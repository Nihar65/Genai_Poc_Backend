import logging
import re
import json
import string

from fastapi.encoders import jsonable_encoder
from sqlalchemy import text
from datetime import date, datetime, timedelta
import json
from sqlalchemy.orm import Session
from app.db.base import Base
from app.utils.redis_services import redis_client
from app.vector_store.pgvector_llama_index import VectorStorePostgresVector
from app.embeddings.embedding import huggingface_embeddings
# from app.models.user import Users,Company,UserTypesMaster, QnA, FAQ
from app.models.chat import ChatData, Chat
from app.models.faq import FAQ
from app.models.user import Users, UserTypes
from app.models.company import Company
from app.models.ticket import Tickets
from app.models.ticket import Categories
from app.utils.doc_summary import merge_summary
from app.core.agent_pool_config import agent_settings
from app.utils.llm_instance import get_instance_answer
from app.utils.chat_services import chat_obj
from app.core.security import authentication
from app.schemas.user import Login
from app.crud.user import user_crud


_logger = logging.getLogger(__name__)

class CRUDQna:

    def __init__(self):
        self.stop_words =  {
            "a", "an", "the", "is", "are", "can", "please", "to", "of", "for", "on", "in", "and", "or", "i"
             "you", "we", "our", "your"
        }

    def all_chat_history(self, user_id: str, company_id: str, db, all_chat=True) -> list:
        history_query = (
                db.query(ChatData)
                .filter(ChatData.user_id == user_id, ChatData.company_id == company_id)
                .order_by(ChatData.createdon.asc())
            )

        if not all_chat:
            today = datetime.utcnow().date()  
            start_of_today = datetime.combine(today, datetime.min.time())
            start_of_tomorrow = start_of_today + timedelta(days=1)

            history_query = history_query.filter(
                ChatData.modifiedon >= start_of_today,
                ChatData.modifiedon < start_of_tomorrow
            )

        history_db = history_query.all()
        
        history = []
        for row in history_db:
            history.extend([
                {"role": "user", "content": row.question},
                {"role": "assistant", "content": row.answer}
            ])
        return history

    def get_user_chat_history(self, user_id: str, company_id: str, db,chat_id) -> list:
        """
        Retrieve the user's recent chat history.
        First attempts to get it from Redis cache (today's key),
        then falls back to the DB if not found.
        """
        # today_str = date.today().isoformat()
        # yesterday_str = (date.today() - timedelta(days=1)).isoformat()
        # redis_key_today = f"chat_history:{user_id}:{chat_id}"
        # # redis_key_yesterday = f"chat_history:{user_id}:{company_id}:{yesterday_str}"

        history = []

        # try:
        #     past_data = redis_client.get(redis_key_today)
        #     if past_data:
        #         history = json.loads(past_data)
        #         value=redis_client.get("goose_ai_extra_config").get("greeting_history_count", 8)
        #         return history[-(int(value)):] if len(history) >= int(value) else history
        #     _logger.info(f"Redis key not found for today's chat: {redis_key_today}")
        #     # redis_client.delete(redis_key_yesterday)
        # except Exception as e:
        #     _logger.warning(f"Redis error while fetching history for {redis_key_today}: {e}")

        # Fallback: Fetch from DB
        try:
            # QnA = Base.classes.goose_chat_data
            history_db = (
                db.query(ChatData)
                .filter(ChatData.chat_id == chat_id)
                .order_by(ChatData.created_at.desc())
                .limit(5)
                .all()
            )
            reverse_history_db = history_db[::-1]  # Reverse to chronological order
            for row in reverse_history_db:
                history.extend([
                    {"role": "user", "content": row.question},
                    {"role": "assistant", "content": row.answer}
                ])

            # try:
            #     redis_client.set(redis_key_today, json.dumps(history))
            #     _logger.info(f"Stored chat history to Redis: {redis_key_today}")
            # except Exception as e:
            #     _logger.warning(f"Redis write failed for key {redis_key_today}: {e}")

        except Exception as e:
            _logger.error(f"Database error fetching chat history for user {user_id}: {e}")
        return history

    def store_user_qa(self, db : Session, user_id: str, company_id: str,query:int, chat_id:int, answer: str,is_ticket : bool, history: list, created_at) -> None:
        """
        Store the new question-answer pair to Redis by appending to existing history.
        """
        today = date.today().isoformat()
        redis_key = f"chat_history:{user_id}:{company_id}:{today}"
        history.extend([
            {"role": "user", "content": query},
            {"role": "assistant", "content": answer}
        ])
        try:
            redis_client.set(redis_key, json.dumps(history))
            _logger.info(f"Appended new Q&A to Redis for user {user_id}, company {company_id}")
        except Exception as e:
            _logger.warning(f"Failed to store Q&A in Redis for key {redis_key}: {e}")

        try:
            print("id.........",chat_id)
            new_entry = ChatData(question=query,chat_id=chat_id, answer=answer,is_ticket = is_ticket, created_at = created_at)
            print("New Entry----------------",new_entry)
            db.add(new_entry)
            db.commit()
            print("new entry.........",new_entry.__dict__)
            _logger.info(f"Stored Q&A in DB for user {user_id}, company {company_id}, entry_id={new_entry.id}")
            db.refresh(new_entry)
            return{
                "success" : True,
                "msg" : "Chat stored successfully",
                "data" :{
                    "id" : new_entry.id,
                    "created_at" : new_entry.created_at
                }
            }
        except Exception as e:
            db.rollback()
            _logger.error(f"Failed to store Q&A in DB for user {user_id}, company {company_id}: {e}")
        finally:
            db.close()

    def get_llm_provider_data(self, db: Session, instance_id):
        """
        Retrieve LLM configuration by instance ID.
        Checks Redis first, then DB with joins across model and provider tables.
        """
        redis_key = f"llm_provider:{instance_id}"
        try:
            instance_redis_data = redis_client.get(redis_key)
            if instance_redis_data:
                _logger.debug(f"LLM config loaded from Redis for instance_id {instance_id}")
                return json.loads(instance_redis_data)
        except Exception as e:
            _logger.warning(f"Redis error fetching LLM config for {redis_key}: {e}")

        # Fallback to DB
        try:
            LLMInstance = Base.classes.llm_instances
            LLMModel = Base.classes.llm_provider_models
            LLMProvider = Base.classes.llm_providers

            rows = (
                db.query(LLMInstance, LLMModel, LLMProvider)
                .join(LLMModel, LLMInstance.llm_model_id == LLMModel.id)
                .join(LLMProvider, LLMModel.llm_provider_id == LLMProvider.id)
                .all()
            )

            result = None
            for instance_row, model_row, provider_row in rows:
                key = f"llm_provider:{instance_row.id}"
                config = {
                    "llm_model_id": instance_row.llm_model_id,
                    "prompt": instance_row.prompt,
                    "temperature": instance_row.temperature,
                    "max_tokens": instance_row.max_tokens,
                    "model_name": model_row.model_name,
                    "provider_name": provider_row.name
                }

                try:
                    redis_client.set(key, json.dumps(config))
                    _logger.info(f"Stored LLM config in Redis for key {key}")
                except Exception as e:
                    _logger.warning(f"Redis set failed for key {key}: {e}")
                if instance_row.id == instance_id:
                    result = config
                    
            return result

        except Exception as e:
            _logger.error(f"Error fetching LLM config from DB: {e}")

        return None

    async def detect_intent(self, params) -> list:
        answer, _ = get_instance_answer(
            pool_instance = agent_settings.MOTHER_LLM.get('pool_handler'),
            llm_config={"system_prompt_template":agent_settings.MOTHER_LLM.get('prompt'), 'temperature': agent_settings.MOTHER_LLM.get('temperature', 0.0)},
            similar_docs="",
            history = [],
            params=params
        )
        try:
            parsed = json.loads(answer)
            if isinstance(parsed, dict):
                return parsed
            else:
                _logger.warning("Intent response is not a dict")
                return {"doc": params.get("query")}  # fallback
        except Exception as e:
            _logger.warning(f"Failed to parse intent JSON: {e}")
            return {"doc": params.get("query")}  # fallback
        
    def _process_doc_response(self, similar_docs) -> list:
        """Process similar docs into response format"""
        result = []
        seen = set()
        
        for i in similar_docs:
            url = i.metadata.get("source")
            name = url.split("/")[-1] if url else "Unknown"
            key = (url, name)

            if key not in seen:
                seen.add(key)
                result.append({
                    "doc_link": url,
                    "doc_name": name,
                })
        return result

    # async def _get_doc_answer(self, current_user, params, history) -> dict:
    #     """Helper to get document answer for combined queries"""
    #     collection_name = f'vector_db_company_id_{current_user.company_id}'
    #     vector_store = VectorStorePostgresVector(collection_name, huggingface_embeddings)
    #     similar_docs = vector_store.get_similar_docs(query=params.query, user_id=current_user.id, k=redis_client.get("goose_ai_extra_config").get("k_rag_search", 5))

    #     answer, cb = await self.get_instance_answer(
    #         pool_instance = agent_settings.RAG_AGENT.get('pool_handler'),
    #         llm_config={'system_prompt_template': agent_settings.RAG_AGENT.get('prompt'),' temperature': agent_settings.RAG_AGENT.get('temperature', 0.0)}, 
    #         similar_docs=similar_docs, 
    #         history=history, 
    #         params=params
    #     )
        
    #     return {
    #         "answer": answer,
    #         "docs_details": self._process_doc_response(similar_docs)
    #     }

    async def _handle_doc_query(self, db: Session, current_user, params, history) -> dict:
        """Handle document-only queries""" 
        prompt = '''
        You are an AI assistant working in a Retrieval-Augmented Generation (RAG) system. Your job is to answer user questions strictly using the provided documents. Follow these rules:
        1. Only use facts and phrases found in the given documents. Do NOT add or infer anything not explicitly mentioned.
        2. Prefer content from documents with the most recent metadata date if available.
        3. Keep responses short, clear, and directly focused on the question.
        4. Do NOT guess or fill in gaps. If the information isn't available, respond: "Sorry, I don't have that information available at the moment."
        5. Do NOT mention the documents or explain how the answer was found.
        6. Maintain a friendly and supportive tone.
        7. Include 3 relevant follow-up questions based strictly on the content.
        8. LOTO means Lockout-Tagout — do not confuse it with anything else (e.g. lottery).
        9. Respond based on document content only, do not make any assumption based on your prior knowledge.
        10. Don't create follow-up questions if the answer is "Sorry, I don't have that information available at the moment."
        11. Create follow-up questions only if they are necessary, based on the answer and the user query.
        12. The output MUST always be valid JSON only — no extra explanations or text outside the JSON.
        13. The output MUST always be parsable using `json.loads()` in Python without errors.

        Input:
        {docs}

        Output:
        Respond EXACTLY in this format:
        {{
        "answer": "<write your grounded answer here. Use \\n for line breaks if needed>","suggested_questions": ["question 1", "question 2", "question 3"]
        }}
        '''
        vector_store = VectorStorePostgresVector(huggingface_embeddings)
        similar_docs = vector_store.get_similar_docs(query=params.get("query"), user_id=current_user.id, company_id = current_user.company_id,k=redis_client.get("goose_ai_extra_config").get("k_rag_search", 5))

        if not similar_docs:
            _logger.error(f'doc not found for query {params.get("query")}')
            return {
            "success": True,
            "data": {
                "answer": "Sorry, I don't have that information available at the moment." ,
                "docs_details": [],
                "quick_replies":[]
            }
        }
        # Get answer from documents
        answer, cb = get_instance_answer(
            pool_instance = agent_settings.RAG_AGENT.get('pool_handler'),
            # llm_config={'system_prompt_template': agent_settings.RAG_AGENT.get('prompt'), 'temperature': agent_settings.RAG_AGENT.get('temperature', 0.0)}, 
            llm_config={'system_prompt_template': prompt, 'temperature': agent_settings.RAG_AGENT.get('temperature', 0.0)}, 
            similar_docs=similar_docs, 
            history=history, 
            params=params
        )
        match = re.search(r'(\{.*\})', answer, re.DOTALL)
        if match:
            answer = match.group(1)
        # match = re.search(r'(\{.*\})', answer, re.DOTALL)
        # if match:
        #     json_str = match.group(1)
        #     answer = json_str.replace('\n', '\\n').replace('"', '\\"')
        try:
            final_answer = json.loads(answer, strict=False)
        except Exception as e:
            final_answer = answer
            result = self._process_doc_response(similar_docs)
            return {
                "success": True,
                "data": {
                    "answer": final_answer,
                    "docs_details": result,
                    "quick_replies": [] 
                }
            }
        # Process and return response
        result = self._process_doc_response(similar_docs)
        return {
            "success": True,
            "data": {
                "answer": final_answer["answer"],
                "docs_details": result,
                "quick_replies": final_answer["suggested_questions"] if final_answer.get("suggested_questions") else [] 
            }
        }
        # return {
        #         "success": True,
        #         "msg": "Question Answered.",
        #         "data":{
        #             "answer": final_answer["answer"],
        #             "type": "text",
        #             "user_id": current_user.id,
        #             "docs_details": result,
        #             "group_id": params.get("group_id"),
        #         "quick_replies": final_answer["suggested_questions"] if final_answer.get("suggested_questions") else [] 
        #     }}

    async def ticket_qna(self, db: Session, current_user, params) -> dict:
        """
        Handles ticket Q&A by querying the vector store and generating a response using LLM.
        """
        # try:
        _logger.info("Ticket Q&A: company_id: %s" % (current_user.company_id))
        if not params.get("query") or not current_user.id:
            return {"success": False, "msg": "Invalid parameters", "data": None}
        query_llm_config = {
            'system_prompt_template': agent_settings.SQL_GENERATOR.get('prompt'),
            'temperature': agent_settings.SQL_GENERATOR.get('temperature', 0.0)
        }
        responce, sql_query = await self.sql_generator_executor(db, params,query_llm_config)
        responce_llm_config = {
            'system_prompt_template':agent_settings.SQL_NL_GENERATOR.get('prompt'),
            'temperature': agent_settings.SQL_NL_GENERATOR.get('temperature', 0.0)
        }
        print("Sql Query Return ------->",responce)
        params["sql_query"] = sql_query
        answer, cb = get_instance_answer(agent_settings.SQL_NL_GENERATOR.get('pool_handler'),responce_llm_config, responce, [], params)
        return {"success": True, "msg": "Query processed successfully", "data": answer}
        # except Exception as e:
        #     _logger.error("Exception in Ticket Q&A: %s" % e)
        #     return {"success": False, "msg": str(e), "data": None}
        
    async def sql_generator_executor(self, db: Session, params, query_llm_config, counter=0, last_error=None):
        _logger.info('into SQL generator')
        if counter <= int(redis_client.get("goose_ai_extra_config").get("max_tries", 3)):
            # Update the prompt with error information if this is a retry
            if counter > 0 and last_error:
                if 'system_prompt_template' not in query_llm_config:
                    query_llm_config['system_prompt_template'] = ''
                
                error_context = (
                    "\n\n--- ERROR CONTEXT ---\n"
                    f"Previous query failed with error: {last_error}\n"
                    "Please correct the SQL query considering this error."
                )
                
                query_llm_config = {
                    **query_llm_config,
                    'system_prompt_template': query_llm_config['system_prompt_template'] + error_context
                }
            # Generate the SQL query
            # db_query, cb = get_instance_answer(agent_settings.SQL_GENERATOR.get('pool_handler'),query_llm_config, '', [], params)
            try:
                params["date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                db_query, cb = get_instance_answer(
                    agent_settings.SQL_GENERATOR.get('pool_handler'),
                    query_llm_config, '', [], params
                )
                print("Database Query --------------", db_query)
                db_query_cleaned = re.sub(r"```sql\s*|\s*```", "", db_query.strip())
                print("Database Query cleaned --------------", db_query_cleaned)
                _logger.info(f'Generated SQL query: {db_query_cleaned}')
                query = text(db_query_cleaned)
                if 'INSERT' in str(query):
                    # insert_stmt = my_table.insert().values(column1='value1', column2='value2')
                    # result = db.execute(insert_stmt)
                    result = db.execute(query)
                    db.commit()
                    if 'Users' in str(query):
                        row = db.query(Users).order_by(Users.id.desc()).first()
                    else:
                        row = db.query(Tickets).order_by(Tickets.id.desc()).first()
                    
                    return jsonable_encoder(row), query
                result = db.execute(query)
                result = result.all()
                _logger.info("result of query: %s", result)
                return result, query
                # else:
                #     _logger.error(f'Query generation failed on attempt {counter + 1}: {db_query}')
                #     if counter < 2:
                #         return await self.sql_generator_executor(
                #             db, 
                #             params, 
                #             query_llm_config, 
                #             counter + 1, 
                #             last_error="Query generation did not match expected pattern"
                #         )
                #     else:
                #         _logger.error("Query generation failed after 3 attempts.")
                #         raise ValueError("Query generation failed after 3 attempts.")
            except Exception as e:
                _logger.error(f'Query execution attempt {counter + 1} failed: {str(e)}')
                return await self.sql_generator_executor(
                    db, 
                    params, 
                    query_llm_config, 
                    counter + 1, 
                    last_error=str(e)
                )

        # Max retries exceeded
        _logger.error(f'Max retries (3) exceeded for query generation')
        raise ValueError(
            "Could not generate a valid SQL query after 3 attempts. "
            f"Last error: {last_error}"
        )
    
    async def handle_user(self, db: Session, params):
        if params.get('logged_in') == 1:
            if params.get('email'):
                login_params = Login(email = params.get('email'))
                response = user_crud.LoginUser(db, login_params)
                return {
                    "success":True,
                    "msg":'user logged in success fully',
                    "data":response
                }
            return {
                'success':False,
                'msg':'user needs to be looged in',
                'data': 'please provide your email'
            }
            # return {
            #         "success": True,
            #         "msg": "Existing response",
            #         "data": 
            #             response
            #         }
        elif params.get('logged_in') == 2:
            print("Prompt for user --------> ",agent_settings.USER_INSERT_AGENT.get('prompt'))
            query_llm_config = {
                'system_prompt_template': agent_settings.USER_INSERT_AGENT.get('prompt'),
                'temperature': agent_settings.USER_INSERT_AGENT.get('temperature', 0.0)
            }
            response = await self.sql_generator_executor(db, params,query_llm_config)
            
            return {"success": True, "msg": "Query processed successfully", "data": response}

    async def get_last_quetion(self, db:Session, chat_id):
        try:
            history_db = (
                db.query(ChatData)
                .filter(ChatData.chat_id == chat_id, ChatData.is_ticket == True)
                .order_by(ChatData.id.desc())
                .limit(1).first()
            )
            print("Last question ----->",history_db.answer)
            return history_db.answer
        except Exception as e:
            _logger.exception("Error occurred in ask_qna")
            return {"success": False, "msg": str(e), "data": None}
        
    async def context(self, db : Session, query,chat_id, current_user, history, last_question = None):
        try:
            query_llm_config = {
                "Agent" : "context",
                'system_prompt_template': agent_settings.CONTEXT_MANAGER.get('prompt'),
                'temperature': agent_settings.CONTEXT_MANAGER.get('temperature', 0.0)
            }
            user_id = current_user.id

            session_key = f"create_ticket_session:{user_id}_{chat_id}"

            session = redis_client.get(session_key)
            if session:
                session = json.loads(session)
            else:
                return {
                    "success":False,
                    "msg" : "No current data found"
                }
            params = {
                "query" :query,
                "last_question":last_question,
                "fields" : session
            }
            check, cb = get_instance_answer(agent_settings.CONTEXT_MANAGER.get('pool_handler'), query_llm_config, '', [], params)
    
            answer = check.strip()
 
            if answer.startswith("```"):
                answer = re.sub(r'^```(?:json|JSON)?\s*\n?', '', answer)
                answer = re.sub(r'\n?```\s*$', '', answer)
                answer = answer.strip()
            verify_state = json.loads(answer, strict=False)
            return verify_state

        except Exception as e:
            _logger.error("Exception in Create Ticket Q&A: %s" % e)
            return {"success": False, "msg": str(e), "data": None}

    async def create_ticket(self, db: Session, query,chat_id, current_user, last_question = None, created_at = None):
    
        user_id = current_user.id

        session_key = f"create_ticket_session:{user_id}_{chat_id}"

        session = redis_client.get(session_key)
        if session:
            session = json.loads(session)
            print("Session Exist ------------",session)
        else:
            session = {
                "category": None,
                "issue_description": None,
                "needed_by_date": None,
                "priority": None,
            }
            redis_client.set(session_key, json.dumps(session))  
        
        categories = db.query(Categories).all()
        categories_list = [cat.category for cat in categories]
    
        params = {
            "query": query,
            "fields": session,
            "categories" : categories_list,
            "last_question" : last_question,
            "todays_date" : created_at
        }

        query_llm_config = {
                'Agent' : "create_ticket",
                'system_prompt_template': agent_settings.CREATE_TICKET.get('prompt'),
                'temperature': agent_settings.CREATE_TICKET.get('temperature', 0.0)
        }
        
        response, cb = get_instance_answer(agent_settings.CREATE_TICKET.get('pool_handler'), query_llm_config, '', [], params)
        answer = response.strip()
 
        if answer.startswith("```"):
            answer = re.sub(r'^```(?:json|JSON)?\s*\n?', '', answer)
            answer = re.sub(r'\n?```\s*$', '', answer)
            answer = answer.strip()
        updated_state = json.loads(answer, strict=False)
        print("Updated State ----------\n",updated_state)

        # # Update redis state
        redis_client.set(session_key, json.dumps(updated_state))


        if updated_state["status"].lower() == "discard":
            redis_client.delete(session_key)
            return  {
                "answer" : "Sure, the ticket creation has been cancelled."
            }
        # history = self.get_user_chat_history(current_user.id, current_user.company_id, db)
        # print("History ---------",history)
        if updated_state["confirmation"] == "yes":
            print("User Confirms -----------------",query)
            session = redis_client.get(session_key)
            session = json.loads(session)

            sql_query_llm_config = {
                'system_prompt_template': agent_settings.SQL_GENERATOR.get('prompt'),
                'temperature': agent_settings.SQL_GENERATOR.get('temperature', 0.0)
            }
            print("Current USer ---------------",current_user.id)
            sql_inputs = {
                "user_id" : current_user.id,
                "fields" : session,
                "query" : "You must give the sql query to create a ticket"
            }
            sql_response, sql_query = await self.sql_generator_executor(db, sql_inputs, sql_query_llm_config)
            print("SQL Response -----------------------",sql_response)

            redis_client.delete(session_key)

            sql_nl_llm_config = {
                'system_prompt_template':agent_settings.SQL_NL_GENERATOR.get('prompt'),
                'temperature': agent_settings.SQL_NL_GENERATOR.get('temperature', 0.0)
            }
            
            nl_params = {
                "query" : "Give the details about the sql query inserted data",
                "sql_query" : sql_query
            }

            answer, cb = get_instance_answer(agent_settings.SQL_NL_GENERATOR.get('pool_handler'),sql_nl_llm_config, sql_response, [], nl_params)
            if updated_state["message"] != '':
                chat_stored = self.store_user_qa(db,current_user.id, current_user.company_id, query,chat_id, updated_state["message"], True, [],created_at)
            else:
                chat_stored = self.store_user_qa(db,current_user.id, current_user.company_id,query,chat_id, answer,True, [], created_at)
            print("SQL NL Response ---------------------",answer)
            return  {
                "status" : updated_state["status"],
                "confirmation" : updated_state["confirmation"],
                "message" : answer
            }, chat_stored
        if updated_state["answer"] != '':
            chat_stored = self.store_user_qa(db,current_user.id, current_user.company_id, query, chat_id, updated_state["answer"],True, [], created_at)
        else:       
            chat_stored = self.store_user_qa(db,current_user.id, current_user.company_id, query,chat_id, updated_state["message"],True, [], created_at)
        return updated_state, chat_stored

        
    async def ask_qna(self, db: Session, params) -> dict:
        try:
            if not params.query:
                return {"success": False, "msg": "Query parameter is not provided", "data": None}
            if params.chat_id is None:
                new_chat=  await self.create_new_chat(db, params)   
            chat_id= params.chat_id if params.chat_id is not None else new_chat["data"]["chat_id"]
            print("Chat ID ----------",chat_id)
            if params.logged_in == 1 or params.logged_in == 2:
                session_key = None
                current_user = None
            else:
                if not params.email:
                    return {"success": False, "msg": "Email is required for logged-in users", "data": None}            
                current_user = db.query(Users).filter(Users.email == params.email).first()
                session_key = f"create_ticket_session:{current_user.id}_{chat_id}"
                print("Session Key----------------------",session_key)
                if not current_user:
                    return {"success": False, "msg": f"User not found with email {params.email}", "data": None}

            params = jsonable_encoder(params)
            created_at = params.get("created_at") if "created_at" in params else None
            print("Created At ----------------",created_at)
            if session_key != None and redis_client.exists(session_key):
                last_question = await self.get_last_quetion(db, params.get("chat_id"))
                history = self.get_user_chat_history(current_user.id, current_user.company_id, db, params.get("chat_id"))
                context_response = await self.context(db, params.get("query"),chat_id , current_user, history, last_question)
                print("Context Response -------------", context_response)
                # print("History ---------",history)
                if context_response["action"] == 'continue':
                    if "confirm_message" in context_response and context_response["confirm_message"] == 'yes':
                        confirmation_message = f"Great! Let's continue creating the ongoing ticket from where we stopped <br><br>  {last_question}"
                        chat_stored = self.store_user_qa(db,current_user.id, current_user.company_id,params.get("query"),chat_id, confirmation_message,False, history, created_at)
                        return{
                        "success":True,
                        "msg" : "User confirmed to go on",
                        "data" :{ 
                            "answer": confirmation_message,
                            # "chat_data":chat_stored["data"]
                        }
                    }
                    create_response, chat_data = await self.create_ticket(db, params.get("query"), chat_id, current_user, last_question, created_at)
                    print("Chat Data ---------------",chat_data)
                elif context_response["action"] == 'exit':
                    redis_client.delete(session_key)
                    exit_message = "Okay! I'm here to assist you further if you have any more questions or need additional help."
                    print("paramsssss",params)
                    chat_stored = self.store_user_qa(db,current_user.id, current_user.company_id,params.get("query"),chat_id, exit_message,False, history, created_at)
                    return{
                        "success":True,
                        "msg" : "Ticket creation flow stopped",
                        "data" : {
                            "answer":exit_message,
                            # "chat_data" : chat_stored
                        }
                    }
                else:
                    confirmation_message = f"It looks like you asked something unrelated to ticket creation. Do you want to continue creating the ticket?"
                    chat_stored = self.store_user_qa(db,current_user.id, current_user.company_id,params.get("query"),chat_id, confirmation_message, False,  history, created_at)
                    return {
                    "success": True,
                    "msg": "Confirmation message sent to user",
                    "data" :{
                        "answer" : confirmation_message,
                        
                        # "chat_data" : chat_stored
                    }
                    
                    }
                # create_response["chat_data"] = chat_stored
                return {
                "success": True,
                "msg": "Create ticket response",
                "data" : create_response,
                "chat_detail": {"chat_id": chat_id if params.get("chat_id") is None else params.get("chat_id"),
                    "chat_name": new_chat["data"]["chat_name"] if params.get("chat_id") is None else None}
                #  "data" : context_response
                 }
            intents = await self.detect_intent(params)
            # return {"success":True, "msg":"Intent detected successfully", "data":intents}
            _logger.info(f"Detected intents: {intents}")
                        
            intents = {k:v for k, v in intents.items() if v}
            _logger.info(f"Detected intents: {intents}")

            query = params.get("query")
            # text = query.translate(str.maketrans('', '', string.punctuation))
            # tokens = text.strip().lower().split()
            # tokens = [t for t in tokens if t not in self.stop_words]
            # normalized_query = "".join(tokens)
            # key_exists = redis_client.exists(normalized_query)
            # print("Normalized Query ------->",normalized_query)
            # if key_exists:
            #     answer = redis_client.get(normalized_query)       
            #     _logger.info(f"Cache hit for query: '{normalized_query}'")
            #     return {
            #         "success": True,
            #         "msg": "Existing response",
            #         "data": {
            #             "answer": answer,
            #             "type": "text",
            #             "docs_details": [],
            #             "group_id": params.get("group_id"),
            #             "quick_replies": [],
            #             "chat_detail": {"chat_id": chat_id,
            #         "chat_name": new_chat["data"]["chat_name"] if params.get("chat_id") is None else None}
            #         }}

            history = []

            # if ("chitchat" in intents) and len(intents)==1:
            #     return {
            #         "success": True,
            #         "msg": "Chitchat response",
            #         "data":{
            #             "answer":intents["chitchat"],
            #             "type": "text",
            #             "user_id": current_user.id,
            #             "docs_details": [],
            #             "group_id": params.get("group_id"),
            #         "quick_replies": []
            #     }}
            combined_answer = ""
            docs_details = []
            quick_replies_rag = []
            if 'create' in intents:
                combined_answer +=  f'{intents["create"]}' + "\n\n"
                response, chat_data = await self.create_ticket(db, query,chat_id, current_user, created_at = created_at)                
                return {
                "success": True,
                "msg": "Create ticket intent got detected properly",
                 "data" : response,
                 "chat_detail": {
                    "chat_id": chat_id,
                    "chat_name": new_chat["data"]["chat_name"] if params.get("chat_id") is None else None
                    }
                 }

            if 'chitchat' in intents:
                combined_answer +=  f'{intents["chitchat"]}' + "\n\n"
                
            if "doc" in intents:
                if params.get('logged_in') != 0:
                    params["query"] = f"User Input : Name = {params.get("name")} and email = {params.get("email")} and other values should be 1 with password in string other two in integer"
                    current_user = await self.handle_user(db, params)
                    return current_user
                params["query"] = intents["doc"]
                print("Params before RAG ----------->",params)
                history = self.get_user_chat_history(current_user.id, current_user.company_id, db, chat_id)
                print("History ---------",history)
                doc = await self._handle_doc_query(db, current_user, params, history)
                combined_answer += f'responce from RAG :{doc["data"]["answer"]}' + "\n\n"
                docs_details = doc["data"]["docs_details"]
                quick_replies_rag = doc["data"]["quick_replies"]
                
            if "tickets" in intents:
                if params.get('logged_in') != 0:
                    params["query"] = f"User Input : Name = {params.get("name")} and email = {params.get("email")}"
                    current_user = await self.handle_user(db, params)
                    return current_user
                print("Ticket Intent ---------->", intents)
                params["query"] = intents["tickets"]
                params['user_id'] = current_user.id
                params["fields"] = None
                print("Before Ticket params ----------->",params)
                ticket = await self.ticket_qna(db, current_user, params)
                if ticket.get("success"):
                    combined_answer += f'Ticket agent Responce :{ticket["data"]}' + "\n\n"
                # combined_answer += 'Currently ticket QNA is not supported'+ "\n\n"
                # combined_answer += "ticket: I'm currently not equipped to query my own database, but I'm working on learning this skill and will be able to do it soon!"
            rephrase_prompt = """
            You are a response generator and assistant designer. You are directly interacting with end users. So your answers should be user friendly.
            your personality is gental polite and formal
            I am providing you combined answer from different different agents bellow.
            combined answer from agents: {docs}
            Your task:
            1. You have to rephrase the combined answer with better task response.
            2. Ensure the merged output is meaningful, respectful in tone, and maintains the integrity and intent of each original answer.
            3. The final response should be clear, polite, and well-structured, avoiding repetition or contradiction.
            4. After that, generate a list of 2 to 3 follow-up or suggested questions a user might naturally ask next, based strictly on the merged answer content and make sure size of follow-up questions should be 3 to 10 words.
            5. If answer is like fallback(don't have any regarding data or answer)
            6. answer should be in json  
            7. suggested_questions should be in list strickly  
            8. Don't make any assumption or give answer based on your prior knowledge, just give answer based on the merged answer content.
            9. If you don't have any follow up questions then just return empty list.
            10. Don't answer anything just rephrase the combined answer.
            11. IF you don't have proper combined answer then, their shouldn't be any follow up questions.
            12. Don't create follow up question based on user query, generate it based on combined answer. Hence, if combined answer is like "I don't have any information regarding this" then don't generate follow up questions.
            13. Please ignore this type of text for rephrase .. responce from RAG and chitchat message from user:
            14. The output MUST always be valid JSON only — no extra explanations or text outside the JSON.
            15. The output MUST always be parsable using `json.loads()` in Python without errors.
            16. Output should **always** follow this exact format (with properly escaped newlines if needed):

            Output:
            Respond EXACTLY in this format:
            {{
            "answer": "<write your grounded answer here. Use \\n for line breaks if needed>","suggested_questions": ["question 1", "question 2", "question 3"]
            }}

 """
            # Please make sure generated follow up question does not have artificially created tickets or assumptions. If you can not think of follow up questions, just generate empty list
           
            #  Respond EXACTLY in this format:
            # ```json
            # {{
            # "answer": "<write your grounded answer here. Use \\n for line breaks if needed>",
            # "suggested_questions": ["question 1", "question 2", "question 3"]
            # }}
            # <suggested_questions should be in a list>
            # You need to be very careful , I need only json output as mentioned above and make sure I dont get any error while I do json.loads in my python
    ##
            # Please make sure generated follow up question does not have artificially created tickets or assumptions. If you can not think of follow up questions, just generate empty list
           
            # Output Format sould be in below format so later on i can load it in python using json.loads() and make sure json is parsable:
            # {{ "answer": "<write the improved combined answer here, use \\n for line breaks>","suggested_questions": ["question 1","question 2","question 3"]}}
            # <suggested_questions should be in a list>
            # You need to be very careful , I need only json output as mentioned above and make sure I dont get any error while I do json.loads in my python
            # """
            # rephrase_prompt = agent_settings.RESPONCE_GENERATOR_AGENT.get('prompt')
            number_of_quick_replies = 3
            goose_ai_extra_config = redis_client.get("goose_ai_extra_config")
            if goose_ai_extra_config is None:
                number_of_quick_replies = 3
            else:
                number_of_quick_replies = int(goose_ai_extra_config.get("number_of_quick_replies", 3))
            print("SQL NL REsponse -------------------------",combined_answer)
            
            history = self.get_user_chat_history(current_user.id, current_user.company_id, db,chat_id) 
            print("History ----------",history)
            rephrased, _ = get_instance_answer(
                pool_instance = agent_settings.RESPONCE_GENERATOR_AGENT.get('pool_handler'),
                llm_config={'system_prompt_template':rephrase_prompt , 'temperature': agent_settings.RESPONCE_GENERATOR_AGENT.get('temperature', 0.0), 'number_of_quick_replies':number_of_quick_replies},
                similar_docs=combined_answer.strip(),
                history=history,
                params=None
            )
            match = re.search(r'(\{.*\})', rephrased, re.DOTALL)
            if match:
                rephrased = match.group(1)
            
            try:
                final_answer = json.loads(rephrased, strict=False)
            except Exception as e:
                final_answer = {"answer":"Oops! Something went wrong. Please try again in a little while. If it still doesn't work, I'll inform my provider so they can fix it as soon as possible."}
            if current_user != None:
                self.store_user_qa(db,current_user.id, current_user.company_id, params.get('query'),chat_id, final_answer.get("answer"),False, history, created_at)
            # print('current_user...',current_user.__dict__)
            # print('current_user_id_2...',current_user.id)
            return {
                "success": True,
                "msg": "Question Answered.",
                "data":{
                    "answer": final_answer["answer"],
                    "type": "text",
                    "docs_details": docs_details,
                    "group_id": params.get("group_id"),
                # "quick_replies": final_answer["suggested_questions"] if final_answer.get("suggested_questions") else [] 
                    "quick_replies":[question for question in quick_replies_rag if question] if quick_replies_rag else final_answer["suggested_questions"] if final_answer.get("suggested_questions") else []
                },
                "chat_detail":{
                    "chat_id": chat_id,
                    "chat_name": new_chat["data"]["chat_name"] if params.get("chat_id") is None else None,
                }
            }

        except Exception as e:
            _logger.exception("Error occurred in ask_qna")
            return {"success": False, "msg": str(e), "data": None}

    def get_summary(self, params) -> dict:
        """
        Generate a summary for the given question using the LLM.
        """
        if not params.query:
            _logger.warning("Missing 'question' in input params")
            return {"success": False, "msg": "Query parameter is not provided", "data": None}
        llm_config = {
            'system_prompt_template': agent_settings.GET_SUMMARY.get('prompt'),
            'temperature': agent_settings.GET_SUMMARY.get('temperature', 0.0)
        }
        params = {"query":params.query}
        # history = self.get_user_chat_history(params.get("user_id"), params.get("company_id"), params.get("db"),chat_id)
        # print("History ----------",history)
        answer, cb = get_instance_answer(agent_settings.GET_SUMMARY.get('pool_handler'),llm_config, '', [], params)
        # _logger.info(f"LLM generated summary: {answer}")
        return {"success": True, "msg": "Summary generated", "data": {"summary": answer}}

    def greeting(self, db, current_user):
        """
            Generate a personalized greeting message for the user.

            Args:
                db (Session): SQLAlchemy database session.
                user_id:  containing user ID.

            Returns:
                dict: A dictionary with success status, message, and personalized greeting.
        """
        
        user_profile= self.user_profile(db,current_user.id,current_user.company_id)
        # history=self.get_user_chat_history(current_user.id, current_user.company_id, db)
        history=[]
        # history = []
        summary = chat_obj.get_chat_summary(current_user.id, current_user.company_id)
        vector_store = VectorStorePostgresVector(huggingface_embeddings)

        similar_docs = vector_store.get_similar_docs(query='', user_id=current_user.id, company_id = current_user.company_id,k=redis_client.get("goose_ai_extra_config").get("k_rag_search", 5))
        # user = db.query(Users.first_name).filter(Users.id==current_user.id, Users.company_id==current_user.company_id).first()
        if not user_profile:
            _logger.warning("Greeting failed: No user found with ID %s or not invalid company", current_user.id)
            return {'success': False, 'msg': 'User not found.', 'data': {}}
        greeting_msg = f"Hello {user_profile.get("first_name")}! Welcome to Goose AI Chat — we're glad to have you here."
        quick_replies_db = db.query(FAQ).all() 
        quick_replies = [i.question for i in quick_replies_db[:2]]
        # if not history or not summary:
        #      return {'success': True,
        #         "msg": "Greeting message got successfully.",
        #         "data": {"answer": greeting_msg, "type": "greeting", "user_id": current_user.id,"quick_replies":quick_replies}}
        try:
            quick_replies, greeting_msg = self.create_quick_question(history, summary, user_profile,similar_docs)
            if not greeting_msg:
                greeting_msg = f"Hello {user_profile.get("first_name")}! Welcome to Goose AI Chat — we're glad to have you here."
            quick_replies = quick_replies if quick_replies else ['What you can do?','Please Give me Document summary']

            _logger.info("Greeting message generated for user ID %s", current_user.id)
        except Exception as e:
            _logger.error(f'error:{e}')
            
        return {'success': True,
                "msg": "Greeting message got successfully.",
                "data": {"answer": greeting_msg, "type": "greeting", "user_id": current_user.id,"quick_replies":quick_replies}}

    def user_profile(self, db, user_id, company_id):
        """
        Retrieve profile information for a specific user.

        Args:
            db (Session): SQLAlchemy database session.
            user_id: The ID of the user to retrieve (id).
            company_id: The ID of the company (optional filter).

        Returns:
            dict: A dictionary with user profile data or error message.
        """
        _logger.debug(f"Fetching user profile for user_id: {user_id}, company_id: {company_id}")
        query = (
        db.query(
            Users.id,
            Users.first_name,
            Users.last_name,
            Users.phone_number,
            Users.email,
            Company.company_name,
            UserTypes.UserTypesname.label('user_type')
        )
        .outerjoin(Company, Users.company_id == Company.id)
        .outerjoin(UserTypes, Users.user_type == UserTypes.id)
        .filter(Users.id == user_id)
        )

        # Optionally filter by company_id if needed
        if company_id:
            query = query.filter(Company.id == company_id)

        user_data = query.first()
        if not user_data:
           return {
            "success": False,
            "message": "User not found",
            "data": None
        }

        # Convert result to dictionary
        profile_data = {
        "user_id": user_id,
        "first_name": user_data.first_name,
        "last_name": user_data.last_name,
        "phone_number": user_data.phone_number,
        "email": user_data.email,
        "company_name": user_data.company_name,
        "user_type": user_data.user_type
        }
        _logger.info(f"User profile fetched successfully for user_id: {user_id}")
        return  profile_data

    def create_quick_question(self, chat_history, chat_summary, user_profile,similar_docs):
        """
            Generate 3 to 5 short, warm, and conversational greeting-style questions/statements
            based on the user's recent chat history, chat summary, and user profile.

            Args:
                chat_history (str): The recent conversation history with the user.
                chat_summary (str): A summarized version of the chat history.
                user_profile (dict): Metadata about the user, e.g., name, preferences, etc.

            Returns:
                str: 3 to 5 conversational-style greeting or follow-up lines.
        """
        

        prompt='''
                    You are a friendly and intelligent conversational agent.

                                    Your task is to generate short, warm, and engaging conversational statements based on the recent chat history and summary along with that you have to generate 3 short question base on docs such RAG LLM can give answer based on doc.
                                    Inputs:
                                    - Chat history: {chat_history}
                                    - Chat summary: {chat_summary}
                                    - User profile: {user_profile}
                                    - Docs: {docs}

                                    Instructions:
                                    - DO NOT write any paragraphs or explanations.
                                    - DO NOT start with phrases like “Here are some questions…” or give instructions.
                                    - Each line must sound like a **natural continuation** of the previous conversation.
                        - All questions must be from the user's perspective, as if the user is asking them directly.
                        - Avoid suggesting what the assistant should do or ask.
                        - Do not frame questions as if the assistant is asking them.
                        - Avoid imperative or assistant-driven phrasing like “Let's talk about…” or “Should we explore…”.
                        - Keep tone warm and conversational, but make it feel like the user is naturally asking out of interest or curiosity.
                                    - Use a conversational tone. Prefer phrasing like:
                                    - “I like to know…?”
                                    - “I'm Curious about…?”
                                    - “Want to explore more about…?”
                                    - “Should we talk about…?”
                        - DO NOT give same type of question.


                                    Output format:           
                                    - Output Format sould be in below format so later on i can load it in python using json.loads() and make sure json is parsable:
                                    - {{"message":"welcome, username!. personlised welcome message on the bases of chat history , chat summary and user profile","suggested_questions": ["question 1","question 2","question 3"]}}
                                    - <suggested_questions should be in a list>
                                    - You need to be very careful , I need only json output as mentioned above and make sure I dont get any error while I do json.loads in my python
            '''

        _logger.info("Calling LLM to generate quick questions.")
        answer, cb = get_instance_answer(
            pool_instance=agent_settings.GREETING_QUESTIONS_GENERATOR.get('pool_handler'),
            llm_config={'system_prompt_template': prompt,
                        ' temperature': agent_settings.GREETING_QUESTIONS_GENERATOR.get('temperature', 0.0)},
            similar_docs=similar_docs,
            history=[],
            params={"chat_history": chat_history,
                    "chat_summary": chat_summary,
                    "user_profile": user_profile}
        )
        
        
        questions = json.loads(answer).get("suggested_questions")
        message = json.loads(answer).get("message")
        
        _logger.debug("LLM response received successfully.")
        return questions, message


    async def create_new_chat(self, db: Session, params):
        """
        Create a new chat session for the user.
 
        Args:
            db (Session): SQLAlchemy database session.
            params (NewChat): Parameters for creating a new chat session.
        Returns:
            Chats: The created chat session object.
        """
        user = db.query(Users).filter(Users.email == params.email).first()
        if not user:
            _logger.warning(f"Chat creation failed: No user found with email {params.email}")
            return {'success': False, 'msg': 'User not found.', 'data': {}}
        chat_name = self.get_summary(params)
        chat_name = self.get_summary(params)
        new_chat = Chat(
            user_id=user.id,
            company_id=user.company_id,
            chat_name=chat_name['data']['summary'] if chat_name['success'] else 'New Chat'
        )
        db.add(new_chat)
        db.commit()
        db.refresh(new_chat)
        _logger.info(f"New chat session created with ID: {new_chat.id}")
        return {'success': True,
                "msg": "New chat created.",
                "data": {"chat_id": new_chat.id,"chat_name": chat_name['data']['summary'] if chat_name['success'] else 'New Chat'}}
 
    def chat_history(self, db:Session, params):
        user = db.query(Users).filter(Users.email == params.email).first()
        if not user:
            _logger.warning(f"Chat creation failed: No user found with email {params.email}")
            return {'success': False, 'msg': 'User not found.', 'data': {}}
        
        all_chats = db.query(Chat).filter(Chat.user_id == user.id).order_by(Chat.created_at.desc()).all()
        all_chats_list = []
        for a in all_chats:
            all_chats_list.append({
                "id":a.id,
                "title":a.chat_name,
                "created_at":str(a.created_at)
            })
        return {'success': True,
                "msg": "All chats fetched successfully",
                "data":all_chats_list}
        
qna = CRUDQna()
