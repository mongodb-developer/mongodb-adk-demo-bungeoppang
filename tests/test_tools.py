from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from pymongo import ReturnDocument

from bungeo_agent import tools


class FakeDatabase:
    def __init__(self, **collections: MagicMock) -> None:
        self.collections = collections

    def __getitem__(self, name: str) -> MagicMock:
        return self.collections[name]


def _tool_context() -> SimpleNamespace:
    return SimpleNamespace(session=SimpleNamespace(id="session-123"))


def test_record_visit_trims_user_input_and_records_session(monkeypatch) -> None:
    stalls = MagicMock()
    stalls.find_one.return_value = {
        "_id": "stall-1",
        "neighborhood": "연남동",
    }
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
    assert result["visited_at"] == saved["visited_at"].isoformat()
    assert "_id" not in result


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
    assert result[0]["last_visited_at"] == last_visited_at.isoformat()


def test_record_sighting_sets_coordinates_and_expiry(monkeypatch) -> None:
    sightings = MagicMock()
    monkeypatch.setattr(
        tools,
        "get_database",
        lambda: FakeDatabase(sightings=sightings),
    )

    result = tools.record_sighting(
        _tool_context(),
        "임시 붕어빵",
        37.55,
        126.92,
        "red_bean",
        "망원동",
        validity_hours=2,
    )

    saved = sightings.insert_one.call_args.args[0]
    assert saved["location"] == {
        "type": "Point",
        "coordinates": [126.92, 37.55],
    }
    assert saved["expires_at"] - saved["reported_at"] == timedelta(hours=2)
    assert saved["source_session_id"] == "session-123"
    assert result["expires_at"] == saved["expires_at"].isoformat()


def test_sighting_expiry_index_uses_ttl(monkeypatch) -> None:
    from bungeo_agent import seed_data

    stalls = MagicMock()
    visits = MagicMock()
    sightings = MagicMock()
    playbooks = MagicMock()
    database = FakeDatabase(
        stalls=stalls,
        visits=visits,
        sightings=sightings,
        playbooks=playbooks,
    )
    monkeypatch.setattr(seed_data, "_ensure_search_index", lambda *_args: None)

    seed_data._ensure_indexes(database)

    sightings.create_index.assert_any_call(
        [("expires_at", 1)],
        name="sighting_expiry",
        expireAfterSeconds=0,
    )
