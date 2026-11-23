import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from bungeo_agent.conversation import (
    create_session,
    messages_from_session,
    resume_session,
    runner_for_session,
    run_turn,
)


def test_create_session_uses_app_scope() -> None:
    session_service = Mock()
    session_service.create_session = AsyncMock(return_value=object())
    runtime = SimpleNamespace(session_service=session_service)

    asyncio.run(create_session(runtime))

    assert session_service.create_session.await_args.kwargs == {
        "app_name": "boongeo_app",
        "user_id": "demo-user",
    }


@pytest.mark.parametrize(
    "app_name", ["boongeo_web", "boongeo_app", "bungeo_web", "bungeo_agent"]
)
def test_resume_session_resolves_scope_by_session_id(app_name: str) -> None:
    class FakeSessionsCollection:
        def find(self, query, projection):
            assert query == {"id": "session-id"}
            assert projection == {"app_name": 1, "user_id": 1}
            return self

        def limit(self, count):
            assert count == 2
            return [{"app_name": app_name, "user_id": "user"}]

    session = SimpleNamespace(id="session-id")
    session_service = SimpleNamespace(
        get_session=AsyncMock(return_value=session)
    )
    runtime = SimpleNamespace(
        client={"demo": {"sessions": FakeSessionsCollection()}},
        database_name="demo",
        session_service=session_service,
    )

    result = asyncio.run(resume_session(runtime, "session-id"))

    assert result is session
    assert session_service.get_session.await_args.kwargs == {
        "app_name": app_name,
        "user_id": "user",
        "session_id": "session-id",
    }


def test_resume_session_rejects_ambiguous_session_ids() -> None:
    class FakeSessionsCollection:
        def find(self, query, projection):
            return self

        def limit(self, count):
            return [
                {"app_name": "boongeo_web", "user_id": "user"},
                {"app_name": "another_app", "user_id": "another_user"},
            ]

    runtime = SimpleNamespace(
        client={"demo": {"sessions": FakeSessionsCollection()}},
        database_name="demo",
        session_service=SimpleNamespace(get_session=AsyncMock()),
    )

    with pytest.raises(ValueError, match="multiple app/user scopes"):
        asyncio.run(resume_session(runtime, "session-id"))


def test_resume_session_returns_none_when_id_is_not_found() -> None:
    class FakeSessionsCollection:
        def find(self, query, projection):
            return self

        def limit(self, count):
            return []

    session_service = SimpleNamespace(get_session=AsyncMock())
    runtime = SimpleNamespace(
        client={"demo": {"sessions": FakeSessionsCollection()}},
        database_name="demo",
        session_service=session_service,
    )

    result = asyncio.run(resume_session(runtime, "missing-session"))

    assert result is None
    session_service.get_session.assert_not_awaited()


def test_runner_for_session_uses_session_app_name(monkeypatch) -> None:
    created = {}

    class FakeRunner:
        def __init__(self, **kwargs):
            created.update(kwargs)

    monkeypatch.setattr("bungeo_agent.conversation.Runner", FakeRunner)
    runtime_runner = SimpleNamespace(
        app=object(),
        app_name="boongeo_app",
        artifact_service=object(),
        credential_service=object(),
    )
    runtime = SimpleNamespace(
        runner=runtime_runner,
        session_service=object(),
    )

    result = runner_for_session(runtime, "boongeo_web")

    assert isinstance(result, FakeRunner)
    assert created["app_name"] == "boongeo_web"
    assert created["app"] is runtime_runner.app
    assert created["session_service"] is runtime.session_service
    assert "memory_service" not in created


def test_messages_from_session_restores_user_and_final_assistant_text() -> None:
    events = [
        SimpleNamespace(
            content=SimpleNamespace(
                role="user",
                parts=[SimpleNamespace(text="지난 방문은?")],
            ),
            is_final_response=lambda: False,
        ),
        SimpleNamespace(
            content=SimpleNamespace(
                role="model",
                parts=[SimpleNamespace(text=None, function_call=object())],
            ),
            is_final_response=lambda: False,
        ),
        SimpleNamespace(
            content=SimpleNamespace(
                role="model",
                parts=[SimpleNamespace(text="연남 붕어빵")],
            ),
            is_final_response=lambda: True,
        ),
    ]

    assert messages_from_session(SimpleNamespace(events=events)) == [
        {"role": "user", "content": "지난 방문은?"},
        {"role": "assistant", "content": "연남 붕어빵"},
    ]


def test_run_turn_reports_tool_and_response_progress() -> None:
    events = [
        SimpleNamespace(
            author="boongeo_agent",
            content=SimpleNamespace(
                parts=[
                    SimpleNamespace(
                        function_call=SimpleNamespace(
                            name="find_recent_visit",
                            args={},
                        ),
                        function_response=None,
                    )
                ]
            ),
            is_final_response=lambda: False,
        ),
        SimpleNamespace(
            author="boongeo_agent",
            content=SimpleNamespace(
                parts=[
                    SimpleNamespace(
                        function_call=None,
                        function_response=SimpleNamespace(
                            name="find_recent_visit",
                        ),
                        text=None,
                    )
                ]
            ),
            is_final_response=lambda: False,
        ),
        SimpleNamespace(
            author="boongeo_agent",
            content=SimpleNamespace(
                parts=[
                    SimpleNamespace(
                        function_call=None,
                        function_response=None,
                        text="연남 붕어빵",
                    )
                ]
            ),
            is_final_response=lambda: True,
        ),
    ]

    class FakeRunner:
        def __init__(self):
            self.run_args = []

        async def run_async(self, **kwargs):
            self.run_args.append(kwargs)
            for event in events:
                yield event

    runner = FakeRunner()
    progress: list[str] = []
    answer, tool_calls = asyncio.run(
        run_turn(
            runner,
            "session-id",
            "지난 방문은?",
            on_progress=progress.append,
            user_id="web-user",
        )
    )

    assert answer == "연남 붕어빵"
    assert tool_calls == [{"name": "find_recent_visit", "args": {}}]
    assert runner.run_args[0]["user_id"] == "web-user"
    assert any("첫 응답까지" in message for message in progress)
    assert any("조회 완료" in message for message in progress)
    assert any("최종 응답 수신" in message for message in progress)
