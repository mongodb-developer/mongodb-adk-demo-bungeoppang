# Tool reference

[한국어](ko/tools.md) · [Memory model](memory.md) · [Demo walkthrough](demo.md)

Examples and food-specific preferences below use the default bungeoppang theme. The [Taiwan variant](demo-taiwan.md) uses the same tools with English labels, custard/red bean/taro fillings, and no bite-order category.

- Eight application-defined tools and two tools from ADK's `MongoDbToolset`.
- `tool_context` is injected by ADK, not supplied by the user.
- Domain data uses the fixed user ID `demo-user`.

## Writing short-term memory

| Tool | Target collection | Behavior and main inputs | Example prompt |
|---|---|---|---|
| `remember_context` | `sessions`, within `state` | Records a region/address, filling, or optional coordinates in `working_context`; SessionService persists the state | "This time, look for custard bungeoppang in 연남동." |

## Writing long-term memory

| Tool | Target collection | Behavior and main inputs | Example prompt |
|---|---|---|---|
| `record_visit` | `visits`, `stalls` | Saves a visit and updates the stall using its name, filling, rating from 1 to 5, note, neighborhood, and optional detailed location; a neighborhood is required for a new stall | "I had custard at 연남 붕어빵 in 연남동. Five out of five—the filling went all the way to the tail." |
| `record_stall` | `stalls` | Saves a report using a name, neighborhood, note, and optional filling and detailed location; does not create a visit, rating, or preference | "I heard 인천붕어빵 in 인천 연수구 sells pizza bungeoppang. I'd like to try it." |
| `update_preference` | `profiles` | Adds, removes, or changes a confirmed preference using a category, value, and action; lists support `add` and `remove`, while bite order requires `set` | "I like custard. Add it to my preferences." |

Both stall-writing tools follow the same [location lookup and update rules](memory.md#location).

## Reading long-term memory: application-defined tools

| Tool | Target collection | Behavior and main inputs | Example prompt |
|---|---|---|---|
| `find_recent_visit` | `visits` | Filters by optional filling and lookback period (default 7 days, maximum 90); returns up to 10 visits, most recent first | "Where did I have custard bungeoppang in the last seven days?" |
| `summarize_visits` | `visits` | Groups visits by stall over a lookback period (default 120 days, maximum 730); returns visit counts, average ratings, and most recent visit times for up to 10 stalls | "Which stall did I visit most in the last three months?" |
| `get_user_preferences` | `profiles` | Retrieves saved preferences with no user-supplied arguments | "What kind of bungeoppang do I like?" |
| `find_nearby_stalls` | `stalls` | Accepts a region/address or coordinates, an optional filling, and a radius (default 1,500 m, maximum 50 km); returns up to five stalls, nearest first | "Find red bean bungeoppang within 1 km of 연남동." |

- If location or filling is omitted from a nearby search, the tool uses the current session's working context.
- A successful nearby search updates working context with explicitly supplied location and filling; a failed search leaves it unchanged.
- Region/address input is resolved to a reference point through Google Maps.
- Search reference-point coordinates are not automatically saved in state; they are separate from stored stall locations.

## Reading long-term memory: ADK MongoDbToolset

| Tool | Target collection | Behavior and main inputs | Example prompt |
|---|---|---|---|
| `mongodb_hybrid_search` | `stalls` | Searches `search_text` using a query string and combines full-text and vector results with `$rankFusion` | "Find a stall with a crisp shell and filling all the way to the tail." |
| `mongodb_vector_search` | `stalls` | Searches `search_text` for semantic similarity to a query string | "Find bungeoppang that's crisp outside and soft inside." |

- A before-tool callback restricts searches to `stalls`, enforces `is_demo=true`, and limits results to five.
- The callback fixes the search indexes, search fields, and returned fields.
- Exact filling and distance constraints use the structured/geospatial tools instead.
- There is no standalone full-text search tool; hybrid search uses `$search` internally.
- The agent chooses tools. Name a tool explicitly when comparing search methods.

## Infrastructure, not an agent tool

| Component | Responsibility | Caller |
|---|---|---|
| `MongoDbSessionService` | Persisting and restoring conversations and state | ADK runtime |

The application does not use a general conversation-recall MemoryService or the `load_memory` tool.
