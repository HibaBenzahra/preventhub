import uuid
import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime
from database import Base


class Patient(Base):
    __tablename__ = "patients"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    age = Column(Integer, nullable=False)
    region = Column(String, nullable=False)
    email = Column(String, default="")
    phone = Column(String, default="")
    preferred_channel = Column(String, default="email")  # email | sms | push
    diabete = Column(Boolean, default=False)
    hypertension = Column(Boolean, default=False)
    vaccine_up_to_date = Column(Boolean, default=True)
    risk_score = Column(Float, default=0.0)
    risk_level = Column(String, default="LOW")           # LOW | MEDIUM | HIGH
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow)
