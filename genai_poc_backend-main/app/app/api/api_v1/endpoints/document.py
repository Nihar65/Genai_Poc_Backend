import shutil
from fastapi import UploadFile, File
from logging import getLogger

from sqlalchemy.orm import Session
from fastapi.responses import JSONResponse
from fastapi import APIRouter, Depends, HTTPException, status
from app.core.security import authentication
from app.db.session import get_db
from app import schemas
from app import crud


document_router = APIRouter()
_logger = getLogger("Document Logger")


@document_router.post('/upload/', response_model=schemas.UploadDocumentResponse)
def document_upload(params: schemas.UploadDocumentRequest = Depends(schemas.UploadDocumentRequest.as_form),
    file: UploadFile = File(...), current_user=Depends(authentication.get_super_user([1, 2, 3])), db: Session = Depends(get_db)) -> JSONResponse:
    try:
        _logger.info("Document upload started for company")
        path = f"/home/shubh/projects/genai_poc_backend/files/{file.filename}"
        with open(path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        params.file_path = path
        response = crud.document.upload_document(db, current_user, params)
        return JSONResponse(
            status_code=200 if response.get("success") else 400, content={"success": response.get("success"),
                "errormsg": response.get("msg"), "data": response.get("data", {})
            },
        )
    except Exception as e:
            _logger.exception("Unexpected error in upload_document: %s", str(e))
            return JSONResponse(status_code=500, content={"success": False, "errormsg": "Internal server error"})


# @app.post("/save-file/")
# def save_file(file: UploadFile = File(...)):
#     path = f"tmp/genai/{file.filename}"
#     with open(path, "wb") as buffer:
#         shutil.copyfileobj(file.file, buffer)
#     return {"file_path": path}
