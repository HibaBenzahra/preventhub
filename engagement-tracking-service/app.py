import uuid
import datetime
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import engine, get_db
import models

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Engagement Tracking Service", version="1.0")

VALID_EVENT_TYPES = {"opened", "clicked", "enrolled", "completed", "dropped"}


# ── Schemas ───────────────────────────────────────────────────────────────────

class EventCreate(BaseModel):
    citizen_id: str
    campaign_id: str
    event_type: str
    channel: str = ""


class EventOut(BaseModel):
    id: str
    citizen_id: str
    campaign_id: str
    event_type: str
    channel: str
    timestamp: datetime.datetime

    model_config = {"from_attributes": True}


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "engagement-tracking"}


@app.post("/events", response_model=EventOut, status_code=201)
def log_event(payload: EventCreate, db: Session = Depends(get_db)):
    if payload.event_type not in VALID_EVENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid event_type. Must be one of: {sorted(VALID_EVENT_TYPES)}",
        )
    ev = models.EngagementEvent(id=str(uuid.uuid4()), **payload.model_dump())
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


@app.get("/events", response_model=List[EventOut])
def list_events(
    campaign_id: Optional[str] = None,
    citizen_id: Optional[str] = None,
    event_type: Optional[str] = None,
    limit: int = 200,
    db: Session = Depends(get_db),
):
    q = db.query(models.EngagementEvent)
    if campaign_id:
        q = q.filter(models.EngagementEvent.campaign_id == campaign_id)
    if citizen_id:
        q = q.filter(models.EngagementEvent.citizen_id == citizen_id)
    if event_type:
        q = q.filter(models.EngagementEvent.event_type == event_type)
    return q.order_by(models.EngagementEvent.timestamp.desc()).limit(limit).all()


@app.get("/campaigns/{campaign_id}/stats")
def campaign_stats(campaign_id: str, db: Session = Depends(get_db)):
    events = (
        db.query(models.EngagementEvent)
        .filter(models.EngagementEvent.campaign_id == campaign_id)
        .all()
    )
    by_type: dict = {}
    by_channel: dict = {}
    citizen_ids: set = set()

    for ev in events:
        by_type[ev.event_type] = by_type.get(ev.event_type, 0) + 1
        by_channel[ev.channel] = by_channel.get(ev.channel, 0) + 1
        citizen_ids.add(ev.citizen_id)

    return {
        "campaign_id": campaign_id,
        "total_events": len(events),
        "unique_citizens": len(citizen_ids),
        "by_event_type": by_type,
        "by_channel": by_channel,
    }


@app.get("/citizens/{citizen_id}/history", response_model=List[EventOut])
def citizen_history(citizen_id: str, db: Session = Depends(get_db)):
    return (
        db.query(models.EngagementEvent)
        .filter(models.EngagementEvent.citizen_id == citizen_id)
        .order_by(models.EngagementEvent.timestamp.desc())
        .all()
    )


@app.get("/stats/global")
def global_stats(db: Session = Depends(get_db)):
    all_events = db.query(models.EngagementEvent).all()
    campaigns: set = set()
    citizens: set = set()
    by_type: dict = {}

    for ev in all_events:
        campaigns.add(ev.campaign_id)
        citizens.add(ev.citizen_id)
        by_type[ev.event_type] = by_type.get(ev.event_type, 0) + 1

    return {
        "total_events": len(all_events),
        "active_campaigns": len(campaigns),
        "engaged_citizens": len(citizens),
        "by_event_type": by_type,
    }
