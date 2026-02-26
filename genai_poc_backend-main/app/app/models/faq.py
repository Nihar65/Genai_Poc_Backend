from datetime import datetime
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Boolean
from sqlalchemy.orm import relationship
from app.db.base_class import Base


class FAQ(Base):
    __tablename__ = "faq"

    id = Column(Integer, primary_key=True, index=True) 
    question = Column(String, nullable=False)
    answer = Column(String, nullable=False)
    active = Column(Boolean, default=True)
    created_by = Column(Integer)
    created_on = Column(DateTime, default=datetime.now)
    modified_by = Column(Integer)
    modified_on = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    similar_questions = relationship(
        "FAQSimilarQuestion",
        back_populates="faq",
        cascade="all, delete-orphan"
    )


class FAQSimilarQuestion(Base):
    __tablename__ = "faq_similar_questions"

    id = Column(Integer, primary_key=True, index=True)  
    faq_id = Column(Integer, ForeignKey("faq.id"), nullable=False)  
    similar_question = Column(String, nullable=False)  
    active = Column(Boolean, default=True)
    created_by = Column(Integer)
    created_on = Column(DateTime, default=datetime.now)
    modified_by = Column(Integer)
    modified_on = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    faq = relationship("FAQ", back_populates="similar_questions")
