import os
from functools import lru_cache

from pymongo import MongoClient
from pymongo.database import Database


APP_NAME = "bungeo_agent"
DEMO_USER_ID = "demo-user"


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"환경 변수 {name}을(를) 설정하세요. .env.example을 참고하세요.")
    return value


@lru_cache(maxsize=1)
def get_mongo_client() -> MongoClient:
    return MongoClient(_required_env("MONGODB_URI"), timeoutMS=10_000)


def get_database() -> Database:
    database_name = os.getenv("MONGODB_DATABASE", "bungeo_demo")
    return get_mongo_client()[database_name]

