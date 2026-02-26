# app/db/base.py

from app.db.base_class import Base

# Import all models here so Alembic sees them
from app.models.user import Users,UserTypes
from app.models.company import Company
from app.models.document import Document
# Add more as needed
from app.models.faq import *
from app.models.llm_models import *
from app.models.chat import *
from app.models.ticket import Tickets
from app.models.chat import *
from app.models.extra_config import *
