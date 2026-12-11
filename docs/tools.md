# Tool reference

[한국어](ko/tools.md) · [Memory model](memory.md) · [Demo walkthrough](demo.md)

This document lists registered tools, their inputs, storage targets, and retrieval methods. See the [memory architecture](memory.md) for the overall design and example documents.

There are eight custom tools and two search tools provided by ADK's `MongoDbToolset`. The agent selects tools based on the conversation. Prompts in the tables are **usage examples**, not observed results. `tool_context` is injected by ADK rather than supplied by the user. Domain data uses the fixed user ID `demo-user`.

Examples and food-specific preferences use the default bungeoppang theme. The [Taiwan variant](demo-taiwan.md) uses the same tools with English labels, custard/red bean/taro fillings, and no bite-order category.

Visit, report, and preference timestamps are stored in UTC. Custom tool results return them in Korea time (`+09:00`) for bungeoppang and Taiwan time (`+08:00`) for hongdoubing, including timestamps in nearby-stall observations. Previously saved tool results and ADK event timestamps are not changed.

## Remembering current conversation constraints

| Tool | Storage | Behavior and main inputs | Example prompt |
|---|---|---|---|
| [`remember_context`](../src/bungeo_agent/tools.py) | `state` within `sessions` | Records a region, address, filling, or coordinates in `working_context`. SessionService persists the changed state. | "Remember 연남동 and custard for this conversation." |

A successful `find_nearby_stalls` call also records explicitly supplied location and filling constraints. These are part of session state, not a separate collection.

## Saving visits, stall information, and preferences

| Tool | Storage | Behavior and main inputs | Example prompt |
|---|---|---|---|
| [`record_visit`](../src/bungeo_agent/tools.py) | `visits`, `stalls` | Saves a visit and updates the stall using its name, filling, rating from 1 to 5, and note. A new stall requires a neighborhood; a detailed location is optional. | "I had custard at 연남 붕어빵 in 연남동. Five out of five—the filling went all the way to the tail." |
| [`record_stall`](../src/bungeo_agent/tools.py) | `stalls` | Saves a report using a name, neighborhood, note, and optional filling and detailed location. Does not create a visit, rating, or preference. | "I heard 인천붕어빵 in 인천 연수구 sells pizza bungeoppang. I'd like to try it." |
| [`update_preference`](../src/bungeo_agent/tools.py) | `profiles` | Adds, removes, or changes a preference using its category and value. Lists support `add` and `remove`; bite order requires `set`. | "I like custard. Add it to my preferences." |

Both stall-writing tools follow the same [location lookup and update rules](memory.md#location).

`record_visit` wraps visit insertion and stall updates in a transaction. `record_stall` saves reports about unvisited stalls only. The agent is instructed to use `update_preference` when the user states or corrects a preference.

## Finding visits, preferences, and nearby stalls

These tools are implemented in the application.

Custom tool names in the tables link to their source file. ADK search tools come from the library, so the links below point to the application's Toolset configuration and search restrictions instead.

| Tool | Collection | Behavior and main inputs | Retrieval method | Example prompt |
|---|---|---|---|---|
| [`find_recent_visit`](../src/bungeo_agent/tools.py) | `visits` | Returns up to 10 recent visits. The period defaults to 7 days, with a maximum of 90; filling is optional. | `find` filters by user, period, and filling; `sort` orders by most recent visit | "Where did I have custard bungeoppang in the last seven days?" |
| [`summarize_visits`](../src/bungeo_agent/tools.py) | `visits` | Returns visit counts, average ratings, and most recent visit times for up to 10 stalls. The period defaults to 120 days, with a maximum of 730. | Aggregation pipeline: `$match` filters by user and period; `$group` aggregates by stall | "Which stall did I visit most in the last three months?" |
| [`get_user_preferences`](../src/bungeo_agent/tools.py) | `profiles` | Retrieves saved preferences with no user-supplied arguments. | `find_one` performs an exact lookup by user `_id` | "What kind of bungeoppang do I like?" |
| [`find_nearby_stalls`](../src/bungeo_agent/tools.py) | `stalls` | Finds up to five stalls near a region, address, or coordinates. Filling is optional; radius defaults to 1,500 m, with a maximum of 50 km. | `$geoNear` finds stalls within the radius in distance order, with a filling filter when supplied | "Find red bean bungeoppang within 1 km of 연남동." |

**Location inputs and conversation constraints for `find_nearby_stalls`**

- If location or filling is omitted from a nearby search, the tool uses the current session's working context.
- A successful nearby search updates working context with explicitly supplied location and filling; a failed search leaves it unchanged.
- Region/address input is resolved to a reference point through Google Maps. This may differ from the user's GPS position or a stall's exact location.
- Search reference-point coordinates are not automatically saved in state; they are separate from stored stall locations.

## Searching stall descriptions

These tools are provided by ADK's `MongoDbToolset`. See the application's [Toolset configuration](../src/bungeo_agent/agent.py) and [search restriction callback](../src/bungeo_agent/agent.py).

| Tool | Collection | Behavior and main inputs | Retrieval method | Example prompt |
|---|---|---|---|---|
| `mongodb_hybrid_search` | `stalls` | Finds stalls whose `search_text` matches the wording and meaning of a query. | Combines `$search` full-text and `$vectorSearch` vector results using `$rankFusion` | "Find a stall with a crisp shell and filling all the way to the tail." |
| `mongodb_vector_search` | `stalls` | Finds stalls whose `search_text` is semantically similar to a query. | `$vectorSearch` semantic similarity search | "Find bungeoppang that's crisp outside and soft inside." |

**Shared settings and restrictions**

- A before-tool callback restricts searches to `stalls`, enforces `is_demo=true`, and limits results to five.
- The callback fixes the search indexes, search fields, and returned fields.
- Exact filling and distance constraints use the structured/geospatial tools instead.
- There is no standalone full-text search tool.
- Atlas `autoEmbed` uses `voyage-4`. The [seed command](setup.md#indexes-created-by-the-seed-command) creates the indexes, and Toolset uses them.
- The agent chooses tools. Name a tool explicitly when comparing search methods.

## Service for storing conversations and state

| Component | Responsibility | Caller |
|---|---|---|
| [`MongoDbSessionService` construction](../src/bungeo_agent/runtime.py) | Persisting and restoring conversations and state | ADK runtime |

The application does not use `MongoDbMemoryService` or the general conversation-recall tool `load_memory`. Custom tools and Toolset handle long-term data instead.
