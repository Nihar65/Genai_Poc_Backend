# from typing import List
# from pydantic import BaseModel

# class StoringFAQ(BaseModel):
#     user_id : int
#     question : str
#     answer : str
#     similar_questions :List[str]

# class UpdateFAQ(BaseModel):
#     faq_id: int
#     status : int

# class StoringSimilarQuestions(BaseModel):
#     faq_id: int
#     questions : List[str]

# class GetQuestions(BaseModel):
#     question : str

# class UpdateAnswer(BaseModel):
#     user_id : int
#     faq_id : int
#     answer : str

from typing import List, Optional
from pydantic import BaseModel


class StoringFAQ(BaseModel):
    user_id: int
    question: str
    answer: str
    similar_questions: List[str]


class UpdateFAQ(BaseModel):
    faq_id: int
    status: int  # 1 for active, 0 for inactive


class StoringSimilarQuestions(BaseModel):
    faq_id: int
    questions: List[str]


class GetQuestions(BaseModel):
    question: str


class UpdateAnswer(BaseModel):
    user_id: int
    faq_id: int
    answer: str

class FAQResponse(BaseModel):
    id: int
    question: str
    answer: str
    status: bool
    similar_count: int


class SimilarQuestionsResponse(BaseModel):
    faq_id: int
    questions: List[str]


class APIResponse(BaseModel):
    success: bool
    msg: str
    data: Optional[dict] = None
