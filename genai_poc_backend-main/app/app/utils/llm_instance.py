import logging
from app.llm_providers.llm_utils import get_llm
from app.utils.redis_services import redis_client


_logger = logging.getLogger(__name__)

def get_instance_answer(pool_instance,llm_config, similar_docs, history, params, 
                                attempts=0, logger_request_id= None, current_user= None):
        """
        Enhanced to handle different query types with appropriate prompts
        """
        _logger.info("Get instance Answer called",
                     extra={"request_id":logger_request_id, "pool instance":pool_instance, "company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None})
        goose_ai_extra_config = redis_client.get("goose_ai_extra_config")
        if goose_ai_extra_config is None:
            max_attempts = 3
        else:
            max_attempts = int(goose_ai_extra_config.get("max_tries", 3))

        if attempts >= max_attempts:
            _logger.error("Maximum attempts reached, unable to fetch answer"),
                        #   extra={"request_id": logger_request_id, "company_id":current_user.companyid if current_user.companyid else None, "user_id":current_user.id if current_user.id else None})
            return None, None
            
        try:
            instance = pool_instance.get_next_instance()
            provider_name = instance.get('provider')
            provider_model = instance.get('model')
            provider_api_key = instance.get('api_key')
            instance_id = instance.get('id')
            
            
            llm = get_llm(provider_name, similar_docs, history, logger_request_id, current_user)
            if not llm:
                _logger.error("LLM provider not initialized",
                        extra={"request_id": logger_request_id,"company_id":current_user.companyid if current_user!=None else None, "user_id":current_user.id if current_user != None else None}
                              )
                return None, None

            answer, cb = llm.ask_query(llm_config, params, provider_model, provider_api_key, logger_request_id, current_user)
            pool_instance.update_instance(
                instance_id=instance_id,
                token_in=cb.prompt_tokens,
                token_out=cb.completion_tokens,
                request_used=cb.successful_requests,
                logger_request_id=logger_request_id
            )
            
            # _logger.info(f"provider_name:{provider_name}, provider_model: {provider_model}, instance_id: {instance_id}")
            _logger.info("Got the Answer from ",
                         extra = {"request_id" : logger_request_id, "provider_name":provider_name, "provider_model":provider_model, "instance_id":instance_id})
            return answer, cb
            
        except Exception as e:
            # _logger.warning(f"Error (Attempt {attempts + 1}/{max_attempts}): {e}")
            _logger.error("Error (Attempt {attempts + 1}/{max_attempts}",
                          exc_info=True,
                          extra={"request_id" :logger_request_id, "error":str(e)})
            return get_instance_answer(pool_instance,
                llm_config, similar_docs, history, params, 
                attempts=attempts+1,logger_request_id=logger_request_id, current_user=current_user
            )