import json
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from pymongo import ReturnDocument
from pymongo.client_session import ClientSession
from pymongo.database import Database

from bungeo_agent.geocoding import geocode_location


STALL_LOCATION_FIELDS = (
    "location",
    "location_description",
    "location_attribution",
    "location_note",
)


def _find_stall(
    database: Database,
    stall_name: str,
    neighborhood: str | None,
    session: ClientSession | None = None,
) -> dict[str, Any] | None:
    query = {"name": stall_name}
    if neighborhood:
        query["neighborhood"] = neighborhood
    matches = list(
        database["stalls"].find(
            query, {"_id": 1, "neighborhood": 1, "location": 1}, session=session
        ).limit(2)
    )
    if len(matches) > 1:
        raise ValueError("Multiple stalls have this name. Specify the neighborhood.")
    return matches[0] if matches else None


def resolve_stall_location(
    database: Database,
    stall_name: str,
    neighborhood: str | None,
    location_description: str | None,
) -> dict[str, Any]:
    """Resolve coordinates before starting the stall/visit transaction."""
    existing = _find_stall(database, stall_name, neighborhood)
    if existing is None and not neighborhood:
        raise ValueError("Provide the visited neighborhood to register a new stall.")
    if location_description is None and existing and existing.get("location"):
        return {}
    description = (
        location_description
        or neighborhood
        or (existing.get("neighborhood") if existing else None)
    )
    if not description:
        raise ValueError("Provide the stall's region or address to save its location.")
    latitude, longitude = geocode_location(description)
    return {
        "location": {"type": "Point", "coordinates": [longitude, latitude]},
        "location_description": description,
        "location_attribution": "Google Maps",
        "location_note": (
            "Reference point for the reported location; "
            "may not be the stall's exact position."
        ),
    }


def stall_search_text_stage() -> dict[str, Any]:
    return {
        "$set": {
            "search_text": {
                "$concat": [
                    "$search_text_base",
                    {
                        "$reduce": {
                            "input": {"$ifNull": ["$observations", []]},
                            "initialValue": "",
                            "in": {
                                "$concat": [
                                    "$$value",
                                    "\nUser-reported observation: ",
                                    "$$this.note",
                                ]
                            },
                        }
                    },
                ]
            }
        }
    }


def update_stall_from_visit(
    database: Database,
    visit: dict[str, Any],
    filling_label: str,
    session: ClientSession,
    location_fields: dict[str, Any],
) -> dict[str, Any]:
    observation = {
        "visit_id": visit["_id"],
        "user_id": visit["user_id"],
        "source_session_id": visit["source_session_id"],
        "observed_at": visit["visited_at"],
        "filling": visit["filling"],
        "note": visit["note"],
    }
    return update_stall_knowledge(
        database, visit["stall_name"], visit["neighborhood"], observation,
        filling_label, session, location_fields,
    )


def update_stall_knowledge(
    database: Database,
    stall_name: str,
    neighborhood: str | None,
    observation: dict[str, Any],
    filling_label: str | None,
    session: ClientSession | None = None,
    location_fields: dict[str, Any] | None = None,
) -> dict[str, Any]:
    stalls = database["stalls"]
    existing = _find_stall(database, stall_name, neighborhood, session)
    if existing:
        stall_id = existing["_id"]
        neighborhood = existing.get("neighborhood") or neighborhood
    else:
        if not neighborhood:
            raise ValueError("Provide the visited neighborhood to register a new stall.")
        identity = json.dumps([stall_name, neighborhood], ensure_ascii=False)
        stall_id = f"stall-{uuid5(NAMESPACE_URL, identity).hex}"

    offerings = (
        [{"filling": observation["filling"], "label": filling_label}]
        if filling_label is not None else []
    )
    observed_at = observation["observed_at"]
    base_text = f"{stall_name} {neighborhood or ''}".strip()
    pipeline = [
        {
            "$set": {
                "name": {"$ifNull": ["$name", {"$literal": stall_name}]},
                "neighborhood": {
                    "$ifNull": ["$neighborhood", {"$literal": neighborhood}]
                },
                "is_demo": {"$ifNull": ["$is_demo", True]},
                "data_source": {
                    "$ifNull": ["$data_source", "seed" if existing else "user_report"]
                },
                "created_at": {"$ifNull": ["$created_at", observed_at]},
                "updated_at": observed_at,
                "search_text_base": {
                    "$ifNull": [
                        "$search_text_base",
                        {"$ifNull": ["$search_text", {"$literal": base_text}]},
                    ]
                },
                "offerings": {
                    "$setUnion": [
                        {"$ifNull": ["$offerings", []]},
                        {"$literal": offerings},
                    ]
                },
                "observations": {
                    "$slice": [
                        {
                            "$concatArrays": [
                                {"$ifNull": ["$observations", []]},
                                {"$literal": [observation]},
                            ]
                        },
                        -3,
                    ]
                },
            }
        },
        stall_search_text_stage(),
    ]
    for key, value in (location_fields or {}).items():
        pipeline[0]["$set"][key] = {"$literal": value}
    stall = stalls.find_one_and_update(
        {"_id": stall_id},
        pipeline,
        upsert=True,
        return_document=ReturnDocument.AFTER,
        projection={
            "_id": 1, "neighborhood": 1,
            **{key: 1 for key in STALL_LOCATION_FIELDS},
        },
        session=session,
    )
    if stall is None:
        raise RuntimeError("Failed to save stall knowledge.")
    return stall
