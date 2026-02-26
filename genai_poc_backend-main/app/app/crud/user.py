from fastapi import Depends
from sqlalchemy.orm import Session
from fastapi.encoders import jsonable_encoder
 
# from app.models.faq import FAQ, FAQSimilarQuestion
from app.models.user import Users, ChatData
from app.models.ticket import Tickets
 
class UserCrud:
    def __init__(self):
        pass
 
    def LoginUser(self,db:Session, params):
        # params_dict = jsonable_encoder(params)
        user =  db.query(Users).filter(Users.email==params.email).first()
        if not user:
            db.close()
            return {"success" : False, "msg" : "User Logged unsuccessfull"}

        db.close()
        return {"success" : True, "msg" : "User Logged successfully", "email":params.email}
        
 
    def full_history(self, db : Session, params):
        
        all_chat = db.query(ChatData).filter(ChatData.chat_id == params.chat_id).order_by(ChatData.created_at.asc()).all()
        all_chat_list = []
        for i in all_chat:
            all_chat_list.append({
                "id" : i.id,
                "question":i.question,
                "answer" : i.answer,
                "created_at" : i.created_at
            })
        
        return {
            "success" : True,
            "msg": "All message fetched for the chat",
            "data" : all_chat_list
        }
    
    def my_all_tickets(self, db : Session, params):
        user =  db.query(Users).filter(Users.email==params).first()
        if not user:
            db.close()
            return {"success" : False, "msg" : "No such User Found"}

        all_tickets = db.query(Tickets).filter(Tickets.user_id == user.id).order_by(Tickets.created_at.desc()).all()
        all_tickets_list = []

        for t in all_tickets:
            all_tickets_list.append({
                "id" : t.id,
                "title" : t.title,
                "description" : t.description,
                "priority" : t.priority,
                "status" : t.status,
                "created_at":t.created_at
            })

        return {
            "success":True,
            "msg" : "All tickets fetched successfully",
            "data" : all_tickets_list
        }
user_crud=UserCrud()