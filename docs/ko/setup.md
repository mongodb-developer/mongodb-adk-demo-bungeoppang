# 환경 설정

[English](../setup.md) · [빠른 시작](../../README.ko.md#빠른-시작) · [서울 실습](demo-seoul.md)

## 공통 준비: 계정과 환경 변수

먼저 저장소와 Atlas·API 키를 준비하고 `.env`를 채웁니다.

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

1. [MongoDB Atlas](https://cloud.mongodb.com/)에서 클러스터를 만들거나 기존 클러스터를 사용합니다. MongoDB 8.0 이상과 Atlas Search·Vector Search·Voyage AI 자동 임베딩이 필요합니다. M10 이상 전용 클러스터는 스토리지 자동 확장을 켭니다.
2. **Connect**에서 DB 사용자를 만들고 네트워크 접근을 허용합니다. DB 사용자는 읽기·쓰기와 인덱스 생성 권한이 필요합니다. 사용자 이름과 비밀번호는 특수문자 없이 영문과 숫자로 만들고, 비밀번호는 충분히 길고 무작위로 정하세요. 실습에는 **Allow Access from Anywhere** (`0.0.0.0/0`)를 사용할 수 있습니다. 실습 후에는 이 항목을 삭제하거나 필요한 IP로 제한하세요.
3. **Drivers**에서 연결 문자열을 복사해 DB 사용자 이름과 비밀번호를 넣습니다. Atlas 로그인 계정이 아닌 DB 사용자의 정보입니다.

별도의 `VOYAGE_API_KEY`는 필요하지 않습니다. 연결에 문제가 생기면 [Atlas 연결 안내](https://www.mongodb.com/docs/atlas/connect-to-database-deployment/)를 참고하세요.

### Gemini와 Google Maps 키

[Google Cloud Console](https://console.cloud.google.com/)에서 결제가 연결된 프로젝트를 사용합니다. 서울 참가자는 [행사 크레딧 안내](https://devfest-seoul-2026.vercel.app/credit-guide)에 따라 준비한 프로젝트와 행사 크레딧 결제 계정이 연결되어 있는지 확인하세요.

1. **Gemini:** [Gemini API](https://console.cloud.google.com/apis/library/generativelanguage.googleapis.com)를 활성화하고 [사용자 인증 정보](https://console.cloud.google.com/apis/credentials)에서 이 API로 제한한 키를 만듭니다. 서비스 계정 연결을 요구하면 화면 안내에 따라 연결합니다. 키는 `GEMINI_API_KEY`에 넣습니다. AI Studio는 사용하지 않습니다.
2. **Google Maps:** 같은 프로젝트에서 [Geocoding API](https://console.cloud.google.com/apis/library/geocoding-backend.googleapis.com)를 활성화하고 이 API로 제한한 별도 키를 만듭니다. 키는 `GOOGLE_MAPS_API_KEY`에 넣습니다.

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

`MONGODB_DATABASE`에 사용할 DB 이름을 설정합니다. 기존 가게·방문 기록이 있으면 실습 결과가 안내와 다를 수 있습니다. 기존 환경 변수에 같은 이름이 설정되어 있으면 `.env`보다 우선할 수 있습니다.

`.env`, 키, 비밀번호와 URI를 커밋하거나 에이전트 채팅·발표 화면에 공유하지 마세요. 에이전트의 파일 접근과 명령 실행 권한을 확인하고, 출력에 비밀값이 노출되지 않도록 주의합니다. 앱의 세션 이벤트에도 발화가 저장될 수 있으므로 개인 정보나 개인 상세 주소를 입력하지 않습니다.

공통 준비가 끝나면 [직접 설정](#직접-설정)과 에이전트 설정([서울](demo-seoul.md#에이전트에게-설정-맡기기) · [인천](demo-incheon.md#에이전트에게-설정-맡기기)) 중 하나를 선택하세요.

## 직접 설정

프로젝트 루트에서 의존성을 설치합니다.

```bash
uv sync --extra dev
```

진행할 행사에 맞는 명령 **하나만** 실행합니다. **`--reset`은 붙이지 않습니다.** 같은 ID의 시드 가게·방문·프로필은 갱신될 수 있습니다.

서울:

```bash
uv run python -m bungeo_agent.seed_data --venue seoul
```

인천:

```bash
uv run python -m bungeo_agent.seed_data --venue incheon
```

완료 메시지와 DB 이름을 확인하고 Atlas **Browse Collections**에서 시드 가게 5건, 방문 6건, 프로필 1건을 확인합니다. `stalls`의 Search Indexes 화면에서 `stalls_search_index`와 `stalls_vector_index`가 READY가 될 때까지 기다립니다.

인덱스 생성과 문서 반영은 비동기입니다. READY만으로 실제 검색까지 확인된 것은 아닙니다. 해당 실습 안내서의 실행과 사전 확인([서울](demo-seoul.md#실행과-사전-확인) · [인천](demo-incheon.md#실행과-사전-확인))으로 돌아가 앱을 실행하고 검색해 보세요.

## 데모 초기화

처음부터 다시 실습하려면 앱을 종료하고 해당 안내서의 초기화 명령을 실행하세요.

**`--reset`은 아래 컬렉션의 모든 문서를 삭제합니다. 데모 전용 DB에서만 실행하세요.**

- 삭제 대상: `stalls`, `visits`, `profiles`, `sessions`, `events`, `app_states`, `user_states`, 과거 데모의 `memories`, `sightings`, `playbooks`
- 보존 대상: DB·인덱스·그 외 컬렉션
- 초기화 명령: [서울](demo-seoul.md#데모-초기화) · [인천](demo-incheon.md#데모-초기화)

초기화 후 인덱스의 READY 상태와 실제 검색 반영을 다시 확인하세요. 오류가 나더라도 문서가 이미 삭제되거나 시드가 입력됐을 수 있습니다.
