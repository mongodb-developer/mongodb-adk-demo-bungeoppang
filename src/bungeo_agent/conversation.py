from typing import Any

from google.adk.runners import Runner
from google.adk.sessions import Session
from google.genai import types

from bungeo_agent.database import APP_NAME, DEMO_USER_ID
from bungeo_agent.runtime import AgentRuntime


async def create_session(
    runtime: AgentRuntime,
    memory_enabled: bool = True,
) -> Session:
    return await runtime.session_service.create_session(
        app_name=APP_NAME,
        user_id=DEMO_USER_ID,
        state={"memory_enabled": memory_enabled},
    )


async def resume_session(
    runtime: AgentRuntime,
    session_id: str,
) -> Session | None:
    return await runtime.session_service.get_session(
        app_name=APP_NAME,
        user_id=DEMO_USER_ID,
        session_id=session_id,
    )


def session_matches_memory_mode(session: Session, memory_enabled: bool) -> bool:
    return session.state.get("memory_enabled", True) == memory_enabled


async def run_turn(
    runner: Runner,
    session_id: str,
    user_text: str,
) -> tuple[str, list[dict[str, Any]]]:
    message = types.Content(
        role="user",
        parts=[types.Part(text=user_text)],
    )
    final_text = ""
    tool_calls: list[dict[str, Any]] = []
    async for event in runner.run_async(
        user_id=DEMO_USER_ID,
        session_id=session_id,
        new_message=message,
    ):
        content = event.content
        if content is None:
            continue
        for part in content.parts:
            function_call = part.function_call
            if function_call is not None:
                tool_calls.append(
                    {
                        "name": function_call.name,
                        "args": function_call.args or {},
                    }
                )
        if event.is_final_response():
            final_text = "".join(
                part.text or ""
                for part in content.parts
                if part.text is not None
            )
    return final_text, tool_calls


async def consolidate_session_memory(
    runtime: AgentRuntime,
    session_id: str,
) -> int:
    if runtime.memory_service is None:
        raise RuntimeError("Long-term memory is disabled for this runtime.")
    session = await resume_session(runtime, session_id)
    if session is None:
        raise ValueError(f"Session {session_id!r} does not exist.")
    await runtime.memory_service.add_session_to_memory(session)
    return len(session.events)
