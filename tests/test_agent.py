from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from google.adk.tools import ToolContext
from pymongo import MongoClient

from bungeo_agent.agent import _restrict_search_tool, build_agent


@pytest.mark.parametrize(
    ("tool_name", "index_args"),
    [
        ("vector_search", {"index_name": "stalls_vector_index"}),
        (
            "hybrid_search",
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
    ]
    assert args["limit"] == 5
    for key, value in index_args.items():
        assert args[key] == value


@pytest.mark.parametrize("tool_name", ["vector_search", "hybrid_search"])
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
        SimpleNamespace(name="vector_search"),
        args,
        Mock(spec=ToolContext),
    )

    assert result is None
    assert args["limit"] == 1


def test_search_tool_rejects_non_integer_limit() -> None:
    result = _restrict_search_tool(
        SimpleNamespace(name="vector_search"),
        {"collection_name": "stalls", "limit": "many"},
        Mock(spec=ToolContext),
    )

    assert result == {
        "status": "ERROR",
        "error_details": "Search limit must be an integer.",
    }


def test_agent_without_memory_has_no_tools() -> None:
    client = MongoClient("mongodb://localhost", connect=False)
    try:
        agent = build_agent(
            client,
            "bungeo_demo",
            memory_enabled=False,
        )
    finally:
        client.close()

    assert agent.tools == []
    assert agent.before_tool_callback is None
    assert "long-term memory disabled" in agent.instruction
