import json
import string

from fastapi import Depends
from sqlalchemy.orm import Session
from fastapi.encoders import jsonable_encoder
from sqlalchemy import func
from app.utils.redis_services import redis_client

from app.models.faq import FAQ, FAQSimilarQuestion
from app.models.user import Users
from app.utils.llm_instance import get_instance_answer
from app.core.agent_pool_config import agent_settings

class FAQCrud:
    def __init__(self):
        self.stop_words =  {
            "a", "an", "the", "is", "are", "can", "please", "to", "of", "for", "on", "in", "and", "or",
             "you", "we", "our", "your"
        }

    def normalize_query(self, text: str) -> str:
        text = text.translate(str.maketrans('', '', string.punctuation))
        tokens = text.strip().lower().split()
        tokens = [t for t in tokens if t not in self.stop_words]
        return "".join(tokens)

    def storing_faq_question(self, db: Session, params):
        new_question = FAQ(question=params.question, answer=params.answer, created_by=params.user_id, modified_by=params.user_id,)
        db.add(new_question)
        db.flush() 

        # Normalize and store main question in Redis
        normalized_query = self.normalize_query(params.question)
        redis_client.set(normalized_query, params.answer)

        # Handle similar questions
        if params.similar_questions:
            similar_objs = []
            for q in params.similar_questions:
                similar_objs.append(
                    FAQSimilarQuestion(
                        faq_id=new_question.id,
                        similar_question=q,
                        created_by=params.user_id,
                        modified_by=params.user_id,
                    )
                )

                # Normalize and store similar question in Redis
                normalized_similar = self.normalize_query(q)
                redis_client.set(normalized_similar, params.answer)

            db.add_all(similar_objs)

        db.commit()
        db.refresh(new_question)

        return {"success": True, "msg": "Question added successfully", "data": {"id": new_question.id}}
    
    def read_all_questions(self, db: Session):
        all_questions = (
            db.query(FAQ.id,FAQ.question,FAQ.answer,FAQ.active,
                func.count(FAQSimilarQuestion.id).label("similar_count")
            )
            .outerjoin(FAQSimilarQuestion, FAQ.id == FAQSimilarQuestion.faq_id)
            .group_by(FAQ.id, FAQ.question, FAQ.answer, FAQ.active)
            .all()
        )
        questions_list = []
        for i in range(len(all_questions)):
            questions_list.append({
                "id":all_questions[i][0],
                "questions":all_questions[i][1],
                "answer":all_questions[i][2],
                "status":all_questions[i][3],
                "similar Question":all_questions[i][4]
            })

        return {"success" : True, "msg" : "Fetched all questions successfully", "data":questions_list}

    def update_status(self, db:Session, params):
        status= True if params.status == 1 else False   
        status_up = db.query(FAQ).filter(params.faq_id == FAQ.id).update({"active":status})
        db.commit()
        return {"success":True, "msg":"Status Updated successfully"}
    
    def read_similar_questions(self, db : Session, params):
        all_questions = db.query(FAQSimilarQuestion).filter(params == FAQSimilarQuestion.faq_id).all()
        print("all questions ---->",all_questions)
        all_question_list = {"faq_id":params}
        if not all_questions:
            return {"success":False, "msg":"No similar questions found"}
        all_question_list["questions"] = [i.similar_question for i in all_questions]
        return {"success":True, "msg":"All questions fetched successfully", "data":all_question_list}
    
    def get_answer(self, db : Session, id):
        answer = db.query(FAQ).filter(FAQ.id == id).first()
        if not answer:
            return {"success":False, "msg":"No questions found"}
        return {"success":True, "msg":"All questions fetched successfully", "data":answer}
    
    def update_answer(self, db : Session, params):
        new_answer = db.query(FAQ).filter(FAQ.id == params.faq_id).update({"answer":params.answer, "modified_by":params.user_id})
        db.commit()
        return {"success":True, "msg":"Updated answer successfully"}
    
    def get_similar_questions(self, db:Session, params):
        """
        Uses LLM to generate similar questions for a given query.
        """
        try:
            llm_config = {
                'system_prompt_template': agent_settings.FAQ.get('prompt'),
                'temperature': agent_settings.FAQ.get('temperature', 0.5)
            }
            query_params = {"query": params.question}
            print("Query Params -------> ",query_params)
            answer, cb = get_instance_answer(
                pool_instance=agent_settings.FAQ.get('pool_handler'),
                llm_config=llm_config,
                similar_docs='',
                history=[],
                params=query_params,
                )
            try:
                parsed_answer = json.loads(answer)
            except Exception:
                parsed_answer = {"questions": "Something went wrong. Please try again later"}
                return {
                    'success': False,
                    'msg': "Error parsing LLM response.",
                    'data': parsed_answer
                }
            return {
                'success': True,
                'msg': "Similar questions generated successfully.",
                'data': parsed_answer
            }

        except Exception as e:
            print("Error coming -----> ",str(e))
            return {
                'success': False,
                'msg': "An error occurred while generating similar questions.",
                'data': None
            }
faq_crud = FAQCrud()
