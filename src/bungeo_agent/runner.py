import argparse
import asyncio

from bungeo_agent.conversation import (
    create_session,
    resume_session,
    runner_for_session,
    run_turn,
)
from bungeo_agent.runtime import create_runtime


async def run(session_id: str | None) -> None:
    runtime = create_runtime()
    try:
        if session_id:
            session = await resume_session(runtime, session_id)
            if session is None:
                raise ValueError(f"Session ID {session_id!r} was not found.")
        else:
            session = await create_session(runtime)
        session_runner = runner_for_session(runtime, session.app_name)

        print(f"Session ID: {session.id}")
        print("붕어봇입니다. exit로 종료합니다.")
        while True:
            user_text = input("\n나: ").strip()
            if user_text.lower() in {"exit", "quit"}:
                break
            if not user_text:
                continue

            response_text, tool_calls = await run_turn(
                session_runner,
                session.id,
                user_text,
                user_id=session.user_id,
            )
            for tool_call in tool_calls:
                print(f"[도구] {tool_call['name']}")
            print(f"\n에이전트: {response_text}")
    finally:
        await runtime.session_service.close()
        runtime.client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="붕어봇 ADK 에이전트 실행")
    parser.add_argument("--session-id", help="기존 ADK 세션을 이어서 사용")
    args = parser.parse_args()
    asyncio.run(run(args.session_id))


if __name__ == "__main__":
    main()
