import asyncio
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from google.adk.integrations.mongodb import MongoDbToolset
from google.adk.tools import ToolContext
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
