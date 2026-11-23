import io
import json
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse
from unittest.mock import MagicMock

import pytest

from bungeo_agent import geocoding


def _response(monkeypatch, payload: dict) -> MagicMock:
    request = MagicMock()
    request.return_value.__enter__.return_value = io.StringIO(json.dumps(payload))
    monkeypatch.setattr(geocoding, "urlopen", request)
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "test-key")
    return request


def test_geocode_korean_region_uses_google_and_validates_coordinates(monkeypatch) -> None:
    request = _response(
        monkeypatch,
        {
            "status": "OK",
            "results": [{"geometry": {"location": {"lat": 37.41, "lng": 126.68}}}],
        },
    )

    assert geocoding.geocode_location(" 인천 연수구 ") == (37.41, 126.68)
    url = urlparse(request.call_args.args[0])
    assert url.scheme == "https"
    assert url.netloc == "maps.googleapis.com"
    assert parse_qs(url.query) == {
        "address": ["인천 연수구"],
        "language": ["ko"],
        "region": ["kr"],
        "key": ["test-key"],
    }
    assert request.call_args.kwargs["timeout"] == 10


def test_hongdoubing_geocoding_uses_taiwan_bias_and_english(monkeypatch) -> None:
    monkeypatch.setenv("DEMO_THEME", "hongdoubing")
    request = _response(monkeypatch, {
        "status": "OK",
        "results": [{"geometry": {"location": {"lat": 25.0188448, "lng": 121.5367001}}}],
    })
    assert geocoding.geocode_location("NTU, Taipei, Taiwan") == (
        25.0188448, 121.5367001,
    )
    parameters = parse_qs(urlparse(request.call_args.args[0]).query)
    assert parameters["language"] == ["en"]
    assert parameters["region"] == ["tw"]


@pytest.mark.parametrize(
    ("payload", "error", "message"),
    [
        ({"status": "ZERO_RESULTS"}, ValueError, "not found"),
        ({"status": "REQUEST_DENIED", "error_message": "test-key"}, RuntimeError,
         "REQUEST_DENIED"),
        ({"status": "OK", "results": [{}, {}]}, ValueError, "ambiguous"),
        ({"status": "OK", "results": [{"partial_match": True}]}, ValueError,
         "partially matched"),
        ({"status": "OK", "results": [
            {"geometry": {"location": {"lat": 91, "lng": 126.68}}}
        ]}, RuntimeError, "invalid coordinates"),
    ],
)
def test_geocode_rejects_errors_and_unreliable_results(
    monkeypatch, payload: dict, error: type[Exception], message: str
) -> None:
    _response(monkeypatch, payload)
    with pytest.raises(error, match=message) as caught:
        geocoding.geocode_location("인천 연수구")
    assert "test-key" not in str(caught.value)


def test_geocode_requires_separate_maps_key(monkeypatch) -> None:
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GOOGLE_MAPS_API_KEY"):
        geocoding.geocode_location("인천 연수구")


def test_geocode_http_error_does_not_expose_key(monkeypatch) -> None:
    request = _response(monkeypatch, {})
    request.side_effect = HTTPError(
        "https://maps.googleapis.com/?key=test-key", 403, "Denied", {}, None
    )
    with pytest.raises(RuntimeError, match="HTTP error 403") as caught:
        geocoding.geocode_location("인천 연수구")
    assert "test-key" not in str(caught.value)
    assert caught.value.__suppress_context__
