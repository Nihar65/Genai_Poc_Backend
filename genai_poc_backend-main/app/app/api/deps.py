from jose import jwt,JWTError
from sqlalchemy.orm import Session
from pydantic import ValidationError
from fastapi.exceptions import HTTPException
from fastapi import APIRouter,Depends, status
from fastapi.security import OAuth2PasswordBearer

from app.db.session import get_db
from app.models.admin import Admin
from app.core.config import settings
from app.schemas.admin import TokenPayload
from app.crud.admin_crud import Admin_Crud_OBJ


reusable_oauth2 = OAuth2PasswordBearer(  tokenUrl=f"/" )


def get_current_user(db: Session = Depends(get_db), token: str = Depends(reusable_oauth2)) -> Admin:
    
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        token_data = TokenPayload(**payload)

    except (jwt.JWTError , ValidationError):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Could not validate credentials")
    user = Admin_Crud_OBJ.get_current_valid_user(db, token_data.email)
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user
