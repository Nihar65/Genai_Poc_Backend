from app.db.base_class import Base
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime
from app.models.company import Company
from app.models.chat import ChatData

class Users(Base):
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, index=True)

    company = relationship("Company", back_populates="users")
    company_id = Column(Integer, ForeignKey("company.id"))

    user_type_id = Column(Integer, ForeignKey("user_type.id"))
    user_type = relationship("UserTypes", back_populates="users")

    chats = relationship("Chat", back_populates="user")


class UserTypes(Base):
    __tablename__ = 'user_type'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, index=True)

    users = relationship("Users", back_populates="user_type")
