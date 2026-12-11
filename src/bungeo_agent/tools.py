from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from google.adk.tools import ToolContext
from pymongo import ReturnDocument
from pymongo.client_session import ClientSession

from bungeo_agent.database import DEMO_USER_ID, get_database
from bungeo_agent.geocoding import geocode_location
from bungeo_agent.stall_memory import (
    STALL_LOCATION_FIELDS,
    resolve_stall_location,
    update_stall_from_visit,
    update_stall_knowledge,
)
from bungeo_agent.themes import get_theme


ALLOWED_TEXTURES = {"crispy", "soft", "moist", "chewy"}
ALLOWED_BITE_ORDERS = {"head_first", "tail_first", "depends"}


def _normalize_filling(value: str) -> str:
    return get_theme().normalize_filling(value)


def _iso_dates(document: dict[str, Any]) -> dict[str, Any]:
    local_timezone = timezone(timedelta(hours=get_theme().utc_offset_hours))

    def convert(value: Any) -> Any:
        if isinstance(value, datetime):
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            return value.astimezone(local_timezone).isoformat()
        if isinstance(value, dict):
            return {key: convert(item) for key, item in value.items()}
        if isinstance(value, list):
            return [convert(item) for item in value]
        return value

    return {key: convert(value) for key, value in document.items()}


def find_recent_visit(filling: str | None = None, days: int = 7) -> list[dict[str, Any]]:
    """Find the user's recent visits, optionally filtered by filling.

    Supported filling IDs are listed in the agent instructions.
    """
    if not 1 <= days <= 90:
        raise ValueError("days must be between 1 and 90.")
    if filling is not None:
        filling = _normalize_filling(filling)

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
    neighborhood: str | None = None,
    location_description: str | None = None,
) -> dict[str, Any]:
    """Record a completed visit and explicitly update the stall's review knowledge.

    Include the visited neighborhood when known; it is required for a new stall.
    Preserve user observations in note, not as verified facts. Do not invent a
    filling or numeric rating if the user has not supplied them; ask first.
    For a known stall, omit location_description to reuse saved coordinates.
    Only pass it if the current message supplies a new location separately from
    the name or explicitly corrects the location. A visit alone does not change
    location. Do not extract an address from the name or repeat a saved address.
    New stalls can use the user's location from earlier replies, or the
    neighborhood as the Google Maps reference point.
    Never ask for coordinates.
    """
    filling = _normalize_filling(filling)
    if not 1 <= rating <= 5:
        raise ValueError("rating must be between 1 and 5.")
    if not stall_name.strip() or not note.strip():
        raise ValueError("stall_name and note must not be empty.")
    if neighborhood is not None and not neighborhood.strip():
        raise ValueError("neighborhood must not be empty when provided.")
    if location_description is not None and not location_description.strip():
        raise ValueError("location_description must not be empty when provided.")

    database = get_database()
    visit = {
        "_id": f"visit-{uuid4().hex}",
        "user_id": DEMO_USER_ID,
        "stall_name": stall_name.strip(),
        "neighborhood": neighborhood.strip() if neighborhood is not None else None,
        "filling": filling,
        "visited_at": datetime.now(timezone.utc),
        "rating": rating,
        "note": note.strip(),
        "source_session_id": tool_context.session.id,
    }

    location_fields = resolve_stall_location(
        database, visit["stall_name"], visit["neighborhood"],
        location_description.strip() if location_description is not None else None,
    )

    def save_visit(session: ClientSession) -> tuple[dict[str, Any], dict[str, Any]]:
        stall = update_stall_from_visit(
            database, visit, get_theme().filling_labels[filling], session, location_fields
        )
        saved = {
            **visit,
            "stall_id": stall["_id"],
            "neighborhood": stall.get("neighborhood"),
        }
        database["visits"].insert_one(saved, session=session)
        return saved, stall

    with database.client.start_session() as session:
        saved, stall = session.with_transaction(save_visit)
    return _iso_dates({
        **{key: value for key, value in saved.items() if key != "_id"},
        **{key: stall[key] for key in STALL_LOCATION_FIELDS if key in stall},
    })


def record_stall(
    stall_name: str,
    neighborhood: str,
    note: str,
    tool_context: ToolContext,
    filling: str | None = None,
    location_description: str | None = None,
) -> dict[str, Any]:
    """Register or update a stall from a user report, without recording a visit.

    Use for a stall the user heard about or wants to try. Require its name and
    neighborhood; preserve the report in note as unverified information.
    Filling is optional. For a new stall, pass the location explicitly supplied
    separately from its name as location_description, preferring it to the
    broader neighborhood. Do not infer a location from the name. For a known
    stall, omit it unless the current message gives a new location or an explicit
    correction. Google Maps can resolve a new stall's neighborhood only when no
    separate location was supplied.
    Do not invent ratings, visits, preferences, or coordinates.
    """
    if not stall_name.strip() or not neighborhood.strip() or not note.strip():
        raise ValueError("stall_name, neighborhood, and note must not be empty.")
    if location_description is not None and not location_description.strip():
        raise ValueError("location_description must not be empty when provided.")
    if filling is not None:
        filling = _normalize_filling(filling)

    observation = {
        "source_type": "report",
        "user_id": DEMO_USER_ID,
        "source_session_id": tool_context.session.id,
        "observed_at": datetime.now(timezone.utc),
        "filling": filling,
        "note": note.strip(),
    }
    database = get_database()
    location_fields = resolve_stall_location(
        database, stall_name.strip(), neighborhood.strip(),
        location_description.strip() if location_description is not None else None,
    )
    stall = update_stall_knowledge(
        database, stall_name.strip(), neighborhood.strip(), observation,
        get_theme().filling_labels[filling] if filling is not None else None,
        location_fields=location_fields,
    )
    return _iso_dates({
        "stall_id": stall["_id"],
        "stall_name": stall_name.strip(),
        "neighborhood": stall.get("neighborhood"),
        **observation,
        **{key: stall[key] for key in STALL_LOCATION_FIELDS if key in stall},
    })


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
    """Return confirmed preferences using canonical filling IDs.

    Filling labels are listed in the agent instructions.
    """
    profile = get_database()["profiles"].find_one(
        {"_id": DEMO_USER_ID},
        {"_id": 0},
    )
    if not profile:
        return {"message": "No saved preferences."}
    return _iso_dates(profile)


def update_preference(
    category: str,
    value: str,
    tool_context: ToolContext,
    action: str = "add",
) -> dict[str, Any]:
    """Add, remove, or set a user preference after they confirm or correct it.

    Supported categories and filling IDs are listed in the agent instructions.
    Use add/remove for filling and texture lists. Bite order, when supported,
    requires set.
    """
    categories = get_theme().preference_categories
    if category not in categories:
        raise ValueError(f"category must be one of {sorted(categories)}.")
    if category == "favorite_fillings":
        value = _normalize_filling(value)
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
    if filling is not None:
        filling = _normalize_filling(filling)
    if (latitude is None) != (longitude is None):
        raise ValueError("latitude and longitude must be provided together.")
    if latitude is not None and not -90 <= latitude <= 90:
        raise ValueError("latitude must be between -90 and 90.")
    if longitude is not None and not -180 <= longitude <= 180:
        raise ValueError("longitude must be between -180 and 180.")
    if not any((location_description, filling, latitude is not None)):
        raise ValueError("Provide at least one location or filling constraint.")

    context = dict(tool_context.state.get("working_context", {}))
    if location_description is not None:
        if (
            location_description.strip() != context.get("location_description")
            and latitude is None
        ):
            context.pop("latitude", None)
            context.pop("longitude", None)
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
    location_description: str | None = None,
) -> list[dict[str, Any]]:
    """Find nearby demo stalls with known coordinates.

    Provide a region or address as location_description; Google Maps resolves
    its reference point, not the user's GPS position. If omitted, use this
    session's working context. Do not ask users for coordinates or invent them.
    Explicit coordinates use latitude, longitude input order.
    Search radius is in meters and must be between 1 and 50,000.
    A successful search saves explicitly supplied constraints for the session.
    """
    explicit_location = location_description
    explicit_filling = filling
    explicit_latitude = latitude
    explicit_longitude = longitude
    context = tool_context.state.get("working_context", {})
    if location_description is None:
        latitude = latitude if latitude is not None else context.get("latitude")
        longitude = longitude if longitude is not None else context.get("longitude")
    filling = filling if filling is not None else context.get("filling")
    if filling is not None:
        filling = _normalize_filling(filling)
    if not 1 <= max_distance_meters <= 50_000:
        raise ValueError("max_distance_meters must be between 1 and 50000.")
    geocoded = False
    if latitude is None or longitude is None:
        address = (
            location_description
            if location_description is not None
            else context.get("location_description")
        )
        if not address:
            raise ValueError("Share a region or address first.")
        latitude, longitude = geocode_location(address)
        geocoded = True
    if not -90 <= latitude <= 90:
        raise ValueError("latitude must be between -90 and 90.")
    if not -180 <= longitude <= 180:
        raise ValueError("longitude must be between -180 and 180.")

    database = get_database()
    near = {
        "type": "Point",
        "coordinates": [longitude, latitude],
    }
    stall_query: dict[str, Any] = {"is_demo": True}
    if filling:
        stall_query["offerings.filling"] = filling

    results: list[dict[str, Any]] = []
    pipeline = [
        {
            "$geoNear": {
                "near": near,
                "key": "location",
                "distanceField": "distance_meters",
                "maxDistance": max_distance_meters,
                "spherical": True,
                "query": stall_query,
            }
        },
        {
            "$project": {
                "_id": 0,
                "name": 1,
                "neighborhood": 1,
                "offerings": 1,
                "location": 1,
                "location_description": 1,
                "location_attribution": 1,
                "location_note": 1,
                "description": 1,
                "queue_note": 1,
                "observations": 1,
                "data_source": 1,
                "distance_meters": 1,
            }
        },
        {"$limit": 5},
    ]
    for row in database["stalls"].aggregate(pipeline):
        row["source"] = "stall"
        if geocoded:
            row["query_location_attribution"] = "Google Maps"
            row["distance_note"] = (
                "Distances are from the region/address reference point, not user GPS."
            )
        results.append(_iso_dates(row))

    coordinates_supplied = (
        explicit_latitude is not None and explicit_longitude is not None
    )
    if explicit_location is not None or explicit_filling is not None or coordinates_supplied:
        if coordinates_supplied and explicit_location is None:
            updated_context = dict(tool_context.state.get("working_context", {}))
            updated_context.pop("location_description", None)
            tool_context.state["working_context"] = updated_context
        remember_context(
            tool_context,
            location_description=explicit_location,
            filling=explicit_filling,
            latitude=explicit_latitude if coordinates_supplied else None,
            longitude=explicit_longitude if coordinates_supplied else None,
        )
    return results
