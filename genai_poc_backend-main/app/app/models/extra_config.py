from datetime import datetime
from sqlalchemy import Column, Integer, Text, ForeignKey, DateTime, String
from sqlalchemy.orm import relationship
from app.db.base_class import Base
import uuid

class GooseAiExtraConfig(Base):
    __tablename__ = "goose_ai_extra_config"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    key = Column(String)
    value = Column(String)
    uuid = Column(String, default=lambda: str(uuid.uuid4()), unique=True, index=True)

