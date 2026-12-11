# GDG DevFest Incheon bungeoppang workshop

[한국어](ko/demo-incheon.md) · [Setup](setup.md) · [Memory model](memory.md) · [Tool reference](tools.md)

Use Songdo Convensia as a reference point to record conversation constraints, a stall report, a visit, and a preference. Then restore the session and retrieve long-term memories.

- Check tool inputs, responses, and stored documents in ADK Web's chat, Events, and State and in Atlas collections.
- Stalls, visits, and wait times are fictional. Coordinates are public-landmark reference points, not actual stall locations.

The prompts are translations of the [Korean Incheon walkthrough](ko/demo-incheon.md). Keep Korean stall names and addresses as written; the bungeoppang agent responds in Korean. Rehearse the translated prompts with your model before presenting.

## Preparation

Follow the [event credit guide](https://docs.google.com/presentation/d/1QovCvlWVWc7NdMG5Ryvm-ge1umj9Na9b4IChKmRr-2c/mobilepresent?slide=id.g3fa6c9edb76_18_2916) and [setup](setup.md) to prepare a Google Cloud project, credentials, and `.env`.

Choose either direct setup or [agent-assisted setup](#agent-assisted-setup). For direct setup, install dependencies and seed Incheon from the project root:

```bash
uv sync --extra dev
uv run python -m bungeo_agent.seed_data --venue incheon
```

To start over, see [resetting the demo](#resetting-the-demo).

### Agent-assisted setup

Open a coding agent such as Codex, GitHub Copilot, or Claude Code in the project folder and send:

```text
Read docs/ko/setup-agent.md and set up the Incheon workshop environment.
I have already written .env. Do not expose secrets in chat or command output.
```

The agent instructions are in Korean. Do not paste `.env` or the connection URI into chat. Review command approvals and any unchecked items in the completion report.

## Incheon seed

- Venue: Songdo Convensia, 인천광역시 연수구 송도동 센트럴로 123
- Location description for queries: `송도컨벤시아`
- Stall neighborhood: 인천 연수구 송도동
- Stall to register: 송도동 붕어빵 찐맛집
- Seed: `--venue incheon` · [seed file](../src/bungeo_agent/data/seed_incheon.json)

Use only `송도컨벤시아` for location lookups. Adding the address or "정문 옆" has produced partial matches that the app rejects.

### Stall placement

Distances are approximate straight-line distances from the venue's reference point, not walking distances.

| Role | Stall | Characteristics |
|---|---|---|
| Closest | 송도컨벤시아 앞 붕어빵 · about 0 m | Custard, thick and fluffy batter |
| Crisp-shell search target | 인천대입구역 앞 황금잉어빵 · about 695 m | Red bean and custard, thin crisp shell, cream to the tail |
| Short-wait pizza stall | 송도 센트럴파크 남쪽 입구 피자붕어빵 · about 722 m | Pizza, soft batter, short wait |
| Long-wait stall | 센트럴파크역 앞 붕어빵 · about 1,161 m | Custard and pizza, crisp shell, fictional 20-minute wait |
| Outside-radius comparison | 동막역 앞 팥붕어빵 · about 2,607 m | Red bean; outside the 1.5 km radius |

The Incheon National University Station seed uses a manually selected station reference point returned as a partial match. The Central Park south entrance stall uses the reference point at 컨벤시아대로 160.

Initially there are five stalls, six visits, and one profile. Visits include three at the crisp-shell stall, two at the pizza stall, and one at the venue stall. The saved preferences are red bean, crisp texture, and eating from the tail first.

## Run and check

In Atlas, check the seeded documents and the READY status of `stalls_search_index` and `stalls_vector_index`. Then run from the project root, or use the existing address if the server is already running:

```bash
uv run adk web --session_service_uri=bungeo-mongodb://sessions dev/adk_web
```

Open [ADK Web](http://127.0.0.1:8000/dev-ui/), select `boongeo_web`, and enter each prompt:

> Is there a bungeoppang stall with plenty of red bean filling?

> Find custard bungeoppang stalls within 1.5 km of 송도컨벤시아.

Check Events for seeded stalls in both search results. Documents can take time to appear even after an index is READY. See [troubleshooting](#troubleshooting) if a request fails.

After these checks, create **session A**. Use the same Web user for session B later. Domain tools use the fixed user ID `demo-user`, separately from the Web user.

## 1. Save and retrieve current constraints

Start session A:

> I'm at 송도컨벤시아. I'd like custard bungeoppang today. Find stalls within 1.5 km.

- Events: location and `custard` arguments and results from `find_nearby_stalls`.
- State: `working_context` contains the location and `filling: "custard"`.
- Results: three custard stalls, including the venue stall; the red bean stall outside the radius is excluded.
- `profiles`: the saved red bean preference remains unchanged.

Then enter:

> Now find pizza bungeoppang instead.

- Events: `find_nearby_stalls` searches using the saved location.
- State: the location remains and the filling changes to `pizza`.

## 2. Save and retrieve a stall report

> I heard there's a stall called ‘송도동 붕어빵 찐맛집’ in 인천 연수구 송도동. Its location is 송도컨벤시아. Apparently it sells pizza bungeoppang, and I'd like to try it. Remember it for me.

- Events: `record_stall` with `location_description: "송도컨벤시아"`.
- `stalls`: a new stall with `pizza`, coordinates, location attribution, and `observations.source_type: "report"`.
- `visits`: six seeded visits remain. `profiles`: the red bean preference remains.

Follow up:

> Search again with the same conditions as before.

- `find_nearby_stalls`: three pizza stalls, including the new stall, using the saved location and `pizza`.

## 3. Record a visit

After confirming the stall's `location` and the nearby search result in step 2, enter:

> I just visited that 찐맛집 I mentioned earlier. I had pizza bungeoppang and give it 5 out of 5. The shell was crisp and the cheese stretched into long strings. The owner looked like Ma Dong-seok but cooked the bungeoppang with a remarkably delicate touch.

- Events: `record_visit` omits `location_description` and reuses the saved coordinates.
- `visits`: seven documents; the new visit has a rating, note, and `source_session_id`.
- The visit's `stall_id` matches the stall `_id` from step 2.
- `stalls`: the report remains, a note with `visit_id` is added, and `search_text` is updated.
- There are still six stalls; pizza is not automatically added to preferences.

## 4. Save a preference

> Pizza bungeoppang is my kind of thing. Add pizza to my favorite fillings, and keep red bean.

- Events: `update_preference`.
- `profiles.preferences.favorite_fillings`: `red_bean` and `pizza`.
- `profiles.source_session_ids`: session A.

## 5. Restore the same session

Save session A's ID, refresh, and select the same session. Check the restored chat, State, and tool history, then enter:

> What filling did I first say I wanted in this conversation?

The expected answer is custard from the first message, not pizza from the current State. You can also restore the session by ID in the [Streamlit helper](development.md#optional-streamlit-session-restoration).

## 6. Retrieve long-term memories in a new session

Create session B for the same Web user without copying A's conversation.

| Prompt | Tool | Expected result |
|---|---|---|
| "Show my pizza bungeoppang visits from the last seven days." | `find_recent_visit` | The seeded visit and the visit just recorded |
| "Where did I have custard bungeoppang in the last seven days?" | `find_recent_visit` | One visit at 인천대입구역 앞 황금잉어빵 |
| "Which stall did I visit most in the last 30 days?" | `summarize_visits` | Crisp-shell stall: three; pizza stall: two; the other visited stalls: one each |
| "What are my favorite fillings?" | `get_user_preferences` | Red bean and pizza |

Check that session B did not inherit A's `working_context`, while the long-term documents remain available.

## 7. Find stalls by their characteristics

Check the selected tools and supporting results in Events.

| Clue | Prompt | What to check |
|---|---|---|
| Distance and filling | "I'd like pizza bungeoppang near 송도컨벤시아. Find stalls within 1.5 km." | `find_nearby_stalls` includes the new stall |
| Texture and filling | "I'd like custard bungeoppang with a thin, crisp shell. Is there a stall where the cream fills it right to the tail?" | The crisp-shell stall's description and offerings support the answer |
| Remembered visit | "What was that pizza bungeoppang stall where the owner looked like Ma Dong-seok and the cheese stretched into long strings?" | The note from step 3 leads to 송도동 붕어빵 찐맛집 |

Wait for the new note to be indexed before searching for it.

Presenter check: description searches may use `mongodb_hybrid_search` or `mongodb_vector_search`. Hybrid search combines `$search` and `$vectorSearch` results with `$rankFusion`; vector search uses semantic similarity.

Final prompt:

> You know what I like, right? Recommend a bungeoppang stall for me~

Check the saved preferences and supporting tool results. If the answer mentions a wait time, compare it with the stall's `queue_note`.

## Optional: the three most recent stall notes

Add visits to the same stall until it has at least four combined report and visit notes. Compare the full history in `visits` with the three-note limit in `stalls.observations`. Reset before repeating the demo.

## Resetting the demo

To start over, stop the app and check the [deletion scope](setup.md#resetting-and-switching-venues) before running:

```bash
uv run python -m bungeo_agent.seed_data --venue incheon --reset
```

**`--reset` deletes all documents in the targeted collections, including sessions and events. Use it only with a dedicated demo database.** Then repeat [run and check](#run-and-check).

## Troubleshooting

- **Atlas connection:** Check the database user and network access list. Do not share the URI or password in chat or on screen.
- **Seed or search indexes:** Check database permissions, Atlas version and feature support, and Search Index status. Documents can take time to appear after READY.
- **Location lookup:** Check `GOOGLE_MAPS_API_KEY`, billing, and the Geocoding API. Use `송도컨벤시아` as the location.
- **Partial match while saving a visit:** If no new location was given for an existing stall, check the `record_visit` `location_description` argument in Events.
- **Answer fails after a visit:** Check Events and `visits` before resending; the visit may already be saved.
- **New note missing from description search:** Check the `stalls` document and nearby search first; use a seeded stall for description search while indexing catches up.
