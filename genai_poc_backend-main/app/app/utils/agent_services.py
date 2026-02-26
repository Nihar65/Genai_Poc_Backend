import logging
from sqlalchemy.orm import Session

from app.models.llm_models import LLMAgent, InstancePoolAssociate, InstancePool, LLMInstance
from app.db.session import get_db
from app.utils.redis_services import redis_client


_logger = logging.getLogger(__name__)


class AgentsAndInstances:
    """
        This class loads LLM agents and instance-pool mappings into Redis cache
        if they are not already present. This helps reduce DB calls by caching
        the necessary data for fast access.
    """

    def __init__(self):
        # Get DB session
        # db: Session = Depends(get_db)
        self.store_agents_in_redis()
        self.store_pool_and_instance_details()
         

    def store_agents_in_redis(self):

        db: Session = next(get_db())
        # Check and cache agent configurations
        # if not redis_client.exists("agents"):
        _logger.info("Caching agents data to Redis.")
        agents = db.query(LLMAgent).all()
        # Create a dict with agent name as key and relevant details as value
        agents_data = {agent.name:
                           {"temperature": agent.temperature,
                            "prompt": agent.prompt,
                            "pool_id": agent.pool_id
                            }
                       for agent in agents}
        redis_client.set("agents", agents_data)
        _logger.info("Agents data cached successfully.")
        db.close()
        # else:
        #     _logger.debug("Agents data already exists in Redis.")

    def store_pool_and_instance_details(self):
        db: Session = next(get_db())
        # Check and cache instance-pool mappings
        # if not redis_client.exists("pool_and_instances"):
        _logger.info("Caching pool and instances data to Redis.")
        instance = db.query(
            InstancePool.name.label("pool_name"),
            InstancePool.id.label("pool_id"),
            LLMInstance,
        ).join(
            InstancePoolAssociate,
            InstancePoolAssociate.instance_pool_id == InstancePool.id
        ).join(
            LLMInstance,
            LLMInstance.id == InstancePoolAssociate.instance_id
        ).all()

        instance_data = {}

        for pool_name, pool_id, instance in instance:
            if pool_id not in instance_data:  # Initialize a new pool key if not already present
                instance_data[pool_id] = {
                    "pool_name": pool_name,
                    "instance": []
                }
            
            # Append the instance details to the respective pool
            instance_data[pool_id]["instance"].append({
                "name": instance.name,
                "request_limit_day": instance.request_limit_day,
                "request_limit_min": instance.request_limit_min,
                "token_limit_day": instance.token_limit_day,
                "token_limit_min": instance.token_limit_min,
                "token_in": instance.token_in,
                "token_out": instance.token_out,
                "request_used": instance.request_used,
                "active": instance.active,
            })

        redis_client.set("pool_and_instances", instance_data)
        _logger.info("Pool and instances data cached successfully.")
        # else:
        #     _logger.debug("Pool and instances data already exists in Redis.")

        db.close()


agent = AgentsAndInstances()
