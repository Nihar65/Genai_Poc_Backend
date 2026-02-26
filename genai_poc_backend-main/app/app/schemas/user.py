from typing import Optional,Literal,List,Dict
from pydantic import BaseModel,EmailStr

class Login(BaseModel):
    email: str

class Fullchat(BaseModel):
    chat_id: int
    