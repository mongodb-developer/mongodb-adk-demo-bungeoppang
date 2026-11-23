from pathlib import Path

from dotenv import load_dotenv
from google.adk.agents import Agent


def _create_root_agent() -> Agent:
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")

    from bungeo_agent.agent import build_agent
    from bungeo_agent.database import get_database, get_mongo_client

    return build_agent(get_mongo_client(), get_database().name)


root_agent = _create_root_agent()
