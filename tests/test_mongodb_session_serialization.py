import json

from google.adk.integrations.mongodb import _session_service

from bungeo_agent.mongodb_session_serialization import (
    serialize_session_state,
    use_unicode_session_state_serialization,
)


def test_session_state_json_keeps_korean_and_round_trips() -> None:
    state = {"working_context": {"location_description": "연남동"}}

    encoded = serialize_session_state(state)

    assert "연남동" in encoded
    assert "\\u" not in encoded
    assert json.loads(encoded) == state


def test_adk_session_service_uses_unicode_state_serializer(monkeypatch) -> None:
    original = _session_service._dumps_state
    monkeypatch.setattr(_session_service, "_dumps_state", original)

    use_unicode_session_state_serialization()

    encoded = _session_service._dumps_state(
        {"location_description": "연남동"}
    )
    assert "연남동" in encoded
