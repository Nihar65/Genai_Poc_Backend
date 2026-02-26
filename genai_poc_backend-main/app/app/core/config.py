import os
from typing import Any, Dict, List, Optional, Union
from dotenv import find_dotenv, load_dotenv
from pydantic_settings import BaseSettings
from pydantic import EmailStr, AnyHttpUrl, HttpUrl, PostgresDsn

load_dotenv(find_dotenv(), verbose=True)


class Settings(BaseSettings):
    API_V1_STR: str = "/api/v1"
    database_hostname:str = os.getenv("DATABASE_HOSTNAME")
    database_port:str = os.getenv("DATABASE_PORT")
    database_password:str = os.getenv("DATABASE_PASSWORD")
    database_name:str = os.getenv("DATABASE_NAME")
    database_username:str = os.getenv("DATABASE_USERNAME")
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", 6379))
    REDIS_DB: int = int(os.getenv("REDIS_DB", 0))
    VECTOR_CONNECTION_STRING: str = os.getenv("VECTOR_CONNECTION_STRING","postgresql://postgres:postgres@192.168.5.10:5432/goose_ai_db")
    BASE_DATA_DIR: str = os.getenv("BASE_DATA_DIR", "./data")
    DATABASE_URL: str = f"postgresql://{database_username}:{database_password}@{database_hostname}:{database_port}/{database_name}"
 
settings = Settings()
