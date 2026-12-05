# GDG DevFest Seoul 붕어빵 에이전트 실습

[English](../demo.md) · [환경 설정](setup.md) · [메모리 구성](memory.md) · [도구 상세](tools.md)

GDG DevFest Seoul 실습 안내서입니다. 준비를 마친 뒤 발표자와 함께 1번부터 진행하세요. 인천에서 실행할 때는 각 단계의 인천용 대사와 [행사별 시드](#행사별-시드)를 사용합니다. NTU 영어 홍도우빙 발표는 [대만 데모 문서](../demo-taiwan.md)를 참고하세요.

행사 후 붕어빵을 먹으러 가는 상황에서 현재 조건 → 가게 제보 → 방문 → 취향 → 세션 복원 → 새 대화에서 조회 순서로 진행합니다.

- 화면: ADK Web의 채팅·Events·State와 각자의 Atlas 컬렉션 조회 화면
- 데이터: 가게·방문·대기 시간은 모두 가상입니다. 좌표는 공공장소 기준점이며 실존 노점·영업 여부와 무관합니다.
- 확인: 모델 답변뿐 아니라 도구 입력·응답과 실제 저장 문서를 살펴봅니다. 답변과 도구 선택은 매번 달라질 수 있습니다.

영문판의 채팅은 한국어 대사를 번역한 예시입니다. 시드와 에이전트의 속재료 표시 지침은 한국어를 기준으로 합니다.

## 실습 전 준비

계정과 실행 환경을 미리 준비합니다. Atlas 클러스터 생성, API 활성화와 검색 인덱스 생성에는 시간이 걸릴 수 있습니다. 각자 별도의 Atlas 인스턴스와 **데모 전용 DB**를 사용합니다.

### 1. 저장소와 실행 환경

Python 3.11–3.15와 [`uv`](https://docs.astral.sh/uv/getting-started/installation/)를 설치하고 터미널에서 실행합니다. 이미 저장소가 있다면 `git clone` 대신 기존 디렉터리로 이동하세요. `.env`가 이미 있다면 마지막 복사 명령은 건너뛰세요.

```bash
git clone https://github.com/mongodb-developer/mongodb-adk-demo-bungeoppang.git
cd mongodb-adk-demo-bungeoppang
uv sync --extra dev
cp .env.example .env
```

Windows에서 `cp`를 사용할 수 없다면 `.env.example`을 `.env`로 복사합니다.

### 2. Atlas 연결 정보

1. [MongoDB Atlas](https://cloud.mongodb.com/)에 로그인하고 프로젝트와 클러스터를 만듭니다. 기존 클러스터를 사용해도 됩니다. MongoDB 8.0 이상과 Atlas Search·Vector Search·Voyage AI Automated Embedding을 지원해야 합니다. Automated Embedding은 M0에서도 사용할 수 있으며, M10 이상 전용 클러스터에서는 스토리지 자동 확장을 켜야 합니다.
2. 클러스터의 **Connect**에서 현재 실행 환경의 IP를 허용하고 데이터베이스 사용자를 만듭니다. 이 사용자는 Atlas 로그인 계정과 별개이며 데모 DB 읽기·쓰기와 인덱스 생성 권한이 필요합니다.
3. **Drivers** 연결 방식을 선택해 `mongodb+srv://...` 연결 문자열을 복사합니다. 문자열의 사용자 이름과 비밀번호 자리에는 방금 만든 **데이터베이스 사용자**의 값을 넣습니다. 비밀번호에 URI 예약 문자가 있으면 [퍼센트 인코딩](https://www.mongodb.com/docs/manual/reference/connection-string/#std-label-connections-connection-string-special-characters)합니다.
4. 실습 중 Atlas 클러스터의 **Browse Collections** 화면에서 DB와 컬렉션을 확인합니다. 데이터는 시드를 입력하면 생성됩니다.

[Atlas 연결 안내](https://www.mongodb.com/docs/atlas/connect-to-database-deployment/)에서 네트워크와 사용자 설정을 확인할 수 있습니다. 이 실습의 [자동 임베딩](https://www.mongodb.com/docs/vector-search/crud-embeddings/automated-embedding/)은 Atlas에서 처리하므로 별도의 `VOYAGE_API_KEY`는 필요하지 않습니다. 클러스터와 기능별 요금·지원 여부는 생성 전에 확인하세요.

### 3. Gemini와 Google Maps 키

1. [Google AI Studio](https://aistudio.google.com/app/apikey)에서 Gemini API 키를 만듭니다.
2. [Google Cloud Console](https://console.cloud.google.com/)에서 프로젝트를 선택하거나 만들고 결제 계정을 연결합니다.
3. 해당 프로젝트에서 [Geocoding API](https://console.cloud.google.com/apis/library/geocoding-backend.googleapis.com)를 활성화합니다.
4. **API 및 서비스 → 사용자 인증 정보**에서 API 키를 만들고 API 제한을 Geocoding API로 설정합니다. 이 키는 Gemini 키와 별개입니다. 자세한 절차는 [Google의 키 발급 안내](https://developers.google.com/maps/documentation/geocoding/guides-v3/get-api-key)를 참고하세요.

Gemini와 Maps는 사용량에 따라 비용이 발생할 수 있습니다. 특히 Maps의 [사용량·과금](https://developers.google.com/maps/documentation/geocoding/usage-and-billing)을 확인하세요.

### 4. 환경 변수와 시드

프로젝트 루트의 `.env`를 편집해 발급받은 값을 넣습니다. 아래는 형식만 보여주는 예시입니다.

```dotenv
GEMINI_API_KEY=발급받은_Gemini_키
GEMINI_MODEL=gemini-3.5-flash-lite
DEMO_THEME=bungeoppang
GOOGLE_MAPS_API_KEY=발급받은_Geocoding_키
MONGODB_URI=mongodb+srv://사용자이름:비밀번호@클러스터주소/
MONGODB_DATABASE=bungeo_demo
```

`MONGODB_DATABASE`에는 다른 데이터가 없는 데모 전용 DB 이름을 사용합니다. `.env`, 키, 비밀번호와 URI를 커밋하거나 채팅·발표 화면에 공유하지 마세요. 이벤트에 발화가 저장될 수 있으므로 개인 정보나 개인 상세 주소도 입력하지 않습니다.

**처음 사용하는 빈 DB**에 서울 시드를 입력합니다.

```bash
uv run python -m bungeo_agent.seed_data --venue seoul
```

완료 메시지와 DB 이름을 확인한 다음, Atlas의 **Browse Collections**에서 `stalls` 5건, `visits` 6건, `profiles` 1건을 확인합니다. `stalls`의 Search Indexes 화면에서 `stalls_search_index`와 `stalls_vector_index`가 READY가 될 때까지 기다립니다. 인덱스 생성과 문서 반영은 비동기이므로 READY만으로 검색 결과가 보장되지는 않습니다. 아래 사전 확인에서 실제 검색 결과도 확인합니다.

기존 DB를 재사용한다면 시드만 다시 입력해도 기존 가게 메모·제보가 남고 시드 방문과 프로필은 갱신됩니다. 깨끗하게 다시 시작하거나 행사 지역을 바꿀 때는 [초기화와 행사 전환](#초기화와-행사-전환)의 삭제 범위를 먼저 확인하세요.

### 5. 실행과 사전 확인

같은 프로젝트 루트에서 실행합니다.

```bash
uv run adk web \
  --session_service_uri=bungeo-mongodb://sessions \
  dev/adk_web
```

[ADK Web](http://127.0.0.1:8000/dev-ui/)을 열어 `boongeo_web`을 선택합니다. 연결과 인덱스를 확인할 수 있도록 먼저 채팅에 입력합니다.

> 하이브리드 검색으로 얇고 바삭한 껍질의 붕어빵 가게를 찾아줘.

Events에서 `mongodb_hybrid_search`의 응답에 시드 가게가 나오는지 확인합니다. 응답이 비어 있으면 인덱스와 데이터 반영을 기다린 후 다시 확인하세요. 오류가 나오면 아래 [문제 해결](#문제-해결)을 참고합니다. 확인 후 **새 세션 A**를 만들어 1번 실습을 시작합니다. 세션 A와 이후 만들 세션 B는 같은 Web 사용자로 진행합니다. 도메인 도구의 사용자 ID는 Web 사용자와 별개로 `demo-user`입니다.

각자 실행이 어렵다면 옆 사람의 화면을 보며 함께 따라가세요.

### 실습 화면에서 확인하는 방법

- **Events:** ADK Web에서 해당 응답의 이벤트를 열어 호출한 도구 이름, 인자와 반환값을 확인합니다. 도구가 다르게 호출됐다면 먼저 인자·응답을 살펴보세요.
- **State:** 같은 세션의 State에서 `working_context`를 확인합니다. 상태는 `sessions` 컬렉션에도 저장됩니다.
- **Atlas 문서:** 클러스터의 Browse Collections에서 `.env`의 DB를 선택하고 `stalls`, `visits`, `profiles`를 엽니다. 가게는 이름, 방문은 `stall_name` 또는 `user_id`, 프로필은 `_id`로 찾아 필드를 펼칩니다. 쓰기 전후의 문서 수와 필드를 비교하세요.

## 행사별 시드

| 구분 | GDG DevFest Seoul | GDG DevFest Incheon |
|---|---|---|
| 장소 | 한국과학기술회관 | 송도컨벤시아 |
| 주소 | 서울 강남구 테헤란로7길 22 | 인천광역시 연수구 송도동 센트럴로 123 |
| 조회용 위치 설명 | 서울특별시 강남구 테헤란로7길 22 | 인천 연수구 센트럴로 123 송도컨벤시아 |
| 시드 선택 | `--venue seoul` | `--venue incheon` |
| 가게 지역 | 서울 강남구 역삼동 | 인천 연수구 송도동 |
| 새로 등록할 가게 | 과학기술회관 정문 옆 피자붕어빵 | 송도컨벤시아 정문 옆 피자붕어빵 |

서울 조회는 건물명 없이 도로명 주소만 사용. 건물명을 붙인 일부 질의에서 Google의 부분 일치 응답 발생.

### 가게 배치

행사장 조회 기준점에서의 대략적인 직선거리. 출입구까지의 도보 거리와 구분.

| 역할 | 서울 | 인천 | 검색용 특징 |
|---|---|---|---|
| 가장 가까운 집 | 과학기술회관 앞 붕어빵 · 약 0m | 송도컨벤시아 앞 붕어빵 · 약 0m | 슈크림, 두툼하고 폭신한 반죽 |
| 바삭함 검색 대상 | 강남역 4번출구 황금잉어빵 · 약 729m | 인천대입구역 앞 황금잉어빵 · 약 695m | 팥·슈크림, 얇고 파삭한 껍질, 끝까지 가득한 크림 |
| 짧은 대기의 피자붕 | 역삼역 3번출구 피자붕어빵 · 약 322m | 송도 센트럴파크 남쪽 입구 피자붕어빵 · 약 722m | 피자, 부드러운 반죽, 짧은 대기 |
| 대기 긴 집 | 강남역 지하쇼핑센터 입구 붕어빵 · 약 420m | 센트럴파크역 앞 붕어빵 · 약 1,161m | 슈크림·피자, 바삭함, 가상 대기 20분 |
| 반경 밖 비교 대상 | 선릉역 앞 팥붕어빵 · 약 1,664m | 동막역 앞 팥붕어빵 · 약 2,607m | 팥, 1.5km 검색에서 제외 |

- 인천대입구역 좌표: Google이 부분 일치로 반환한 역 기준점을 시드용으로 수동 선택한 값. 런타임 geocoder가 허용한 결과나 출구 단위 위치 확인 아님
- 센트럴파크 남쪽 입구 가게: 컨벤시아대로 160 기준점 사용. 실제 입구 측량 위치 아님
- 초기 문서: 가게 5개, 방문 6개, 프로필 1개
- 방문 분포: 황금잉어빵 3회, 피자붕어빵 2회, 행사장 앞 붕어빵 1회
- 방문 시각: 시드 실행일 기준 3·5·10·12·15·20일 전
- 최근 7일 슈크림 방문: 황금잉어빵 한 건, 3일 전
- 초기 취향: 팥, 바삭한 식감, 꼬리부터 먹기

## 초기화와 행사 전환

같은 DB·인덱스 재사용. Atlas 검색 인덱스 개수 제한과 다른 지역 데이터의 검색·집계 혼입 방지.

1. ADK Web·Streamlit·터미널 에이전트 종료
2. 행사 선택 후 초기화·시드 입력
3. 검색 인덱스의 READY 상태와 해당 행사 문서의 실제 검색 반영 확인
4. 동일한 `MONGODB_DATABASE`로 UI 실행

```bash
# 서울
uv run python -m bungeo_agent.seed_data --venue seoul --reset

# 인천: 서울 대신 선택
uv run python -m bungeo_agent.seed_data --venue incheon --reset
```

**`--reset`은 세션·이벤트를 포함한 데모 문서 삭제 옵션. 데모 전용 DB에서만 실행.**

- 삭제 대상: `stalls`, `visits`, `profiles`, `sessions`, `events`, `app_states`, `user_states`, 과거 데모의 `memories`, `sightings`, `playbooks`
- 보존 대상: DB·인덱스·그 외 컬렉션
- `--reset` 생략 시: 시드 ID 기준 upsert, 가게의 기존 방문 메모·제보 유지. 시드 방문 시각과 프로필은 시드 값으로 갱신
- 시드 파일: [서울](../../src/bungeo_agent/data/seed.json), [인천](../../src/bungeo_agent/data/seed_incheon.json)

실행:

```bash
uv run adk web \
  --session_service_uri=bungeo-mongodb://sessions \
  dev/adk_web
```

앱 `boongeo_web`에서 같은 사용자로 세션 A·B 생성. 도메인 도구의 사용자 ID는 Web 사용자와 별개로 `demo-user` 고정.

## 1. 현재 조건 저장·조회

세션 A 시작. 서울용 채팅:

> 지금 서울특별시 강남구 테헤란로7길 22에 있어. 오늘은 슈크림으로 먹고 싶어. 이 위치와 속재료를 이번 대화 조건으로 기억하고, 반경 1.5km 안에서 찾아줘.

인천용 채팅:

> 지금 인천 연수구 센트럴로 123 송도컨벤시아에 있어. 오늘은 슈크림으로 먹고 싶어. 이 위치와 속재료를 이번 대화 조건으로 기억하고, 반경 1.5km 안에서 찾아줘.

- 도구: `find_nearby_stalls` (`remember_context`가 먼저 호출될 수도 있음)
- State: `working_context`의 위치 설명·`filling: "custard"`
- DB: `sessions.state`를 JSON으로 해석한 값, `events`의 도구 호출·응답
- 결과: 행사장 앞 가게를 포함한 슈크림 가게 3개, 반경 밖 팥붕어빵 제외
- 유지 조건: `profiles`의 기존 팥 선호. 오늘의 검색 조건과 장기 취향의 분리

이어서 입력:

> 같은 행사장 기준으로 슈크림 말고 피자붕 가게를 찾아줘.

- State: 위치는 유지되고 속재료는 `pizza`로 변경
- `profiles`: 평소 팥 선호는 그대로. 오늘의 검색 조건을 바꿔도 장기 취향은 바뀌지 않음

## 2. 가게 제보 저장·조회

서울용 채팅:

> 서울 강남구 역삼동에 ‘과학기술회관 정문 옆 피자붕어빵’이 있대. 위치는 서울특별시 강남구 테헤란로7길 22야. 피자 판다는데 가보고 싶어. 가게 정보로 기억해줘.

인천용 채팅:

> 인천 연수구 송도동에 ‘송도컨벤시아 정문 옆 피자붕어빵’이 있대. 위치는 인천 연수구 센트럴로 123 송도컨벤시아야. 피자 판다는데 가보고 싶어. 가게 정보로 기억해줘.

- 도구: `record_stall`
- DB: `stalls`의 새 가게·`pizza`·좌표·위치 출처·`observations.source_type: "report"`
- 유지 조건: 방문 6건과 팥 선호. 가게 제보만 저장하고 방문·취향 추가 없음

후속 채팅:

> 같은 행사장 기준으로 반경 1.5km 안의 피자붕 가게를 찾아줘. 슈크림 말고 피자로 검색해줘.

- 도구: `find_nearby_stalls` (`remember_context`가 먼저 호출될 수도 있음)
- 결과: 새 가게를 포함한 피자붕 가게 3개
- State: 위치 유지, 속재료만 `pizza`로 변경

## 3. 방문 저장

서울용 채팅:

> 방금 서울 강남구 역삼동의 ‘과학기술회관 정문 옆 피자붕어빵’ 다녀왔어. 피자붕 먹었고 5점이야. 겉이 파삭하고 치즈가 길게 늘어났어. 사장님이 지드래곤 닮았어.

인천용 채팅:

> 방금 인천 연수구 송도동의 ‘송도컨벤시아 정문 옆 피자붕어빵’ 다녀왔어. 피자붕 먹었고 5점이야. 겉이 파삭하고 치즈가 길게 늘어났어. 사장님이 지드래곤 닮았어.

- 도구: `record_visit`
- `visits`: 7건, 새 방문의 평점·메모·`source_session_id`
- 연결: 방문의 `stall_id`와 2단계 가게 `_id` 일치
- `stalls`: 기존 제보 유지, `visit_id`가 있는 메모 추가, `search_text` 갱신
- 유지 조건: 가게 6개, 피자 취향 자동 추가 없음
- 답변 오류 시: `events`와 `visits`에서 저장 여부를 먼저 확인. 저장됐다면 같은 방문 발화를 재전송하지 않음

## 4. 취향 저장

> 피자붕은 내 취향 맞네. 좋아하는 속재료에 피자도 추가해줘. 팥은 그대로 두고.

- 도구: `update_preference`
- DB: `profiles.preferences.favorite_fillings`의 `red_bean`·`pizza`
- 근거: `profiles.source_session_ids`의 세션 A

## 5. 같은 세션 복원

세션 A의 ID 확보 후 새로고침·같은 세션 재선택. 이전 대화·State·도구 실행 내역 확인 후 채팅:

> 이 대화에서 처음 먹고 싶다고 했던 속재료가 뭐였지?

- 기대 답변: 첫 발화의 슈크림. 현재 Working 조건인 피자와 구분
- 근거: 장기 기억 검색이 아닌 동일 세션의 대화·상태 복원
- 선택 시연: [Streamlit 보조 화면](development.md#선택-streamlit-세션-복원)의 **기존 세션 이어가기**에 같은 ID 입력, 대화 복원

## 6. 새 세션에서 장기 기억 조회

세션 B 생성. 이전 대화의 복사 없이 동일 사용자로 진행.

| 채팅 | 도구 | 확인할 결과 |
|---|---|---|
| “최근 7일 동안 슈크림 먹은 곳 어디였지?” | `find_recent_visit` | 해당 행사의 황금잉어빵 한 건 |
| “최근 30일에 제일 자주 간 가게는?” | `summarize_visits` | 황금잉어빵 3회, 피자붕어빵 2회, 나머지 각 1회 |
| “내가 좋아하는 속재료 뭐였지?” | `get_user_preferences` | 팥·피자 |
| “최근 7일에 먹은 피자붕 기록 보여줘.” | `find_recent_visit` | 시드 방문과 방금 저장한 방문 |

DB 확인: 세션 B에 A의 `working_context` 자동 복사 없음, 장기 기억 문서 유지.

## 7. 검색 방식 비교

| 방식 | 채팅 | 확인할 결과 |
|---|---|---|
| 지리 | “서울특별시 강남구 테헤란로7길 22 기준으로 반경 1.5km 안의 피자붕 가게를 찾아줘.” | `find_nearby_stalls` 결과에 새 가게 포함 |
| 하이브리드 | “하이브리드 검색으로 얇은 껍질이 과자처럼 부서지고 끝부분까지 크림이 들어 있는 가게 찾아줘.” | `mongodb_hybrid_search`, 황금잉어빵 설명 근거 |
| 벡터 | “같은 설명을 이번에는 mongodb_vector_search로 찾아줘.” | `mongodb_vector_search`, 표현이 달라도 유사한 가게 설명 검색 |

지리 검색에서는 세션 B에 저장된 위치가 없으므로 해당 행사의 조회용 주소 명시 필요.

마무리 채팅:

> 내 취향을 확인하고, 서울특별시 강남구 테헤란로7길 22 근처 피자붕 중에서 오늘 갈 곳 하나 골라줘. 빨리 살 수 있는 곳이면 좋겠어.

- 인천에서는 위 두 채팅의 서울 주소를 행사별 시드의 인천 조회용 위치 설명으로 바꿉니다.
- 확인: 취향·거리·필요한 방문 이력의 조합과 추천 근거. 대기시간이 추천한 가게의 `queue_note`에 실제로 있는지 확인하고, 없다면 대기 미상으로 다루는지 살펴봅니다.
- 서울 시드의 대기시간은 역삼역 피자붕 3분, 강남역 지하쇼핑센터 가게 20분이라는 가상 설정입니다. 특정 가게를 골라야 하는 것은 아닙니다.
- 검색 순위·점수와 자연어 도구 선택은 모델·인덱스 상태에 따라 변동
- 새 메모 검색은 Atlas 비동기 반영 후 진행. 저장 직후 확인은 문서 조회·지리 검색 사용
- 하이브리드의 `$search`·`$vectorSearch`·`$rankFusion`과 정확한 속재료·거리 필터의 구분

## 선택: 방문 저장 코드 추적

코딩 에이전트가 있다면 아래 요청으로 실습에서 본 문서를 코드와 대조해 보세요.

> 이 프로젝트에서 방문 한 건을 저장할 때 `visits`와 `stalls`가 함께 갱신되는 코드 경로를 찾아줘. 트랜잭션 경계와 각 문서에 저장되는 필드를 파일과 줄 번호로 설명해줘. 코드는 수정하지 마.

[`record_visit`](../../src/bungeo_agent/tools.py#L61)과 [`update_stall_from_visit`](../../src/bungeo_agent/stall_memory.py)을 열어 AI의 설명이 코드와 저장 문서에 맞는지 확인합니다. 코딩 에이전트가 없다면 편집기에서 직접 살펴봐도 됩니다.

## 선택: 가게의 최근 메모 3개

- 같은 가게에 추가 방문 메모를 남겨 제보·방문 합계 4개 이상 생성
- `visits`의 전체 방문 이력 유지와 `stalls.observations`의 최근 3개 제한 대조
- 재시연 전 초기화 필요

## 문제 해결

- **Atlas 연결 오류:** `.env`의 URI에 Atlas 로그인 계정이 아닌 DB 사용자 정보가 들어갔는지, 현재 네트워크의 IP가 허용됐는지 확인합니다. 실습 장소에서 네트워크가 바뀌었다면 새 IP를 추가해야 할 수 있습니다.
- **시드 또는 검색 인덱스 오류:** DB 사용자의 권한, Atlas 버전·기능 지원, Search Indexes의 오류와 상태를 확인합니다. 기존 인덱스 정의가 호환되지 않으면 시드 명령이 오류를 표시합니다. 인덱스가 READY여도 문서 반영을 기다려야 할 수 있습니다.
- **주소 조회 실패:** `GOOGLE_MAPS_API_KEY`, 결제 계정과 Geocoding API 활성화를 확인합니다. 서울에서는 건물명 대신 `서울특별시 강남구 테헤란로7길 22`를 사용합니다. 부분 일치·다중 결과·오류 시 임의 좌표를 사용하지 않습니다.
- **방문 저장 후 답변 오류:** 모델 요청이 실패해도 방문이 이미 저장됐을 수 있습니다. 같은 발화를 다시 보내기 전에 Events와 `visits`를 확인하고, 저장됐다면 재전송하지 마세요.
- **새 메모가 설명 검색에 없음:** 검색 인덱스 갱신은 비동기입니다. 먼저 `stalls` 문서와 지리 검색으로 저장을 확인하고, 설명 검색은 시드 가게로 진행합니다.

설정과 데이터 취급의 자세한 내용은 [환경 설정](setup.md), 구현은 [메모리 구성](memory.md)과 [도구 상세](tools.md)를 참고하세요.
