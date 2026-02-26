import logging
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app import schemas, crud
from app.core.security import authentication
from app.db.session import get_db


chat_router = APIRouter()
_logger = logging.getLogger(__name__)

@chat_router.post("/ask", response_model=schemas.QnaResponse)
async def ask_qna(*, db: Session = Depends(get_db), params: schemas.AskQna) -> Any:
    try:
        response = await crud.qna.ask_qna(db, params)
        _logger.info("Ask Qna Response : %r" % response)
        return JSONResponse(status_code=200 if response.get('success') else 400,
                            content={'success': response.get('success'), "errormsg": response.get('msg'),
                                        'data': response.get('data'),'chat_detail': response.get('chat_detail') if response.get('chat_detail') else None,})
    except Exception as e:
        _logger.error("Exception in Ask Qna: %s" % e)
        return JSONResponse(status_code=400, content={'success': False, "errormsg": str(e)})
    
@chat_router.post("/new_chat", response_model=schemas.QnaResponse)
async def create_new_chat(*, db: Session = Depends(get_db), params: schemas.NewChat) -> Any:
    try:
        response = await crud.qna.create_new_chat(db, params)
        _logger.info("Create New Chat Response : %r" % response)
        return JSONResponse(status_code=200 if response.get('success') else 400,
                            content={'success': response.get('success'), "errormsg": response.get('msg'),
                                        'data': response.get('data')})
    except Exception as e:
        _logger.error("Exception in Create New Chat: %s" % e)
        return JSONResponse(status_code=400, content={'success': False, "errormsg": str(e)})

@chat_router.post("/chat_title")
def chat_history(*, db: Session = Depends(get_db), params: schemas.ChatHistory) -> Any:
    try:
        response = crud.qna.chat_history(db, params)
        _logger.info("Create New Chat Response : %r" % response)
        return JSONResponse(status_code=200 if response.get('success') else 400,
                            content={'success': response.get('success'), "errormsg": response.get('msg'),
                                        'data': response.get('data')})
    except Exception as e:
        _logger.error("Exception in Create New Chat: %s" % e)
        return JSONResponse(status_code=400, content={'success': False, "errormsg": str(e)})
    
# @chat_router.post("/get_summary", response_model=schemas.SummaryResponse)
# def get_summary(*, db: Session = Depends(get_db), params: schemas.GetSummary,
#                 current_user =Depends(authentication.get_super_user([1, 2, 3]))) -> Any:
#     try:
#         _logger.info("Get Summary: company_id: %s" % (current_user.companyid))
#         response = crud.qna.get_summary(params, current_user)
#         _logger.info("Get Summary Response : %r" % response)
#         return JSONResponse(status_code=200 if response.get('success') else 400,
#                             content={'success': response.get('success'), "errormsg": response.get('msg'),
#                                         'data': response.get('data')})
#     except Exception as e:
#         _logger.error("Exception in Get Summary: %s" % e)
#         return JSONResponse(status_code=400, content={'success': False, "errormsg": str(e)})


# @chat_router.get("/greeting/", response_model=schemas.GreetingResponse)
# def greeting(*, db: Session = Depends(get_db),
#              current_user =Depends(authentication.get_super_user([1, 2, 3]))) -> Any:
#     try:
#         response = crud.qna.greeting(db, current_user)
#         # response = crud.qna.greeting(db, user_id, current_company.id)
#         return JSONResponse(status_code=200 if response.get('success') else 400,
#                             content={'success': response.get('success'),
#                                     "errormsg": response.get('msg'),
#                                     'data': response.get('data')})
#     except Exception as e:
#         _logger.error("Exception in Greeting: %s" % e)
#         return JSONResponse(status_code=400, content={'success': False, "errormsg": str(e)})
