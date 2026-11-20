# 붕어봇

> 붕어는 잊어도, 붕어봇은 기억합니다.

Google ADK와 Gemini, MongoDB Atlas로 에이전트 메모리 설계를 체험하는 워크숍 데모입니다.

## 시연 기능

- ADK `MongoDbSessionService`를 사용한 대화 세션과 세션 상태의 영속성
- 방문 기록(episodic), 구조화된 취향 사실(semantic), 만료되는 위치 제보, 버전 관리 플레이북
- MongoDB 정확 조회, 집계, 지리 검색, `MongoDbToolset` 하이브리드 검색
- 선택 실습: ADK `MongoDbMemoryService`의 세션 이벤트 기반 회상
- 세션 관리, 도구 호출 확인, 간단한 데이터 탐색을 제공하는 Streamlit UI

시드된 가게와 방문은 모두 가상 데이터이며 실제 영업 정보가 아닙니다.

## 준비물

- Python 3.11–3.15
- [`uv`](https://docs.astral.sh/uv/)
- [Google AI Studio](https://aistudio.google.com/app/apikey)에서 발급한 Gemini API 키
- Search와 Vector Search를 사용할 수 있는 MongoDB Atlas. 하이브리드 검색의 `$rankFusion`은 Atlas 8.0 이상이 필요합니다.

## 설치와 설정

```bash
uv sync --extra dev
cp .env.example .env
```

`.env`에 `GEMINI_API_KEY`와 `MONGODB_URI`를 설정합니다. `GEMINI_MODEL`은 선택 사항이며 기본값은 `gemini-3.5-flash-lite`입니다. ADK의 Gemini 모델은 Google Gen AI SDK를 사용하며 환경 변수의 `GEMINI_API_KEY`를 읽습니다. 별도의 ADK 인증 객체나 Google Cloud 인증은 필요하지 않습니다.

앱에서 `VOYAGE_API_KEY`는 필요하지 않습니다. Atlas Vector Search의 `autoEmbed`가 문서와 질의 임베딩에 Atlas 호스팅 Voyage AI를 사용합니다.

MongoDB 사용자는 데모 DB의 읽기/쓰기 및 인덱스 생성 권한이 필요합니다. `.env`와 인증 정보를 저장소에 커밋하지 마세요.

## 시드 데이터 넣기

```bash
uv run python -m bungeo_agent.seed_data
```

멱등 시드 명령은 가상 가게·방문·취향·추천 플레이북을 upsert합니다. 문서에는 임베딩 대신 검색 텍스트만 저장하고, Atlas Vector Search의 `autoEmbed` 인덱스가 문서와 질의를 모두 Voyage AI `voyage-4`로 임베딩합니다. 시드 명령은 지리·하이브리드 검색 인덱스, 방문 조회 인덱스, 플레이북 인덱스, 위치 제보 TTL 인덱스를 생성합니다.

이는 Atlas Automated Embedding(Preview)을 사용합니다. Atlas 프로젝트에서 Voyage AI 자동 임베딩을 활성화/설정해야 합니다. Search 인덱스와 문서 임베딩은 비동기로 빌드되므로 하이브리드 검색 전에 `stalls_vector_index`와 `stalls_search_index`가 준비될 때까지 기다리세요. 설명/검색 문장을 변경했다면 시드 명령을 다시 실행해 Atlas가 임베딩을 다시 만들도록 하세요.

“지난주” 시드 방문은 7일 경계에서 빠지지 않도록 최근 7일 안쪽의 여유 있는 시각으로 기록됩니다.

## Streamlit UI 실행

```bash
uv run streamlit run src/bungeo_agent/ui.py
```

사이드바의 **장기 기억 사용** 토글로 기억 에이전트와 기억 도구가 없는 기본 에이전트를 비교할 수 있습니다. 모드를 바꾸면 새 세션이 시작되며 서로 다른 모드의 세션은 이어갈 수 없습니다. 기억 끄기는 저장 데이터를 삭제하지 않고 에이전트의 접근만 막습니다. 현재 대화 안의 맥락은 계속 유지됩니다. 기억 켜짐 모드에서는 세션 이벤트를 ADK 일반 메모리로 복사하거나 데모 컬렉션을 확인할 수 있습니다. 세션 이벤트에는 사용자 입력과 도구 결과가 저장될 수 있으므로 데모 정보만 입력하세요.

## 터미널 에이전트 실행

```bash
uv run python -m bungeo_agent.runner
```

시작할 때 출력된 세션 ID로 대화를 이어갈 수 있습니다.

```bash
uv run python -m bungeo_agent.runner --session-id <SESSION_ID>
```

`/remember`는 현재 세션 이벤트를 `MongoDbMemoryService`에 추가하고, `exit`로 종료합니다.

예시 질문:

- “지난주에 먹은 슈크림 붕어빵은 어디였지?”
- “이번 겨울에 제일 자주 간 곳은 어디야?”
- “위도 37.56, 경도 126.92 근처에 팥 붕어빵 파는 곳 찾아줘.”
- “꼬리까지 속이 꽉 차고 바삭한 곳 알려줘.”
- “방금 망원동에서 팥붕 세 마리 먹었어. 꼬리가 바삭했어.” (방문 기록)
- “나는 바삭한 꼬리를 좋아한다고 기억해줘.” (취향 갱신)

좌표 없는 “이 근처” 검색은 위치 설명과 좌표를 먼저 대화에 알려주세요. 붕어봇은 좌표를 해당 세션의 Working memory로 저장합니다.

## 테스트

```bash
uv run pytest
```

## 통합 주의사항

`google-adk[mongodb]`는 2.15.0으로 고정되어 있습니다. 이 버전의 MongoDB 세션 서비스, 검색 설정과 도구 세트는 experimental로 표시됩니다. 발표 전에 [ADK 통합 README](https://github.com/google/adk-python/blob/v2.15.0/src/google/adk/integrations/mongodb/README.md)를 확인하고, 실제 Atlas에서 세션 복원·자동 임베딩/검색 인덱스 준비·하이브리드 검색·메모리 회상을 리허설하세요. Gemini 응답은 `GEMINI_API_KEY`를 통한 Gemini Developer API, 가게/질의 임베딩은 Atlas의 Voyage AI가 처리합니다.

