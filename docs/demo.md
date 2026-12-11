# Demo walkthrough

[한국어: 서울](ko/demo-seoul.md) · [한국어: 인천](ko/demo-incheon.md) · [Setup](setup.md) · [Memory model](memory.md) · [Tool reference](tools.md)

This page covers the default bungeoppang theme. For the English-language hongdoubing presentation at NTU, use the [Taiwan walkthrough](demo-taiwan.md).

The scenario follows someone looking for bungeoppang after the event: set current constraints, report a stall, record a visit, confirm a preference, restore the session, then retrieve memories in a new conversation.

- **Screens:** ADK Web chat, Events, and State, alongside MongoDB collection queries.
- **Data:** all stalls, visits, and queue times are fictional. Coordinates are public-landmark reference points, not verified businesses or live operating locations.
- **Evidence:** inspect tool responses and stored documents, not just the model's answer.

The English prompts below are translations of the Korean walkthroughs for [Seoul](ko/demo-seoul.md) and [Incheon](ko/demo-incheon.md). Retain the Korean stall names, neighborhoods, and addresses exactly: stall identity depends on name and neighborhood. Rehearse translated prompts with your selected model before presenting.

The seed data and the agent's filling-name guidance remain Korean-oriented; translating the documentation does not localize the application.

## Venue datasets

| Item | GDG DevFest Seoul | GDG DevFest Incheon |
|---|---|---|
| Venue | Korea Science and Technology Center | Songdo Convensia |
| Address | 서울 강남구 테헤란로7길 22 | 인천광역시 연수구 송도동 센트럴로 123 |
| Location description for queries | 서울특별시 강남구 테헤란로7길 22 | 송도컨벤시아 |
| Seed selection | `--venue seoul` | `--venue incheon` |
| Stall neighborhood | 서울 강남구 역삼동 | 인천 연수구 송도동 |
| Stall to register during the demo | 과학기술회관 정문 옆 피자붕어빵 | 송도동 붕어빵 찐맛집 |

For Seoul lookups, use the street address without the building name. For Incheon, use only `송도컨벤시아`. Google Maps has returned partial matches for both `인천 연수구 센트럴로 123 송도컨벤시아` and `송도컨벤시아 정문 옆`. Keep the stall name separate from the lookup location, and do not append descriptions such as ‘정문 옆’ to the lookup address.

### Stall placement

Distances are approximate straight-line distances from the venue's query reference point, not walking distances to an entrance.

| Role | Seoul | Incheon | Searchable characteristics |
|---|---|---|---|
| Closest stall | 과학기술회관 앞 붕어빵 · about 0 m | 송도컨벤시아 앞 붕어빵 · about 0 m | Custard, thick and fluffy batter |
| Crisp-shell search target | 강남역 4번출구 황금잉어빵 · about 729 m | 인천대입구역 앞 황금잉어빵 · about 695 m | Red bean/custard, thin crisp shell, cream to the tail |
| Short-wait pizza stall | 역삼역 3번출구 피자붕어빵 · about 322 m | 송도 센트럴파크 남쪽 입구 피자붕어빵 · about 722 m | Pizza filling, soft batter, short queue |
| Long-wait stall | 강남역 지하쇼핑센터 입구 붕어빵 · about 420 m | 센트럴파크역 앞 붕어빵 · about 1,161 m | Custard/pizza, crisp shell, fictional 20-minute wait |
| Outside-radius comparison | 선릉역 앞 팥붕어빵 · about 1,664 m | 동막역 앞 팥붕어빵 · about 2,607 m | Red bean; excluded from a 1.5 km search |

- Google marked the Incheon National University Station lookup as a partial match. Its station reference point was selected manually for the seed, not accepted by the runtime geocoder; it is not an exit-level location.
- The stall named for Central Park's south entrance uses the reference point at 컨벤시아대로 160, not a surveyed entrance location.
- Initial documents: five stalls, six visits, and one profile.
- Visit distribution: three at the crisp-shell stall, two at the pizza stall, and one at the venue stall.
- Visit times: 3, 5, 10, 12, 15, and 20 days before seeding.
- Custard visits in the last seven days: one, at the crisp-shell stall, three days before seeding.
- Initial preferences: red bean, crisp texture, and eating from the tail first.

## Resetting and switching venues

Reuse the same database and indexes to stay within Atlas search-index limits and avoid mixing venues in searches and visit summaries.

1. Stop ADK Web, Streamlit, and terminal agents.
2. Select a venue and reset/reseed the data.
3. Check that the search indexes are READY and the selected venue's documents are actually searchable.
4. Start the UI with the same `MONGODB_DATABASE`.

```bash
# Seoul
uv run python -m bungeo_agent.seed_data --venue seoul --reset

# Incheon: choose this instead of Seoul
uv run python -m bungeo_agent.seed_data --venue incheon --reset
```

**`--reset` deletes demo documents, including sessions and events. Use it only in a dedicated demo database.**

- **Deleted:** `stalls`, `visits`, `profiles`, `sessions`, `events`, `app_states`, `user_states`, and the legacy demo collections `memories`, `sightings`, and `playbooks`.
- **Preserved:** the database, indexes, and all other collections.
- **Without `--reset`:** upsert by seed ID and preserve existing stall notes/reports; seeded visit times and the profile are overwritten with seed values.
- **Seed files:** [Seoul](../src/bungeo_agent/data/seed.json), [Incheon](../src/bungeo_agent/data/seed_incheon.json).

Start the app:

```bash
uv run adk web \
  --session_service_uri=bungeo-mongodb://sessions \
  dev/adk_web
```

In `boongeo_web`, use the same Web user for sessions A and B. Domain tools use the fixed ID `demo-user`, separately from the Web session's user ID.

## 1. Save and read current constraints

Start session A. Seoul prompt:

> I'm at 서울특별시 강남구 테헤란로7길 22. I'd like custard bungeoppang today. Remember this location and filling for this conversation, and find stalls within 1.5 km.

Incheon prompt:

> I'm at 송도컨벤시아. I'd like custard bungeoppang today. Find stalls within 1.5 km.

- **Tool:** `find_nearby_stalls`; the model may also call `remember_context` first.
- **State:** `working_context` contains the location description and `filling: "custard"`.
- **Database:** decode the JSON in `sessions.state`; inspect tool calls and responses in `events`.
- **Results:** three custard stalls, including the venue stall; the outside-radius red bean stall is excluded.
- **Unchanged:** the saved red bean preference in `profiles`. Today's search constraints are separate from lasting preferences.

Then ask. Seoul prompt:

> Using the same venue as the reference point, find pizza bungeoppang stalls instead of custard.

Incheon prompt:

> Now find pizza bungeoppang instead.

- **Incheon tool call:** the location is not repeated, so `find_nearby_stalls` uses the location in State. The model may still fill in the location argument.
- **State:** the location remains unchanged and the filling changes to `pizza`.
- **`profiles`:** the saved red bean preference remains unchanged.

## 2. Save and retrieve a stall report

Seoul prompt:

> I heard there's a stall called ‘과학기술회관 정문 옆 피자붕어빵’ in 서울 강남구 역삼동. Its location is 서울특별시 강남구 테헤란로7길 22. Apparently it sells pizza bungeoppang, and I'd like to try it. Save this stall information.

Incheon prompt:

> I heard there's a stall called ‘송도동 붕어빵 찐맛집’ in 인천 연수구 송도동. Its location is 송도컨벤시아. Apparently it sells pizza bungeoppang, and I'd like to try it. Remember it for me.

- **Tool:** `record_stall`.
- **Incheon location argument:** `location_description: "송도컨벤시아"`.
- **Database:** a new `stalls` document with `pizza`, coordinates, location attribution, and `observations.source_type: "report"`.
- **Unchanged:** six visits and the red bean preference. A stall report creates neither a visit nor a preference.

Seoul follow-up:

> Using the same venue as the reference point, find pizza bungeoppang stalls within 1.5 km. Search for pizza instead of custard.

Incheon follow-up:

> Search again with the same conditions as before.

- **Tool:** `find_nearby_stalls`; the model may also call `remember_context` first. In Incheon, both the location and `pizza` come from State; the model may pass them as explicit arguments.
- **Results:** three pizza stalls, including the new one.
- **State:** location and `pizza` filling unchanged.

## 3. Record a visit

Seoul prompt:

> I just visited ‘과학기술회관 정문 옆 피자붕어빵’ in 서울 강남구 역삼동. I had pizza bungeoppang and give it 5 out of 5. The shell was crisp and the cheese stretched into long strings. The owner looked like G-Dragon.

Incheon prompt:

Check that step 2 saved the stall's `location` and that the follow-up geospatial search returns it, then enter:

> I just visited that 찐맛집 I mentioned earlier. I had pizza bungeoppang and give it 5 out of 5. The shell was crisp and the cheese stretched into long strings. The owner looked like Ma Dong-seok but cooked the bungeoppang with a remarkably delicate touch.

- **Tool:** `record_visit`.
- **Incheon location argument:** omit `location_description` to reuse the existing coordinates.
- **`visits`:** seven documents; the new visit contains the rating, note, and `source_session_id`.
- **Link:** the visit's `stall_id` matches the `_id` registered in step 2. Check that the model resolves `찐맛집` to the full name of the previously registered stall.
- **`stalls`:** the report remains, a note with `visit_id` is added, and `search_text` is updated.
- **Unchanged:** six stalls; pizza is not automatically added to preferences.
- **If the answer fails:** check `events` and `visits` first. If the visit was saved, do not resend the same visit report.
- **If an Incheon visit fails with a partial location match:** check whether `record_visit` received part of the stall name as `location_description`. For a known stall with no newly supplied location, the agent should omit this argument. Check the agent and tool location instructions, and verify whether the visit was saved before retrying.

## 4. Save a confirmed preference

> Pizza bungeoppang is my kind of thing. Add pizza to my favorite fillings, and keep red bean.

- **Tool:** `update_preference`.
- **Database:** `profiles.preferences.favorite_fillings` contains `red_bean` and `pizza`.
- **Provenance:** `profiles.source_session_ids` includes session A.

## 5. Restore the same session

Save session A's ID, refresh, and reselect that session. Check the restored chat, State, and tool history, then ask:

> What filling did I first say I wanted in this conversation?

- **Expected answer:** custard from the first message, not pizza from the current working context.
- **Evidence:** restored conversation and state, not a long-term memory search.
- **Optional:** enter the same ID under **기존 세션 이어가기** ("Resume an existing session") in the [Streamlit helper](development.md#optional-streamlit-session-restoration).

## 6. Read long-term memories in a new session

Create session B for the same Web user, without copying the previous conversation.

| Prompt | Tool | Expected result |
|---|---|---|
| "Show my pizza bungeoppang visits from the last seven days." | `find_recent_visit` | The seeded visit and the visit just recorded |
| "Where did I have custard bungeoppang in the last seven days?" | `find_recent_visit` | One visit, at the venue's crisp-shell stall |
| "Which stall did I visit most in the last 30 days?" | `summarize_visits` | Crisp-shell stall: three; pizza stall: two; the other visited stalls: one each |
| "What are my favorite fillings?" | `get_user_preferences` | Red bean and pizza |

In MongoDB, check that session B did not inherit A's `working_context`, while the long-term documents remain available.

## 7. Find stalls by their characteristics

Users describe what they want to eat or what they remember. Leave search methods and tool names out of the dialogue; inspect the agent's chosen tools and supporting results in Events.

| Clue | Prompt | What to check |
|---|---|---|
| Distance and filling | "I'd like pizza bungeoppang near the venue. Find stalls within 1.5 km." | `find_nearby_stalls` includes the new stall |
| Texture and filling | "I'd like custard bungeoppang with a thin, crisp shell. Is there a stall where the cream fills it right to the tail?" | The crisp-shell stall's description and offerings support the answer |
| Remembered visit details | Seoul: "What was that pizza bungeoppang stall where the owner looked like G-Dragon and the cheese stretched into long strings?" Incheon: "What was that pizza bungeoppang stall where the owner looked like Ma Dong-seok and the cheese stretched into long strings?" | The note saved in step 3 identifies the newly registered stall |

Replace “the venue” with its actual query address: session B does not yet have a saved location. Wait for the new note to be indexed before asking about its details.

Presenter checks:

- The agent may choose `mongodb_hybrid_search` or `mongodb_vector_search` for descriptions and observations. Check the actual search results and supporting documents rather than requiring a particular tool.
- Hybrid search combines `$search` and `$vectorSearch` results with `$rankFusion`; vector search uses semantic similarity. Explain the distinction through tool execution and implementation, not by asking the user to switch algorithms.

Final prompt for Seoul:

> Check my preferences and pick a pizza bungeoppang stall near the venue for today. I'd prefer somewhere with a short wait.

Final prompt for Incheon:

> You know what I like, right? Recommend a bungeoppang stall for me~

- Incheon: check whether the prior nearby search saved Songdo Convensia and pizza as session conditions. In a new session, provide the location again.
- Incheon: check the stored preferences and evidence for the recommendation. Red bean is also a favorite, so neither pizza nor a particular stall is guaranteed; the earlier pizza condition may also affect the result.
- Distances are between reference points, not actual travel distances. If wait times are mentioned, check the stall's `queue_note`; missing wait information is unknown and seeded wait times are fictional.
- Check how the answer combines preferences, distance, and relevant visit history.
- Rankings, scores, and natural-language tool selection can vary with the model and index state.
- Search for new notes only after Atlas has indexed them. Immediately after a write, use document queries and geospatial search to verify it.
- Distinguish description and observation similarity from exact filling and distance filters.

## Optional: keep only three recent stall notes

- Record more visits at the same stall until the combined report/visit note count exceeds three.
- Compare the full history in `visits` with the three-note subset in `stalls.observations`.
- Reset before repeating the demo.
