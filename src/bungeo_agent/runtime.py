from dataclasses import dataclass
import os

from dotenv import load_dotenv
from google.adk.integrations.mongodb import (
    MongoDbMemoryService,
    MongoDbSessionService,
)
from google.adk.runners import Runner
from pymongo import MongoClient

from bungeo_agent.agent import build_agent
from bungeo_agent.database import APP_NAME, get_database, get_mongo_client


@dataclass
class AgentRuntime:
    client: MongoClient
    database_name: str
    session_service: MongoDbSessionService
    memory_service: MongoDbMemoryService | None
    memory_enabled: bool
    runner: Runner


def create_runtime(memory_enabled: bool = True) -> AgentRuntime:
    load_dotenv()
    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("Set GEMINI_API_KEY in .env. See .env.example.")
    client = get_mongo_client()
    database_name = get_database().name
    session_service = MongoDbSessionService(
        mongo_client=client,
        database_name=database_name,
    )
    memory_service = (
        MongoDbMemoryService(
            mongo_client=client,
            database_name=database_name,
            retrieval_mode="keyword",
            max_results=10,
        )
        if memory_enabled
        else None
    )
    agent = build_agent(client, database_name, memory_enabled=memory_enabled)
    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service,
        memory_service=memory_service,
    )
    return AgentRuntime(
        client=client,
        database_name=database_name,
        session_service=session_service,
        memory_service=memory_service,
        memory_enabled=memory_enabled,
        runner=runner,
    )
