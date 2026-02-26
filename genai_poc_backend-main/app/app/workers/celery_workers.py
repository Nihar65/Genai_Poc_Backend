from datetime import date
from sqlalchemy import func
# import torch.multiprocessing as mp # Set the multiprocessing start method to 'spawn' for GPU support
from celery import Celery
import os
import sys
sys.path.append('../../')

import tempfile
import logging
from app.loader.utils import get_loader
from app.vector_store.pgvector_llama_index import VectorStorePostgresVector
from app.embeddings.embedding import huggingface_embeddings
from app.utils.doc_summary import get_summary_data
from app.utils.chat_services import chat_obj
from app.core.config import settings
from app.crud.crud_chat import qna
from app.db.session import get_db
from app.models.chat import ChatData

_logger = logging.getLogger(__name__)
celery = Celery('tasks', broker=f'redis://{settings.REDIS_HOST}:6379/{settings.REDIS_DB}',backend=f'redis://{settings.REDIS_HOST}:6379/{settings.REDIS_DB}')


@celery.task(name="upload_document", autoretry_for=(Exception,), retry_backoff=3)
def upload_document(s3_url: str, document_id, module, user_ids, company_id, user_id, doc_access_type:int,user_type):
    """
    A Celery task to download a document from S3, extract its data, and store it in a PostgreSQL vector store.
    Retries are enabled in case of failure.

#     :param s3_url: URL of the S3 file to be downloaded.
#     :param document_id: Unique identifier for the document.
#     :param collection_name: Name of the collection where documents will be stored.
#     :param bucket_name: S3 bucket name where the file is located.
#     :return: Vector store instance or False in case of failure.
#     """
#     # Temporary directory to store the downloaded file
    # with tempfile.TemporaryDirectory() as temp_dir:
        # file_name = os.path.basename(s3_url)
        # download_location = os.path.join(temp_dir, file_name)
        # _logger.info(f"Downloading file from S3 URL {s3_url} to {download_location}")
        # s3_service.download_file_from_s3(bucket_name, s3_url, download_location)

        # Load the file data for processing
    load_file_data = get_loader(s3_url)  # Use the correct file path here
    data = load_file_data.extract_docs(chunk_size=512, overlap_chunk=100)
    
    # Initialize vector store with embeddings and collection name
    vector_store = VectorStorePostgresVector(
        embeddings=huggingface_embeddings,
    )
    if user_type != 1:
        if user_id not in user_ids:
            user_ids = user_ids + [user_id]
    # Store the extracted documents in the vector store
    vector_store.store_docs_to_collection(docs= data['pages'], document_id=document_id, module = module, document_path=s3_url, user_ids = user_ids,company_id =company_id,document_access_type = doc_access_type)            
    # storing it in txt file 
    limit = min(2,len(data['pages']))
    summary_data = data['pages'][:limit]
    get_summary_data(summary_data, module, document_id , company_id, user_ids, doc_access_type)
    return True

@celery.task
def create_today_user_summary(all_user=False):
    """
        Celery task to create user chat summaries.

        Args:
            all_user (bool): If True, fetches all distinct user and company combinations.
                             If False, filters by today's chat modifications only.
    """
    try:
        _logger.info(f"Starting user summary creation. all_user={all_user}")
        db= next(get_db())
        query = (
        db.query(ChatData.user_id, ChatData.company_id).distinct()     # Build query to get unique (user_id, company_id) pairs

    )
        if not all_user:
            # Filter records to only those modified today
            _logger.debug("Filtering QnA records by today's date.")
            query = query.filter(func.date(ChatData.modifiedon) == date.today())
        results = query.all()
        _logger.info(f"Found {len(results)} unique user-company pairs to process.")

        for data in results:
            _logger.debug(f"Processing summary for user_id={data.user_id}, company_id={data.company_id}")

            summary = chat_obj.get_chat_summary(data.user_id, data.company_id)  # Try to get existing summary
            if summary:
                history = qna.all_chat_history(data.user_id, data.company_id, db, all_chat=False)
            else:
                history = qna.all_chat_history(data.user_id, data.company_id, db, all_chat=True)   # Retrieve chat history (with or without summary)
            created_chat_summary=chat_obj.create_chat_summary(history,summary,data.user_id,data.company_id)

        _logger.info("User summary creation completed successfully.")
    except Exception as e:
        _logger.error(f"Error in create_today_user_summary: {e}", exc_info=True)
