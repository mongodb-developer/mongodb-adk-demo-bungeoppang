import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from google.adk.agents import Agent
from google.adk.integrations.mongodb import MongoDbToolset
from google.adk.models import Gemini
from google.adk.runners import InMemoryRunner
from google.adk.tools import ToolContext
from google.genai import errors, types
from google.genai._api_client import HttpRequest, HttpResponse
from pymongo import MongoClient

from bungeo_agent.agent import _instruction, _restrict_search_tool, build_agent


@pytest.mark.parametrize(
    "working_context",
    [{}, {"location_description": "인천 연수구", "filling": "kimchi"}],
)
def test_instruction_renders_working_context_as_readable_json(
    working_context: dict[str, str],
) -> None:
    prompt = _instruction(
        SimpleNamespace(state={"working_context": working_context})
    )

    encoded = prompt.split("```json\n", 1)[1].split("\n```", 1)[0]
    assert json.loads(encoded) == working_context
    assert "\\u" not in encoded
    if working_context:
        assert '\n  "location_description": "인천 연수구"' in encoded


def test_hongdoubing_instruction_and_metadata_use_english(monkeypatch) -> None:
    monkeypatch.setenv("DEMO_THEME", "hongdoubing")
    prompt = _instruction(SimpleNamespace(state={}))
    assert "Wheel Cake Guide" in prompt
    assert "Respond in English." in prompt
    assert "Taiwan time (UTC+08:00)" in prompt
    assert "`taro`: Taro" in prompt
    assert "Supported preference categories: favorite_fillings, preferred_texture." in prompt
    assert "붕어" not in prompt
    assert "`tail_first`" not in prompt
    assert "pizza" not in prompt
    client = MongoClient("mongodb://localhost", connect=False)
    try:
        agent = build_agent(client, "theme-test")
        assert agent.name == "boongeo_agent"
        assert "hongdoubing" in agent.description
    finally:
        client.close()


def test_unknown_theme_fails_during_agent_construction(monkeypatch) -> None:
    monkeypatch.setenv("DEMO_THEME", "unknown")
    with pytest.raises(ValueError, match="DEMO_THEME must be"):
        build_agent(Mock(spec=MongoClient), "theme-test")


@pytest.mark.parametrize(
    ("tool_name", "index_args"),
    [
        ("mongodb_vector_search", {"index_name": "stalls_vector_index"}),
        (
            "mongodb_hybrid_search",
            {
                "text_search_field": "search_text",
                "vector_index_name": "stalls_vector_index",
                "search_index_name": "stalls_search_index",
            },
        ),
    ],
)
def test_search_tools_override_unsafe_arguments(
    tool_name: str,
    index_args: dict[str, str],
) -> None:
    args = {
        "collection_name": "stalls",
        "filter": {"is_demo": False},
        "index_name": "untrusted_index",
        "output_fields": ["private_field"],
        "limit": 99,
    }

    result = _restrict_search_tool(
        SimpleNamespace(name=tool_name),
        args,
        Mock(spec=ToolContext),
    )

    assert result is None
    assert args["filter"] == {"is_demo": True}
    assert args["embedding_field"] == "search_text"
    assert args["output_fields"] == [
        "name",
        "neighborhood",
        "offerings",
        "description",
        "queue_note",
        "texture",
        "observations",
        "data_source",
    ]
    assert args["limit"] == 5
    for key, value in index_args.items():
        assert args[key] == value


@pytest.mark.parametrize("tool_name", ["mongodb_vector_search", "mongodb_hybrid_search"])
def test_search_tools_reject_other_collections(tool_name: str) -> None:
    result = _restrict_search_tool(
        SimpleNamespace(name=tool_name),
        {"collection_name": "users"},
        Mock(spec=ToolContext),
    )

    assert result == {
        "status": "ERROR",
        "error_details": "Search is restricted to the stalls collection.",
    }


def test_search_tool_clamps_nonpositive_limit() -> None:
    args = {"collection_name": "stalls", "limit": 0}

    result = _restrict_search_tool(
        SimpleNamespace(name="mongodb_vector_search"),
        args,
        Mock(spec=ToolContext),
    )

    assert result is None
    assert args["limit"] == 1


def test_search_tool_rejects_non_integer_limit() -> None:
    result = _restrict_search_tool(
        SimpleNamespace(name="mongodb_vector_search"),
        {"collection_name": "stalls", "limit": "many"},
        Mock(spec=ToolContext),
    )

    assert result == {
        "status": "ERROR",
        "error_details": "Search limit must be an integer.",
    }


def test_agent_registers_domain_tools_without_generic_recall() -> None:
    client = MongoClient("mongodb://localhost", connect=False)
    try:
        agent = build_agent(
            client,
            "bungeo_demo",
        )
    finally:
        client.close()

    from bungeo_agent.tools import find_recent_visit, record_stall, record_visit

    assert find_recent_visit in agent.tools
    assert record_visit in agent.tools
    assert record_stall in agent.tools
    assert all(getattr(tool, "name", None) != "load_memory" for tool in agent.tools)
    assert agent.before_tool_callback is _restrict_search_tool


@pytest.mark.parametrize("failures", [1, 3])
def test_gemini_retries_503_at_http_request_boundary(monkeypatch, failures: int) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    client = MongoClient("mongodb://localhost", connect=False)
    try:
        model = build_agent(client, "bungeo_demo").model
        assert isinstance(model, Gemini)
        assert model.retry_options is not None
        model.retry_options.initial_delay = 0.001
        model.retry_options.max_delay = 0.001
        model.retry_options.jitter = 0.001
        api = model.api_client._api_client
        response = HttpResponse(headers={}, response_stream="{}")
        request = HttpRequest(headers={}, url="https://example.invalid", method="POST", data={})
        unavailable = errors.ServerError(503, {"error": {"message": "unavailable"}})
        send = AsyncMock(side_effect=[unavailable] * failures + [response])
        monkeypatch.setattr(api, "_async_request_once", send)

        if failures == 3:
            with pytest.raises(errors.ServerError):
                asyncio.run(api._async_request(request))
        else:
            assert asyncio.run(api._async_request(request)) is response
        assert send.await_count == failures + (failures < 3)
    finally:
        client.close()


def test_gemini_does_not_retry_non_503_api_errors(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    client = MongoClient("mongodb://localhost", connect=False)
    try:
        model = build_agent(client, "bungeo_demo").model
        assert isinstance(model, Gemini)
        api = model.api_client._api_client
        send = AsyncMock(side_effect=errors.ClientError(400, {"error": {"message": "bad request"}}))
        monkeypatch.setattr(api, "_async_request_once", send)
        request = HttpRequest(headers={}, url="https://example.invalid", method="POST", data={})

        with pytest.raises(errors.ClientError):
            asyncio.run(api._async_request(request))
        assert send.await_count == 1
    finally:
        client.close()


def test_gemini_retry_after_write_does_not_repeat_tool(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    client = MongoClient("mongodb://localhost", connect=False)
    writes = []

    def save_visit() -> str:
        """Save a visit."""
        writes.append("visit")
        return "saved"

    async def run() -> None:
        model = build_agent(client, "bungeo_demo").model
        assert isinstance(model, Gemini)
        assert model.retry_options is not None
        model.retry_options.initial_delay = 0.001
        model.retry_options.max_delay = 0.001
        model.retry_options.jitter = 0.001
        api = model.api_client._api_client

        def response(part: dict) -> HttpResponse:
            data = {"candidates": [{
                "content": {"role": "model", "parts": [part]}, "finishReason": "STOP"
            }]}
            return HttpResponse(headers={}, response_stream=[json.dumps(data)])

        send = AsyncMock(side_effect=[
            response({"functionCall": {"name": "save_visit", "args": {}}}),
            errors.ServerError(503, {"error": {"message": "unavailable"}}),
            response({"text": "Saved."}),
        ])
        monkeypatch.setattr(api, "_async_request_once", send)
        runner = InMemoryRunner(agent=Agent(name="test_agent", model=model, tools=[save_visit]))
        try:
            session = await runner.session_service.create_session(
                app_name=runner.app_name, user_id="test-user"
            )
            events = [
                event async for event in runner.run_async(
                    user_id="test-user",
                    session_id=session.id,
                    new_message=types.Content(role="user", parts=[types.Part(text="Save")]),
                )
            ]
            assert events[-1].content.parts[0].text == "Saved."
            assert writes == ["visit"]
            assert send.await_count == 3
        finally:
            await runner.close()

    try:
        asyncio.run(run())
    finally:
        client.close()


def test_search_policy_applies_to_registered_toolset_names() -> None:
    client = MongoClient("mongodb://localhost", connect=False)
    try:
        agent = build_agent(client, "bungeo_demo")
        toolset = next(tool for tool in agent.tools if isinstance(tool, MongoDbToolset))
        tools = asyncio.run(toolset.get_tools_with_prefix())
        assert len(tools) == 2
        for tool in tools:
            args = {"collection_name": "stalls", "limit": 99}
            assert _restrict_search_tool(tool, args, Mock(spec=ToolContext)) is None
            assert args["filter"] == {"is_demo": True}
            assert args["limit"] == 5
    finally:
        client.close()
