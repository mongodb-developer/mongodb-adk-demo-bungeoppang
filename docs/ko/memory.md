# 메모리 유형

[English](../memory.md) · [도구 일람](tools.md) · [데모 흐름](demo.md)

단기 기억은 세션의 대화·현재 조건, 장기 기억은 가게·방문·취향으로 구성. 아래 JSON은 저장 형태를 설명하기 위한 예시 문서.

예시는 기본 붕어빵 테마 기준. [대만 변형](../demo-taiwan.md)도 같은 문서 구조를 사용하되, 속재료 명칭이 다르고 머리·꼬리 취향은 제외.

여기서 단기는 세션 단위의 범위를 뜻하며, 자동 만료·삭제를 뜻하지 않음.

내용 유형별로 방문 경험은 일화 기억(episodic memory), 가게 정보·취향은 의미 기억(semantic memory)에 해당.

## 단기

### Session: 현재 대화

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

- 저장 대상: `sessions`, `events`
- 스키마·저장 담당: ADK `MongoDbSessionService`
- 저장 시점: 대화 이벤트 발생과 세션 상태 변경
- 읽기: 앱·사용자·세션 키로 조회 후 state와 시간순 이벤트 복원

`state`와 `event_data`는 JSON 문자열. ADK 전체의 형식 제약이 아닌 MongoDB 통합 구현의 선택으로, 임의의 state 키를 원형대로 저장·복원하기 위한 방식. MongoDB의 중첩 문서 지원 여부와는 별개.

이 프로젝트에서는 state의 한글을 ASCII escape 없이 저장하도록 직렬화 조정. 기존 escape 문자열도 동일하게 복원 가능.

### Working: 이번 대화의 조건

예시: `sessions.state` 문자열을 역직렬화한 내용

```json
{
  "working_context": {
    "location_description": "연남동",
    "filling": "custard"
  }
}
```

- 저장 대상: `sessions.state.working_context`
- 스키마 정의: 애플리케이션의 위치·속재료 키
- 저장: `remember_context` 또는 성공한 `find_nearby_stalls`의 명시적 검색 조건이 state 변경, SessionService가 영속화
- 읽기: 복원된 state를 에이전트 지시문과 도구에서 참조
- 범위: 현재 세션. 같은 세션 복원 시 유지, 새 세션으로 자동 복사 없음

## 장기

### Semantic: 가게 정보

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

- 스키마·쓰기 담당: 애플리케이션의 PyMongo 코드
- 가게 식별: 이름과 지역. 지역 없는 동명 가게 조회에서 여러 건 발견 시 오류
- `record_visit`: 방문 저장과 함께 해당 가게 정보 갱신
- `record_stall`: 아직 방문하지 않은 가게의 제보 저장, 방문·평점·취향 생성 없음

#### 위치

- `location.coordinates`: GeoJSON `[경도, 위도]` 순서
- 입력: 상세 주소·위치 설명, 생략 시 가게 지역명
- 조회: Google Maps의 명확한 단일 결과만 사용. 부분 일치·다중 결과·API 오류 시 쓰기 중단
- 저장: 좌표, 입력 설명, 출처, 기준점 안내
- 갱신: 기존 좌표 유지. `location_description` 명시 시 재조회·갱신
- 지역 기준점: “연남동”처럼 지역만 지정한 좌표도 허용하되 실제 노점 위치와 구분
- API 호출 시점: 방문 저장 트랜잭션 시작 전

#### 방문 메모와 가게 제보

- `observations`: 두 종류를 합친 최근 3개 메모만 보관하는 subset
- 방문 메모: `visit_id` 포함
- 가게 제보: `source_type: "report"` 포함, `visit_id` 없음
- `search_text_base`: 시드의 원래 설명 또는 신규 가게의 이름·지역
- `search_text`: 기본 설명과 최근 메모의 조합, Atlas 자동 임베딩 대상
- 신뢰 범위: 사용자 메모·제보이며 검증된 가게 사실과 구분
- 과거 이력: 전체 방문은 별도 `visits`에 유지. 오래된 가게 제보는 subset에서 제외되며 원래 대화는 세션 이벤트에 보관

#### 검색

- 지리: `$geoNear`와 속재료 필터, 좌표가 있는 가게 대상
- 하이브리드: `mongodb_hybrid_search`, full-text·벡터 결과를 `$rankFusion`으로 결합
- 벡터: `mongodb_vector_search`, 설명의 의미 유사도 검색
- 임베딩: Atlas `autoEmbed`의 `voyage-4`, 문서 내 임베딩 배열 직접 저장 없음
- 인덱스 생성: [시드 명령](setup.md#시드-명령이-생성하는-인덱스). Toolset은 생성된 인덱스 사용

### Episodic: 방문 경험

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

- 스키마·저장 담당: 애플리케이션의 `record_visit`
- 입력 조건: 실제 방문 보고, 먹은 속재료, 1–5점 평점, 메모. 신규 가게의 지역 필수
- 원자성: 가게 갱신과 방문 저장을 MongoDB 트랜잭션으로 함께 커밋
- 연결: `stall_id`로 가게 참조, `source_session_id`로 원래 대화 추적
- 조회: `find_recent_visit`의 사용자·기간·속재료 필터와 최신순 정렬
- 집계: `summarize_visits`의 가게별 방문 횟수·평균 평점

### Semantic: 사용자 취향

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

- 스키마·저장 담당: 애플리케이션의 `update_preference`
- 저장 조건: 사용자가 확인하거나 정정한 취향. 한 번의 방문·평점에서 자동 추론 없음
- 읽기: `get_user_preferences`의 사용자 `_id` 정확 조회
- 속재료: `custard`·`red_bean`·`pizza`·`kimchi` 코드로 저장, 한국어 입력 정규화·응답 시 표시 이름 사용
- 사용자 범위: 현재 도메인 도구는 `demo-user` 고정. ADK Web의 세션 사용자 ID와 별개

가게 지식과 취향 모두 semantic memory에 해당하지만 검색 방식은 서로 다름. 기억의 내용 유형이 아닌 질문의 조건에 따라 조회 방식 선택.
