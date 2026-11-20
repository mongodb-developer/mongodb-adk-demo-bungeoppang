import copy
import json
import os
from datetime import datetime, timedelta, timezone
from importlib.resources import files
from typing import Any

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.operations import SearchIndexModel


VECTOR_SEARCH_INDEX_DEFINITION = {
    "fields": [
        {
            "type": "autoEmbed",
            "path": "search_text",
            "model": "voyage-4",
            "modality": "text",
        },
        {"type": "filter", "path": "is_demo"},
    ]
}
FULL_TEXT_SEARCH_INDEX_DEFINITION = {
    "mappings": {
        "dynamic": False,
        "fields": {"search_text": {"type": "string"}},
    }
}


def load_seed_data() -> dict[str, list[dict[str, Any]]]:
    seed_path = files("bungeo_agent").joinpath("data/seed.json")
    with seed_path.open("r", encoding="utf-8") as seed_file:
        return json.load(seed_file)


def prepare_seed_data(
    seed: dict[str, list[dict[str, Any]]],
    now: datetime | None = None,
) -> dict[str, list[dict[str, Any]]]:
    prepared = copy.deepcopy(seed)
    seed_time = now or datetime.now(timezone.utc)
    for visit in prepared["visits"]:
        days_ago = visit.pop("days_ago")
        visit["visited_at"] = seed_time - timedelta(days=days_ago)

    for stall in prepared["stalls"]:
        stall["is_demo"] = True

    return prepared


def _ensure_search_index(
    collection: Collection[dict[str, Any]],
    index_name: str,
    index_type: str,
    definition: dict[str, Any],
) -> None:
    for existing in collection.list_search_indexes():
        if existing["name"] != index_name:
            continue
        existing_type = existing.get("type")
        existing_definition = existing.get(
            "latestDefinition",
            existing.get("definition", {}),
        )
        if existing_type != index_type:
            raise RuntimeError(
                f"Search index {index_name!r} exists as {existing_type!r}; "
                f"expected {index_type!r}. Replace it in Atlas before reseeding."
            )
        if index_type == "vectorSearch":
            expected_fields = definition["fields"]
            actual_fields = existing_definition.get("fields", [])
            if not all(field in actual_fields for field in expected_fields):
                raise RuntimeError(
                    f"Search index {index_name!r} does not match the Voyage "
                    "autoEmbed definition. Replace it in Atlas before reseeding."
                )
        elif (
            existing_definition.get("mappings", {}).get("fields", {}).get(
                "search_text", {}
            )
            != definition["mappings"]["fields"]["search_text"]
        ):
            raise RuntimeError(
                f"Search index {index_name!r} does not index search_text. "
                "Replace it in Atlas before reseeding."
            )
        return
    collection.create_search_index(
        SearchIndexModel(
            name=index_name,
            type=index_type,
            definition=definition,
        )
    )


def _ensure_indexes(database: Any) -> None:
    stalls = database["stalls"]
    stalls.create_index([("location", "2dsphere")], name="location_2dsphere")
    _ensure_search_index(
        stalls,
        "stalls_vector_index",
        "vectorSearch",
        VECTOR_SEARCH_INDEX_DEFINITION,
    )
    _ensure_search_index(
        stalls,
        "stalls_search_index",
        "search",
        FULL_TEXT_SEARCH_INDEX_DEFINITION,
    )

    database["visits"].create_index(
        [("user_id", 1), ("visited_at", -1), ("filling", 1)],
        name="user_visit_time_filling",
    )
    database["sightings"].create_index(
        [("location", "2dsphere")],
        name="sighting_location_2dsphere",
    )
    database["sightings"].create_index(
        [("expires_at", 1)],
        name="sighting_expiry",
        expireAfterSeconds=0,
    )
    database["playbooks"].create_index(
        [("task", 1), ("version", 1)],
        name="playbook_task_version",
    )


def seed_database() -> None:
    load_dotenv()
    uri = os.getenv("MONGODB_URI")
    if not uri:
        raise RuntimeError("Set MONGODB_URI. See .env.example.")

    database_name = os.getenv("MONGODB_DATABASE", "bungeo_demo")
    seed = prepare_seed_data(load_seed_data())
    with MongoClient(uri, timeoutMS=10_000) as client:
        database = client[database_name]
        for collection_name, documents in seed.items():
            collection = database[collection_name]
            for document in documents:
                collection.replace_one(
                    {"_id": document["_id"]},
                    document,
                    upsert=True,
                )
        _ensure_indexes(database)

    print(f"Seeded demo data and search indexes in database '{database_name}'.")


if __name__ == "__main__":
    seed_database()
