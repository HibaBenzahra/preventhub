import os
import uuid
import datetime
from typing import Optional, List

import httpx
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import engine, get_db
import models

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Campaign Management Service", version="1.0")

RISK_URL = os.getenv("RISK_SERVICE_URL", "http://risk-stratification:8000")
COMM_URL = os.getenv("COMMUNICATION_SERVICE_URL", "http://communication:8000")


# ── Schemas ───────────────────────────────────────────────────────────────────

class CampaignCreate(BaseModel):
    title: str
    type: str
    target_age_min: int = 0
    target_age_max: int = 120
    target_region: str
    target_risk_level: str = "LOW"
    start_date: datetime.date
    message_template: str
    cost: float = 0.0
    population_target: int = 0


class CampaignUpdate(BaseModel):
    title: Optional[str] = None
    type: Optional[str] = None
    target_age_min: Optional[int] = None
    target_age_max: Optional[int] = None
    target_region: Optional[str] = None
    target_risk_level: Optional[str] = None
    start_date: Optional[datetime.date] = None
    message_template: Optional[str] = None
    status: Optional[str] = None
    cost: Optional[float] = None
    population_target: Optional[int] = None


class CampaignOut(BaseModel):
    id: str
    title: str
    type: str
    target_age_min: int
    target_age_max: int
    target_region: str
    target_risk_level: str
    start_date: datetime.date
    message_template: str
    status: str
    cost: float
    population_target: int
    created_at: datetime.datetime

    model_config = {"from_attributes": True}


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "campaign-management"}


@app.post("/campaigns", response_model=CampaignOut, status_code=201)
def create_campaign(payload: CampaignCreate, db: Session = Depends(get_db)):
    c = models.Campaign(id=str(uuid.uuid4()), **payload.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@app.get("/campaigns", response_model=List[CampaignOut])
def list_campaigns(
    status: Optional[str] = None,
    type: Optional[str] = None,
    region: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(models.Campaign)
    if status:
        q = q.filter(models.Campaign.status == status)
    if type:
        q = q.filter(models.Campaign.type == type)
    if region:
        q = q.filter(models.Campaign.target_region == region)
    return q.order_by(models.Campaign.created_at.desc()).all()


@app.get("/campaigns/{campaign_id}", response_model=CampaignOut)
def get_campaign(campaign_id: str, db: Session = Depends(get_db)):
    c = db.query(models.Campaign).filter(models.Campaign.id == campaign_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return c


@app.put("/campaigns/{campaign_id}", response_model=CampaignOut)
def update_campaign(
    campaign_id: str, payload: CampaignUpdate, db: Session = Depends(get_db)
):
    c = db.query(models.Campaign).filter(models.Campaign.id == campaign_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(c, k, v)
    c.updated_at = datetime.datetime.utcnow()
    db.commit()
    db.refresh(c)
    return c


@app.delete("/campaigns/{campaign_id}", status_code=204)
def delete_campaign(campaign_id: str, db: Session = Depends(get_db)):
    c = db.query(models.Campaign).filter(models.Campaign.id == campaign_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    db.delete(c)
    db.commit()


@app.post("/campaigns/{campaign_id}/launch")
async def launch_campaign(campaign_id: str, db: Session = Depends(get_db)):
    c = db.query(models.Campaign).filter(models.Campaign.id == campaign_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if c.status == "cancelled":
        raise HTTPException(status_code=400, detail="Cannot launch a cancelled campaign")
    if c.status == "completed":
        raise HTTPException(status_code=400, detail="Campaign already completed")

    async with httpx.AsyncClient(timeout=30.0) as client:
        # 1. Fetch matching citizens from risk service
        risk_resp = await client.get(
            f"{RISK_URL}/patients",
            params={
                "region": c.target_region,
                "age_min": c.target_age_min,
                "age_max": c.target_age_max,
                "min_risk_level": c.target_risk_level,
            },
        )
        if risk_resp.status_code != 200:
            raise HTTPException(
                status_code=502, detail=f"Risk service error: {risk_resp.text}"
            )
        citizens = risk_resp.json()

        if not citizens:
            return {
                "campaign_id": campaign_id,
                "status": "launched",
                "citizens_targeted": 0,
                "messages_sent": 0,
                "messages_failed": 0,
                "note": "No citizens matched targeting criteria",
            }

        # 2. Send messages via communication service
        sent, failed = 0, 0
        for citizen in citizens:
            msg_resp = await client.post(
                f"{COMM_URL}/send",
                json={
                    "citizen": citizen,
                    "campaign_id": campaign_id,
                    "subject": f"[PreventHub] {c.title}",
                    "body": c.message_template,
                },
            )
            if msg_resp.status_code == 200:
                sent += 1
            else:
                failed += 1

    c.status = "active"
    c.updated_at = datetime.datetime.utcnow()
    db.commit()

    return {
        "campaign_id": campaign_id,
        "status": "launched",
        "citizens_targeted": len(citizens),
        "messages_sent": sent,
        "messages_failed": failed,
    }


@app.post("/campaigns/{campaign_id}/complete")
def complete_campaign(campaign_id: str, db: Session = Depends(get_db)):
    c = db.query(models.Campaign).filter(models.Campaign.id == campaign_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    c.status = "completed"
    c.updated_at = datetime.datetime.utcnow()
    db.commit()
    return {"campaign_id": campaign_id, "status": "completed"}


@app.post("/campaigns/{campaign_id}/cancel")
def cancel_campaign(campaign_id: str, db: Session = Depends(get_db)):
    c = db.query(models.Campaign).filter(models.Campaign.id == campaign_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    c.status = "cancelled"
    c.updated_at = datetime.datetime.utcnow()
    db.commit()
    return {"campaign_id": campaign_id, "status": "cancelled"}
