import uuid
import datetime
import random
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import engine, get_db
import models
from risk_engine import compute_score, classify, meets_minimum_level

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Risk Stratification Service", version="1.0")


# ── Schemas ───────────────────────────────────────────────────────────────────

class PatientCreate(BaseModel):
    name: str
    age: int
    region: str
    email: str = ""
    phone: str = ""
    preferred_channel: str = "email"
    diabete: bool = False
    hypertension: bool = False
    vaccine_up_to_date: bool = True


class PatientUpdate(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = None
    region: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    preferred_channel: Optional[str] = None
    diabete: Optional[bool] = None
    hypertension: Optional[bool] = None
    vaccine_up_to_date: Optional[bool] = None


class PatientOut(BaseModel):
    id: str
    name: str
    age: int
    region: str
    email: str
    phone: str
    preferred_channel: str
    diabete: bool
    hypertension: bool
    vaccine_up_to_date: bool
    risk_score: float
    risk_level: str
    created_at: datetime.datetime

    model_config = {"from_attributes": True}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _refresh_risk(p: models.Patient) -> None:
    data = {
        "age": p.age,
        "diabete": p.diabete,
        "hypertension": p.hypertension,
        "vaccine_up_to_date": p.vaccine_up_to_date,
    }
    p.risk_score = compute_score(data)
    p.risk_level = classify(p.risk_score)
    p.updated_at = datetime.datetime.utcnow()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "risk-stratification"}


@app.post("/patients", response_model=PatientOut, status_code=201)
def create_patient(payload: PatientCreate, db: Session = Depends(get_db)):
    p = models.Patient(id=str(uuid.uuid4()), **payload.model_dump())
    _refresh_risk(p)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@app.get("/patients", response_model=List[PatientOut])
def list_patients(
    region: Optional[str] = None,
    age_min: Optional[int] = None,
    age_max: Optional[int] = None,
    risk_level: Optional[str] = None,
    min_risk_level: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(models.Patient)
    if region:
        q = q.filter(models.Patient.region == region)
    if age_min is not None:
        q = q.filter(models.Patient.age >= age_min)
    if age_max is not None:
        q = q.filter(models.Patient.age <= age_max)
    if risk_level:
        q = q.filter(models.Patient.risk_level == risk_level.upper())

    patients = q.all()

    if min_risk_level:
        patients = [
            p for p in patients
            if meets_minimum_level(p.risk_level, min_risk_level.upper())
        ]

    return patients


@app.get("/patients/stats")
def patient_stats(db: Session = Depends(get_db)):
    all_p = db.query(models.Patient).all()
    counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0}
    for p in all_p:
        counts[p.risk_level] = counts.get(p.risk_level, 0) + 1
    return {"total": len(all_p), "by_risk_level": counts}


@app.get("/patients/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: str, db: Session = Depends(get_db)):
    p = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    return p


@app.put("/patients/{patient_id}", response_model=PatientOut)
def update_patient(
    patient_id: str, payload: PatientUpdate, db: Session = Depends(get_db)
):
    p = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    _refresh_risk(p)
    db.commit()
    db.refresh(p)
    return p


@app.delete("/patients/{patient_id}", status_code=204)
def delete_patient(patient_id: str, db: Session = Depends(get_db)):
    """Right to erasure — permanently removes all patient data."""
    p = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    db.delete(p)
    db.commit()


@app.post("/patients/{patient_id}/score")
def recalculate_score(patient_id: str, db: Session = Depends(get_db)):
    p = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    _refresh_risk(p)
    db.commit()
    return {"patient_id": patient_id, "risk_score": p.risk_score, "risk_level": p.risk_level}


@app.post("/seed")
def seed_demo_patients(db: Session = Depends(get_db)):
    """Create 30 demo patients across different regions and risk profiles."""
    regions = ["Casablanca", "Rabat", "Marrakech", "Fes", "Tanger"]
    channels = ["email", "sms", "push"]

    demo = [
        # High-risk patients
        {"name": "Ahmed Benali", "age": 67, "region": "Casablanca", "email": "ahmed@demo.ma",
         "phone": "+212600000001", "preferred_channel": "email",
         "diabete": True, "hypertension": True, "vaccine_up_to_date": False},
        {"name": "Fatima Zahra", "age": 72, "region": "Rabat", "email": "fatima@demo.ma",
         "phone": "+212600000002", "preferred_channel": "sms",
         "diabete": True, "hypertension": False, "vaccine_up_to_date": False},
        {"name": "Karim Idrissi", "age": 65, "region": "Marrakech", "email": "karim@demo.ma",
         "phone": "+212600000003", "preferred_channel": "email",
         "diabete": False, "hypertension": True, "vaccine_up_to_date": False},
        # Medium-risk patients
        {"name": "Nadia Alami", "age": 45, "region": "Casablanca", "email": "nadia@demo.ma",
         "phone": "+212600000004", "preferred_channel": "email",
         "diabete": True, "hypertension": False, "vaccine_up_to_date": True},
        {"name": "Youssef Tazi", "age": 50, "region": "Fes", "email": "youssef@demo.ma",
         "phone": "+212600000005", "preferred_channel": "sms",
         "diabete": False, "hypertension": True, "vaccine_up_to_date": True},
        {"name": "Salma Chraibi", "age": 38, "region": "Tanger", "email": "salma@demo.ma",
         "phone": "+212600000006", "preferred_channel": "push",
         "diabete": False, "hypertension": False, "vaccine_up_to_date": False},
        # Low-risk patients
        {"name": "Omar Mansouri", "age": 25, "region": "Casablanca", "email": "omar@demo.ma",
         "phone": "+212600000007", "preferred_channel": "email",
         "diabete": False, "hypertension": False, "vaccine_up_to_date": True},
        {"name": "Hind Berrada", "age": 30, "region": "Rabat", "email": "hind@demo.ma",
         "phone": "+212600000008", "preferred_channel": "email",
         "diabete": False, "hypertension": False, "vaccine_up_to_date": True},
        {"name": "Mehdi Ouali", "age": 33, "region": "Marrakech", "email": "mehdi@demo.ma",
         "phone": "+212600000009", "preferred_channel": "sms",
         "diabete": False, "hypertension": False, "vaccine_up_to_date": True},
        {"name": "Zineb Hajji", "age": 28, "region": "Fes", "email": "zineb@demo.ma",
         "phone": "+212600000010", "preferred_channel": "push",
         "diabete": False, "hypertension": False, "vaccine_up_to_date": True},
    ]

    # Generate 20 more random patients
    first_names = ["Ali", "Sara", "Hassan", "Amina", "Rachid", "Laila", "Mourad", "Houda",
                   "Tarik", "Rim", "Jawad", "Ghita", "Ismail", "Soukaina", "Adil"]
    last_names = ["El Amrani", "Bensouda", "Filali", "Bouhali", "Kettani", "Sekkat", "Benmoussa"]

    for i in range(20):
        name = f"{random.choice(first_names)} {random.choice(last_names)}"
        age = random.randint(18, 80)
        demo.append({
            "name": name,
            "age": age,
            "region": random.choice(regions),
            "email": f"user{i+11}@demo.ma",
            "phone": f"+21260000{i+11:04d}",
            "preferred_channel": random.choice(channels),
            "diabete": random.random() < 0.2,
            "hypertension": random.random() < 0.25,
            "vaccine_up_to_date": random.random() > 0.3,
        })

    created = 0
    for d in demo:
        p = models.Patient(id=str(uuid.uuid4()), **d)
        _refresh_risk(p)
        db.add(p)
        created += 1

    db.commit()
    return {"created": created, "message": f"{created} demo patients seeded successfully"}
