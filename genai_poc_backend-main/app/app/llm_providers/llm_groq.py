from secrets import choice
import logging

from langchain_community.callbacks import get_openai_callback
from langchain_groq import ChatGroq

from app.utils.auth import decrypt
from .llm_base import BaseLLM

_logger = logging.getLogger(__name__)


class GroqLLM(BaseLLM):
    def __init__(self, docs, history_context):
        super().__init__(docs, history_context)

    def user_prompt(self, llm_config, params):
        if "Agent" in  llm_config:
            if llm_config["Agent"] == 'create_ticket':
                query = f'''
                    last_question: {params['last_question']}
                    ticket_state: {params['fields']}
                    user_message: {params['query']}
                    categories: {params['categories']}
                    todays_date:{params['todays_date']}'''
            elif llm_config["Agent"] == 'context':
                query = f'''
                    last_question: {params['last_question']}
                    ticket_state: {params['fields']}
                    user_message: {params['query']}
                    '''
            else:
                query = params.get("query") if params else ''
        else:
            query = params.get("query") if params else ''
        
        return query
    def ask_query(self, llm_config, params, model_name, provider_api_key, logger_request_id= None, current_user= None):
        answer, cb, history = '', None, self.history_context
        # default_prompt_template = '''You are an AI assistant helping customer to get the answers for their queries or questions.
        #                     Use the following pieces of context to answer the question at the end in the markdown format. 
        #                     If you don't know the answer, just say that you don't know, don't try to make up an answer.
        #                     Context: {docs}
        #                     "### Question:\n{question}"
        #                     Helpful Answer in Markdown format, Give answer in List format only if you have information from context, Do not try to build list on your own.:
        #                     and remember you have to return only answer and not any extra text or content.
        #                     '''
        default_prompt_template = """
[INST] Instruction:
                           You are an AI assistant named Goose. Your purpose is to provide accurate, relevant, and 
                           helpful information to users in a friendly, warm, and supportive manner, similar to ChatGPT.
                            You only have to provide information from the docs provided. When resp>      
                           - Do not answer anything outside of the documents provided. just take a friendly exit.              
                           - Retrieve relevant information from your knowledge base to formulate accurate and informative responses.
                           - Give short answers.
                           - Remember LOTO here means Lock out Tag out and not any lottery.
                           - Always maintain a positive, friendly, and encouraging tone in your interactions with users.
                           - Strictly write short, crisp and clear answers, don't write unnecessary stuff.
                           - Only answer the asked question, don't hallucinate or print any pre-information.
                           - After providing the answer, always ask for any other help needed in the next paragraph.
                           - Writing in bullet format is our top preference.
                           Remember, your goal is to be a reliable, friendly, and supportive AI assistant 
                           that provides accurate information while creating a positive user experience,
                            just like ChatGPT. Adapt your com>
                            Context: {docs}
                                        """
        # Load the system prompt template from llm_config or use the default one
        system_prompt_template = llm_config.get("system_prompt_template", default_prompt_template)
        # system_prompt_template=default_prompt_template
        try:
            _logger.info(
                "GroqLLM.ask_query called",
                extra={"request_id": logger_request_id, "company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None}
            )
            with get_openai_callback() as cb:
                temperature = llm_config.get("temperature", 0.5)
                bot_personality_type = llm_config.get("bot_personality_type", 'Formal')
                api_key = decrypt(provider_api_key)
                # INSTANTIATE the Groq LLM with the provided API key and settings
                llm = ChatGroq(temperature=temperature,
                                groq_api_key=api_key,
                                max_tokens=llm_config.get("llm_max_tokens_generations", 1000),
                                model=model_name)
                # Prepare the query ,history context and user prompt

                query = self.user_prompt(llm_config, params)

                print("Message User ------->",query)
                format_args = {
                    "docs": self.docs,
                    "bot_personality_type": bot_personality_type,
                    **({k: v for k, v in params.items()} if params else {}),
                    # **{k: v for k, v in llm_config.items() if k in [""]}
                }
                # Prepare the query, history context, and user prompt
                messages = (
                        [{"role": "system", "content": system_prompt_template.format(**format_args)}]
                        + history
                        + [{"role": "user", "content": query}]
                    )               
                _logger.info(
                    "Sending messages to Groq LLM",
                    extra={"request_id": logger_request_id,"company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None, "query": query}
                )
                # Invoke the LLM with the prepared messages
                ai_msg = llm.invoke(messages)
                answer = ai_msg.content
                _logger.info(
                    "Received answer from Groq LLM",
                    extra={"request_id": logger_request_id, "company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None, "answer": answer}
                )
                # return answer, cb, eval(llm_config.get("has_citation_enabled", 'False')), self.docs, '\n'.join(
                #     [system_prompt_template, query])
                return answer, cb
        except Exception as e:
            _logger.error(f"Error in GroqLLM.ask_query",
                exc_info=True,
                extra={
                    "request_id": logger_request_id, "company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None, "error":str(e)}
                    )
            return answer, cb
