from dataclasses import dataclass
import os

from dotenv import load_dotenv
from google.adk.integrations.mongodb import MongoDbSessionService
from google.adk.runners import Runner
from pymongo import MongoClient

from bungeo_agent.agent import build_agent
from bungeo_agent.database import APP_NAME, get_database, get_mongo_client
from bungeo_agent.mongodb_session_serialization import (
    use_unicode_session_state_serialization,
)


@dataclass
class AgentRuntime:
    client: MongoClient
    database_name: str
    session_service: MongoDbSessionService
    runner: Runner


def create_runtime() -> AgentRuntime:
    load_dotenv()
    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("Set GEMINI_API_KEY in .env. See .env.example.")
    use_unicode_session_state_serialization()
    client = get_mongo_client()
    database_name = get_database().name
    session_service = MongoDbSessionService(
        mongo_client=client,
        database_name=database_name,
    )
    agent = build_agent(client, database_name)
    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service,
    )
    return AgentRuntime(
        client=client,
        database_name=database_name,
        session_service=session_service,
        runner=runner,
    )
