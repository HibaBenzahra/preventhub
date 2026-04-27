import uuid
import datetime
from sqlalchemy import Column, String, Integer, Float, Date, DateTime
from database import Base


class Campaign(Base):
    __tablename__ = "campaigns"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String, nullable=False)
    type = Column(String, nullable=False)           # vaccination | depistage | hygiene
    target_age_min = Column(Integer, default=0)
    target_age_max = Column(Integer, default=120)
    target_region = Column(String, nullable=False)
    target_risk_level = Column(String, default="LOW")  # LOW | MEDIUM | HIGH (minimum)
    start_date = Column(Date)
    message_template = Column(String, nullable=False)
    status = Column(String, default="draft")        # draft | active | completed | cancelled
    cost = Column(Float, default=0.0)               # budget in MAD
    population_target = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow)
