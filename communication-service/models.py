import uuid
import datetime
from sqlalchemy import Column, String, DateTime, Text
from database import Base


class Message(Base):
    __tablename__ = "messages"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    citizen_id = Column(String, nullable=False, index=True)
    campaign_id = Column(String, nullable=False, index=True)
    channel = Column(String, nullable=False)          # email | sms | push
    recipient = Column(String, default="")            # email address or phone
    subject = Column(String, default="")
    body = Column(Text, default="")
    status = Column(String, default="pending")        # sent | failed | mock
    error = Column(String, default="")
    sent_at = Column(DateTime, default=datetime.datetime.utcnow)
