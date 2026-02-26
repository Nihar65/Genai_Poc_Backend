import logging
from secrets import choice

from langchain_community.callbacks import get_openai_callback
from langchain_google_genai import ChatGoogleGenerativeAI

from app.utils.auth import decrypt
from .llm_base import BaseLLM

_logger = logging.getLogger(__name__)

class GeminiLLM(BaseLLM):
    def __init__(self, docs, history_context):
        super().__init__(docs, history_context)
        print("In GEMINI -------------------------")
    def ask_query(self, llm_config, params, model_name, provider_api_key, logger_request_id= None, current_user= None):
        answer, cb, history = '', None, self.history_context
        system_prompt_template = llm_config.get("system_prompt_template")
        # system_prompt_template=default_prompt_template
        try:
            _logger.info(
                "GeminiLLM.ask_query called",
                extra={"request_id": logger_request_id, "company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None}
            )
            with get_openai_callback() as cb:
                temperature = llm_config.get("temperature", 0.5)
                bot_personality_type = llm_config.get("bot_personality_type", 'Formal')
                # INSTANTIATE the Gemini LLM with the provided API key and settings
                api_key = decrypt(provider_api_key)
                llm = ChatGoogleGenerativeAI(temperature=temperature,
                               google_api_key=api_key,
                               max_tokens=llm_config.get("llm_max_tokens_generations", 1000),
                               model=model_name)
                query = params.get("query") if params else 'give answer according to prompt'
                format_args = {
                    "docs": self.docs,
                    "bot_personality_type": bot_personality_type,
                    **({k: v for k, v in params.items()} if params else {}),
                    # **{k: v for k, v in llm_config.items() if k in [""]}  
                    
                }
                if not isinstance(history, list): 
                    history = [history]
                messages = (
                        [{"role": "system", "content": system_prompt_template.format(**format_args)}]
                        + history
                        + [{"role": "user", "content": query}]
                    )
                _logger.info(
                    "Sending messages to Gemini LLM",
                    extra={"request_id": logger_request_id, "company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None, "query": query}
                )
                # Invoke the LLM with the prepared messages
                ai_msg = llm.invoke(messages)
                answer = ai_msg.content
                _logger.info(
                    "Received answer from Gemini LLM",
                    extra={"request_id": logger_request_id, "company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None, "answer": answer}
                )
                # return answer, cb, eval(llm_config.get("has_citation_enabled", 'False')), self.docs, '\n'.join(
                #     [system_prompt_template, query])
                return answer, cb
        except Exception as e:
            _logger.error(f"Error in GeminiLLM.ask_query",
                exc_info=True,
                extra={
                    "request_id": logger_request_id,"company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None, "error":str(e)}
                    )
            return answer, cb
            
