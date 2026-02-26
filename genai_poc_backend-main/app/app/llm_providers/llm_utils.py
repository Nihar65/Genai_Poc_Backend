import logging
from .llm_gemini import GeminiLLM
from .llm_groq import GroqLLM

_logger = logging.getLogger(__name__)

def get_llm(selected_llm: str, docs, history_context, logger_request_id= None, current_user= None):
    _logger.info("In get LLM ",
                extra={"request_id": logger_request_id, "company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None, "selected LLM":selected_llm})
    selected_llm = selected_llm.lower()
    if selected_llm == 'gemini':
        return GeminiLLM(docs, history_context)
    elif selected_llm == 'groq':
        return GroqLLM(docs, history_context)
    else:
        _logger.warning("No Valid LLM Selected",
                extra={
                    "request_id": logger_request_id, "company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None}
        )
        return None