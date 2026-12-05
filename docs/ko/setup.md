# 환경 설정

[English](../setup.md) · [빠른 시작](../../README.ko.md#빠른-시작) · [서울 실습](demo-seoul.md)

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
- 행사 전환 시 인덱스 재생성 대신 같은 DB·인덱스 재사용. [초기화 절차](demo-seoul.md#초기화와-행사-전환) 참고

## 데이터 취급

- 데모 전용 DB와 가상 데이터 사용
- 세션 이벤트에 사용자 발화·도구 결과 저장 가능. 개인정보·개인 상세 주소 입력 금지
- Geocoding API 요청에는 위치 설명만 포함. 대화 전체·방문·취향 문서 전송 없음
- 조회 좌표·입력 위치·출처는 가게 문서에 저장되며, 도구 결과를 통해 이벤트에도 포함 가능
- 지역 기준점의 거리와 사용자 GPS·실제 가게 위치의 구분, Google Maps 출처 표시
- 데모 이외의 좌표 보관·사용 전 [Geocoding API 정책](https://developers.google.com/maps/documentation/geocoding/policies)과 적용되는 저장 조건 확인

## 통합 버전

`google-adk[mongodb]`는 `2.15.0`으로 고정. 해당 버전의 MongoDB 통합은 experimental, Atlas Automated Embedding은 Preview 기능. 발표 전 실제 프로젝트에서 세션 복원·검색 반영·API 권한 재확인 필요.

- [ADK MongoDB 통합 README](https://github.com/google/adk-python/blob/v2.15.0/src/google/adk/integrations/mongodb/README.md)
- [MongoDB Google ADK 시작 가이드](https://www.mongodb.com/docs/atlas/ai-integrations/google-adk/get-started/)
