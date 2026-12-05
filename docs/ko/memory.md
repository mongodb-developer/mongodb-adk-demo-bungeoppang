# 에이전트의 메모리 구성

[English](../memory.md) · [도구 상세](tools.md) · [서울 실습](demo-seoul.md)

이 문서는 붕어빵 에이전트가 대화와 데이터를 어떻게 저장하고 다시 사용하는지 설명합니다. 도구별 입력과 제약은 [도구 상세](tools.md)에서 확인할 수 있습니다.

예시는 기본 붕어빵 테마의 **설명용 문서**입니다. [대만 변형](../demo-taiwan.md)도 같은 구조를 사용하지만 속재료 명칭이 다르고 머리·꼬리 취향은 없습니다.

## 서비스와 도구의 역할

| 구성 요소 | 역할 | 이 앱에서의 사용 |
|---|---|---|
| [`MongoDbSessionService`](../../src/bungeo_agent/runtime.py#L31) | ADK의 세션 저장 서비스 | 런타임이 대화 이벤트와 세션 상태를 저장·복원 |
| `MongoDbMemoryService` | ADK의 장기 기억 서비스 | 사용하지 않음 |
| [`MongoDbToolset`](../../src/bungeo_agent/agent.py#L210) | ADK의 MongoDB 검색 도구 묶음 | 가게 설명의 하이브리드·벡터 검색 제공 |
| [커스텀 도구](../../src/bungeo_agent/tools.py) | 앱에서 작성한 Python 함수 | 현재 대화의 조건과 방문·취향·가게 정보의 저장과 조회 |

서비스와 Toolset 링크는 라이브러리 내부 구현이 아니라 이 앱의 생성·설정 코드로 연결됩니다. 각 커스텀 도구의 함수 정의는 [도구 상세](tools.md)에서 바로 열 수 있습니다.

장기 기억은 사용하지만 `MongoDbMemoryService`로 구현하지 않았습니다. 앱이 직접 설계한 `visits`, `profiles`, `stalls` 컬렉션과 커스텀 도구로 관리합니다. 일반 대화 회상용 `load_memory` 도구도 사용하지 않습니다.

```text
사용자 발화
  → 에이전트가 필요한 도구 선택
  ├─ 현재 조건 → 커스텀 도구 → 세션 state
  ├─ 방문·취향·가게 저장 → 커스텀 도구 → visits / profiles / stalls
  └─ 저장된 정보 조회 → 커스텀 도구 또는 MongoDbToolset → 답변

ADK 런타임의 MongoDbSessionService → 대화 이벤트와 state 저장·복원
```

`MongoDbSessionService`는 에이전트가 선택해 호출하는 도구가 아니라 런타임의 기반 서비스입니다. 에이전트는 지시문과 대화 맥락에 따라 도구를 선택합니다. 모든 발화에서 기억을 자동 추출하는 별도 파이프라인은 없습니다.

## 무엇을 기억하나

| 구분 | 내용과 저장 위치 | 저장·조회 |
|---|---|---|
| 세션 | 현재 대화의 이벤트와 상태: `events`, `sessions` | `MongoDbSessionService`가 저장·복원 |
| 작업 기억 | 이번 대화의 지역·속재료 등: `sessions.state`의 `working_context` | `remember_context` 또는 성공한 `find_nearby_stalls`가 상태 변경 |
| 방문 경험 | 일화 기억: `visits` | `record_visit`으로 저장, `find_recent_visit`·`summarize_visits`로 조회 |
| 사용자 취향 | 의미 기억: `profiles` | `update_preference`로 저장, `get_user_preferences`로 조회 |
| 가게 정보 | 의미 기억: `stalls` | `record_visit`·`record_stall`로 갱신, 위치·하이브리드·벡터 검색으로 조회 |

세션과 작업 기억은 이 문서에서 **단기 기억**으로 부릅니다. 단기는 세션 범위를 뜻하며 자동 만료·삭제를 뜻하지 않습니다. 방문·취향·가게 정보는 새 세션에서도 조회할 수 있는 **장기 기억**입니다. 절차 기억을 위한 별도 저장소는 구현하지 않았습니다.

현재 도메인 도구는 사용자 ID `demo-user`를 고정해서 사용합니다. 이 ID는 ADK Web의 세션 사용자 ID와 별개입니다.

## 단기 기억

### 대화 기록과 세션 상태: `events`, `sessions`

`MongoDbSessionService`는 대화 이벤트와 세션 상태를 각각 `events`와 `sessions`에 저장합니다. 같은 앱·사용자·세션 키로 조회하면 상태와 시간순 이벤트를 복원합니다.

예시 문서: `sessions`

```json
{
  "_id": {
    "app_name": "boongeo_app",
    "user_id": "demo-user",
    "session_id": "session-demo"
  },
  "id": "session-demo",
  "app_name": "boongeo_app",
  "user_id": "demo-user",
  "state": "{\"working_context\": {\"location_description\": \"연남동\", \"filling\": \"custard\"}}",
  "create_time": 1795431600.0,
  "update_time": 1795431660.0,
  "revision": 4
}
```

예시 문서: `events`

```json
{
  "_id": {
    "app_name": "boongeo_app",
    "user_id": "demo-user",
    "session_id": "session-demo",
    "event_id": "event-demo"
  },
  "app_name": "boongeo_app",
  "user_id": "demo-user",
  "session_id": "session-demo",
  "timestamp": 1795431600.0,
  "revision": 1,
  "event_data": "{\"id\":\"event-demo\",\"invocation_id\":\"invocation-demo\",\"author\":\"user\",\"timestamp\":1795431600.0,\"content\":{\"role\":\"user\",\"parts\":[{\"text\":\"연남동에서 슈크림 붕어빵 찾아줘\"}]},\"actions\":{\"state_delta\":{},\"artifact_delta\":{},\"requested_auth_configs\":{},\"requested_tool_confirmations\":{}}}"
}
```

`state`와 `event_data`는 JSON 문자열입니다. ADK 전체의 형식 제약이 아닌 MongoDB 통합 구현의 선택으로, 임의의 state 키를 원형대로 저장·복원하기 위한 방식입니다. MongoDB의 중첩 문서 지원 여부와는 별개입니다.

이 프로젝트에서는 state의 한글을 ASCII escape 없이 저장하도록 직렬화를 조정했습니다. 기존 escape 문자열도 동일하게 복원할 수 있습니다.

### 현재 대화의 조건: 작업 기억 · `sessions`의 `state`

작업 기억은 별도 서비스나 컬렉션이 아니라 세션 상태 안의 앱 정의 필드입니다. 예를 들어 “이번에는 연남동에서 슈크림으로 찾아줘”의 지역과 속재료를 담습니다.

예시: `sessions.state` 문자열을 역직렬화한 내용

```json
{
  "working_context": {
    "location_description": "연남동",
    "filling": "custard"
  }
}
```

`remember_context`가 조건을 기록하고, `find_nearby_stalls`도 검색에 성공하면 명시적으로 전달된 조건을 기록합니다. SessionService가 변경된 상태를 저장하고, 에이전트 지시문과 도구가 복원된 상태를 참조합니다. 같은 세션을 다시 열면 유지되지만 새 세션에 자동으로 복사되지는 않습니다.

## 장기 기억

### 가게 정보: 의미 기억 · `stalls`

가게 문서는 앱의 PyMongo 코드가 관리합니다. `record_visit`은 방문 저장과 함께 해당 가게를 갱신하고, `record_stall`은 아직 방문하지 않은 가게의 제보를 저장합니다. 제보만으로 방문·평점·취향을 만들지는 않습니다.

예시 문서: `stalls`

```json
{
  "_id": "stall-yeonnam-demo",
  "name": "연남 붕어빵 (데모)",
  "neighborhood": "연남동",
  "location": {
    "type": "Point",
    "coordinates": [126.9237, 37.5636]
  },
  "location_description": "연남동",
  "location_attribution": "Google Maps",
  "location_note": "Reference point for the reported location; may not be the stall's exact position.",
  "offerings": [
    {"filling": "custard", "label": "슈크림"}
  ],
  "is_demo": true,
  "data_source": "user_report",
  "created_at": {"$date": "2026-11-23T10:00:00Z"},
  "updated_at": {"$date": "2026-11-23T10:00:00Z"},
  "search_text_base": "연남 붕어빵 (데모) 연남동",
  "observations": [
    {
      "visit_id": "visit-demo",
      "user_id": "demo-user",
      "source_session_id": "session-demo",
      "observed_at": {"$date": "2026-11-23T10:00:00Z"},
      "filling": "custard",
      "note": "꼬리까지 슈크림이 꽉 차 있었다."
    }
  ],
  "search_text": "연남 붕어빵 (데모) 연남동\nUser-reported observation: 꼬리까지 슈크림이 꽉 차 있었다."
}
```

가게는 이름과 지역으로 식별합니다. 지역 없이 이름만 조회했을 때 여러 가게가 일치하면 오류를 반환합니다.

#### 위치

- `location.coordinates`는 GeoJSON 순서인 `[경도, 위도]`로 저장합니다.
- 상세 주소나 위치 설명이 없으면 가게 지역명으로 조회합니다. “연남동” 같은 지역 기준점은 실제 노점 위치와 구분합니다.
- Google Maps의 명확한 단일 결과만 사용합니다. 부분 일치, 다중 결과, API 오류 시 쓰기를 중단합니다.
- 좌표와 함께 입력한 위치 설명, 출처, 기준점 안내를 저장합니다. 기존 좌표는 유지하되 `location_description`을 명시하면 다시 조회해 갱신합니다.
- 방문 저장 시 위치 조회는 트랜잭션 시작 전에 수행합니다.

#### 방문 메모와 가게 제보

`observations`에는 방문 메모와 가게 제보를 합쳐 최근 3개만 보관합니다. 방문 메모에는 `visit_id`가 있고, 가게 제보에는 대신 `source_type: "report"`가 있습니다. 둘 다 사용자 보고이며 검증된 가게 사실과 구분합니다.

`search_text_base`는 시드의 원래 설명이나 신규 가게의 이름·지역입니다. 여기에 최근 메모를 합친 `search_text`가 Atlas 자동 임베딩 대상입니다.

전체 방문 이력은 `visits`에 유지됩니다. 오래된 가게 제보는 가게 문서의 최근 메모에서 제외되지만 원래 대화는 세션 이벤트에 보관됩니다.

#### 검색

같은 가게 컬렉션을 대상으로 하더라도 질문의 조건에 따라 검색 경로가 다릅니다.

| 질문 예시 | 도구 | 제공 계층과 검색 방식 |
|---|---|---|
| “연남동 근처에서 슈크림 붕어빵 파는 곳?” | `find_nearby_stalls` | 커스텀 도구: `$geoNear`와 속재료 필터 |
| “꼬리까지 속이 꽉 차고 바삭한 곳?” | `mongodb_hybrid_search` | ADK `MongoDbToolset`: 전문 검색과 벡터 검색을 `$rankFusion`으로 결합 |
| “겉바속촉 스타일 가게?” | `mongodb_vector_search` | ADK `MongoDbToolset`: 설명의 의미 유사도 검색 |

위치 검색은 좌표가 있는 가게를 대상으로 합니다. 지역·주소는 Google Maps로 기준 좌표를 구하므로, 결과는 사용자의 GPS나 가게의 정확한 위치와 다를 수 있습니다.

Toolset 검색은 `search_text`를 대상으로 합니다. Atlas의 `autoEmbed`가 `voyage-4`로 임베딩을 관리하며, 앱이 임베딩 배열을 문서에 직접 저장하지 않습니다. [시드 명령](setup.md#시드-명령이-생성하는-인덱스)이 인덱스를 만들고 Toolset은 만들어진 인덱스를 사용합니다. 검색 전 콜백의 제한과 각 도구의 입력은 [도구 상세](tools.md#가게-설명으로-검색하기)에서 확인할 수 있습니다.

### 방문 경험: 일화 기억 · `visits`

실제 방문을 보고하면 `record_visit`이 방문을 저장하고 가게의 관찰 정보도 갱신합니다. 두 쓰기는 MongoDB 트랜잭션으로 함께 커밋됩니다.

예시 문서: `visits`

```json
{
  "_id": "visit-demo",
  "user_id": "demo-user",
  "stall_id": "stall-yeonnam-demo",
  "stall_name": "연남 붕어빵 (데모)",
  "neighborhood": "연남동",
  "filling": "custard",
  "visited_at": {"$date": "2026-11-23T10:00:00Z"},
  "rating": 5,
  "note": "꼬리까지 슈크림이 꽉 차 있었다.",
  "source_session_id": "session-demo"
}
```

- 저장에는 실제 방문 보고와 먹은 속재료, 1–5점 평점, 메모가 필요합니다. 신규 가게라면 지역도 필요합니다.
- `stall_id`로 가게를 참조하고 `source_session_id`로 원래 대화를 추적합니다.
- `find_recent_visit`은 사용자·기간·속재료로 필터링해 최신순으로 조회합니다. `summarize_visits`는 가게별 방문 횟수와 평균 평점을 집계합니다.

### 사용자 취향: 의미 기억 · `profiles`

`update_preference`는 사용자가 밝히거나 정정한 취향을 저장하고, `get_user_preferences`는 저장된 취향을 읽습니다. 한 번의 방문이나 평점만으로 취향을 자동 확정하지 않도록 에이전트에 지시되어 있습니다.

예시 문서: `profiles`

```json
{
  "_id": "demo-user",
  "preferences": {
    "favorite_fillings": ["custard", "red_bean"],
    "preferred_texture": ["crispy"],
    "bite_order": "tail_first"
  },
  "updated_at": {"$date": "2026-11-23T10:00:00Z"},
  "source_session_ids": ["session-demo"]
}
```

`get_user_preferences`는 사용자 `_id`로 정확히 조회합니다. 속재료는 `custard`·`red_bean`·`pizza`·`kimchi` 코드로 저장하며, 한국어 입력은 정규화하고 답변에는 표시 이름을 사용합니다.

가게 정보와 취향은 모두 의미 기억이지만 조회 방식은 다릅니다. 기억의 분류만이 아니라 질문의 조건에 맞춰 도구를 선택합니다.
