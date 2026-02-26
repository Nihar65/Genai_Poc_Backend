from typing import Optional, List
from pydantic import BaseModel, EmailStr


class CreateExtraConfig(BaseModel):
    key: str
    value: str


class UpdateExtraConfig(BaseModel):
    uuid: str
    value: str

class ReadExtraConfig(BaseModel):
    id: int

class ExtraConfigResponse(BaseModel):
    status: bool
    data: Optional[List[ReadExtraConfig]]
    errormsg: Optional[str] = None