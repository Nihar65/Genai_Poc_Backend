from app.db.base_class import Base
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime,Text
from sqlalchemy.orm import relationship
from datetime import datetime
from app.models.user import Users

class Tickets(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(200), nullable=False)
    description = Column(Text)
    category = Column(String(200), nullable=False)
    
    user_id = Column(Integer, ForeignKey(Users.id), nullable=True)

    status = Column(String(50), nullable=False, default="Pending")
    priority = Column(String(200), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    assigned_at = Column(DateTime, nullable=True)
    resolved_at = Column(DateTime, nullable=True)

class Categories(Base):
    __tablename__ = "categories"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(200), nullable=False)

