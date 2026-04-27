import uuid
import datetime
from sqlalchemy import Column, String, DateTime
from database import Base


class EngagementEvent(Base):
    __tablename__ = "engagement_events"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    citizen_id = Column(String, nullable=False, index=True)
    campaign_id = Column(String, nullable=False, index=True)
    event_type = Column(String, nullable=False)   # opened | clicked | enrolled | completed | dropped
    channel = Column(String, default="")          # email | sms | push
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True)
