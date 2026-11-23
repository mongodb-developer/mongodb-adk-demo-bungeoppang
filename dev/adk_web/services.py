from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google.adk.cli.service_registry import get_service_registry
from google.adk.integrations.mongodb import MongoDbSessionService

from bungeo_agent.database import get_database, get_mongo_client
from bungeo_agent.mongodb_session_serialization import (
    use_unicode_session_state_serialization,
)

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
use_unicode_session_state_serialization()


def _session_service(_uri: str, **_kwargs: Any) -> MongoDbSessionService:
    return MongoDbSessionService(
        mongo_client=get_mongo_client(),
        database_name=get_database().name,
    )


registry = get_service_registry()
registry.register_session_service("bungeo-mongodb", _session_service)
