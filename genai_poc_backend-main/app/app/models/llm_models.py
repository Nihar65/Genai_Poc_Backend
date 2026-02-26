from sqlalchemy import (
    Column, Integer, String, Boolean, Text, ForeignKey,
    DateTime, Sequence, func, UniqueConstraint, Double
)
from sqlalchemy.orm import relationship, declarative_base

from app.db.base_class import Base


class LLMProvider(Base):
    __tablename__ = "llm_providers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String)
    uuid = Column(String)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now())

    models = relationship("LLMProviderModel", back_populates="provider")


class LLMProviderModel(Base):
    __tablename__ = "llm_provider_models"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String)
    llm_provider_id = Column(Integer, ForeignKey("llm_providers.id"))
    model_name = Column(String)
    uuid = Column(String)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now())

    provider = relationship("LLMProvider", back_populates="models")
    instances = relationship("LLMInstance", back_populates="model")


class LLMInstance(Base):
    __tablename__ = "llm_instances"

    id = Column(Integer, primary_key=True, autoincrement=True)
    llm_model_id = Column(Integer, ForeignKey("llm_provider_models.id"))
    name = Column(String)
    api_key = Column(String)
    uuid = Column(String)
    active = Column(Boolean, default=True)
    request_limit_day = Column(Integer)
    token_limit_day = Column(Integer)
    request_limit_min = Column(Integer)
    token_limit_min = Column(Integer)
    token_in = Column(Integer)
    token_out = Column(Integer)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now())
    request_used = Column(Integer, default=0)

    model = relationship("LLMProviderModel", back_populates="instances")
    pools = relationship("InstancePoolAssociate", back_populates="instance")


class InstancePool(Base):
    __tablename__ = "instance_pools"

    id = Column(Integer, Sequence("instance_groups_id_seq"), primary_key=True)
    name = Column(String)
    uuid = Column(String)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now())

    associations = relationship("InstancePoolAssociate", back_populates="pool")
    agents = relationship("LLMAgent", back_populates="pool")


class InstancePoolAssociate(Base):
    __tablename__ = "instance_pool_associate_table"
    __table_args__ = (
        UniqueConstraint("instance_pool_id", "instance_id"),
    )

    id = Column(Integer, Sequence("instance_group_associate_table_id_seq"), primary_key=True)
    instance_pool_id = Column(Integer, ForeignKey("instance_pools.id", ondelete="CASCADE"), nullable=False)
    instance_id = Column(Integer, ForeignKey("llm_instances.id", ondelete="CASCADE"), nullable=False)

    pool = relationship("InstancePool", back_populates="associations")
    instance = relationship("LLMInstance", back_populates="pools")


class LLMAgent(Base):
    __tablename__ = "llm_agents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String)
    pool_id = Column(Integer, ForeignKey("instance_pools.id", ondelete="SET NULL"))
    temperature = Column(Double)
    prompt = Column(Text)
    uuid = Column(String)
    default_prompt = Column(Text)

    pool = relationship("InstancePool", back_populates="agents")
