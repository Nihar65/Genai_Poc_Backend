import logging
import uuid
from typing import Any
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from utils.uuid_generator import create_uuid
from app.core.security import authentication
from app.db.session import get_db
from app import crud
from app import schemas

router_extra_config = APIRouter()
_logger = logging.getLogger(__name__)

#
@router_extra_config.post("/create/extra_config/", response_model=schemas.ExtraConfigResponse)
def create_extra_config(*, db: Session = Depends(get_db), request: schemas.CreateExtraConfig, current_user =Depends(authentication.get_super_user([1]))) -> Any:
    try:
        logger_request_id = create_uuid()
        # _logger.info("Create Extra Config: request: %r ", request)
       
        response = crud.extra_configs_crud.create_extra_config(logger_request_id, db, request)
        # _logger.info("Create Extra Config Response: %r", response)
        _logger.info("Create Extra Config Response",
                    extra={"request_id": logger_request_id, "response":response})
        return JSONResponse(
            status_code=200 if response.get("success") else 400,
            content={
                "success": response.get("success"),
                "errormsg": response.get("msg"),
                "data": response.get("data")
            }
        )
    except Exception as e:
        # _logger.error("Exception in Create Extra Config: %s", e)
        _logger.error(
            "Exception in Create Extra Config",
            exc_info=True,
            extra={"request_id": logger_request_id}
        )
        return JSONResponse(
            status_code=400,
            content={"success": False, "errormsg": str(e)}
        )


@router_extra_config.get('/read/all/extra_config/', response_model=schemas.ExtraConfigResponse)
def read_all_extra_config(*, db: Session = Depends(get_db), current_user =Depends(authentication.get_super_user([1,2,3]))):
    try:
        logger_request_id = create_uuid()
        # _logger.info("Read Extra Config")
        _logger.info(
            "Read Extra Config",
            extra={"request_id": logger_request_id, "company_id":current_user.company_id if current_user.company_id else None, "user_id":current_user.id if current_user.id else None}
        )
        response = crud.extra_configs_crud.read_all_extra_configs(logger_request_id, db)
        # _logger.info("Extra Config Read Response : %r" % response)
        _logger.info("Extra Config Read Response",
                    extra={"request_id": logger_request_id, "response":response})
        return JSONResponse(status_code=200 if response.get('success') else 400,
                            content={'success': response.get('success'), "errormsg": response.get('msg'),
                                     'data': jsonable_encoder(response.get('data'))})
    except Exception as e:
        # _logger.error("Exception in Read Extra Config: %s" % e)
        _logger.error(
            "Exception in Read Extra Config",
            exc_info=True,
            extra={"request_id": logger_request_id, "error":str(e)}
        )
        return JSONResponse(status_code=400, content={'success': False, "errormsg": str(e)})


# @router_extra_config.get('/read_extra_config/{id}/',response_model=schemas.ExtraConfigResponse)
# def read_extra_config(* ,id:int, db:Session = Depends(get_db), current_user =Depends(authentication.get_super_user([1]))):
#     try:
#         _logger.info("Read Extra Config: request: %r ", id)
#         response = crud.extra_configs_crud.read_extra_config(db, id)
#         _logger.info("Read Extra Config Read Response : %r" % response)
#         return JSONResponse(status_code=200 if response.get('success') else 400,
#                             content={'success': response.get('success'), "errormsg": response.get('msg'),
#                                      'data': jsonable_encoder(response.get('data'))})
#     except Exception as e:
#         _logger.error("Exception in Read Extra Config Read: %s" % e)
#         return JSONResponse(status_code=400, content={'success': False, "errormsg": str(e)})

@router_extra_config.put('/update/extra_config/', response_model=schemas.ExtraConfigResponse)
def update_extra_config(*, params: schemas.UpdateExtraConfig, db: Session = Depends(get_db), current_user =Depends(authentication.get_super_user([1]))):
    try:
        logger_request_id = create_uuid()
        # _logger.info("Update Extra Config")
        _logger.info(
            "Update Extra Config",
            extra={"request_id": logger_request_id, "company_id":current_user.companyid if current_user.companyid else None, "user_id":current_user.efar_user_id if current_user.efar_user_id else None}
        )
        response = crud.extra_configs_crud.update_extra_config(logger_request_id, db, params)
        # _logger.info("Update Extra Config Read Response : %r" % response)
        _logger.info("Update Extra Config",
                    extra={"request_id": logger_request_id, "response":response})
        return JSONResponse(status_code=200 if response.get('success') else 400,
                            content={'success': response.get('success'), "errormsg": response.get('msg'),
                                     'data': response.get('data')})
    except Exception as e:
        # _logger.error("Exception in update Extra Config Read: %s" % e)
        _logger.error(
            "Exception in update Extra Config",
            exc_info=True,
            extra={"request_id": logger_request_id,"company_id":current_user.companyid if current_user.companyid else None, "user_id":current_user.efar_user_id if current_user.efar_user_id else None, "error":str(e)}
        )
        return JSONResponse(status_code=400, content={'success': False, "errormsg": str(e)})