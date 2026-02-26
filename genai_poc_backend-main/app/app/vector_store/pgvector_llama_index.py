import logging
from typing import List
from datetime import datetime
from llama_index.core.schema import Document
from llama_index.core.vector_stores.types import MetadataFilters
from llama_index.core import VectorStoreIndex, StorageContext
from llama_index.vector_stores.postgres import PGVectorStore
from llama_index.core.vector_stores import MetadataFilter, MetadataFilters, VectorStoreQuery
from app.core.config import settings
from app.utils.page_summary import get_page_summary
from llama_index.embeddings.langchain import LangchainEmbedding
from llama_index.core.schema import Document
from llama_index.core import Settings as llama_settings
from llama_index.core.postprocessor import SimilarityPostprocessor

llama_settings.llm = None

_logger = logging.getLogger(__name__)


class MyDocument(Document):
    def get_doc_id(self):
        # Return the unique ID from metadata, or fallback to something else
        return self.metadata.get("id") or id(self)

class VectorStorePostgresVector:
    """
    Handles interaction with a PostgreSQL-backed vector store (PGVector)
    using LlamaIndex's PGVectorStore integration.
    """

    def __init__(self, embeddings: LangchainEmbedding):
        self.collection_name = "llama_index_documents"
        self.connection_string = settings.VECTOR_CONNECTION_STRING
        self.schema_name = "public"
        self.embed_dim = 384
        self.embeddings = embeddings

        sync_conn = self.connection_string.replace("+asyncpg", "")
        async_conn = (
            self.connection_string
            if "+asyncpg" in self.connection_string
            else self.connection_string.replace("postgresql://", "postgresql+asyncpg://")
        )

        self.vector_store = PGVectorStore.from_params(
            connection_string=sync_conn,
            async_connection_string=async_conn,
            table_name=self.collection_name,
            embed_dim=384,
            hybrid_search=True,
            text_search_config="english",
            schema_name=self.schema_name,
            perform_setup=True,
        )
        self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
        self.index = VectorStoreIndex.from_vector_store(self.vector_store,embed_model=self.embeddings) 
        # self.index = None  # Initialize index as None, will be created on first use
    def get_summary(self,doc_list):
            try:
                string_docs = ','.join(doc.page_content for doc in doc_list)
                return get_page_summary(string_docs)
            except Exception as e:
                _logger.info(f'error while getting summary:{e}')
                return ''

    def store_docs_to_collection(
        self,
        docs: List[Document],
        document_id: str,
        document_path: str,
        module:int,
        user_ids: List[str],
        company_id: int,
        document_access_type: int,
    ) -> bool:
        """
        Stores documents into the PGVector collection with associated metadata.
        """
        try:
            _logger.info("Storing documents to collection")
            new_docs = []
            for i,doc in enumerate(docs):
                doc_list = []
                if i > 0:
                    doc_list.append(docs[i - 1])
                doc_list.append(doc)
                if i < len(docs) - 1:
                    doc_list.append(docs[i + 1])
                summary = self.get_summary(doc_list)
                inner_metadata = {
                    'id': document_id,
                    'source': document_path,
                    'upload_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'user_ids': list(map(str, user_ids)),
                    'company_id': company_id,
                    'document_access_type': document_access_type,
                    'module' : module,
                    'summary':summary
                }
                for k, v in doc.metadata.items():
                    if k in ['id', 'page', 'source', 'page_number', 'row', 'upload_date','user_ids', 'company_id', 'document_access_type']:
                        if v is None:
                            inner_metadata[k] = ""
                        else:
                            if k == 'page_number':
                                k = 'page'
                                v = int(v) - 1
                            if k == 'source':
                                if v != document_path:
                                    v = document_path
                                v = v.strip()
                            inner_metadata[k] = str(v)
                new_doc = MyDocument(text=doc.page_content, metadata=inner_metadata, doc_id=str(document_id))
                new_docs.append(new_doc)

            self.index = VectorStoreIndex.from_documents(
                new_docs,
                storage_context=self.storage_context,
                embed_model=self.embeddings,
            )
            _logger.info("Successfully stored documents into vector store.")
            return True
        except Exception as e:
            _logger.error("Exception in store_docs_to_collection: %s", e)
            raise
    def update_user_ids_by_company(self, module:int, company_id: int, new_user_ids: List[str], doc_id: int):
        try:
            filters = MetadataFilters(
                filters=[
                    MetadataFilter(key="id", value=doc_id),  # Use "id" as in your metadata
                    MetadataFilter(key="company_id", value=company_id),
                    MetadataFilter(key="module",value=module)
                ],
                condition="and",
            )
            query = VectorStoreQuery(
                query_embedding=None,
                similarity_top_k=100,
                filters=filters
            )
            new_user_ids = list(map(str, new_user_ids))
            results = self.vector_store.query(query)
            for node in results.nodes:
                self.vector_store.delete(node.ref_doc_id)
                node.metadata['user_ids'] = new_user_ids
                doc = Document(text=node.text, metadata=node.metadata, id_=node.id_)
                self.index.update_ref_doc(doc)
            _logger.info("Updated user_ids for doc_id=%s and company_id=%s", doc_id, company_id)
            return True
        except Exception as e:
            _logger.error("Exception in update_user_ids_by_company: %s", e)
            return False


    def delete_document_from_collection(self, module:int, document_id: str,company_id:int) -> bool:
        """
        Deletes a document from the PGVector collection by document ID.
        """
        try:
            filters = MetadataFilters(
                filters=[
                    MetadataFilter(key="id", value=document_id),
                    MetadataFilter(key="company_id", value=company_id),
                    MetadataFilter(key="module",value=module)
                ],
                condition="and",
            )
            query = VectorStoreQuery(
            query_embedding=None,  # Not needed for metadata-only filter
            similarity_top_k=10000000,  # Arbitrary large number
            filters=filters
            )
            results = self.vector_store.query(query)
            for node in results.nodes:
                self.vector_store.delete(node.ref_doc_id)
            _logger.info("Deleted document from collection: %s", document_id)
            return True
        except Exception as e:
            _logger.error("Exception in delete_document_from_collection: %s", e)
            return False

    def get_similar_docs(self, query: str, user_id: str, company_id: int, k: int = 5) -> List[Document]:
        """
        Perform similarity search for a given query, filtered by metadata.
        """
        try:
            _logger.info("Performing similarity search for query: %s", query)
            metadata_filters = MetadataFilters(
                        filters=[
                            MetadataFilter(key="document_access_type", value=2),
                            MetadataFilters(
                                filters=[
                                    MetadataFilter(key="document_access_type", value=1),
                                    MetadataFilter(key="company_id", value=company_id),
                                ],
                                condition="and",
                            ),
                            MetadataFilters(
                                filters=[
                                    MetadataFilter(key="document_access_type", value=0),
                                    MetadataFilter(key="user_ids", value=user_id, operator="contains")

                                ],
                                condition="and",
                            ),
                        ],
                        condition="or",
                    )
            if self.index is None:
                self.index = VectorStoreIndex.from_vector_store(self.vector_store,embed_model=self.embeddings) 

            query_engine = self.index.as_query_engine(
                filters=metadata_filters,
                similarity_top_k=k,
                node_postprocessors=[SimilarityPostprocessor(similarity_cutoff=0.1)]
            )
            response = query_engine.query(query)
            _logger.info("Found %d similar documents.", len(response.source_nodes))
            return [node.node for node in response.source_nodes]
        except Exception as e:
            import traceback
            traceback.print_exc()
            _logger.error("Exception in get_similar_docs: %s", e)
            return []
