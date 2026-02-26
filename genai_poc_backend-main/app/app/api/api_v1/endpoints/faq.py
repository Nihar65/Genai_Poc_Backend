from logging import getLogger

from sqlalchemy.orm import Session
from fastapi.responses import JSONResponse
from fastapi import APIRouter, Depends, HTTPException, status

from app.db.session import get_db
from app.schemas.faq import StoringFAQ, UpdateFAQ, GetQuestions, UpdateAnswer
from app.crud.faq import faq_crud

faq_router = APIRouter()

@faq_router.post('/store_new_question')
def store_new_question(*, db:Session = Depends(get_db), request :StoringFAQ):
    response = faq_crud.storing_faq_question(db, request)
    return response

@faq_router.get('/read_all_questions')
def read_all_questions(*, db:Session = Depends(get_db)):
    response = faq_crud.read_all_questions(db)
    return response

@faq_router.put('/update_status')
def update_question_status(*, db:Session = Depends(get_db), request:UpdateFAQ):
    response = faq_crud.update_status(db, request)
    return response
    
@faq_router.get("/read_similar_questions/{faq_id}")
def read_similar_questions(*, db:Session = Depends(get_db), faq_id:int):
    response = faq_crud.read_similar_questions(db,faq_id)
    return response

@faq_router.post('/get_similar_questions')
def get_similar_questions(*, db:Session = Depends(get_db), request :GetQuestions):
    response = faq_crud.get_similar_questions(db, request)
    return response

@faq_router.get("/get_answer/{faq_id}")
def get_answer(*, db:Session = Depends(get_db), faq_id:int):
    response = faq_crud.get_answer(db, faq_id)
    return response

@faq_router.put("/update_answer")
def update_answer(*, db:Session = Depends(get_db), request :UpdateAnswer):
    response = faq_crud.update_answer(db, request)
    return response
