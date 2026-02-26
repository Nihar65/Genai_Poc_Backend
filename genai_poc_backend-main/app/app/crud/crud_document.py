import logging
import os
from app.models.user import Users
from app.models.document import Document

_logger = logging.getLogger(__name__)


class DocumentCRUD:
    """
    Handles document-related operations including upload, deletion,
    and checking the vectorstore processing status via Celery tasks.
    """

    def __init__(self):
        pass
    
    def upload_document(self, db, current_user, params):
        from app.workers.celery_workers import upload_document
        """
        Initiates a Celery task to upload and process a document.

        Args:
            params: An object containing s3_url, document_id, company_id, and bucket_name.

        Returns:
            dict: A response dictionary indicating success or failure, along with task_id if successful.
        """
        try:
            if current_user.user_type_id==1:
                company_id=params.company_id
            elif current_user.user_type_id==2:
                company_id=current_user.company_id
            else:
                if params.module == 2 or params.module == 3:
                    company_id=current_user.company_id
                else:
                    return {
                        "success": False,
                        "msg": f"Access denied: User not allow to upload document",
                        "data": {}
                    }
            if params.doc_access_type == 2:
                if current_user.user_type_id != 1:
                    _logger.warning(
                        f"Access denied: user_type_id={current_user.user_type_id} attempted to access doc_access_type=2"
                    )
                    return {
                        "success": False,
                        "msg": f"Access denied: Only admin users can access doc_access_type with {params.doc_access_type}.",
                        "data": {}
                    }
            elif params.doc_access_type in (2, 1):
                if current_user.user_type_id not in (1, 2):
                    _logger.warning(
                        f"Access denied: user_type_id={current_user.user_type_id} attempted to access doc_access_type={params.doc_access_type}"
                    )
                    return {
                        "success": False,
                        "msg": f"Access denied: Only admin or standard users are allowed to access this doc_access_type {params.doc_access_type}.",
                        "data": {}
                    }
            user_ids = params.user_ids
            valid_users = db.query(Users).filter(
            Users.id.in_(user_ids),
            Users.company_id == company_id
                ).all()
            if len(valid_users) != len(user_ids):
                _logger.warning("Some user_ids are not associated with company_id %s", company_id)
                return {
                    "success": False,
                    "msg": "One or more users do not belong to the selected company.",
                    "data": {}
                }
            _logger.info("Submitting Celery task for document upload. Document ID: %s", params.document_id)
            s3_url = params.file_path

            response = os.path.exists(s3_url)
            if not response:
                _logger.error("file not found: The requested file does not exist or could not be accessed in the S3 bucket.")
                return {
                    "success": False,
                    "msg": "file not found. Please ensure the file exists and the path is correct.",
                    "data": {}
                }
            print('current user',current_user.user_type_id)
            document = Document(user_id = current_user.id , doc_access_type = params.doc_access_type)
            db.add(document)
            db.commit()
            db.refresh(document)
            doc_id = document.id
            task = upload_document.delay(s3_url, doc_id, params.module, user_ids, company_id, current_user.id, params.doc_access_type,current_user.user_type_id)
            if task:
                _logger.info("Celery task submitted successfully. Task ID: %s", task.id)
                return {
                    "success": True,
                    "msg": "Document processing started successfully.",
                    "data": {"task_id": task.id}
                }
            _logger.error("Failed to submit Celery task for document ID: %s", params.document_id)
            return {
                "success": False,
                "msg": f"Failed to process document {params.document_id}."
            }
        except Exception as e:
            _logger.exception("Exception occurred while uploading document: %s", str(e))
            return {
                "success": False,
                "Error": f"Error: {e}",
                "msg": "Failed to upload document."
            }

document = DocumentCRUD()
