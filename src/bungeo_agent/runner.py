import argparse
import asyncio

from dotenv import load_dotenv

from bungeo_agent.conversation import (
    consolidate_session_memory,
    create_session,
    resume_session,
    run_turn,
)
from bungeo_agent.runtime import create_runtime


async def run(session_id: str | None) -> None:
    runtime = create_runtime()
    try:
        session = (
            await resume_session(runtime, session_id)
            if session_id
            else None
        )
        if session is None:
            session = await create_session(runtime)

        print(f"Session ID: {session.id}")
        print("붕어봇입니다. /remember로 현재 대화를 장기 기억에 등록하고, exit로 종료합니다.")
        while True:
            user_text = input("\n나: ").strip()
            if user_text.lower() in {"exit", "quit"}:
                break
            if user_text == "/remember":
                count = await consolidate_session_memory(runtime, session.id)
                print(f"{count}개 세션 이벤트를 일반 회상 메모리에 등록했습니다.")
                continue
            if not user_text:
                continue

            response_text, tool_calls = await run_turn(
                runtime.runner,
                session.id,
                user_text,
            )
            for tool_call in tool_calls:
                print(f"[도구] {tool_call['name']}")
            print(f"\n에이전트: {response_text}")
    finally:
        await runtime.session_service.close()
        runtime.client.close()


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="붕어봇 ADK 에이전트 실행")
    parser.add_argument("--session-id", help="기존 ADK 세션을 이어서 사용")
    args = parser.parse_args()
    asyncio.run(run(args.session_id))


if __name__ == "__main__":
    main()
