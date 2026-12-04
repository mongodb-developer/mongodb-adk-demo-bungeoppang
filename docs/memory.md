# Memory model

[한국어](ko/memory.md) · [Tool reference](tools.md) · [Demo walkthrough](demo.md)

Short-term memory holds the current conversation and its working constraints. Long-term memory holds stall information, visits, and preferences. The JSON below illustrates the stored document shapes; Korean sample values are retained to match the demo.

Examples use the default bungeoppang theme. The [Taiwan variant](demo-taiwan.md) shares these document structures, but uses its own filling vocabulary and omits the bite-order preference.

Here, short-term means session-scoped, not automatically expired or deleted.

By content, visits are **episodic memory**, while stall knowledge and preferences are **semantic memory**. A separate store for **procedural memory**—knowledge of how to perform a task—is outside this demo's implementation scope.

## Short-term memory

### Session: the current conversation

Example `sessions` document:

```json
{
  "_id": {
    "app_name": "boongeo_app",
    "user_id": "demo-user",
    "session_id": "session-demo"
  },
  "id": "session-demo",
  "app_name": "boongeo_app",
  "user_id": "demo-user",
  "state": "{\"working_context\": {\"location_description\": \"연남동\", \"filling\": \"custard\"}}",
  "create_time": 1795431600.0,
  "update_time": 1795431660.0,
  "revision": 4
}
```

Example `events` document:

```json
{
  "_id": {
    "app_name": "boongeo_app",
    "user_id": "demo-user",
    "session_id": "session-demo",
    "event_id": "event-demo"
  },
  "app_name": "boongeo_app",
  "user_id": "demo-user",
  "session_id": "session-demo",
  "timestamp": 1795431600.0,
  "revision": 1,
  "event_data": "{\"id\":\"event-demo\",\"invocation_id\":\"invocation-demo\",\"author\":\"user\",\"timestamp\":1795431600.0,\"content\":{\"role\":\"user\",\"parts\":[{\"text\":\"연남동에서 슈크림 붕어빵 찾아줘\"}]},\"actions\":{\"state_delta\":{},\"artifact_delta\":{},\"requested_auth_configs\":{},\"requested_tool_confirmations\":{}}}"
}
```

- **Storage:** `sessions` and `events`.
- **Schema and persistence:** ADK's `MongoDbSessionService`.
- **Write timing:** conversation events and session-state changes.
- **Restoration:** look up the app/user/session key, then restore state and chronologically ordered events.

`state` and `event_data` are JSON strings. This is a choice made by the MongoDB integration, not a format requirement imposed by ADK as a whole. It supports round-tripping arbitrary state keys and is unrelated to MongoDB's support for nested documents.

This project adjusts state serialization to keep Korean characters readable rather than ASCII-escaped. Previously escaped strings still deserialize correctly.

### Working: constraints for this conversation

The decoded contents of `sessions.state`:

```json
{
  "working_context": {
    "location_description": "연남동",
    "filling": "custard"
  }
}
```

- **Storage:** `working_context` within the serialized `sessions.state`.
- **Schema:** application-defined keys for location and filling.
- **Writing:** `remember_context` or explicitly supplied constraints in a successful `find_nearby_stalls` call update state; SessionService persists it.
- **Reading:** agent instructions and tools access the restored state.
- **Scope:** the current session. Constraints survive restoration of that session but are not automatically copied to a new one.

## Long-term memory

### Semantic: stall knowledge

Example `stalls` document:

```json
{
  "_id": "stall-yeonnam-demo",
  "name": "연남 붕어빵 (데모)",
  "neighborhood": "연남동",
  "location": {
    "type": "Point",
    "coordinates": [126.9237, 37.5636]
  },
  "location_description": "연남동",
  "location_attribution": "Google Maps",
  "location_note": "Reference point for the reported location; may not be the stall's exact position.",
  "offerings": [
    {"filling": "custard", "label": "슈크림"}
  ],
  "is_demo": true,
  "data_source": "user_report",
  "created_at": {"$date": "2026-11-23T10:00:00Z"},
  "updated_at": {"$date": "2026-11-23T10:00:00Z"},
  "search_text_base": "연남 붕어빵 (데모) 연남동",
  "observations": [
    {
      "visit_id": "visit-demo",
      "user_id": "demo-user",
      "source_session_id": "session-demo",
      "observed_at": {"$date": "2026-11-23T10:00:00Z"},
      "filling": "custard",
      "note": "꼬리까지 슈크림이 꽉 차 있었다."
    }
  ],
  "search_text": "연남 붕어빵 (데모) 연남동\nUser-reported observation: 꼬리까지 슈크림이 꽉 차 있었다."
}
```

- **Schema and writes:** application code using PyMongo.
- **Identity:** stall name and neighborhood. A name-only lookup that matches multiple stalls raises an error.
- **`record_visit`:** updates stall knowledge while saving a completed visit.
- **`record_stall`:** saves a report about an unvisited stall without creating a visit, rating, or preference.

#### Location

- `location.coordinates` uses GeoJSON order: `[longitude, latitude]`.
- **Input:** a detailed address or location description, falling back to the stall's neighborhood if omitted.
- **Lookup:** only a single unambiguous Google Maps result is accepted. Partial matches, multiple results, or API errors abort the write.
- **Stored fields:** coordinates, input description, attribution, and a reference-point warning.
- **Updates:** preserve existing coordinates unless `location_description` is explicitly supplied for a new lookup.
- **Regional reference points:** a region such as 연남동 is accepted, but its reference point is not a verified stall position.
- **API timing:** resolve the location before starting the visit transaction.

#### Visit notes and stall reports

- `observations` keeps a **subset of the three most recent notes**, combining completed visits and unvisited-stall reports.
- Visit notes include `visit_id`.
- Unvisited-stall reports include `source_type: "report"` and no `visit_id`.
- `search_text_base` holds the original seed description or a new stall's name and neighborhood.
- `search_text` combines the base text with recent notes for Atlas automatic embedding.
- These are user reports, not verified facts about a stall.
- The full visit history remains in `visits`. Older stall reports leave the subset; the original conversation remains in session events.

#### Retrieval

- **Geospatial:** `$geoNear` with a filling filter, for stalls with coordinates.
- **Hybrid:** `mongodb_hybrid_search`, combining full-text and vector results with `$rankFusion`.
- **Vector:** `mongodb_vector_search`, finding semantically similar descriptions.
- **Embedding:** Atlas `autoEmbed` with `voyage-4`; no embedding arrays stored directly in documents.
- **Indexes:** created by the [seed command](setup.md#indexes-created-by-the-seed-command), then used by Toolset.

### Episodic: visit experiences

Example `visits` document:

```json
{
  "_id": "visit-demo",
  "user_id": "demo-user",
  "stall_id": "stall-yeonnam-demo",
  "stall_name": "연남 붕어빵 (데모)",
  "neighborhood": "연남동",
  "filling": "custard",
  "visited_at": {"$date": "2026-11-23T10:00:00Z"},
  "rating": 5,
  "note": "꼬리까지 슈크림이 꽉 차 있었다.",
  "source_session_id": "session-demo"
}
```

- **Schema and persistence:** the application's `record_visit` tool.
- **Required information:** a completed visit, filling, rating from 1 to 5, and note. A neighborhood is required for a new stall.
- **Atomicity:** stall updates and visit insertion commit together in a MongoDB transaction.
- **Links:** `stall_id` references the stall; `source_session_id` traces the originating conversation.
- **Lookup:** `find_recent_visit` filters by user, period, and filling, most recent first.
- **Aggregation:** `summarize_visits` groups visits by stall to compute counts and average ratings.

### Semantic: user preferences

Example `profiles` document:

```json
{
  "_id": "demo-user",
  "preferences": {
    "favorite_fillings": ["custard", "red_bean"],
    "preferred_texture": ["crispy"],
    "bite_order": "tail_first"
  },
  "updated_at": {"$date": "2026-11-23T10:00:00Z"},
  "source_session_ids": ["session-demo"]
}
```

- **Schema and persistence:** the application's `update_preference` tool.
- **Write condition:** a preference confirmed or corrected by the user, not automatically inferred from one visit or rating.
- **Reading:** `get_user_preferences` performs an exact lookup by the user's `_id`.
- **Fillings:** stored as `custard`, `red_bean`, `pizza`, or `kimchi`; Korean inputs are normalized, and responses use their display names.
- **User scope:** domain tools currently use the fixed ID `demo-user`, independently of the ADK Web session's user ID.

Stall knowledge and preferences are both semantic memory, but use different retrieval methods. The question's constraints—not the memory category alone—determine how to retrieve the data.
