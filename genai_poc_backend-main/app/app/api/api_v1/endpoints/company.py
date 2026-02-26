from logging import getLogger

from sqlalchemy.orm import Session
from fastapi.responses import JSONResponse
from fastapi import APIRouter, Depends, HTTPException, status
from app.core.security import authentication
from app.db.session import get_db

from app import schemas
from app.crud.crud_company import CompanyCrud

company_router = APIRouter()
_logger = getLogger("superadmin Logger")


@company_router.post('/create_company', status_code=status.HTTP_200_OK)
async def create_company(params:schemas.CreateCompany,db: Session = Depends(get_db),current_user=Depends(authentication.get_super_user([1]))):
    try:
        
        print('api call',params)
        crud_company=CompanyCrud()
        res=crud_company.CreateCompany(db,params)
        print('crud_res..........',res)
    except Exception as e:
        _logger.error("Exception %s" % e)
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST,content={'success': False, 'msg': str(e)})

# @company_router.post("/companies/", response_model=schemas.CompanyOut)
# def create_company(
#     company: CompanyCreate,
#     db: Session = Depends(get_db),
#     current_user: User = Depends(require_superuser)
# ):
#     db_company = Company(**company.dict())
#     db.add(db_company)
#     db.commit()
#     db.refresh(db_company)
#     return db_company