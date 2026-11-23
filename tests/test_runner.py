import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from bungeo_agent import runner


def _runtime() -> SimpleNamespace:
    return SimpleNamespace(
        runner=object(),
        client=Mock(),
        session_service=SimpleNamespace(close=AsyncMock()),
    )


def test_terminal_resume_preserves_original_app_and_user(monkeypatch) -> None:
    runtime = _runtime()
    session = SimpleNamespace(
        id="web-session", app_name="boongeo_web", user_id="web-user"
    )
    scoped_runner = object()
    select_runner = Mock(return_value=scoped_runner)
    run_turn = AsyncMock(return_value=("이전 대화의 답변", []))
    inputs = iter(["처음 먹고 싶었던 건?", "exit"])
    monkeypatch.setattr(runner, "create_runtime", lambda: runtime)
    monkeypatch.setattr(runner, "resume_session", AsyncMock(return_value=session))
    monkeypatch.setattr(runner, "runner_for_session", select_runner)
    monkeypatch.setattr(runner, "run_turn", run_turn)
    monkeypatch.setattr("builtins.input", lambda _prompt: next(inputs))

    asyncio.run(runner.run(session.id))

    select_runner.assert_called_once_with(runtime, session.app_name)
    run_turn.assert_awaited_once_with(
        scoped_runner,
        session.id,
        "처음 먹고 싶었던 건?",
        user_id=session.user_id,
    )
    runtime.session_service.close.assert_awaited_once()
    runtime.client.close.assert_called_once()


def test_terminal_missing_session_does_not_create_another_session(monkeypatch) -> None:
    runtime = _runtime()
    create_session = AsyncMock(
        return_value=SimpleNamespace(
            id="unexpected", app_name="boongeo_app", user_id="demo-user"
        )
    )
    monkeypatch.setattr(runner, "create_runtime", lambda: runtime)
    monkeypatch.setattr(runner, "resume_session", AsyncMock(return_value=None))
    monkeypatch.setattr(runner, "create_session", create_session)
    monkeypatch.setattr("builtins.input", lambda _prompt: "exit")

    with pytest.raises(ValueError, match="missing-session"):
        asyncio.run(runner.run("missing-session"))

    create_session.assert_not_awaited()
    runtime.session_service.close.assert_awaited_once()
    runtime.client.close.assert_called_once()
