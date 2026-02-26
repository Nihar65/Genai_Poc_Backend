from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


class NewChat(BaseModel):
    email: EmailStr
    query: str

class AskQna(BaseModel):
    query: str
    chat_id: Optional[int] = None
    group_id: int
    isnew: bool
    name : Optional[str] = None
    email: Optional[EmailStr] = None
    logged_in : int
    created_at : Optional[datetime] = None

class QnaResponse(BaseModel):
    status: bool
    data: Optional[list]
    errormsg: Optional[str]
    quick_replies: Optional[list]
    chat_detail: Optional[dict]

class NewChatTitle(BaseModel):
    query: str

class ChatHistory(BaseModel):
    email : EmailStr