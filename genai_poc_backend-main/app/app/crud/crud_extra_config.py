import logging
import uuid

from sqlalchemy.orm import Session

from app.models.extra_config import GooseAiExtraConfig

_logger = logging.getLogger(__name__)


class ExtraConfigsCrud:

    def create_extra_config(self, logger_request_id, db, params):
        """
            Create a new extra configuration.

        Args:
            db (Session): SQLAlchemy session.
            params: Object containing configuration key and value.

        Returns:
            dict: Result of the create operation including success status and message.
        """
        _logger.info(
            "Creating new extra config",
            extra={
                "request_id": logger_request_id,
                "query": params
                }
            )
        new_config = GooseAiExtraConfig(key=params.key, value=params.value)
        db.add(new_config)
        db.commit()
        db.close()
        # _logger.info("New extra config created with key: %s", params.key)
        _logger.info(
            "New extra config created",
            extra={
                "request_id": logger_request_id,
                "key": params.key
            }
        )
        return {'success': True, 'msg': 'new extra config created successfully'}

    def read_all_extra_configs(self,logger_request_id, db: Session) -> dict:
        """
        Fetch all extra configurations from the database.

        Args:
            db (Session): SQLAlchemy database session.

        Returns:
            dict: Dictionary containing operation status, message, and list of extra configurations.
        """
        extra_configs = db.query(GooseAiExtraConfig).all()
        print("extra_configs", extra_configs)
        if not extra_configs:
            db.close()
            _logger.info("No extra configurations found in the database.",
                         extra = {"request_id":logger_request_id})
            return {'success': False, 'msg': 'No extra configurations found'}

        # Prepare the response data
        read_data = [{
            "key": config.key,
            "value": config.value
        } for config in extra_configs]
        db.close()
        # _logger.info("Fetched %d extra configuration(s) from the database.", len(read_data))
        _logger.info(
            "Fetched extra configuration(s) from the database.",
            extra={
                "request_id": logger_request_id,
                "config_count": len(read_data)
            }
        )

        return {'success': True, 'msg': 'Successfully retrieved extra configurations', 'data': read_data}
    
    # def read_extra_config(self, db: Session, id:int) -> dict:
    #     """
    #     Retrieve a specific extra config.

    #     Args:
    #         db (Session): SQLAlchemy database session.
    #         id (int): ID of the extra config to retrieve.

    #     Returns:
    #         dict: Dictionary containing the operation status, message, and extra config details (if found).
    #     """
    #     extra_config = db.query(GooseAiExtraConfig).filter(GooseAiExtraConfig.id == id).first()
    #     if not extra_config:
    #         db.close()
    #         _logger.info("No extra config found in the database.")
    #         return {'success': False, 'msg': 'No extra config found'}

    #     read_data = {
    #         "key": extra_config.key,
    #         "value": extra_config.value
    #     }
    #     db.close()
    #     _logger.info("Fetched extra config: %s", read_data)
    #     return {'success': True, 'msg': 'Successfully retrieved extra config', 'data': read_data}

    def update_extra_config(self, logger_request_id, db: Session, params) -> dict:

        # Fetch the extra config by ID
        extra_configs = db.query(GooseAiExtraConfig).filter(GooseAiExtraConfig.uuid == params.uuid).first()
        # If the extra config does not exist, log and return an error
        if not extra_configs:
            db.close()
            # _logger.info("Extra config with ID %s not found.", params.uuid)
            _logger.info(
                "Extra configuration with UUID '%s' not found in the database.",
                params.uuid,
                extra={
                    "request_id": logger_request_id,
                    "uuid": params.uuid
                }
            )
            return {'success': False, 'msg': 'Extra config does not exist!'}

        # Update the fields
        extra_configs.value = params.value

        db.commit()
        db.close()
        # _logger.info("Extra config updated successfully. ID: %s", params.uuid)
        _logger.info(
            "Extra config updated successfully.",
            extra={
                "request_id": logger_request_id,
                "uuid": params.uuid
            }
        )
        return {'success': True, 'msg': 'Extra config updated successfully',"data":{"uuid":params.uuid}}


extra_configs_crud = ExtraConfigsCrud()