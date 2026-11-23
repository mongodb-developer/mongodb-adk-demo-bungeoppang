import asyncio
import time
from collections.abc import Callable
from typing import Any

from google.adk.runners import Runner
from google.adk.sessions import Session
from google.genai import types

from bungeo_agent.database import APP_NAME, DEMO_USER_ID
from bungeo_agent.runtime import AgentRuntime


async def create_session(
    runtime: AgentRuntime,
) -> Session:
    return await runtime.session_service.create_session(
        app_name=APP_NAME,
        user_id=DEMO_USER_ID,
    )


async def resume_session(
    runtime: AgentRuntime,
    session_id: str,
) -> Session | None:
    sessions = runtime.client[runtime.database_name]["sessions"]
    documents = await asyncio.to_thread(
        lambda: list(
            sessions.find(
                {"id": session_id},
                {"app_name": 1, "user_id": 1},
            ).limit(2)
        )
    )
    if not documents:
        return None
    if len(documents) > 1:
        raise ValueError(
            f"Session ID {session_id!r} matches multiple app/user scopes."
        )

    app_name = documents[0].get("app_name")
    user_id = documents[0].get("user_id")
    if not isinstance(app_name, str) or not isinstance(user_id, str):
        raise ValueError(
            f"Session ID {session_id!r} has no valid app/user scope."
        )
    return await runtime.session_service.get_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )


def runner_for_session(runtime: AgentRuntime, app_name: str) -> Runner:
    if app_name == runtime.runner.app_name:
        return runtime.runner
    return Runner(
        app=runtime.runner.app,
        app_name=app_name,
        artifact_service=runtime.runner.artifact_service,
        session_service=runtime.session_service,
        credential_service=runtime.runner.credential_service,
    )


def messages_from_session(session: Session) -> list[dict[str, str]]:
    messages = []
    for event in session.events:
        content = event.content
        if content is None:
            continue

        if content.role == "user":
            role = "user"
        elif event.is_final_response():
            role = "assistant"
        else:
            continue

        text = "".join(
            part.text or "" for part in content.parts if part.text is not None
        )
        if text:
            messages.append({"role": role, "content": text})
    return messages


async def run_turn(
    runner: Runner,
    session_id: str,
    user_text: str,
    on_progress: Callable[[str], None] | None = None,
    user_id: str = DEMO_USER_ID,
) -> tuple[str, list[dict[str, Any]]]:
    message = types.Content(
        role="user",
        parts=[types.Part(text=user_text)],
    )
    final_text = ""
    tool_calls: list[dict[str, Any]] = []
    started_at = time.perf_counter()
    tool_started_at: dict[str, float] = {}
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=message,
    ):
        content = event.content
        if content is None:
            if event.author in tool_started_at:
                tool_elapsed = time.perf_counter() - tool_started_at.pop(
                    event.author
                )
                if on_progress:
                    on_progress(
                        f"{event.author} 조회 완료 · {tool_elapsed:.1f}초; "
                        "Gemini가 답변을 작성하고 있어요"
                    )
            continue
        for part in content.parts:
            function_call = part.function_call
            if function_call is not None:
                tool_name = function_call.name
                tool_calls.append(
                    {
                        "name": tool_name,
                        "args": function_call.args or {},
                    }
                )
                tool_started_at[tool_name] = time.perf_counter()
                if on_progress:
                    model_elapsed = time.perf_counter() - started_at
                    on_progress(
                        f"Gemini가 {tool_name} 도구를 요청했어요 · "
                        f"첫 응답까지 {model_elapsed:.1f}초"
                    )
            function_response = part.function_response
            if (
                function_response is not None
                and function_response.name in tool_started_at
            ):
                tool_name = function_response.name
                tool_elapsed = time.perf_counter() - tool_started_at.pop(
                    tool_name
                )
                if on_progress:
                    on_progress(
                        f"{tool_name} 조회 완료 · {tool_elapsed:.1f}초; "
                        "Gemini가 답변을 작성하고 있어요"
                    )
        if event.is_final_response():
            final_text = "".join(
                part.text or ""
                for part in content.parts
                if part.text is not None
            )
            if on_progress:
                elapsed = time.perf_counter() - started_at
                on_progress(f"최종 응답 수신 · 총 {elapsed:.1f}초")
    return final_text, tool_calls
