
import logging
import uuid
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
# from starlette.middleware.sessions import SessionMiddleware
from uvicorn.workers import UvicornWorker
# from .utils.agent_services import agent

import sys
sys.path.append('../')

from app.api.api_v1.api import api_router
# from app.utils.agent_services import agent

logging.basicConfig(level=logging.INFO)
app = FastAPI()
 
origins = ["*"]
 
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
 
app.include_router(api_router)

class CustomUvicornWorker(UvicornWorker):
    CONFIG_KWARGS = {
        "log_config": "./logging_config.yaml",
    }
