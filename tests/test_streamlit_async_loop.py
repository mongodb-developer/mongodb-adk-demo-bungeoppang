import asyncio

from dev.streamlit.async_loop import AsyncLoop


def test_async_loop_reuses_the_same_loop_across_calls() -> None:
    async_loop = AsyncLoop()
    try:
        async def current_loop_id() -> int:
            return id(asyncio.get_running_loop())

        assert async_loop.run(current_loop_id()) == async_loop.run(current_loop_id())
    finally:
        async_loop.close()
