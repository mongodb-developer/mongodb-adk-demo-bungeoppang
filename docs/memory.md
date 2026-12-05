# Agent memory architecture

[한국어](ko/memory.md) · [Tool reference](tools.md) · [Demo walkthrough](demo.md)

This document explains how the bungeoppang agent stores conversations and domain data, then uses them in later responses. See the [tool reference](tools.md) for tool inputs and limits.

The JSON documents are **illustrative examples** for the default bungeoppang theme; Korean values are retained to match the demo. The [Taiwan variant](demo-taiwan.md) uses the same structures with different filling vocabulary and no bite-order preference.

## Services and tools

| Component | Role | Use in this application |
|---|---|---|
| [`MongoDbSessionService`](../src/bungeo_agent/runtime.py#L31) | ADK session persistence service | The runtime stores and restores conversation events and session state |
| `MongoDbMemoryService` | ADK long-term memory service | Not used |
| [`MongoDbToolset`](../src/bungeo_agent/agent.py#L210) | ADK's collection of MongoDB search tools | Provides hybrid and vector search for stall descriptions |
| [Custom tools](../src/bungeo_agent/tools.py) | Python functions written in the application | Store and retrieve current conversation constraints, visits, preferences, and stall information |

Service and Toolset links point to their construction and configuration in this application, not the library internals. The [tool reference](tools.md) links directly to each custom tool's function definition.

The application uses long-term memory, but does not implement it through `MongoDbMemoryService`. It manages the application-defined `visits`, `profiles`, and `stalls` collections through custom tools. It also does not use the general conversation-recall tool `load_memory`.

```text
User message
  -> Agent selects the tools it needs
  |-- Current constraints -> Custom tools -> Session state
  |-- Store visits, preferences, stalls -> Custom tools -> visits / profiles / stalls
  `-- Retrieve stored information -> Custom tools or MongoDbToolset -> Response

ADK runtime's MongoDbSessionService -> Store and restore conversation events and state
```

`MongoDbSessionService` is runtime infrastructure, not a tool selected by the agent. The agent chooses tools based on its instructions and conversation context. There is no separate pipeline that automatically extracts memories from every message.

## What the agent remembers

| Category | Contents and storage | Writing and retrieval |
|---|---|---|
| Session | Current conversation events and state: `events`, `sessions` | Stored and restored by `MongoDbSessionService` |
| Working memory | Location, filling, and other current constraints: `working_context` within `sessions.state` | Updated by `remember_context` or successful `find_nearby_stalls` calls |
| Visit experiences | Episodic memory: `visits` | Written by `record_visit`, retrieved by `find_recent_visit` and `summarize_visits` |
| User preferences | Semantic memory: `profiles` | Written by `update_preference`, retrieved by `get_user_preferences` |
| Stall information | Semantic memory: `stalls` | Updated by `record_visit` and `record_stall`, retrieved through geospatial, hybrid, or vector search |

This document calls session and working memory **short-term memory**. Short-term means session-scoped, not automatically expired or deleted. Visits, preferences, and stall information are **long-term memory**, available in new sessions. A separate store for procedural memory is not implemented.

Domain tools currently use the fixed user ID `demo-user`, independently of the ADK Web session's user ID.

## Short-term memory

### Conversation history and session state: `events`, `sessions`

`MongoDbSessionService` stores conversation events in `events` and session state in `sessions`. Looking up the same app/user/session key restores state and chronologically ordered events.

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

`state` and `event_data` are JSON strings. This is a choice made by the MongoDB integration, not a format requirement imposed by ADK as a whole. It supports round-tripping arbitrary state keys and is unrelated to MongoDB's support for nested documents.

This project adjusts state serialization to keep Korean characters readable rather than ASCII-escaped. Previously escaped strings still deserialize correctly.

### Current conversation constraints: working memory in `sessions.state`

Working memory is an application-defined field within session state, not a separate service or collection. For example, "This time, find custard bungeoppang in 연남동" supplies a location and filling.

The decoded contents of `sessions.state`:

```json
{
  "working_context": {
    "location_description": "연남동",
    "filling": "custard"
  }
}
```

`remember_context` records these constraints. A successful `find_nearby_stalls` call also records explicitly supplied constraints. SessionService persists the changed state, and agent instructions and tools access the restored values. They survive restoration of the same session but are not automatically copied to a new one.

## Long-term memory

### Stall information: semantic memory in `stalls`

Application code using PyMongo manages stall documents. `record_visit` updates the stall while saving a visit, and `record_stall` saves a report about an unvisited stall. A report alone does not create a visit, rating, or preference.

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

Stalls are identified by name and neighborhood. A name-only lookup that matches multiple stalls raises an error.

#### Location

- `location.coordinates` uses GeoJSON order: `[longitude, latitude]`.
- Without a detailed address or location description, the lookup uses the stall's neighborhood. A regional reference point such as 연남동 is not a verified stall position.
- Only a single unambiguous Google Maps result is accepted. Partial matches, multiple results, or API errors abort the write.
- Coordinates are stored with the input description, attribution, and a reference-point warning. Existing coordinates are preserved unless `location_description` is explicitly supplied for a new lookup.
- For visit writes, location lookup happens before the transaction starts.

#### Visit notes and stall reports

`observations` keeps only the three most recent notes, combining visits and stall reports. Visit notes have a `visit_id`; unvisited-stall reports have `source_type: "report"` instead. Both are user reports, not verified stall facts.

`search_text_base` contains the original seed description or a new stall's name and neighborhood. Adding recent notes produces `search_text`, the input for Atlas automatic embedding.

The full visit history remains in `visits`. Older stall reports leave the recent-note subset, but their original conversations remain in session events.

#### Retrieval

The question's constraints determine the retrieval path, even when the tools search the same collection.

| Example question | Tool | Provider and retrieval method |
|---|---|---|
| "Where can I get custard bungeoppang near 연남동?" | `find_nearby_stalls` | Custom tool: `$geoNear` with a filling filter |
| "Where is the shell crisp and the filling packed to the tail?" | `mongodb_hybrid_search` | ADK `MongoDbToolset`: full-text and vector results combined with `$rankFusion` |
| "Which stall makes bungeoppang that's crisp outside and soft inside?" | `mongodb_vector_search` | ADK `MongoDbToolset`: semantic similarity search |

Geospatial search uses stalls with coordinates. Google Maps resolves regions and addresses to reference points, which may differ from the user's GPS position or a stall's exact location.

Toolset searches `search_text`. Atlas `autoEmbed` manages embeddings with `voyage-4`; the application does not store embedding arrays directly in documents. The [seed command](setup.md#indexes-created-by-the-seed-command) creates indexes, and Toolset uses them. See the [tool reference](tools.md#searching-stall-descriptions) for inputs and before-tool callback restrictions.

### Visit experiences: episodic memory in `visits`

When the user reports a completed visit, `record_visit` saves it and updates the stall's observations. Both writes commit together in a MongoDB transaction.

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

- Saving a visit requires a completed visit report, filling, rating from 1 to 5, and note. A new stall also requires a neighborhood.
- `stall_id` references the stall; `source_session_id` traces the originating conversation.
- `find_recent_visit` filters by user, period, and filling, most recent first. `summarize_visits` computes visit counts and average ratings by stall.

### User preferences: semantic memory in `profiles`

`update_preference` saves preferences the user states or corrects, and `get_user_preferences` retrieves them. The agent is instructed not to infer a lasting preference from a single visit or rating.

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

`get_user_preferences` performs an exact lookup by the user's `_id`. Fillings are stored as `custard`, `red_bean`, `pizza`, or `kimchi`; Korean inputs are normalized, and responses use their display names.

Stall knowledge and preferences are both semantic memory, but use different retrieval methods. The question's constraints—not the memory category alone—determine how to retrieve the data.
