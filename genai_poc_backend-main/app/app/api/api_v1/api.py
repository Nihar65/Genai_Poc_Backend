# app/api/api_v1/api.py
from fastapi import APIRouter
from app.api.api_v1.endpoints.document import document_router
from app.api.api_v1.endpoints.user import user_router
from app.api.api_v1.endpoints.faq import faq_router
from app.api.api_v1.endpoints.company import company_router 
from app.api.api_v1.endpoints.chat import chat_router
from app.api.api_v1.endpoints.extra_config import router_extra_config 


api_router = APIRouter()
api_router.include_router(document_router,prefix='/document',tags=["Document"])
api_router.include_router(faq_router,prefix='/faq',tags=["FAQ"])
api_router.include_router(user_router,prefix='/user',tags=["User"])
api_router.include_router(company_router,prefix='/company',tags=["Company"])
api_router.include_router(chat_router,prefix='/chat',tags=["Chat"])
api_router.include_router(router_extra_config,prefix='/extra_config',tags=["Extra Config"])


