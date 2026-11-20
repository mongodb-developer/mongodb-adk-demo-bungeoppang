# 붕어봇 — 프로젝트 브리프

> **붕어는 잊어도, 붕어봇은 기억합니다.**  
> 지난주 퇴근길에 먹은 슈크림 붕어빵, 어디였더라?

## 목표

Google ADK와 Gemini로 붕어빵 방문 기록과 취향을 기억하는 에이전트를 만들고, **기억의 유형마다 알맞은 저장 구조와 MongoDB 검색 방법(정확 조회, 하이브리드 검색, 지리 검색, 집계)을 하나씩 연결하는 워크숍**으로 발전시킨다. 결과물은 DevFest 발표뿐 아니라 MongoDB Developer Relations의 지속 가능한 레퍼런스가 되는 것을 목표로 한다.

- 발표: 인천 90분, 서울 60분, 타이베이 40분(영어, 이번 범위 밖 — 아래 참고)
- 스택: Python, Google ADK, Gemini Developer API(Google AI Studio API 키), MongoDB Atlas
- 제목 후보: *From Session Persistence to Agent Memory Design with Google ADK and MongoDB Atlas*

### 발표의 논리

“ADK MongoDB 통합으로는 부족하다”가 아니라 **“ADK MongoDB 통합을 기반으로, 에이전트 메모리를 실제 도메인에 맞게 설계한다”**이다. 통합이 제공하는 세션 영속성과 검색 도구를 그대로 쓰고, 그 위에 붕어빵 도메인의 기억 모델을 올린다.

## 시나리오

대화가 끝나면 모든 것을 잊는 에이전트에게 “지난주 퇴근길에 먹은 슈크림 붕어빵, 어디였더라?”라고 묻는다. 붕어봇은 가게의 위치와 판매 종류, 사용자의 방문 경험과 맛 평가, 취향을 기억해 답한다.

붕어빵은 이동식 노점에서 계절 한정으로 팔아 찾기 어렵다(“붕세권”, 붕어빵 지도 서비스). 속재료(팥·슈크림·피자 등), 식감(바삭·촉촉·폭신), 반죽(얇은 잉어빵 vs 두툼한 붕어빵), 꼬리까지 찬 속, 머리/꼬리 중 어디부터 먹는지 같은 친숙한 취향이 기억 설계를 설명하는 소재가 된다. 실제 서비스가 아닌 **가상 가게·방문 데이터**로 시연한다.

## 기억 설계

두 축을 분리한다. **단기/장기는 보존 기간(생애주기) 축**, **episodic/semantic/procedural은 내용 유형 축**이다. 또한 *semantic memory*(사실·개념 지식이라는 유형)와 *semantic search*(벡터 유사도로 찾는 방법)는 다른 말이다. 기억 유형이 검색 기술을 강제하지 않으며, 질문이 검색 방법을 정한다.

| 기억 | 붕어봇 예시 | 컬렉션 / 저장소 | 언제 만들어지나 | 어떻게 찾나 |
|---|---|---|---|---|
| Session (단기) | 현재 대화, 이벤트 | ADK `MongoDbSessionService` | 매 턴 자동 | 세션 ID로 복원 |
| Working (단기) | 이번 대화의 현재 위치, 찾는 속재료 | ADK session state | 대화 중 도구가 기록 | 현재 세션 맥락에서 바로 사용 |
| Episodic (장기) | 언제 어느 가게에서 무엇을 먹고 어땠는지 | `visits` | 사용자가 먹었다고 말할 때 `record_visit` | 사용자·기간·속재료 **정확 필터 + 최신순**, 통계는 **집계** |
| Semantic (장기) — 사용자 사실 | 팥붕파, 바삭한 꼬리 선호, 꼬리부터 먹음 | `profiles` | 사용자가 취향을 확인/정정할 때 `update_preference` | `_id`로 **정확 조회** |
| Semantic (장기) — 가게 지식 | “피가 얇고 바삭, 슈크림이 꼬리까지”, “줄은 길지만 금방 빠짐” | `stalls` (설명·리뷰 노트 + 임베딩) | 시드 + 방문 리뷰에서 축적 | **하이브리드 검색**(키워드 + 벡터), 위치는 **지리 검색** |
| Procedural (장기) | “가게 추천 절차: 취향 → 거리 → 최근 다녀온 곳은 후순위 → 줄 길이 언급” | `playbooks` | 시드(운영자 정의), 버전 관리 | 작업 유형·버전으로 **정확 선택**, 모호할 때만 의미 검색 |

### 검색 방법별 시연 포인트

- **정확 조회 + 최신순:** “지난주 슈크림 붕어빵” → `visits`에서 `user_id`, `visited_at`, `filling` 필터. 벡터 검색이 필요 없는 질문임을 보여준다.
- **집계:** “이번 겨울에 제일 자주 간 곳은? 평점은?” → `visits`를 가게별 `$group`, 평균 평점.
- **지리 검색:** “여기 근처에 팥붕 파는 곳?” → `stalls.location`의 2dsphere + `$geoNear`.
- **하이브리드 검색:** “바삭하고 속이 꼬리까지 꽉 찬 곳”, “줄은 길어도 기다릴 만한 곳” → 표현이 다양한 식감·대기 묘사. 키워드만으로는 `바삭/빠삭/크리스피`, `촉촉/눅눅/폭신`, `줄이 길다/웨이팅/한참 기다림` 같은 바꿔 말하기를 놓치고, 벡터만으로는 `슈크림` 같은 정확한 속재료 조건이 흐려진다. 둘을 합치는 이유를 이 대비로 설명한다. 동의어 사전(검색어 확장)으로 어디까지 되는지도 함께 비교해 볼 만하다.
- **Procedural:** “오늘 뭐 먹을지 골라줘” → `get_playbook("recommend_stall")`로 절차를 가져오고, 그 절차에 따라 프로필·지리·방문 기록 도구를 순서대로 호출한다.

### 생애주기

- **생성 시점:** 기억은 대화 로그에서 자동으로 몽땅 만들지 않는다. 방문을 말했을 때, 취향을 확인했을 때처럼 **사건이 완결된 시점**에 도구가 명시적으로 기록한다.
- **근거 추적:** 기록되는 기억에 `source_session_id`를 남겨 “이 기억은 어느 대화에서 왔나”를 답할 수 있게 한다.
- **보존·만료:** 노점은 자리를 옮기므로 “오늘 여기서 팔더라” 같은 위치 제보는 TTL 인덱스로 만료시키는 예를 든다. 방문 기록과 취향은 장기 보존한다.

### 도구 설계

모든 기억을 하나의 `search_memory`에 숨기지 않고, 유형별 도구로 나눈다. 청중에게 “왜 이 질문은 정확 조회이고 저 질문은 하이브리드 검색인가”를 보여주기 쉽고, 결과도 예측 가능하다.

| 도구 | 기억 | 동작 |
|---|---|---|
| `find_recent_visit` | Episodic | 정확 필터 + 최신순 |
| `summarize_visits` | Episodic | 집계 |
| `record_visit` | Episodic | 방문 기록 생성 (쓰기) |
| `get_user_preferences` / `update_preference` | Semantic | 프로필 조회 / 갱신 |
| `find_nearby_stalls` | Semantic(가게) | 지리 검색 |
| 하이브리드 검색 도구 (`MongoDbToolset` 기반) | Semantic(가게) | 키워드 + 벡터 |
| `get_playbook` | Procedural | 작업 유형·버전 선택 |
| `remember_context` | Working | session state에 현재 조건 기록 |

## ADK MongoDB 통합의 활용

`google-adk[mongodb]` **2.15.0**(2026-11-20 확인)이 제공하는 세 가지를 각자의 역할에 맞게 쓴다.

1. **`MongoDbSessionService`** — 세션·이벤트·상태 영속성. Session/Working 기억의 기반. 같은 세션 ID로 대화가 이어지는 것을 첫 시연으로 보여준다.
2. **`MongoDbToolset`** — 벡터/하이브리드 검색 도구. 가게 지식(Semantic)의 하이브리드 검색에 사용한다.
3. **`MongoDbMemoryService`** — 세션 이벤트를 수집해 키워드 또는 벡터로 회상하는 범용 장기 기억. “지난번에 내가 뭐라고 했지?” 같은 일반 회상의 예로 소개하고, 유형별 도구(정확 조회·집계·지리)와 무엇이 다른지 대비한다. 90분 버전에서 실습, 60분 버전에서는 설명만 한다.

통합이 직접 다루지 않는 날짜·사용자 조건 조회, 집계, 지리 검색은 같은 Atlas 데이터베이스를 쓰는 도메인 도구로 구현한다.

주의:
- 통합은 experimental로 표시되어 있다. 버전을 고정하고 발표 전 실제 Atlas에서 세션 생성·복원, 인덱스, Toolset 하이브리드 검색, MemoryService 검색 모드를 리허설로 검증한다.
- Atlas 문서는 `MongoDbMemoryService`를 키워드 기반으로, ADK README는 vector/auto 옵션까지 설명한다. Toolset의 검색과 MemoryService의 검색 모드를 구분해서 설명한다.
- 가게 설명의 문서 임베딩과 하이브리드 검색 질의 임베딩은 Atlas `autoEmbed` 인덱스의 Voyage AI `voyage-4`로 처리한다. Gemini 생성은 Gemini Developer API(`GEMINI_API_KEY`)가 맡는다. Atlas Automated Embedding은 Preview이므로 실제 프로젝트에서 모델/인덱스 지원을 리허설한다.

참고:
- [ADK MongoDB Integration README (v2.15.0)](https://github.com/google/adk-python/blob/v2.15.0/src/google/adk/integrations/mongodb/README.md)
- [MongoDB Google ADK 시작 가이드](https://www.mongodb.com/docs/atlas/ai-integrations/google-adk/get-started/)
- [MongoDB 통합 소개](https://www.mongodb.com/company/blog/product-release-announcements/introducing-mongodb-google-adk-integration-durable-memory-agent-state)

## 인터뷰 코치에서 가져올 점

`interview-coach-agent-framework-mdb`는 메모리 모델링과 데모 흐름의 참고 사례다(구현 스택은 다르며, 해당 프로젝트는 ADK MongoDB 통합을 쓰지 않았다). 가져올 것은 **질문별로 기억을 구분한 설계**와 발표 흐름이다: 메모리 설계 일반론 → 도메인 기억 구현 → **MongoDB MCP(VS Code MongoDB 확장 내장)로 실제 저장된 기억을 탐색**.

| 인터뷰 코치 | 붕어봇 |
|---|---|
| 언제 어떤 면접을 봤지? (정확 조회) | 지난주 슈크림 붕어빵 어디였지? |
| 어느 회사가 디버깅을 칭찬했지? (벡터) | 바삭하고 속이 꽉 찬 곳은? (하이브리드) |
| 반복된 개선점은? (집계) | 이번 겨울 제일 자주 간 곳은? |
| 다음 면접 답변 절차 (Procedural) | 오늘 뭐 먹을지 추천 절차 |

## 발표 흐름

1. **기본 에이전트:** 메모리·도구 없는 ADK + Gemini Developer API 에이전트. 대화가 끝나면 잊는 것을 보여준다.
2. **메모리 설계 일반론:** 두 분류 축, semantic memory ≠ semantic search, 생애주기.
3. **세션 기억:** `MongoDbSessionService`로 같은 세션 ID의 대화가 이어지는 것을 보여준다.
4. **기억 쓰기와 정확 조회:** `record_visit`으로 방문을 기억하고, “지난주 슈크림 붕어빵”을 정확 조회로 답한다. 집계 질문으로 확장한다.
5. **취향·위치·하이브리드:** 프로필 조회, 근처 가게 지리 검색, `MongoDbToolset` 하이브리드 검색.
6. **Procedural:** 추천 플레이북을 꺼내 여러 도구를 순서대로 쓰는 추천.
7. **들여다보기:** MongoDB MCP로 저장된 세션·방문·프로필을 탐색하고, 기억의 근거와 만료 정책을 이야기한다.

시간별 조정: **60분(서울)**은 1–5 실습 + 6–7 시연, **90분(인천)**은 전 과정 실습 + `MongoDbMemoryService` 비교 실습.

핵심 시연 질문:

- “방금 망원동에서 팥붕 세 마리 먹었어. 꼬리가 바삭했어.” (기억 생성)
- “지난주 퇴근길에 먹은 슈크림 붕어빵, 어디였더라?” (정확 조회)
- “이번 겨울에 제일 자주 간 곳은 어디야?” (집계)
- “이 근처에 팥붕 파는 곳 있어?” (지리 검색)
- “바삭하고 속이 꼬리까지 꽉 찬 곳 알려줘.” (하이브리드 검색)
- “오늘 뭐 먹을지 골라줘.” (Procedural)

## 저장소와 데이터

- 이름: `bungeo-agent` (화면 이름 **붕어봇**, 패키지 `bungeo_agent`)
- 컬렉션: `stalls`(GeoJSON 위치·판매 속재료·설명/리뷰 노트·임베딩), `visits`(사용자·시각·속재료·평점·메모·`source_session_id`), `profiles`(확인된 취향), `playbooks`(작업 유형·버전·절차), `sightings`(위치 제보, TTL)
- 속재료는 언어 중립 코드(`red_bean`, `custard`, `pizza` …)로 저장하고, 표시 이름은 별도로 둔다.
- 시드 데이터는 가상임을 명시하고 `_id` 기반 upsert로 반복 실행해도 중복되지 않게 한다. 방문 시각은 실행 시점 기준 상대값으로 만들어 “지난주” 질문을 재현한다.
- 하이브리드 검색이 의미 있도록 가게 설명은 같은 뜻을 다르게 표현한 문장(바삭/빠삭/크리스피, 웨이팅/줄이 길다 등)을 섞어 작성한다.
- Atlas 접속 정보와 Gemini API 키는 환경 변수로 주입하고 커밋하지 않는다.

## 산출물과 지역별 버전

- **코드 저장소:** 영문 기준(식별자·주석·README·에이전트 지시문). 한국어 README·실습 안내는 문서만 별도로 둔다.
- **슬라이드:** 한국어 붕어빵 테마(서울 60분, 인천 90분).
- **이번 범위 밖:** 타이베이용 홍도우빙(紅豆餅/車輪餅) 영어 버전과 슬라이드. 원본 메모에 40분/45분이 섞여 있으므로 슬롯 길이는 추후 확인한다.

### 홍도우빙 확장에 대비한 결정 (지금은 고민만)

- `WinterSnack` 같은 클래스 추상화는 만들지 않는다. 대신 **데이터로 차이를 흡수**한다.
- 속재료는 이미 언어 중립 코드로 저장하므로 팥(`red_bean`)·커스터드(`custard`)는 그대로 공유되고, 홍도우빙 고유 속(예: `taro`, `radish`)은 코드만 추가하면 된다.
- 나중에 필요해지면 `stalls`/`visits`에 `snack: "bungeoppang" | "hongdoubing"` 필드 하나와 locale별 표시 이름·시드·에이전트 지시문을 추가한다. 머리/꼬리처럼 붕어빵에만 있는 취향은 프로필의 자유 형식 취향 항목으로 두어 스키마를 강제하지 않는다.
- 타이베이 발표는 이번 자료(설계 논리·검색 방법 대비)를 축약하고 시드와 지시문만 바꾸는 것을 목표로 한다.

## 현재 구현 상태

- 구현: ADK 세션 저장/복원, 방문 기록 읽기·쓰기와 `source_session_id`, 취향 조회·갱신, 방문 집계, Working memory(session state), 가게 지리 검색, 임시 위치 제보와 TTL, 버전 관리 플레이북, Voyage AI Atlas autoEmbed 기반 하이브리드 검색, `MongoDbMemoryService` 비교 경로, 메모리 on/off와 세션 경계 시연이 가능한 Streamlit UI, 영문 README와 한국어 README 분리, 시드/테스트.
- 검증 완료(2026-11-20): Atlas 8.0.39에서 Voyage autoEmbed 하이브리드 검색과 TTL 만료를 확인하고, ADK 세션 복원·키워드 MemoryService 회상·Gemini 3.5 Flash Lite 도구 호출을 실제 실행했다. 메모리 끔 모드는 저장된 방문을 회상하지 않고 도구를 호출하지 않는 것도 확인했으며, Streamlit 토글 전환 때 새 세션이 시작된다. 테스트 23개 통과.
- 남은 작업은 발표 흐름·슬라이드 리허설이다. Atlas의 Search 인덱스는 Preview/experimental 기능이므로 발표 직전에도 READY 상태를 확인한다.

## 참고 자료

- `agent-lab-korean.pdf`: MongoDB Developer Relations의 기본 Agent Lab 덱
- `interview-coach-korean.pdf`: Interview Coach와 메모리 설계 사례를 다룬 한국어 밋업 덱
