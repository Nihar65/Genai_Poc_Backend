from typing import List
from pydantic import BaseModel

class CreateCompany(BaseModel):
    name:str
    authorized_email:str