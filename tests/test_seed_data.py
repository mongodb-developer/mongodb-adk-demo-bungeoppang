from datetime import datetime, timedelta, timezone

import pytest

from bungeo_agent.seed_data import (
    VECTOR_SEARCH_INDEX_DEFINITION,
    load_seed_data,
    prepare_seed_data,
)


def test_seed_data_has_a_recent_custard_visit() -> None:
    seed = load_seed_data()

    visit = next(
        visit
        for visit in seed["visits"]
        if visit["filling"] == "custard" and visit["days_ago"] <= 7
    )
    assert visit["stall_name"] == "연남 붕어빵 (데모)"
    assert visit["neighborhood"] == "연남동"


def test_seeded_stalls_have_geojson_points_and_offerings() -> None:
    seed = load_seed_data()

    assert seed["stalls"]
    for stall in seed["stalls"]:
        point = stall["location"]
        assert point["type"] == "Point"
        assert len(point["coordinates"]) == 2
        assert stall["offerings"]


def test_seed_data_uses_atlas_voyage_auto_embedding_without_client_vectors() -> None:
    seed = load_seed_data()
    now = datetime(2026, 11, 20, tzinfo=timezone.utc)

    prepared = prepare_seed_data(seed, now)

    assert prepared["stalls"][0]["is_demo"] is True
    assert "search_text" in prepared["stalls"][0]
    assert "embedding" not in prepared["stalls"][0]
    assert prepared["visits"][0]["visited_at"] == now - timedelta(days=3)
    assert seed["visits"][0]["days_ago"] == 3
    assert VECTOR_SEARCH_INDEX_DEFINITION["fields"][0] == {
        "type": "autoEmbed",
        "path": "search_text",
        "model": "voyage-4",
        "modality": "text",
    }


def test_seed_index_rejects_existing_index_with_incompatible_definition() -> None:
    from bungeo_agent.seed_data import _ensure_search_index

    class ExistingIndexCollection:
        def list_search_indexes(self):
            return [
                {
                    "name": "stalls_vector_index",
                    "type": "vectorSearch",
                    "latestDefinition": {
                        "fields": [
                            {
                                "type": "vector",
                                "path": "embedding",
                                "numDimensions": 768,
                                "similarity": "cosine",
                            }
                        ]
                    },
                }
            ]

        def create_search_index(self, model):
            pytest.fail("Must not create a conflicting index silently.")

    with pytest.raises(RuntimeError, match="Voyage autoEmbed"):
        _ensure_search_index(
            ExistingIndexCollection(),
            "stalls_vector_index",
            "vectorSearch",
            VECTOR_SEARCH_INDEX_DEFINITION,
        )

