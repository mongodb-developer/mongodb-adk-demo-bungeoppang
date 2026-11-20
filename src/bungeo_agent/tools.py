from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from google.adk.tools import ToolContext
from pymongo import ReturnDocument

from bungeo_agent.database import DEMO_USER_ID, get_database


ALLOWED_FILLINGS = {"custard", "red_bean", "pizza"}
ALLOWED_TEXTURES = {"crispy", "soft", "moist", "chewy"}
ALLOWED_BITE_ORDERS = {"head_first", "tail_first", "depends"}
PREFERENCE_CATEGORIES = {
    "favorite_fillings",
    "preferred_texture",
    "bite_order",
}


def _iso_dates(document: dict[str, Any]) -> dict[str, Any]:
    for key, value in document.items():
        if isinstance(value, datetime):
            document[key] = value.isoformat()
    return document


def find_recent_visit(filling: str | None = None, days: int = 7) -> list[dict[str, Any]]:
    """Find the user's recent visits, optionally filtered by filling.

    Filling values are custard, red_bean, or pizza.
    """
    if not 1 <= days <= 90:
        raise ValueError("days must be between 1 and 90.")
    if filling is not None and filling not in ALLOWED_FILLINGS:
        raise ValueError(f"Unsupported filling: {filling}.")

    query: dict[str, Any] = {
        "user_id": DEMO_USER_ID,
        "visited_at": {"$gte": datetime.now(timezone.utc) - timedelta(days=days)},
    }
    if filling:
        query["filling"] = filling

    visits = (
        get_database()["visits"]
        .find(query, {"_id": 0})
        .sort("visited_at", -1)
        .limit(10)
    )
    return [_iso_dates(visit) for visit in visits]


def record_visit(
    stall_name: str,
    filling: str,
    rating: int,
    note: str,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Record a completed bungeoppang visit the user explicitly describes."""
    if filling not in ALLOWED_FILLINGS:
        raise ValueError(f"filling must be one of {sorted(ALLOWED_FILLINGS)}.")
    if not 1 <= rating <= 5:
        raise ValueError("rating must be between 1 and 5.")
    if not stall_name.strip() or not note.strip():
        raise ValueError("stall_name and note must not be empty.")

    database = get_database()
    stall = database["stalls"].find_one(
        {"name": stall_name.strip()},
        {"_id": 1, "neighborhood": 1},
    )
    visit = {
        "_id": f"visit-{uuid4().hex}",
        "user_id": DEMO_USER_ID,
        "stall_id": stall["_id"] if stall else None,
        "stall_name": stall_name.strip(),
        "neighborhood": stall.get("neighborhood") if stall else None,
        "filling": filling,
        "visited_at": datetime.now(timezone.utc),
        "rating": rating,
        "note": note.strip(),
        "source_session_id": tool_context.session.id,
    }
    database["visits"].insert_one(visit)
    return _iso_dates({key: value for key, value in visit.items() if key != "_id"})


def summarize_visits(days: int = 120) -> list[dict[str, Any]]:
    """Aggregate visit counts and average ratings by stall for a recent period."""
    if not 1 <= days <= 730:
        raise ValueError("days must be between 1 and 730.")

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    pipeline = [
        {
            "$match": {
                "user_id": DEMO_USER_ID,
                "visited_at": {"$gte": cutoff},
            }
        },
        {
            "$group": {
                "_id": "$stall_id",
                "stall_name": {"$last": "$stall_name"},
                "visit_count": {"$sum": 1},
                "average_rating": {"$avg": "$rating"},
                "last_visited_at": {"$max": "$visited_at"},
            }
        },
        {"$sort": {"visit_count": -1, "last_visited_at": -1}},
        {"$limit": 10},
        {"$project": {"_id": 0}},
    ]
    return [
        _iso_dates(row)
        for row in get_database()["visits"].aggregate(pipeline)
    ]


def get_user_preferences() -> dict[str, Any]:
    """Return the user's confirmed bungeoppang preferences."""
    profile = get_database()["profiles"].find_one(
        {"_id": DEMO_USER_ID},
        {"_id": 0},
    )
    return profile or {"message": "No saved preferences."}


def update_preference(
    category: str,
    value: str,
    tool_context: ToolContext,
    action: str = "add",
) -> dict[str, Any]:
    """Add, remove, or set a user preference after they confirm or correct it.

    Categories: favorite_fillings, preferred_texture, bite_order.
    """
    if category not in PREFERENCE_CATEGORIES:
        raise ValueError(f"category must be one of {sorted(PREFERENCE_CATEGORIES)}.")
    if category == "favorite_fillings" and value not in ALLOWED_FILLINGS:
        raise ValueError(f"value must be one of {sorted(ALLOWED_FILLINGS)}.")
    if category == "preferred_texture" and value not in ALLOWED_TEXTURES:
        raise ValueError(f"value must be one of {sorted(ALLOWED_TEXTURES)}.")

    database = get_database()
    profiles = database["profiles"]
    if category == "bite_order":
        if value not in ALLOWED_BITE_ORDERS:
            raise ValueError(f"value must be one of {sorted(ALLOWED_BITE_ORDERS)}.")
        if action != "set":
            raise ValueError("bite_order only supports action='set'.")
        update = {"$set": {f"preferences.{category}": value}}
    else:
        if action == "add":
            update = {"$addToSet": {f"preferences.{category}": value}}
        elif action == "remove":
            update = {"$pull": {f"preferences.{category}": value}}
        else:
            raise ValueError("List preferences support action='add' or 'remove'.")

    update.setdefault("$set", {})["updated_at"] = datetime.now(timezone.utc)
    update.setdefault("$addToSet", {})["source_session_ids"] = (
        tool_context.session.id
    )
    profile = profiles.find_one_and_update(
        {"_id": DEMO_USER_ID},
        {
            **update,
            "$setOnInsert": {"_id": DEMO_USER_ID},
        },
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return _iso_dates(profile)


def remember_context(
    tool_context: ToolContext,
    location_description: str | None = None,
    filling: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
) -> dict[str, Any]:
    """Remember temporary location and filling constraints for this session."""
    if (latitude is None) != (longitude is None):
        raise ValueError("latitude and longitude must be provided together.")
    if latitude is not None and not -90 <= latitude <= 90:
        raise ValueError("latitude must be between -90 and 90.")
    if longitude is not None and not -180 <= longitude <= 180:
        raise ValueError("longitude must be between -180 and 180.")
    if filling is not None and filling not in ALLOWED_FILLINGS:
        raise ValueError(f"Unsupported filling: {filling}.")
    if not any((location_description, filling, latitude is not None)):
        raise ValueError("Provide at least one location or filling constraint.")

    context = dict(tool_context.state.get("working_context", {}))
    if location_description is not None:
        context["location_description"] = location_description.strip()
    if latitude is not None and longitude is not None:
        context["latitude"] = latitude
        context["longitude"] = longitude
    if filling is not None:
        context["filling"] = filling
    tool_context.state["working_context"] = context
    return context


def find_nearby_stalls(
    tool_context: ToolContext,
    latitude: float | None = None,
    longitude: float | None = None,
    filling: str | None = None,
    max_distance_meters: int = 1500,
) -> list[dict[str, Any]]:
    """Find nearby demo stalls and unexpired stall sightings.

    When coordinates are omitted, use coordinates previously saved in this
    session's working context. Coordinates use latitude, longitude input order.
    """
    context = tool_context.state.get("working_context", {})
    latitude = latitude if latitude is not None else context.get("latitude")
    longitude = longitude if longitude is not None else context.get("longitude")
    filling = filling if filling is not None else context.get("filling")
    if latitude is None or longitude is None:
        return [{"message": "Share a location or latitude/longitude first."}]
    if not -90 <= latitude <= 90:
        raise ValueError("latitude must be between -90 and 90.")
    if not -180 <= longitude <= 180:
        raise ValueError("longitude must be between -180 and 180.")
    if not 1 <= max_distance_meters <= 10_000:
        raise ValueError("max_distance_meters must be between 1 and 10000.")
    if filling is not None and filling not in ALLOWED_FILLINGS:
        raise ValueError(f"Unsupported filling: {filling}.")

    database = get_database()
    near = {
        "type": "Point",
        "coordinates": [longitude, latitude],
    }
    now = datetime.now(timezone.utc)
    stall_query: dict[str, Any] = {"is_demo": True}
    sighting_query: dict[str, Any] = {"expires_at": {"$gt": now}}
    if filling:
        stall_query["offerings.filling"] = filling
        sighting_query["filling"] = filling

    results: list[dict[str, Any]] = []
    for collection_name, query, source in (
        ("stalls", stall_query, "seeded_stall"),
        ("sightings", sighting_query, "temporary_sighting"),
    ):
        pipeline = [
            {
                "$geoNear": {
                    "near": near,
                    "key": "location",
                    "distanceField": "distance_meters",
                    "maxDistance": max_distance_meters,
                    "spherical": True,
                    "query": query,
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "name": 1,
                    "stall_name": 1,
                    "neighborhood": 1,
                    "offerings": 1,
                    "filling": 1,
                    "location": 1,
                    "description": 1,
                    "queue_note": 1,
                    "reported_at": 1,
                    "expires_at": 1,
                    "distance_meters": 1,
                }
            },
            {"$limit": 5},
        ]
        for row in database[collection_name].aggregate(pipeline):
            row["source"] = source
            results.append(_iso_dates(row))

    return sorted(results, key=lambda row: row["distance_meters"])[:5]


def record_sighting(
    tool_context: ToolContext,
    stall_name: str,
    latitude: float,
    longitude: float,
    filling: str,
    neighborhood: str,
    validity_hours: int = 24,
) -> dict[str, Any]:
    """Record a user-reported temporary stall location with an expiry time."""
    if not stall_name.strip() or not neighborhood.strip():
        raise ValueError("stall_name and neighborhood must not be empty.")
    if filling not in ALLOWED_FILLINGS:
        raise ValueError(f"filling must be one of {sorted(ALLOWED_FILLINGS)}.")
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError("Coordinates are outside the valid latitude/longitude range.")
    if not 1 <= validity_hours <= 72:
        raise ValueError("validity_hours must be between 1 and 72.")

    now = datetime.now(timezone.utc)
    sighting = {
        "_id": f"sighting-{uuid4().hex}",
        "user_id": DEMO_USER_ID,
        "stall_name": stall_name.strip(),
        "neighborhood": neighborhood.strip(),
        "filling": filling,
        "location": {
            "type": "Point",
            "coordinates": [longitude, latitude],
        },
        "reported_at": now,
        "expires_at": now + timedelta(hours=validity_hours),
        "source_session_id": tool_context.session.id,
    }
    get_database()["sightings"].insert_one(sighting)
    return _iso_dates({key: value for key, value in sighting.items() if key != "_id"})


def get_playbook(task: str, version: str = "1.0") -> dict[str, Any]:
    """Retrieve a versioned procedure by its exact task and version."""
    playbook = get_database()["playbooks"].find_one(
        {"task": task, "version": version},
        {"_id": 0},
    )
    return playbook or {"message": f"No playbook found for {task} version {version}."}
