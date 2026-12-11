from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from pymongo import ReturnDocument
import pytest

from bungeo_agent import stall_memory, tools


class FakeDatabase:
    def __init__(self, **collections: MagicMock) -> None:
        self.collections = collections
        self.client = MagicMock()
        session = self.client.start_session.return_value.__enter__.return_value
        session.with_transaction.side_effect = lambda callback: callback(session)

    def __getitem__(self, name: str) -> MagicMock:
        return self.collections[name]


def _tool_context() -> SimpleNamespace:
    return SimpleNamespace(session=SimpleNamespace(id="session-123"))


def test_hongdoubing_visit_saves_english_label_and_canonical_filling(
    monkeypatch,
) -> None:
    monkeypatch.setenv("DEMO_THEME", "hongdoubing")
    stalls = MagicMock()
    existing = {
        "_id": "stall-taipei-taro", "neighborhood": "Da'an District, Taipei",
        "location": {"type": "Point", "coordinates": [121.5338416, 25.0168952]},
    }
    stalls.find.return_value.limit.return_value = [existing]
    stalls.find_one_and_update.return_value = existing
    visits = MagicMock()
    monkeypatch.setattr(
        tools, "get_database", lambda: FakeDatabase(stalls=stalls, visits=visits),
    )
    tools.record_visit(
        "NTU Main Gate Taro Wheel Cakes", "Taro wheel cakes", 5,
        "Soft, with plenty of taro.", _tool_context(),
        neighborhood="Da'an District, Taipei",
    )
    saved = visits.insert_one.call_args.args[0]
    assert saved["filling"] == "taro"
    pipeline = stalls.find_one_and_update.call_args.args[1]
    assert pipeline[0]["$set"]["offerings"]["$setUnion"][1]["$literal"] == [
        {"filling": "taro", "label": "Taro"},
    ]


def test_hongdoubing_preference_normalizes_english_label(monkeypatch) -> None:
    monkeypatch.setenv("DEMO_THEME", "hongdoubing")
    profiles = MagicMock()
    profiles.find_one_and_update.return_value = {}
    monkeypatch.setattr(tools, "get_database", lambda: FakeDatabase(profiles=profiles))
    tools.update_preference("favorite_fillings", "Red bean", _tool_context())
    update = profiles.find_one_and_update.call_args.args[1]
    assert update["$addToSet"]["preferences.favorite_fillings"] == "red_bean"


@pytest.mark.parametrize(
    ("category", "value", "action"),
    [
        ("bite_order", "tail_first", "set"),
        ("favorite_fillings", "kimchi", "add"),
        ("favorite_fillings", "pizza", "add"),
    ],
)
def test_hongdoubing_rejects_korean_theme_preferences_before_writing(
    monkeypatch, category, value, action,
) -> None:
    monkeypatch.setenv("DEMO_THEME", "hongdoubing")
    database = MagicMock()
    monkeypatch.setattr(tools, "get_database", database)
    with pytest.raises(ValueError, match="category must be|Unsupported filling"):
        tools.update_preference(category, value, _tool_context(), action)
    database.assert_not_called()


@pytest.fixture
def stall_geocoder(monkeypatch) -> MagicMock:
    lookup = MagicMock(return_value=(37.41, 126.68))
    monkeypatch.setattr(stall_memory, "geocode_location", lookup)
    return lookup


def test_record_visit_trims_user_input_and_records_session(
    monkeypatch, stall_geocoder,
) -> None:
    stalls = MagicMock()
    existing = {"_id": "stall-1", "neighborhood": "연남동"}
    stalls.find.return_value.limit.return_value = [existing]
    stalls.find_one_and_update.return_value = existing
    visits = MagicMock()
    monkeypatch.setattr(
        tools,
        "get_database",
        lambda: FakeDatabase(stalls=stalls, visits=visits),
    )

    result = tools.record_visit(
        " 연남 붕어빵 ",
        "custard",
        5,
        " 맛있었어요 ",
        _tool_context(),
    )

    saved = visits.insert_one.call_args.args[0]
    assert saved["stall_name"] == "연남 붕어빵"
    assert saved["neighborhood"] == "연남동"
    assert saved["note"] == "맛있었어요"
    assert saved["source_session_id"] == "session-123"
    assert saved["stall_id"] == "stall-1"
    assert visits.insert_one.call_args.kwargs["session"] is (
        stalls.find_one_and_update.call_args.kwargs["session"]
    )
    assert result["visited_at"] == saved["visited_at"].astimezone(
        timezone(timedelta(hours=9))
    ).isoformat()
    assert "_id" not in result


def test_record_visit_registers_new_stall_with_observation_subset(
    monkeypatch, stall_geocoder,
) -> None:
    stalls = MagicMock()
    stalls.find.return_value.limit.return_value = []
    stalls.find_one_and_update.side_effect = lambda query, *_args, **_kwargs: {
        "_id": query["_id"], "neighborhood": "인천 연수구"
    }
    visits = MagicMock()
    monkeypatch.setattr(
        tools, "get_database", lambda: FakeDatabase(stalls=stalls, visits=visits)
    )

    result = tools.record_visit(
        " 인천붕어빵 ", "팥", 5, "$쫀득하고 사장님이 지드래곤 닮았다",
        _tool_context(), neighborhood=" 인천 연수구 ",
    )

    query, pipeline = stalls.find_one_and_update.call_args.args
    observation = pipeline[0]["$set"]["observations"]["$slice"][0][
        "$concatArrays"
    ][1]["$literal"][0]
    saved = visits.insert_one.call_args.args[0]
    assert result["stall_id"] == query["_id"]
    assert observation == {
        "visit_id": saved["_id"],
        "user_id": saved["user_id"],
        "source_session_id": saved["source_session_id"],
        "observed_at": saved["visited_at"],
        "filling": "red_bean",
        "note": saved["note"],
    }
    assert "rating" not in observation
    stall_geocoder.assert_called_once_with("인천 연수구")
    assert pipeline[0]["$set"]["location"] == {
        "$literal": {"type": "Point", "coordinates": [126.68, 37.41]}
    }
    assert "description" not in pipeline[0]["$set"]


def test_record_visit_requires_neighborhood_for_unknown_stall(monkeypatch) -> None:
    stalls = MagicMock()
    stalls.find.return_value.limit.return_value = []
    visits = MagicMock()
    monkeypatch.setattr(
        tools, "get_database", lambda: FakeDatabase(stalls=stalls, visits=visits)
    )

    with pytest.raises(ValueError, match="visited neighborhood"):
        tools.record_visit("새 붕어빵", "custard", 4, "맛있다", _tool_context())

    stalls.find_one_and_update.assert_not_called()
    visits.insert_one.assert_not_called()


def test_record_visit_rejects_ambiguous_stall_name(monkeypatch) -> None:
    stalls = MagicMock()
    stalls.find.return_value.limit.return_value = [
        {"_id": "stall-1", "neighborhood": "연남동"},
        {"_id": "stall-2", "neighborhood": "망원동"},
    ]
    visits = MagicMock()
    monkeypatch.setattr(
        tools, "get_database", lambda: FakeDatabase(stalls=stalls, visits=visits)
    )

    with pytest.raises(ValueError, match="Multiple stalls"):
        tools.record_visit("붕어빵", "custard", 4, "맛있다", _tool_context())

    visits.insert_one.assert_not_called()


def test_update_preference_uses_atomic_add_and_tracks_session(monkeypatch) -> None:
    profiles = MagicMock()
    profiles.find_one_and_update.return_value = {
        "_id": "demo-user",
        "preferences": {"favorite_fillings": ["custard"]},
        "updated_at": datetime(2026, 11, 20, tzinfo=timezone.utc),
    }
    monkeypatch.setattr(
        tools,
        "get_database",
        lambda: FakeDatabase(profiles=profiles),
    )

    tools.update_preference(
        "favorite_fillings",
        "custard",
        _tool_context(),
    )

    query, update = profiles.find_one_and_update.call_args.args
    options = profiles.find_one_and_update.call_args.kwargs
    assert query == {"_id": "demo-user"}
    assert update["$addToSet"] == {
        "preferences.favorite_fillings": "custard",
        "source_session_ids": "session-123",
    }
    assert update["$setOnInsert"] == {"_id": "demo-user"}
    assert options == {"upsert": True, "return_document": ReturnDocument.AFTER}


@pytest.mark.parametrize(
    ("filling", "canonical"),
    [
        ("피자붕어빵", "pizza"),
        ("김치붕어빵", "kimchi"),
        ("슈크림붕어빵", "custard"),
        ("팥붕어빵", "red_bean"),
    ],
)
def test_update_preference_normalizes_korean_filling(
    monkeypatch,
    filling: str,
    canonical: str,
) -> None:
    profiles = MagicMock()
    profiles.find_one_and_update.return_value = {"_id": "demo-user"}
    monkeypatch.setattr(
        tools,
        "get_database",
        lambda: FakeDatabase(profiles=profiles),
    )

    tools.update_preference(
        "favorite_fillings",
        filling,
        _tool_context(),
    )

    update = profiles.find_one_and_update.call_args.args[1]
    assert update["$addToSet"]["preferences.favorite_fillings"] == canonical


def test_summarize_visits_groups_by_stall_and_serializes_dates(monkeypatch) -> None:
    last_visited_at = datetime(2026, 11, 20, tzinfo=timezone.utc)
    visits = MagicMock()
    visits.aggregate.return_value = [
        {"stall_name": "연남 붕어빵", "last_visited_at": last_visited_at}
    ]
    monkeypatch.setattr(
        tools,
        "get_database",
        lambda: FakeDatabase(visits=visits),
    )

    result = tools.summarize_visits()

    pipeline = visits.aggregate.call_args.args[0]
    assert pipeline[0]["$match"]["user_id"] == "demo-user"
    assert pipeline[1]["$group"]["_id"] == "$stall_id"
    assert result[0]["last_visited_at"] == "2026-11-20T09:00:00+09:00"


@pytest.mark.parametrize(
    "visited_at",
    [datetime(2026, 12, 11, 16, 2), datetime(2026, 12, 11, 16, 2, tzinfo=timezone.utc)],
)
@pytest.mark.parametrize(
    ("theme", "expected"),
    [
        ("bungeoppang", "2026-12-12T01:02:00+09:00"),
        ("hongdoubing", "2026-12-12T00:02:00+08:00"),
    ],
)
def test_recent_visits_return_local_time_without_changing_query(
    monkeypatch, visited_at, theme, expected,
) -> None:
    monkeypatch.setenv("DEMO_THEME", theme)
    visits = MagicMock()
    visits.find.return_value.sort.return_value.limit.return_value = [
        {"visited_at": visited_at}
    ]
    monkeypatch.setattr(tools, "get_database", lambda: FakeDatabase(visits=visits))

    assert tools.find_recent_visit()[0]["visited_at"] == expected
    cutoff = visits.find.call_args.args[0]["visited_at"]["$gte"]
    assert cutoff.tzinfo == timezone.utc


@pytest.mark.parametrize(
    ("theme", "expected"),
    [
        ("bungeoppang", "2026-12-11T23:02:00+09:00"),
        ("hongdoubing", "2026-12-11T22:02:00+08:00"),
    ],
)
def test_nearby_stall_observations_return_local_time(monkeypatch, theme, expected) -> None:
    monkeypatch.setenv("DEMO_THEME", theme)
    observed_at = datetime(2026, 12, 11, 14, 2)
    stalls = MagicMock()
    stalls.aggregate.return_value = [
        {"name": "demo", "observations": [{"observed_at": observed_at, "note": "crisp"}]}
    ]
    monkeypatch.setattr(tools, "get_database", lambda: FakeDatabase(stalls=stalls))
    context = _tool_context()
    context.state = {}

    results = tools.find_nearby_stalls(context, latitude=25.0, longitude=121.5)

    assert results[0]["observations"] == [{"observed_at": expected, "note": "crisp"}]
    assert stalls.aggregate.return_value[0]["observations"][0]["observed_at"] == observed_at


def test_taiwan_preferences_return_local_time(monkeypatch) -> None:
    monkeypatch.setenv("DEMO_THEME", "hongdoubing")
    profiles = MagicMock()
    profiles.find_one.return_value = {"updated_at": datetime(2026, 12, 11, 14, 2)}
    monkeypatch.setattr(tools, "get_database", lambda: FakeDatabase(profiles=profiles))

    assert tools.get_user_preferences()["updated_at"] == "2026-12-11T22:02:00+08:00"


@pytest.mark.parametrize("filling", ["피자붕어빵", None])
def test_record_stall_saves_report_without_a_visit(
    monkeypatch, filling, stall_geocoder,
) -> None:
    stalls = MagicMock()
    stalls.find.return_value.limit.return_value = []
    stalls.find_one_and_update.side_effect = lambda query, *_args, **_kwargs: {
        "_id": query["_id"], "neighborhood": "인천 연수구"
    }
    monkeypatch.setattr(
        tools, "get_database", lambda: FakeDatabase(stalls=stalls),
    )

    result = tools.record_stall(
        " 인천붕어빵 ", " 인천 연수구 ", " $피자 판다는데 가보고싶어 ",
        _tool_context(), filling=filling,
    )

    query, pipeline = stalls.find_one_and_update.call_args.args
    fields = pipeline[0]["$set"]
    observation = fields["observations"]["$slice"][0]["$concatArrays"][1]["$literal"][0]
    assert result["stall_id"] == query["_id"]
    assert observation["source_type"] == "report"
    assert observation["note"] == "$피자 판다는데 가보고싶어"
    assert observation["source_session_id"] == "session-123"
    assert "visit_id" not in observation
    assert "rating" not in observation
    stall_geocoder.assert_called_once_with("인천 연수구")
    assert fields["location"] == {
        "$literal": {"type": "Point", "coordinates": [126.68, 37.41]}
    }
    assert fields["location_attribution"] == {"$literal": "Google Maps"}
    assert fields["location_description"] == {"$literal": "인천 연수구"}
    assert fields["observations"]["$slice"][1] == -3
    assert fields["offerings"]["$setUnion"][1]["$literal"] == (
        [{"filling": "pizza", "label": "피자"}] if filling else []
    )
    assert result["observed_at"] == observation["observed_at"].astimezone(
        timezone(timedelta(hours=9))
    ).isoformat()
    assert result["filling"] == ("pizza" if filling else None)


def test_record_stall_and_visit_share_existing_stall(
    monkeypatch, stall_geocoder,
) -> None:
    stalls = MagicMock()
    existing = {"_id": "stall-1", "neighborhood": "연남동"}
    stalls.find.return_value.limit.return_value = [existing]
    stalls.find_one_and_update.return_value = existing
    visits = MagicMock()
    monkeypatch.setattr(
        tools, "get_database", lambda: FakeDatabase(stalls=stalls, visits=visits)
    )
    report = tools.record_stall(
        "연남 붕어빵", "연남동", "피자 판다는데 가보고싶어", _tool_context(), "피자"
    )
    visits.insert_one.assert_not_called()
    visit = tools.record_visit(
        "연남 붕어빵", "피자", 5, "먹어봤는데 맛있다", _tool_context(), "연남동"
    )
    assert report["stall_id"] == visit["stall_id"] == "stall-1"
    for call in stalls.find_one_and_update.call_args_list:
        assert call.args[0] == {"_id": "stall-1"}


@pytest.mark.parametrize(
    "arguments",
    [
        {"stall_name": " "},
        {"neighborhood": " "},
        {"note": " "},
        {"filling": "unknown"},
        {"location_description": " "},
    ],
)
def test_record_stall_rejects_invalid_input_before_writing(monkeypatch, arguments) -> None:
    database = MagicMock()
    monkeypatch.setattr(tools, "get_database", database)
    kwargs = {
        "stall_name": "붕어빵", "neighborhood": "연남동", "note": "가보고싶어",
        **arguments,
    }
    with pytest.raises(ValueError):
        tools.record_stall(tool_context=_tool_context(), **kwargs)
    database.assert_not_called()


def test_record_stall_surfaces_failed_write(monkeypatch, stall_geocoder) -> None:
    stalls = MagicMock()
    stalls.find.return_value.limit.return_value = []
    stalls.find_one_and_update.return_value = None
    monkeypatch.setattr(tools, "get_database", lambda: FakeDatabase(stalls=stalls))
    with pytest.raises(RuntimeError, match="Failed to save stall knowledge"):
        tools.record_stall("붕어빵", "연남동", "가보고싶어", _tool_context())


@pytest.mark.parametrize("record_type", ["visit", "stall"])
def test_stall_location_geocodes_description_before_transaction(
    monkeypatch, record_type, stall_geocoder,
) -> None:
    stalls = MagicMock()
    stalls.find.return_value.limit.return_value = []
    visits = MagicMock()
    database = FakeDatabase(stalls=stalls, visits=visits)
    monkeypatch.setattr(tools, "get_database", lambda: database)

    def geocode(description):
        assert description == "$연남동 동교로 123 앞"
        database.client.start_session.assert_not_called()
        return 37.56, 126.92

    stall_geocoder.side_effect = geocode

    def save(query, pipeline, **_kwargs):
        fields = pipeline[0]["$set"]
        return {
            "_id": query["_id"],
            "neighborhood": "연남동",
            **{key: fields[key]["$literal"] for key in stall_memory.STALL_LOCATION_FIELDS},
        }

    stalls.find_one_and_update.side_effect = save
    arguments = {
        "stall_name": "연남 붕어빵",
        "neighborhood": "연남동",
        "note": "슈크림이 꽉 차 있대",
        "filling": "custard",
        "tool_context": _tool_context(),
        "location_description": " $연남동 동교로 123 앞 ",
    }
    if record_type == "visit":
        result = tools.record_visit(**arguments, rating=5)
        assert "location" not in visits.insert_one.call_args.args[0]
    else:
        result = tools.record_stall(**arguments)
        visits.insert_one.assert_not_called()

    assert result["location"] == {"type": "Point", "coordinates": [126.92, 37.56]}
    assert result["location_description"] == "$연남동 동교로 123 앞"
    assert result["location_attribution"] == "Google Maps"
    assert "Reference point" in result["location_note"]
    stall_geocoder.assert_called_once()


@pytest.mark.parametrize("record_type", ["visit", "stall"])
@pytest.mark.parametrize(
    "error",
    [ValueError("Location is ambiguous."), RuntimeError("Google Maps failed.")],
)
def test_stall_geocoding_failure_prevents_all_writes(
    monkeypatch, record_type, error, stall_geocoder,
) -> None:
    stalls = MagicMock()
    stalls.find.return_value.limit.return_value = []
    visits = MagicMock()
    database = FakeDatabase(stalls=stalls, visits=visits)
    monkeypatch.setattr(tools, "get_database", lambda: database)
    stall_geocoder.side_effect = error
    arguments = {
        "stall_name": "붕어빵", "neighborhood": "연남동",
        "filling": "custard", "note": "맛있어", "tool_context": _tool_context(),
    }
    with pytest.raises(type(error), match=str(error)):
        if record_type == "visit":
            tools.record_visit(**arguments, rating=5)
        else:
            tools.record_stall(**arguments)
    stalls.find_one_and_update.assert_not_called()
    visits.insert_one.assert_not_called()
    database.client.start_session.assert_not_called()


@pytest.mark.parametrize("explicit_location", [None, "연남동 동교로 123 앞"])
@pytest.mark.parametrize("record_type", ["visit", "stall"])
def test_existing_coordinates_preserved_unless_location_explicit(
    monkeypatch, explicit_location, record_type, stall_geocoder,
) -> None:
    stalls = MagicMock()
    existing = {
        "_id": "stall-1", "neighborhood": "연남동",
        "location": {"type": "Point", "coordinates": [126.9237, 37.5636]},
    }
    stalls.find.return_value.limit.return_value = [existing]
    stalls.find_one_and_update.return_value = existing
    monkeypatch.setattr(
        tools, "get_database",
        lambda: FakeDatabase(stalls=stalls, visits=MagicMock()),
    )
    arguments = {
        "stall_name": "붕어빵", "neighborhood": "연남동",
        "filling": "custard", "note": "맛있어", "tool_context": _tool_context(),
        "location_description": explicit_location,
    }
    if record_type == "visit":
        tools.record_visit(**arguments, rating=5)
    else:
        tools.record_stall(**arguments)

    fields = stalls.find_one_and_update.call_args.args[1][0]["$set"]
    if explicit_location:
        stall_geocoder.assert_called_once_with(explicit_location)
        assert fields["location"]["$literal"]["coordinates"] == [126.68, 37.41]
    else:
        stall_geocoder.assert_not_called()
        assert "location" not in fields


def test_find_nearby_stalls_allows_50_kilometer_radius(monkeypatch) -> None:
    stalls = MagicMock()
    database = FakeDatabase(stalls=stalls)
    monkeypatch.setattr(tools, "get_database", lambda: database)
    context = _tool_context()
    context.state = {}

    tools.find_nearby_stalls(
        context,
        latitude=37.56,
        longitude=126.92,
        max_distance_meters=50_000,
    )

    assert stalls.aggregate.call_args.args[0][0]["$geoNear"]["maxDistance"] == 50_000
    stalls.aggregate.assert_called_once()


def test_find_nearby_stalls_rejects_radius_above_50_kilometers() -> None:
    context = _tool_context()
    context.state = {}

    with pytest.raises(ValueError, match="between 1 and 50000"):
        tools.find_nearby_stalls(
            context,
            latitude=37.56,
            longitude=126.92,
            max_distance_meters=50_001,
        )


def test_find_nearby_stalls_geocodes_region_without_persisting_google_coordinates(
    monkeypatch,
) -> None:
    stalls = MagicMock()
    stalls.aggregate.return_value = [{"name": "demo", "distance_meters": 120}]
    database = FakeDatabase(stalls=stalls)
    monkeypatch.setattr(tools, "get_database", lambda: database)
    lookup = MagicMock(return_value=(37.41, 126.68))
    monkeypatch.setattr(tools, "geocode_location", lookup)
    context = _tool_context()
    context.state = {
        "working_context": {"location_description": "인천 연수구", "filling": "custard"}
    }

    result = tools.find_nearby_stalls(context)

    lookup.assert_called_once_with("인천 연수구")
    geo = stalls.aggregate.call_args.args[0][0]["$geoNear"]
    assert geo["near"]["coordinates"] == [126.68, 37.41]
    assert geo["query"]["offerings.filling"] == "custard"
    assert result[0]["query_location_attribution"] == "Google Maps"
    assert "latitude" not in context.state["working_context"]
    assert "longitude" not in context.state["working_context"]


def test_nearby_search_saves_explicit_filling_without_remember_call(monkeypatch) -> None:
    stalls = MagicMock()
    monkeypatch.setattr(tools, "get_database", lambda: FakeDatabase(stalls=stalls))
    monkeypatch.setattr(tools, "geocode_location", lambda _: (37.5, 127.03))
    context = _tool_context()
    context.state = {
        "working_context": {
            "location_description": "서울특별시 강남구 테헤란로7길 22",
            "filling": "custard",
        }
    }

    tools.find_nearby_stalls(context, filling="pizza")

    assert stalls.aggregate.call_args.args[0][0]["$geoNear"]["query"][
        "offerings.filling"
    ] == "pizza"
    assert context.state["working_context"] == {
        "location_description": "서울특별시 강남구 테헤란로7길 22",
        "filling": "pizza",
    }


def test_nearby_search_does_not_save_constraints_on_failure(monkeypatch) -> None:
    stalls = MagicMock()
    stalls.aggregate.side_effect = RuntimeError("database unavailable")
    monkeypatch.setattr(tools, "get_database", lambda: FakeDatabase(stalls=stalls))
    monkeypatch.setattr(tools, "geocode_location", lambda _: (37.5, 127.03))
    context = _tool_context()
    context.state = {"working_context": {"location_description": "서울", "filling": "custard"}}

    with pytest.raises(RuntimeError, match="database unavailable"):
        tools.find_nearby_stalls(context, location_description="강남", filling="pizza")

    assert context.state["working_context"] == {
        "location_description": "서울", "filling": "custard"
    }


def test_nearby_search_updates_explicit_location_and_clears_old_coordinates(
    monkeypatch,
) -> None:
    monkeypatch.setattr(tools, "get_database", lambda: FakeDatabase(stalls=MagicMock()))
    monkeypatch.setattr(tools, "geocode_location", lambda _: (37.5, 127.03))
    context = _tool_context()
    context.state = {
        "working_context": {
            "location_description": "연남동", "latitude": 37.56,
            "longitude": 126.92, "filling": "custard",
        }
    }

    tools.find_nearby_stalls(context, location_description="강남")

    assert context.state["working_context"] == {
        "location_description": "강남", "filling": "custard"
    }


def test_nearby_search_explicit_coordinates_replace_old_location(monkeypatch) -> None:
    monkeypatch.setattr(tools, "get_database", lambda: FakeDatabase(stalls=MagicMock()))
    context = _tool_context()
    context.state = {"working_context": {"location_description": "연남동", "filling": "custard"}}

    tools.find_nearby_stalls(context, latitude=37.5, longitude=127.03)

    assert context.state["working_context"] == {
        "latitude": 37.5, "longitude": 127.03, "filling": "custard"
    }


def test_nearby_stalls_keeps_stall_reference_note_when_query_is_geocoded(
    monkeypatch,
) -> None:
    stalls = MagicMock()
    stalls.aggregate.return_value = [{
        "name": "붕어빵", "distance_meters": 120,
        "location_attribution": "Google Maps",
        "location_note": "Reference point for 연남동, not exact.",
    }]
    monkeypatch.setattr(tools, "get_database", lambda: FakeDatabase(stalls=stalls))
    monkeypatch.setattr(tools, "geocode_location", lambda _: (37.56, 126.92))
    context = _tool_context()
    context.state = {}

    result = tools.find_nearby_stalls(context, location_description="연남동")

    assert result[0]["location_note"] == "Reference point for 연남동, not exact."
    assert result[0]["query_location_attribution"] == "Google Maps"
    assert "not user GPS" in result[0]["distance_note"]
    projection = stalls.aggregate.call_args.args[0][1]["$project"]
    assert projection["location_note"] == 1
    assert projection["location_description"] == 1


def test_new_location_clears_previous_coordinates_and_uses_new_region(monkeypatch) -> None:
    context = _tool_context()
    context.state = {
        "working_context": {
            "location_description": "연남동",
            "latitude": 37.56,
            "longitude": 126.92,
            "filling": "custard",
        }
    }
    tools.remember_context(context, location_description="인천 연수구")
    assert context.state["working_context"] == {
        "location_description": "인천 연수구", "filling": "custard"
    }
    lookup = MagicMock(return_value=(37.41, 126.68))
    monkeypatch.setattr(tools, "geocode_location", lookup)
    monkeypatch.setattr(
        tools, "get_database",
        lambda: FakeDatabase(stalls=MagicMock()),
    )

    tools.find_nearby_stalls(context, location_description="인천 연수구")

    lookup.assert_called_once_with("인천 연수구")


def test_indexes_only_require_stalls_and_visits(monkeypatch) -> None:
    from bungeo_agent import seed_data

    stalls = MagicMock()
    visits = MagicMock()
    database = FakeDatabase(
        stalls=stalls,
        visits=visits,
    )
    monkeypatch.setattr(seed_data, "_ensure_search_index", lambda *_args: None)

    seed_data._ensure_indexes(database)

    stalls.create_index.assert_called_once()
    visits.create_index.assert_called_once()
