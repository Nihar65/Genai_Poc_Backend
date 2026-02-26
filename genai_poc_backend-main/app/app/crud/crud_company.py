from fastapi import Depends
from sqlalchemy.orm import Session
from fastapi.encoders import jsonable_encoder
 
# from app.models.faq import FAQ, FAQSimilarQuestion
from app.models.company import Company
from app.models.user import Users
 
class CompanyCrud:
    def __init__(self):
        pass
 
    def CreateCompany(self,db:Session, params):
        # params_dict = jsonable_encoder(params)
        company=Company(name=params.name)
        db.add(company)
        db.commit()
        db.refresh(company)

        company_id=db.query(Company).filter(Company.name==params.name).first()
        company_name='admin' + params.name
        print('company_id..........',company_id.id)
        user=Users(name=company_name,password=params.name,email=params.authorized_email,company_id=company_id.id,user_type_id=2)
        db.add(user)
        db.commit()
        
        return {"success" : True, "msg" : "Company created successfull"}
        
 
company_crud=CompanyCrud()