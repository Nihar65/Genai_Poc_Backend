import logging
# from app.core.config import settings
from sqlalchemy.orm import aliased

from app.db.session import get_db
from app.utils.redis_services import redis_client
from app.models.llm_models import LLMProviderModel, LLMProvider, LLMInstance, InstancePoolAssociate, InstancePool

_logger = logging.getLogger(__name__)


class PoolHandler:
    def __init__(self, pool=1):
        self.pool = pool
        self.instance_details = self.get_instance_details()
        self.instance_index = 0
        self.max_instance_index = len(self.instance_details['instance_list']) - 1

    def get_instances(self):
        db = next(get_db())
        model_alias = aliased(LLMProviderModel)
        provider_alias = aliased(LLMProvider)
        pool = db.query(InstancePool).filter(InstancePool.id == self.pool).first()
        
        if not pool:
            _logger.info("Group not found")
            return None

        instance_pool = db.query(InstancePoolAssociate).filter(InstancePoolAssociate.instance_pool_id == pool.id).all()
        if not instance_pool:
            _logger.info("Instance pool not found")
            return None

        instance_pool_list = [instance.instance_id for instance in instance_pool]

        instances_details = db.query(
            LLMInstance,
            model_alias.model_name,
            provider_alias.name.label("provider_name")
        ).join(
            model_alias, LLMInstance.llm_model_id == model_alias.id
        ).join(
            provider_alias, model_alias.llm_provider_id == provider_alias.id
        ).filter(
            LLMInstance.id.in_(instance_pool_list)
        ).all()
        if not instances_details:
            _logger.info("Instance details not found")
            return None

        data = {"pool": self.pool,
                "instance_list": [
                    {
                        "name": inst_details.name,
                        'id': inst_details.id,
                        "api_key": inst_details.api_key,
                        "provider": provider_name,
                        "model": model_name,
                        "req_per_min": inst_details.request_limit_min,
                        "req_per_day": inst_details.request_limit_day,
                        "token_per_min": inst_details.token_limit_min,
                        "token_per_day": inst_details.token_limit_day,
                        "active": 1 if inst_details.active else 0,
                        "token_in": inst_details.token_in if inst_details.token_in is not None else 0,
                        "token_out": inst_details.token_out if inst_details.token_out is not None else 0,
                        "request_used": inst_details.request_used if inst_details.request_used else 0,
                    } for inst_details, model_name, provider_name in instances_details]}
        db.close()
        return data

    def get_instance_details(self):
        """
        Retrieves the instance details from the pool.

        Returns:
            dict: A dictionary containing instance details.
        """
        data = self.get_instances()
        if not data:
            _logger.error(f"No instance details found for the pool:{self.pool}")
            return {"pool": self.pool, "instance_list": []}
        for instance in data.get('instance_list'):
            # if not redis_client.exists(f'instance_{instance.get("id")}'):
                _logger.info(f"Loading instance: {instance['name']}")
                _logger.info(f"Loading instance: {instance['name']}")
                for i, j in instance.items():
                    if j is None:
                        instance[i] = 0
                    redis_client.hset_state(f'instance_{instance.get("id")}', i, j)
                _logger.info(f"Instance {instance['id']} loaded successfully.")
        return data

    def get_next_instance(self):
        """
        Retrieves the next instance details in a round-robin fashion.
        Skips instances that have exhausted their quotas.
        Only attempts each instance once per call.

        Returns:
            dict: The next valid instance details, or None if all are exhausted.
        """
        attempts = 0
        list_instance = [f'instance_{instance.get('id')}' for instance in self.instance_details.get("instance_list") if
                         self.instance_details.get("pool") == self.pool]
        _logger.debug(f"List of instances: {list_instance}")

        while attempts <= (len(list_instance) - 1):
            if self.instance_index > len(list_instance) - 1:
                self.instance_index = 0
            # Check quotas
            instance = redis_client.hgetall(list_instance[self.instance_index])
            _logger.debug(f"Instance details: {instance}")
            if all(int(instance.get(key, 0)) > 0 for key in
                   ['req_per_min', 'req_per_day', 'token_per_min', 'token_per_day']):
                _logger.debug(f"Using instance: {instance['name']}")
                self.instance_index += 1
                return instance
            else:
                _logger.debug(f"Instance {instance['name']} has exhausted its quota. Skipping.")
                self.instance_index += 1
                attempts += 1
        return None

    def get_provider(self):
        """
        Retrieves the provider name of the next instance.

        Returns:
            str: The provider name of the next instance, or None if no valid instance is available.
        """
        instance = self.get_next_instance()
        if instance:
            provider_name, provider_model, provider_api_key = instance.get('provider'), instance.get(
                'model'), instance.get('api_key')
            _logger.info(f"Selected provider: {provider_name}, model: {provider_model}")
            return provider_name, provider_model, provider_api_key
        return None, None, None

    def update_instance(self, instance_id, token_in, token_out, request_used, logger_request_id):
        """
        Updates the instance details in Redis.

        Args:
            instance_id (str): The ID of the instance to update.
            token_in (int): The number of tokens added to the instance.
            token_out (int): The number of tokens used by the instance.
            request_used (int): The number of requests used by the instance.
        """
        redis_key = f'instance_{instance_id}'
        _logger.info(
            f"Updating instance {instance_id} with tokens in: {token_in}, tokens out: {token_out}, requests used: {request_used}")
        redis_client.h_increment(redis_key, 'token_in', token_in,logger_request_id)
        redis_client.h_increment(redis_key, 'token_out', token_out,logger_request_id)
        redis_client.h_increment(redis_key, 'request_used', request_used,logger_request_id)

# pool_instance = PoolHandler(12)