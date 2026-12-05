# 환경 설정

[English](../setup.md) · [빠른 시작](../../README.ko.md#빠른-시작) · [서울 실습](demo-seoul.md)

## 공통 준비: 계정과 환경 변수

직접 설정하든 코딩 에이전트에게 맡기든 이 단계는 참가자가 먼저 진행합니다. Atlas 클러스터 생성과 API 활성화에는 시간이 걸릴 수 있으니 행사 전에 준비하세요. 각자 별도의 Atlas 인스턴스와 **데모 전용 DB**를 사용합니다.

### 저장소 준비

Python 3.11–3.15와 [`uv`](https://docs.astral.sh/uv/getting-started/installation/)를 설치하고 터미널에서 실행합니다. 이미 저장소가 있다면 `git clone` 대신 기존 디렉터리로 이동하세요.

```bash
git clone https://github.com/mongodb-developer/mongodb-adk-demo-bungeoppang.git
cd mongodb-adk-demo-bungeoppang
```

`.env`가 아직 없다면 아래 명령으로 예시 파일을 복사합니다. **기존 `.env`가 있다면 덮어쓰지 마세요.**

```bash
cp .env.example .env
```

Windows에서 `cp`를 사용할 수 없다면 `.env.example`을 `.env`로 복사합니다.

### Atlas 연결 정보

1. [MongoDB Atlas](https://cloud.mongodb.com/)에 로그인하고 프로젝트와 클러스터를 만듭니다. 기존 클러스터를 사용해도 됩니다. MongoDB 8.0 이상과 Atlas Search·Vector Search·Voyage AI Automated Embedding을 지원해야 합니다. Automated Embedding은 M0에서도 사용할 수 있으며, M10 이상 전용 클러스터에서는 스토리지 자동 확장을 켜야 합니다.
2. 클러스터의 **Connect**에서 현재 실행 환경의 IP를 허용하고 데이터베이스 사용자를 만듭니다. 이 사용자는 Atlas 로그인 계정과 별개이며 데모 DB 읽기·쓰기와 인덱스 생성 권한이 필요합니다.
3. **Drivers** 연결 방식을 선택해 `mongodb+srv://...` 연결 문자열을 복사합니다. 문자열의 사용자 이름과 비밀번호 자리에는 방금 만든 **데이터베이스 사용자**의 값을 넣습니다. 비밀번호에 URI 예약 문자가 있으면 [퍼센트 인코딩](https://www.mongodb.com/docs/manual/reference/connection-string/#std-label-connections-connection-string-special-characters)합니다.
4. 실습 중 Atlas 클러스터의 **Browse Collections** 화면에서 DB와 컬렉션을 확인합니다. 데이터는 시드를 입력하면 생성됩니다.

[Atlas 연결 안내](https://www.mongodb.com/docs/atlas/connect-to-database-deployment/)에서 네트워크와 사용자 설정을 확인할 수 있습니다. 이 실습의 [자동 임베딩](https://www.mongodb.com/docs/vector-search/crud-embeddings/automated-embedding/)은 Atlas에서 처리하므로 별도의 `VOYAGE_API_KEY`는 필요하지 않습니다. 클러스터와 기능별 요금·지원 여부는 생성 전에 확인하세요.

### Gemini와 Google Maps 키

1. [Google AI Studio](https://aistudio.google.com/app/apikey)에서 Gemini API 키를 만듭니다.
2. [Google Cloud Console](https://console.cloud.google.com/)에서 프로젝트를 선택하거나 만들고 결제 계정을 연결합니다.
3. 해당 프로젝트에서 [Geocoding API](https://console.cloud.google.com/apis/library/geocoding-backend.googleapis.com)를 활성화합니다.
4. **API 및 서비스 → 사용자 인증 정보**에서 API 키를 만들고 API 제한을 Geocoding API로 설정합니다. 이 키는 Gemini 키와 별개입니다. 자세한 절차는 [Google의 키 발급 안내](https://developers.google.com/maps/documentation/geocoding/guides-v3/get-api-key)를 참고하세요.

Gemini와 Maps는 사용량에 따라 비용이 발생할 수 있습니다. 특히 Maps의 [사용량·과금](https://developers.google.com/maps/documentation/geocoding/usage-and-billing)을 확인하세요.

### `.env` 작성

프로젝트 루트의 `.env`를 직접 편집해 발급받은 값을 넣습니다. 아래는 형식만 보여주는 예시입니다.

```dotenv
GEMINI_API_KEY=발급받은_Gemini_키
GEMINI_MODEL=gemini-3.5-flash-lite
DEMO_THEME=bungeoppang
GOOGLE_MAPS_API_KEY=발급받은_Geocoding_키
MONGODB_URI=mongodb+srv://사용자이름:비밀번호@클러스터주소/
MONGODB_DATABASE=bungeo_demo
```

`MONGODB_DATABASE`에는 **다른 데이터가 없는 새 데모 전용 DB 이름**을 사용합니다. 기존 환경 변수에 같은 이름이 설정되어 있으면 `.env`보다 우선할 수 있으므로 실행 환경도 확인하세요.

`.env`, 키, 비밀번호와 URI를 커밋하거나 에이전트 채팅·발표 화면에 공유하지 마세요. 에이전트의 파일 접근과 명령 실행 권한을 확인하고, 출력에 비밀값이 노출되지 않도록 주의합니다. 앱의 세션 이벤트에도 발화가 저장될 수 있으므로 개인 정보나 개인 상세 주소를 입력하지 않습니다.

공통 준비가 끝나면 [직접 설정](#직접-설정)하거나 [서울 실습의 에이전트 설정](demo-seoul.md#에이전트에게-설정-맡기기)을 선택하세요.

## 직접 설정

프로젝트 루트에서 의존성을 설치합니다.

```bash
uv sync --extra dev
```

`.env`의 DB가 새 데모 전용 DB인지 Atlas에서 확인한 다음, 진행할 행사에 맞는 명령 **하나만** 실행합니다. **`--reset`은 붙이지 않습니다.**

서울:

```bash
uv run python -m bungeo_agent.seed_data --venue seoul
```

인천:

```bash
uv run python -m bungeo_agent.seed_data --venue incheon
```

완료 메시지와 DB 이름을 확인하고 Atlas **Browse Collections**에서 `stalls` 5건, `visits` 6건, `profiles` 1건을 확인합니다. `stalls`의 Search Indexes 화면에서 `stalls_search_index`와 `stalls_vector_index`가 READY가 될 때까지 기다립니다.

기존 DB에 다시 시드하면 `--reset`이 없어도 시드 방문과 프로필은 갱신되고 기존 가게 메모·제보는 남습니다. 다시 시작하거나 행사 지역을 바꾸려면 먼저 [초기화 범위](#데모-초기화와-행사-전환)를 확인하세요.

인덱스 생성과 문서 반영은 비동기입니다. READY만으로 실제 검색까지 확인된 것은 아닙니다. 해당 실습 안내서의 실행과 사전 확인([서울](demo-seoul.md#실행과-사전-확인) · [인천](demo-incheon.md#실행과-사전-확인))으로 돌아가 앱을 실행하고 검색해 보세요.

## 데모 초기화와 행사 전환

재실습하거나 다른 지역 시드로 전환할 때는 같은 DB와 인덱스를 재사용할 수 있습니다. 다른 지역 데이터가 검색·집계에 섞이지 않도록 앱을 모두 종료하고 초기화한 뒤 선택한 지역의 시드를 입력합니다.

**`--reset`은 세션·이벤트를 포함한 데모 문서를 삭제합니다. 데모 전용 DB에서만 실행하세요.**

- 삭제 대상: `stalls`, `visits`, `profiles`, `sessions`, `events`, `app_states`, `user_states`, 과거 데모의 `memories`, `sightings`, `playbooks`
- 보존 대상: DB·인덱스·그 외 컬렉션
- `--reset` 생략 시: 시드 ID 기준 upsert, 가게의 기존 방문 메모·제보 유지. 시드 방문 시각과 프로필은 시드 값으로 갱신
- 지역별 명령: [서울](demo-seoul.md#초기화와-행사-전환) · [인천](demo-incheon.md#초기화와-행사-전환)

초기화 후 인덱스의 READY 상태와 해당 지역 문서의 실제 검색 반영을 확인하고, 같은 `MONGODB_DATABASE`로 UI를 실행합니다. 인덱스 정의가 호환되지 않으면 시드 명령은 오류를 반환합니다. **삭제와 시드 입력이 인덱스 검사보다 먼저 진행되므로**, 오류가 나더라도 초기 데이터가 이미 변경됐을 수 있습니다.

## 로컬 환경

- Python 3.11–3.15와 [`uv`](https://docs.astral.sh/uv/)
- 프로젝트 루트에서 `uv sync --extra dev` 실행
- [환경 변수 예시](../../.env.example)를 `.env`로 복사 후 값 설정
- `.env`와 API 키·접속 URI의 커밋 금지

| 환경 변수 | 용도 | 기본값 |
|---|---|---|
| `GEMINI_API_KEY` | Gemini Developer API 인증 | 필수 |
| `GEMINI_MODEL` | 응답 생성 모델 | `gemini-3.5-flash-lite` |
| `DEMO_THEME` | 시작 시 선택할 테마: `bungeoppang` 또는 `hongdoubing` | `bungeoppang` |
| `MONGODB_URI` | Atlas 연결 URI | 필수 |
| `MONGODB_DATABASE` | 시드·세션·도메인 데이터의 공통 DB | `bungeo_demo` |
| `GOOGLE_MAPS_API_KEY` | 주소·지역 기준점 조회 | 위치 조회 시 필수 |

## Gemini

- [Google AI Studio](https://aistudio.google.com/app/apikey)에서 API 키 발급
- Google Gen AI SDK가 `GEMINI_API_KEY`를 읽는 Gemini Developer API 경로 사용
- 별도의 ADK 인증 객체·Google Cloud 서비스 계정 인증 불필요
- Gemini HTTP 503은 개별 모델 요청을 최대 3회 시도. 도구나 전체 대화 턴을 재실행하지 않으며, 지속적인 오류는 반환됨
- 답변이 실패해도 앞서 실행한 저장 도구는 완료됐을 수 있으므로 재전송 전 이벤트와 문서 확인

## Google Maps

- Google Cloud 프로젝트의 결제 계정 연결 및 **Geocoding API** 활성화
- Gemini 키와 별도의 `GOOGLE_MAPS_API_KEY` 사용
- API 키의 사용 범위를 Geocoding API로 제한하고 요청 쿼터 설정
- 무료 한도 초과 시 과금 가능. [사용량·과금](https://developers.google.com/maps/documentation/geocoding/usage-and-billing)과 [가격표](https://developers.google.com/maps/billing-and-pricing/pricing) 확인

지역·주소 검색과 신규 가게의 좌표 저장에 사용. 이미 좌표가 있는 가게는 상세 위치를 새로 지정하지 않는 한 기존 좌표 유지. 조회 실패·부분 일치·다중 결과 시 임의 좌표 사용 없이 오류 반환.

기본 테마는 한국어 응답·한국 지역 우선 검색 설정. [대만 테마](../demo-taiwan.md)는 영어 응답·대만 지역 우선 검색 설정.

## MongoDB Atlas

- `$rankFusion`을 지원하는 MongoDB 8.0 이상
- Atlas Search·Vector Search 및 Voyage AI Automated Embedding 지원 프로젝트
- Automated Embedding을 사용하는 M10 이상 전용 클러스터는 스토리지 자동 확장 활성화 필요
- DB 사용자의 데모 DB 읽기·쓰기 및 인덱스 생성 권한
- Atlas 네트워크 액세스 목록에 실행 환경의 IP 허용
- 방문·가게의 동시 저장에 MongoDB 트랜잭션 사용

Atlas의 `autoEmbed`가 문서와 질의를 `voyage-4`로 임베딩. 애플리케이션의 `VOYAGE_API_KEY`나 별도 임베딩 배열 저장 불필요.

### 시드 명령이 생성하는 인덱스

| 컬렉션 | 인덱스 | 용도 |
|---|---|---|
| `stalls` | `location_2dsphere` | 위치 기준 거리 검색 |
| `stalls` | `stalls_search_index` | `search_text`의 full-text 검색 |
| `stalls` | `stalls_vector_index` | `search_text`의 Voyage 자동 임베딩·벡터 검색, `is_demo` 필터 |
| `visits` | `user_visit_time_filling` | 사용자·시각·속재료 조회 |

세션·이벤트 관련 인덱스는 ADK SessionService에서 관리.

- 시드 명령의 기존 검색 인덱스 이름·정의 확인, 호환되지 않는 정의 발견 시 오류 반환
- Search 인덱스와 임베딩의 비동기 생성·갱신. READY 상태뿐 아니라 실제 문서 검색 반영 확인 필요
- 행사 전환 시 인덱스 재생성 대신 같은 DB·인덱스 재사용. [초기화 절차](#데모-초기화와-행사-전환) 참고

## 데이터 취급

- 데모 전용 DB와 가상 데이터 사용
- 세션 이벤트에 사용자 발화·도구 결과 저장 가능. 개인정보·개인 상세 주소 입력 금지
- Geocoding API 요청에는 위치 설명만 포함. 대화 전체·방문·취향 문서 전송 없음
- Atlas Automated Embedding은 가게의 `search_text`와 검색 질의를 임베딩 서비스로 전송. 방문 메모가 가게 검색 문장에 포함될 수 있으므로 개인 정보 입력 금지
- 조회 좌표·입력 위치·출처는 가게 문서에 저장되며, 도구 결과를 통해 이벤트에도 포함 가능
- 지역 기준점의 거리와 사용자 GPS·실제 가게 위치의 구분, Google Maps 출처 표시
- 데모 이외의 좌표 보관·사용 전 [Geocoding API 정책](https://developers.google.com/maps/documentation/geocoding/policies)과 적용되는 저장 조건 확인

## 통합 버전

`google-adk[mongodb]`는 `2.15.0`으로 고정. 해당 버전의 MongoDB 통합은 experimental. 발표 전 실제 프로젝트에서 세션 복원·검색 반영·API 권한 재확인 필요.

- [ADK MongoDB 통합 README](https://github.com/google/adk-python/blob/v2.15.0/src/google/adk/integrations/mongodb/README.md)
- [MongoDB Google ADK 시작 가이드](https://www.mongodb.com/docs/atlas/ai-integrations/google-adk/get-started/)
