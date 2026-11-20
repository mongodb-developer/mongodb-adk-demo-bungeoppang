import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from bungeo_agent.conversation import (
    consolidate_session_memory,
    create_session,
    session_matches_memory_mode,
)


@pytest.mark.parametrize("memory_enabled", [True, False])
def test_create_session_persists_memory_mode(memory_enabled: bool) -> None:
    session_service = Mock()
    session_service.create_session = AsyncMock(return_value=object())
    runtime = SimpleNamespace(session_service=session_service)

    asyncio.run(create_session(runtime, memory_enabled=memory_enabled))

    assert session_service.create_session.await_args.kwargs["state"] == {
        "memory_enabled": memory_enabled
    }


@pytest.mark.parametrize(
    ("state", "memory_enabled", "expected"),
    [
        ({"memory_enabled": False}, False, True),
        ({"memory_enabled": False}, True, False),
        ({}, True, True),
        ({}, False, False),
    ],
)
def test_session_mode_must_match(
    state: dict[str, bool],
    memory_enabled: bool,
    expected: bool,
) -> None:
    assert session_matches_memory_mode(
        SimpleNamespace(state=state),
        memory_enabled,
    ) is expected


def test_consolidating_memory_fails_when_disabled() -> None:
    runtime = SimpleNamespace(memory_service=None)

    with pytest.raises(RuntimeError, match="Long-term memory is disabled"):
        asyncio.run(consolidate_session_memory(runtime, "session-id"))
