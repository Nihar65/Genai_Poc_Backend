from app.round_robin.pool_handler import PoolHandler
from app.utils.agent_services import agent
from app.utils.redis_services import redis_client


class AgentSettings():
    def __init__(self):
        self.agent_pool_mapping = redis_client.get("agents")
        self.SQL_GENERATOR = self.get_agent_details('SQL_GENERATOR')
        self.SQL_NL_GENERATOR= self.get_agent_details('SQL_NL_GENERATOR')
        self.MOTHER_LLM = self.get_agent_details('MOTHER_LLM')
        self.GET_SUMMARY = self.get_agent_details('GET_SUMMARY')
        self.RAG_AGENT = self.get_agent_details('RAG_AGENT')
        self.RESPONCE_GENERATOR_AGENT = self.get_agent_details('RESPONCE_GENERATOR_AGENT')
        self.FAQ = self.get_agent_details('FAQ_GENERATOR')
        self.GREETING_QUESTIONS_GENERATOR = self.get_agent_details('GREETING_QUESTIONS_GENERATOR')
        self.CHAT_SUMMARY = self.get_agent_details("CHAT_SUMMARY")
        self.USER_INSERT_AGENT= self.get_agent_details("USER_INSERT_AGENT")
        self.CREATE_TICKET= self.get_agent_details("CREATE_TICKET")
        self.CONTEXT_MANAGER= self.get_agent_details("CONTEXT_MANAGER")

    
    def get_agent_details(self, agent_name):
        agent = self.agent_pool_mapping.get(agent_name)
        if not agent:
            raise ValueError(f"Agent '{agent_name}' not found in mapping.")
        agent_data = {
            'prompt': agent.get("prompt"),
            'pool_handler': PoolHandler(agent.get('pool_id')),
            'temperature': agent.get("temperature")
        }
        return agent_data
    
    
        
agent_settings = AgentSettings()
    
    
    
