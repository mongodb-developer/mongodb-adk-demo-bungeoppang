import atexit
import queue
import time

import streamlit as st

from bungeo_agent.async_loop import AsyncLoop
from bungeo_agent.conversation import (
    create_session,
    messages_from_session,
    resume_session,
    runner_for_session,
    run_turn,
)
from bungeo_agent.database import APP_NAME, DEMO_USER_ID
from bungeo_agent.runtime import AgentRuntime, create_runtime


@st.cache_resource
def get_async_loop() -> AsyncLoop:
    async_loop = AsyncLoop()
    atexit.register(async_loop.close)
    return async_loop


@st.cache_resource
def get_runtime() -> AgentRuntime:
    return create_runtime()


def _new_session(runtime: AgentRuntime) -> None:
    session = get_async_loop().run(create_session(runtime))
    st.session_state.session_id = session.id
    st.session_state.session_app_name = session.app_name
    st.session_state.session_user_id = session.user_id
    st.session_state.messages = []
    st.session_state.tool_calls = []


def _initialize_session(runtime: AgentRuntime) -> None:
    if "session_id" not in st.session_state:
        _new_session(runtime)
    st.session_state.setdefault("session_app_name", APP_NAME)
    st.session_state.setdefault("session_user_id", DEMO_USER_ID)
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
                try:
                    session = get_async_loop().run(
                        resume_session(runtime, resume_id.strip())
                    )
                except ValueError as error:
                    st.error(str(error))
                else:
                    if session is None:
                        st.error("해당 세션을 찾지 못했습니다.")
                    else:
                        st.session_state.session_id = session.id
                        st.session_state.session_app_name = session.app_name
                        st.session_state.session_user_id = session.user_id
                        st.session_state.messages = messages_from_session(
                            session
                        )
                        st.session_state.tool_calls = []
                        st.success(
                            "세션을 불러왔습니다. 이전 대화 내용을 이어갑니다."
                        )
                        st.rerun()

        st.caption(
            "대화 이벤트에는 사용자 입력과 도구 결과가 저장될 수 있습니다. "
            "데모용 데이터만 입력하세요."
        )


def main() -> None:
    st.set_page_config(page_title=APP_NAME, page_icon="🐟", layout="wide")
    st.title(APP_NAME)
    st.caption("ADK 세션 ID로 대화를 복원하고 이어갑니다.")
    try:
        runtime = get_runtime()
        _initialize_session(runtime)
    except Exception as error:
        st.error(f"에이전트 초기화에 실패했습니다: {error}")
        st.stop()

    _render_sidebar(runtime)
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if st.session_state.tool_calls:
        with st.expander("이번 대화에서 호출한 기억 도구"):
            for call in st.session_state.tool_calls:
                st.markdown(f"- `{call['name']}` — `{call['args']}`")

    diagnostics = st.session_state.get("last_turn_diagnostics")
    if diagnostics:
        with st.expander(
            f"응답 처리 시간 · {diagnostics['elapsed']:.1f}초",
        ):
            for message in diagnostics["progress"]:
                st.markdown(f"- {message}")

    if prompt := st.chat_input("예: 지난주에 먹은 슈크림 붕어빵은 어디였지?"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            progress_updates: queue.Queue[str] = queue.Queue()
            async_loop = get_async_loop()
            started_at = time.perf_counter()
            progress_log: list[str] = []
            with st.status(
                "Gemini에 응답을 요청하고 있어요...",
                expanded=True,
            ) as status:
                try:
                    future = async_loop.submit(
                        run_turn(
                            runner_for_session(
                                runtime,
                                st.session_state.session_app_name,
                            ),
                            st.session_state.session_id,
                            prompt,
                            on_progress=progress_updates.put,
                            user_id=st.session_state.session_user_id,
                        )
                    )
                    while not future.done():
                        try:
                            message = progress_updates.get(timeout=0.1)
                            progress_log.append(message)
                            status.update(label=message)
                        except queue.Empty:
                            pass
                    answer, calls = future.result()
                    while True:
                        try:
                            progress_log.append(progress_updates.get_nowait())
                        except queue.Empty:
                            break
                except Exception as error:
                    status.update(label="응답 생성 실패", state="error")
                    st.error(f"응답 생성에 실패했습니다: {error}")
                    st.stop()
                elapsed = time.perf_counter() - started_at
                st.session_state.last_turn_diagnostics = {
                    "elapsed": elapsed,
                    "progress": progress_log,
                }
                status.update(
                    label=f"답변 완료 · 총 {elapsed:.1f}초",
                    state="complete",
                )
            st.markdown(answer)
        st.session_state.messages.append(
            {"role": "assistant", "content": answer}
        )
        st.session_state.tool_calls.extend(calls)
        st.rerun()


if __name__ == "__main__":
    main()
