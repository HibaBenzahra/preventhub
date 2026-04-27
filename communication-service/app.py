import os
import uuid
import datetime
from typing import Optional, List, Any

import httpx
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import engine, get_db
import models
from sender import dispatch

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Communication Service", version="1.0")

ENGAGEMENT_URL = os.getenv("ENGAGEMENT_SERVICE_URL", "http://engagement-tracking:8000")


# ── Schemas ───────────────────────────────────────────────────────────────────

class SendRequest(BaseModel):
    citizen: dict
    campaign_id: str
    subject: str
    body: str


class MessageOut(BaseModel):
    id: str
    citizen_id: str
    campaign_id: str
    channel: str
    recipient: str
    subject: str
    body: str
    status: str
    error: str
    sent_at: datetime.datetime

    model_config = {"from_attributes": True}


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "communication"}


@app.post("/send", response_model=MessageOut)
async def send_message(payload: SendRequest, db: Session = Depends(get_db)):
    citizen = payload.citizen
    citizen_id = citizen.get("id", "unknown")

    result = dispatch(citizen, payload.subject, payload.body)

    msg = models.Message(
        id=str(uuid.uuid4()),
        citizen_id=citizen_id,
        campaign_id=payload.campaign_id,
        channel=result.get("channel", "unknown"),
        recipient=result.get("recipient", ""),
        subject=payload.subject,
        body=payload.body,
        status=result.get("status", "failed"),
        error=result.get("error", ""),
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    # Log the send event to engagement tracking (best-effort)
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(
                f"{ENGAGEMENT_URL}/events",
                json={
                    "citizen_id": citizen_id,
                    "campaign_id": payload.campaign_id,
                    "event_type": "opened",
                    "channel": result.get("channel", ""),
                },
            )
    except Exception:
        pass  # Engagement logging is non-blocking

    return msg


@app.get("/messages", response_model=List[MessageOut])
def list_messages(
    campaign_id: Optional[str] = None,
    citizen_id: Optional[str] = None,
    status: Optional[str] = None,
    channel: Optional[str] = None,
    limit: int = 200,
    db: Session = Depends(get_db),
):
    q = db.query(models.Message)
    if campaign_id:
        q = q.filter(models.Message.campaign_id == campaign_id)
    if citizen_id:
        q = q.filter(models.Message.citizen_id == citizen_id)
    if status:
        q = q.filter(models.Message.status == status)
    if channel:
        q = q.filter(models.Message.channel == channel)
    return q.order_by(models.Message.sent_at.desc()).limit(limit).all()


@app.get("/messages/{message_id}", response_model=MessageOut)
def get_message(message_id: str, db: Session = Depends(get_db)):
    m = db.query(models.Message).filter(models.Message.id == message_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Message not found")
    return m


@app.get("/stats")
def message_stats(db: Session = Depends(get_db)):
    all_msgs = db.query(models.Message).all()
    by_status: dict = {}
    by_channel: dict = {}
    for m in all_msgs:
        by_status[m.status] = by_status.get(m.status, 0) + 1
        by_channel[m.channel] = by_channel.get(m.channel, 0) + 1
    return {
        "total_messages": len(all_msgs),
        "by_status": by_status,
        "by_channel": by_channel,
    }
