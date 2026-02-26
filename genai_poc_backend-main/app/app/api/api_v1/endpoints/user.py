from logging import getLogger

from sqlalchemy.orm import Session
from pydantic import EmailStr
from fastapi.responses import JSONResponse
from fastapi import APIRouter, Depends, HTTPException, status
from app.schemas import  user
from app.db.session import get_db
from app.crud.user import user_crud

user_router = APIRouter()
_logger = getLogger("User Logger")


@user_router.post('/login', status_code=status.HTTP_200_OK)
async def login_user(*,db: Session = Depends(get_db),email:user.Login):
    try:
        print('email......',email)
        res=user_crud.LoginUser(db,email)
        print('res.........',res)
        return res
    except Exception as e:
        _logger.error("Exception %s" % e)
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST,content={'success': False, 'msg': str(e)})
    
@user_router.post('/chat_history', status_code=status.HTTP_200_OK)
async def user_chat(*,db: Session = Depends(get_db),params:user.Fullchat):
    try:
        res=user_crud.full_history(db,params)

        return res
    except Exception as e:
        _logger.error("Exception %s" % e)
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST,content={'success': False, 'msg': str(e)})
# @user_router.post('/login', status_code=status.HTTP_200_OK)
# async def login_user(*,db: Session = Depends(get_db),email:user.Login):
#     try:
#         print('email......',email)
#         res=user_crud.LoginUser(db,email)
#         print('res.........',res)
#         return res
#     except Exception as e:
#         _logger.error("Exception %s" % e)
#         return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST,content={'success': False, 'msg': str(e)})

@user_router.get('/my_tickets', status_code=status.HTTP_200_OK)
async def my_tickets(*,db: Session = Depends(get_db), email:EmailStr):
    try:
        res=user_crud.my_all_tickets(db,email)

        return res
    except Exception as e:
        _logger.error("Exception %s" % e)
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST,content={'success': False, 'msg': str(e)})