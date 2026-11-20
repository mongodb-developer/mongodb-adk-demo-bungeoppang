import asyncio
from datetime import datetime
from typing import Any

import streamlit as st
from bson import ObjectId

from bungeo_agent.conversation import (
    consolidate_session_memory,
    create_session,
    resume_session,
    run_turn,
    session_matches_memory_mode,
)
from bungeo_agent.runtime import AgentRuntime, create_runtime


@st.cache_resource
def get_runtime(memory_enabled: bool) -> AgentRuntime:
    return create_runtime(memory_enabled=memory_enabled)


def _display_value(value: Any) -> Any:
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {
            key: _display_value(item)
            for key, item in value.items()
            if key not in {"embedding", "event_data"}
        }
    if isinstance(value, list):
        return [_display_value(item) for item in value]
    return value


def _new_session(runtime: AgentRuntime) -> None:
    session = asyncio.run(
        create_session(runtime, memory_enabled=runtime.memory_enabled)
    )
    st.session_state.session_id = session.id
    st.session_state.active_memory_enabled = runtime.memory_enabled
    st.session_state.messages = []
    st.session_state.tool_calls = []


def _initialize_session(runtime: AgentRuntime) -> None:
    if (
        "session_id" not in st.session_state
        or st.session_state.get("active_memory_enabled")
        != runtime.memory_enabled
    ):
        _new_session(runtime)
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("tool_calls", [])


def _render_sidebar(runtime: AgentRuntime) -> None:
    with st.sidebar:
        st.header("세션")
        st.code(st.session_state.session_id, language=None)
        if st.button("새 대화", use_container_width=True):
            _new_session(runtime)
            st.rerun()

        with st.expander("기존 세션 이어가기"):
            resume_id = st.text_input("Session ID", key="resume_id")
            if st.button("세션 불러오기"):
                session = asyncio.run(resume_session(runtime, resume_id.strip()))
                if session is None:
                    st.error("해당 세션을 찾지 못했습니다.")
                elif not session_matches_memory_mode(
                    session,
                    runtime.memory_enabled,
                ):
                    st.error("다른 기억 모드에서 만든 세션은 불러올 수 없습니다.")
                else:
                    st.session_state.session_id = session.id
                    st.session_state.active_memory_enabled = (
                        runtime.memory_enabled
                    )
                    st.session_state.messages = []
                    st.session_state.tool_calls = []
                    st.success("세션을 불러왔습니다. 이전 대화 내용을 이어갑니다.")
                    st.rerun()

        st.divider()
        st.header("기억")
        if runtime.memory_enabled:
            st.caption("현재 대화 전체를 일반 장기 기억으로 복사합니다.")
            if st.button("현재 세션 기억하기", use_container_width=True):
                event_count = asyncio.run(
                    consolidate_session_memory(
                        runtime,
                        st.session_state.session_id,
                    )
                )
                st.success(f"{event_count}개 세션 이벤트를 기억에 추가했습니다.")
        else:
            st.caption("장기 기억이 꺼져 있습니다. 현재 대화 맥락은 유지됩니다.")

        if runtime.memory_enabled:
            collection_names = [
                "stalls",
                "visits",
                "profiles",
                "playbooks",
                "sightings",
                "memories",
            ]
            selected_collection = st.selectbox(
                "저장된 데이터 확인",
                collection_names,
            )
            if st.button("데이터 새로고침", use_container_width=True):
                collection = runtime.client[
                    runtime.database_name
                ][selected_collection]
                documents = [
                    _display_value(document)
                    for document in collection.find().limit(10)
                ]
                if documents:
                    st.json(documents, expanded=False)
                else:
                    st.info("이 컬렉션에 표시할 문서가 없습니다.")

            st.caption(
                "대화 이벤트와 장기 기억에는 사용자가 입력한 내용이 저장될 수 있습니다. "
                "데모용 데이터만 사용하세요."
            )


def main() -> None:
    st.set_page_config(page_title="붕어봇", page_icon="🐟", layout="wide")
    st.title("붕어봇")
    st.caption("붕어는 잊어도, 붕어봇은 기억합니다.")
    memory_enabled = st.sidebar.toggle(
        "장기 기억 사용",
        value=True,
        key="memory_enabled",
        help="모드를 바꾸면 새 대화가 시작됩니다. 저장 데이터는 삭제되지 않습니다.",
    )
    try:
        runtime = get_runtime(memory_enabled)
        _initialize_session(runtime)
    except Exception as error:
        st.error(f"에이전트 초기화에 실패했습니다: {error}")
        st.stop()

    _render_sidebar(runtime)
    if not memory_enabled:
        st.info(
            "장기 기억 꺼짐: 저장된 방문·취향·가게를 조회하지 않습니다. "
            "현재 대화 안의 맥락은 계속 참고합니다. 저장 데이터는 삭제되지 않습니다."
        )
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if st.session_state.tool_calls:
        with st.expander("이번 대화에서 호출한 기억 도구"):
            for call in st.session_state.tool_calls:
                st.markdown(f"- `{call['name']}` — `{call['args']}`")

    if prompt := st.chat_input("예: 지난주에 먹은 슈크림 붕어빵은 어디였지?"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner(
                "기억을 확인하고 있어요..." if memory_enabled else "생각 중이에요..."
            ):
                try:
                    answer, calls = asyncio.run(
                        run_turn(
                            runtime.runner,
                            st.session_state.session_id,
                            prompt,
                        )
                    )
                except Exception as error:
                    st.error(f"응답 생성에 실패했습니다: {error}")
                    st.stop()
            st.markdown(answer)
        st.session_state.messages.append(
            {"role": "assistant", "content": answer}
        )
        st.session_state.tool_calls.extend(calls)
        st.rerun()


if __name__ == "__main__":
    main()
