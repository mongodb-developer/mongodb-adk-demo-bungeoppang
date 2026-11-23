import json
from typing import Any

from google.adk.integrations.mongodb import _session_service
from google.adk.sessions import _session_util


def serialize_session_state(state: dict[str, Any]) -> str:
    safe_state = _session_util.make_json_safe_state(state)
    return json.dumps(safe_state, ensure_ascii=False)


def use_unicode_session_state_serialization() -> None:
    # ADK 2.15.0 defaults to ASCII escapes; its json.loads reader accepts both.
    _session_service._dumps_state = serialize_session_state
