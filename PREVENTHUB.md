# PreventHub — Public Health Prevention Platform

**Project 7 — AI Agents & Decision Systems**
**Authors:** Es-Saouita Assia & Benzahra Hiba
**Institution:** ENSAM Rabat — Filière INDIA S4
**Year:** 2025/2026 — Supervisor: Pr. Abderrahim Elqadi

---

## Table of Contents

1. [Problem Statement](#1-problem-statement)
2. [System Actors](#2-system-actors)
3. [Expected Deliverables](#3-expected-deliverables)
4. [System Architecture](#4-system-architecture)
5. [Full Data Pipeline](#5-full-data-pipeline)
6. [Microservices — Deep Dive](#6-microservices--deep-dive)
   - [Service 1 — Campaign Management](#service-1--campaign-management-port-8001)
   - [Service 2 — Risk Stratification](#service-2--risk-stratification-port-8002)
   - [Service 3 — Engagement Tracking](#service-3--engagement-tracking-port-8003)
   - [Service 4 — Impact Analytics](#service-4--impact-analytics-port-8004)
   - [Service 5 — Communication](#service-5--communication-port-8005)
7. [Inter-Service Communication Map](#7-inter-service-communication-map)
8. [Database Design](#8-database-design)
9. [Risk Scoring Engine](#9-risk-scoring-engine)
10. [ROI & Impact Calculation](#10-roi--impact-calculation)
11. [Deployment — Docker Compose](#11-deployment--docker-compose)
12. [Project File Structure](#12-project-file-structure)
13. [How to Run](#13-how-to-run)
14. [API Reference](#14-api-reference)
15. [Ethics & Data Protection](#15-ethics--data-protection)
16. [Improvements Over the Original PDF](#16-improvements-over-the-original-pdf)

---

## 1. Problem Statement

Public health systems struggle to efficiently target their prevention campaigns (vaccination, screening, hygiene) across populations with heterogeneous risk profiles. Generic, one-size-fits-all approaches produce:

- Low sanitary ROI (resources spent on low-risk populations)
- Insufficient citizen engagement and adherence
- No measurable feedback loop on campaign effectiveness
- No visibility into which channels (email, SMS, push) produce the best results

**PreventHub** solves this by combining citizen risk stratification, targeted campaign management, multi-channel communication, and real-time impact analytics into a single, modular microservices platform.

---

## 2. System Actors

| Actor | Role in PreventHub |
|---|---|
| **Citizens / Patients** | Receive targeted prevention messages; their engagement is tracked |
| **Healthcare Professionals** | Can relay campaigns and prescribe prevention measures |
| **Public Health Agencies** | Create and pilot campaigns; evaluate ROI and coverage |
| **Local Authorities** | Coordinate campaigns at the regional level |
| **System Administrator** | Manages patients, seeds data, monitors service health |

---

## 3. Expected Deliverables

| Deliverable | Status |
|---|---|
| Targeting model: demographic, geographic, clinical rules | Implemented in `risk-stratification-service` |
| Medically validated prevention message library | Supported via `message_template` in campaigns |
| Functional `docker-compose.yml` with all services | Implemented with health checks + volumes |
| Report: ethics, impact measurement, data protection | Covered in this document and in code |

---

## 4. System Architecture

PreventHub is built as a **microservices** platform. Each service is:
- An independent Python process (FastAPI)
- Containerised in its own Docker image
- Backed by its own SQLite database (persistent via Docker volumes)
- Reachable via REST API on a dedicated port
- Connected to all other services via a private Docker bridge network (`preventhub-net`)

```
┌─────────────────────────────────────────────────────────────────────┐
│                        preventhub-net (Docker bridge)               │
│                                                                     │
│  ┌──────────────────┐        ┌───────────────────────┐              │
│  │ campaign-mgmt    │───────▶│ risk-stratification   │              │
│  │ :8001            │        │ :8002                 │              │
│  └────────┬─────────┘        └───────────────────────┘              │
│           │                                                          │
│           │ calls                                                    │
│           ▼                                                          │
│  ┌──────────────────┐        ┌───────────────────────┐              │
│  │ communication    │───────▶│ engagement-tracking   │              │
│  │ :8005            │        │ :8003                 │              │
│  └──────────────────┘        └──────────┬────────────┘              │
│                                         │                            │
│                               ┌─────────▼──────────┐                │
│                               │ impact-analytics   │                │
│                               │ :8004              │                │
│                               └────────────────────┘                │
└─────────────────────────────────────────────────────────────────────┘
```

### Technology Stack

| Layer | Technology |
|---|---|
| API Framework | FastAPI (Python 3.11) |
| Data Validation | Pydantic v2 |
| ORM / Database | SQLAlchemy 2.0 + SQLite |
| Inter-service HTTP | httpx (async) |
| Containerisation | Docker + Docker Compose v3.9 |
| Email | smtplib (configurable SMTP / mock mode) |
| SMS | Mock (plug-in ready for Twilio/OVH) |
| Push notifications | Mock (plug-in ready for Firebase FCM) |

---

## 5. Full Data Pipeline

The complete lifecycle of a prevention campaign flows through all 5 services:

```
STEP 1 — Patient Registration
  Admin  ──POST /patients──▶  risk-stratification-service
                               │
                               └── Computes risk score (0.0–1.0)
                               └── Classifies: LOW / MEDIUM / HIGH
                               └── Persists to risk.db

STEP 2 — Campaign Creation
  Admin  ──POST /campaigns──▶  campaign-management-service
                                │
                                └── Stores: title, type, region, age range,
                                │   min risk level, budget, message template
                                └── Status: "draft"
                                └── Persists to campaigns.db

STEP 3 — Campaign Launch
  Admin  ──POST /campaigns/{id}/launch──▶  campaign-management-service
                                            │
                              ┌─────────────▼──────────────────┐
                              │  GET /patients?region=X        │
                              │         &age_min=Y             │──▶  risk-stratification
                              │         &min_risk_level=Z      │     Returns matching citizens
                              └─────────────┬──────────────────┘
                                            │
                              ┌─────────────▼──────────────────┐
                              │  POST /send  (for each citizen) │──▶  communication-service
                              └─────────────┬──────────────────┘
                                            │
                              ┌─────────────▼──────────────────┐
                              │  Dispatches by preferred channel│
                              │  email → smtplib / mock        │
                              │  sms   → Twilio stub / mock    │
                              │  push  → FCM stub / mock       │
                              └─────────────┬──────────────────┘
                                            │
                              ┌─────────────▼──────────────────┐
                              │  POST /events {type: "opened"} │──▶  engagement-tracking
                              └────────────────────────────────┘     Persists to engagement.db

STEP 4 — Citizen Engagement (ongoing)
  Citizen action  ──POST /events──▶  engagement-tracking-service
                                      │
                                      └── Records: clicked / enrolled /
                                          completed / dropped
                                      └── With timestamp + channel

STEP 5 — Impact Analysis
  Admin  ──GET /campaigns/{id}/impact──▶  impact-analytics-service
                                           │
                             ┌─────────────▼──────────────────┐
                             │  GET /campaigns/{id}           │──▶  campaign-management
                             │  Returns: cost, target pop.    │
                             └─────────────┬──────────────────┘
                                           │
                             ┌─────────────▼──────────────────┐
                             │  GET /campaigns/{id}/stats     │──▶  engagement-tracking
                             │  Returns: enrolled, completed  │
                             └─────────────┬──────────────────┘
                                           │
                             ┌─────────────▼──────────────────┐
                             │  Computes:                     │
                             │  - Coverage rate (%)           │
                             │  - Cost per person (MAD)       │
                             │  - Cases avoided (estimate)    │
                             │  - ROI (%)                     │
                             └────────────────────────────────┘
```

---

## 6. Microservices — Deep Dive

---

### Service 1 — Campaign Management (port 8001)

**Purpose:** Central hub for creating, targeting, scheduling, and launching prevention campaigns.

**Files:**
- `app.py` — FastAPI application and all endpoints
- `models.py` — SQLAlchemy `Campaign` model
- `database.py` — SQLite engine and session factory

**Campaign Model:**

| Field | Type | Description |
|---|---|---|
| `id` | UUID string | Auto-generated unique identifier |
| `title` | string | Human-readable campaign name |
| `type` | string | `vaccination`, `depistage`, or `hygiene` |
| `target_age_min` | int | Minimum citizen age for targeting |
| `target_age_max` | int | Maximum citizen age for targeting |
| `target_region` | string | Geographic targeting (e.g., "Casablanca") |
| `target_risk_level` | string | Minimum risk level: `LOW`, `MEDIUM`, or `HIGH` |
| `start_date` | date | Planned campaign start date |
| `message_template` | string | The prevention message to send |
| `status` | string | `draft` → `active` → `completed` / `cancelled` |
| `cost` | float | Campaign budget in MAD |
| `population_target` | int | Expected number of citizens to reach |
| `created_at` / `updated_at` | datetime | Audit timestamps |

**Campaign Status Lifecycle:**
```
draft ──(launch)──▶ active ──(complete)──▶ completed
  └──(cancel)──▶ cancelled
```

**Endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Service health check |
| POST | `/campaigns` | Create a new campaign |
| GET | `/campaigns` | List all campaigns (filter by status, type, region) |
| GET | `/campaigns/{id}` | Get a single campaign |
| PUT | `/campaigns/{id}` | Update campaign fields |
| DELETE | `/campaigns/{id}` | Delete a campaign |
| POST | `/campaigns/{id}/launch` | **Launch** — triggers risk query + message dispatch |
| POST | `/campaigns/{id}/complete` | Mark campaign as completed |
| POST | `/campaigns/{id}/cancel` | Cancel campaign |

**Launch flow (detailed):**
1. Validates campaign exists and is not cancelled/completed
2. Calls `GET /patients` on risk service with region + age range + min risk level filters
3. For each matching citizen, calls `POST /send` on communication service
4. Updates campaign status to `active`
5. Returns count of targeted citizens, messages sent, messages failed

---

### Service 2 — Risk Stratification (port 8002)

**Purpose:** Manages the citizen/patient registry and computes individual health risk scores used for campaign targeting.

**Files:**
- `app.py` — FastAPI application
- `models.py` — SQLAlchemy `Patient` model
- `risk_engine.py` — Scoring and classification logic
- `database.py` — SQLite engine and session factory

**Patient Model:**

| Field | Type | Description |
|---|---|---|
| `id` | UUID string | Auto-generated unique identifier |
| `name` | string | Patient full name |
| `age` | int | Patient age |
| `region` | string | Geographic region |
| `email` | string | Contact email |
| `phone` | string | Contact phone number |
| `preferred_channel` | string | `email`, `sms`, or `push` |
| `diabete` | boolean | Diabetes diagnosis |
| `hypertension` | boolean | Hypertension diagnosis |
| `vaccine_up_to_date` | boolean | Whether vaccination is current |
| `risk_score` | float | Computed score 0.0–1.0 |
| `risk_level` | string | `LOW`, `MEDIUM`, or `HIGH` |

Risk score is **automatically computed** whenever a patient is created or updated.

**Endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Service health check |
| POST | `/patients` | Register a patient (auto-computes risk score) |
| GET | `/patients` | List patients with filters (region, age range, min risk level) |
| GET | `/patients/{id}` | Get a patient |
| PUT | `/patients/{id}` | Update patient data (auto-recomputes risk score) |
| DELETE | `/patients/{id}` | Permanently delete patient (GDPR right to erasure) |
| POST | `/patients/{id}/score` | Force-recalculate risk score |
| GET | `/patients/stats` | Aggregate counts by risk level |
| POST | `/seed` | Create 30 demo patients for testing |

**Listing filter parameters:**

| Param | Type | Effect |
|---|---|---|
| `region` | string | Exact match on patient region |
| `age_min` | int | Patients with age >= value |
| `age_max` | int | Patients with age <= value |
| `risk_level` | string | Exact match: LOW / MEDIUM / HIGH |
| `min_risk_level` | string | Minimum level: e.g., MEDIUM includes MEDIUM + HIGH |

---

### Service 3 — Engagement Tracking (port 8003)

**Purpose:** Records every citizen interaction with a campaign (message opens, clicks, enrollments, completions, dropouts) and provides aggregate statistics.

**Files:**
- `app.py` — FastAPI application
- `models.py` — SQLAlchemy `EngagementEvent` model
- `database.py` — SQLite engine and session factory

**EngagementEvent Model:**

| Field | Type | Description |
|---|---|---|
| `id` | UUID string | Auto-generated |
| `citizen_id` | string | References a patient ID |
| `campaign_id` | string | References a campaign ID |
| `event_type` | string | `opened`, `clicked`, `enrolled`, `completed`, `dropped` |
| `channel` | string | Which channel triggered the event |
| `timestamp` | datetime | When the event occurred |

**Event Types Explained:**

| Event | Meaning |
|---|---|
| `opened` | Citizen received and opened the message (auto-logged by communication service) |
| `clicked` | Citizen clicked a link in the message |
| `enrolled` | Citizen signed up / registered for the campaign |
| `completed` | Citizen completed the campaign action (e.g., got vaccinated) |
| `dropped` | Citizen abandoned after enrolling |

**Endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Service health check |
| POST | `/events` | Log a new engagement event |
| GET | `/events` | List events (filter by campaign, citizen, event type) |
| GET | `/campaigns/{id}/stats` | Aggregate stats for a campaign |
| GET | `/citizens/{id}/history` | All events for a specific citizen |
| GET | `/stats/global` | Platform-wide engagement stats |

**Sample campaign stats response:**
```json
{
  "campaign_id": "abc-123",
  "total_events": 47,
  "unique_citizens": 32,
  "by_event_type": {
    "opened": 30,
    "enrolled": 12,
    "completed": 8,
    "dropped": 4
  },
  "by_channel": {
    "email": 20,
    "sms": 8,
    "push": 4
  }
}
```

---

### Service 4 — Impact Analytics (port 8004)

**Purpose:** Aggregates data from the campaign and engagement services to compute measurable impact metrics: coverage rate, cost efficiency, estimated cases avoided, and ROI.

This service has **no database of its own** — it is a pure analytics layer that queries other services in real time.

**Files:**
- `app.py` — FastAPI application with async httpx calls to other services

**Endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Service health check |
| GET | `/campaigns/{id}/impact` | Full impact report for one campaign |
| GET | `/dashboard` | Platform-wide summary dashboard |

**Sample impact report response:**
```json
{
  "campaign_id": "abc-123",
  "campaign_title": "Campagne Vaccination Casablanca",
  "campaign_type": "vaccination",
  "campaign_status": "active",
  "population_target": 100,
  "enrolled": 42,
  "completed": 28,
  "dropped": 6,
  "coverage_pct": 42.0,
  "completion_rate_pct": 66.67,
  "dropout_rate_pct": 14.29,
  "cost_mad": 50000,
  "cost_per_person_mad": 1190.48,
  "cases_avoided_estimate": 5.0,
  "roi_pct": -94.0,
  "engagement_breakdown": { "opened": 42, "enrolled": 42, "completed": 28, "dropped": 6 },
  "channel_breakdown": { "email": 30, "sms": 10, "push": 2 },
  "unique_citizens_engaged": 42,
  "notes": {
    "protection_rate": "12.0% (WHO average for prevention campaigns)",
    "cost_per_case_reference": "500 MAD (DPRF 2023)"
  }
}
```

---

### Service 5 — Communication (port 8005)

**Purpose:** Dispatches prevention messages to citizens through their preferred channel (email, SMS, push notification) and logs every message to the database. Also auto-notifies the engagement tracking service when a message is sent.

**Files:**
- `app.py` — FastAPI application
- `sender.py` — Channel dispatch logic (email / SMS / push)
- `models.py` — SQLAlchemy `Message` model
- `database.py` — SQLite engine and session factory

**Message Model:**

| Field | Type | Description |
|---|---|---|
| `id` | UUID string | Auto-generated |
| `citizen_id` | string | Target citizen |
| `campaign_id` | string | Source campaign |
| `channel` | string | `email`, `sms`, or `push` |
| `recipient` | string | Email address or phone number used |
| `subject` | string | Message subject |
| `body` | string | Full message text |
| `status` | string | `sent`, `failed`, or `mock` |
| `error` | string | Error detail if status is `failed` |
| `sent_at` | datetime | Send timestamp |

**Channel Dispatch Logic (`sender.py`):**

```
dispatch(citizen, subject, body)
    │
    ├── preferred_channel == "email" AND email exists?
    │       └── send_email() → smtplib SMTP (or mock log)
    │
    ├── preferred_channel == "sms" AND phone exists?
    │       └── send_sms() → Twilio stub (or mock log)
    │
    └── otherwise
            └── send_push() → FCM stub (or mock log)
```

**Mock mode** (default): All channels log to stdout and record `status: "mock"` in the database. Set `MOCK_EMAIL=false` in `.env` to enable real SMTP sending.

**Endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Service health check |
| POST | `/send` | Send a message to one citizen |
| GET | `/messages` | List all messages (filter by campaign, citizen, status, channel) |
| GET | `/messages/{id}` | Get a single message |
| GET | `/stats` | Aggregate message stats by status and channel |

**Automatic engagement event:** Every successful `POST /send` call fires a non-blocking `POST /events` to the engagement tracking service with `event_type: "opened"`.

---

## 7. Inter-Service Communication Map

```
campaign-management ──────GET /patients─────────────────▶ risk-stratification
                    ──────POST /send (per citizen)───────▶ communication

communication       ──────POST /events {opened}──────────▶ engagement-tracking

impact-analytics    ──────GET /campaigns/{id}─────────────▶ campaign-management
                    ──────GET /campaigns/{id}/stats────────▶ engagement-tracking
                    ──────GET /campaigns (dashboard)───────▶ campaign-management
                    ──────GET /stats/global (dashboard)────▶ engagement-tracking
```

All inter-service calls use **httpx** (async HTTP client). Service hostnames resolve via Docker's internal DNS using the service names defined in `docker-compose.yml`.

Internal base URLs (set in `.env`):
- `CAMPAIGN_SERVICE_URL=http://campaign-management:8000`
- `RISK_SERVICE_URL=http://risk-stratification:8000`
- `ENGAGEMENT_SERVICE_URL=http://engagement-tracking:8000`
- `COMMUNICATION_SERVICE_URL=http://communication:8000`

---

## 8. Database Design

Each service owns its own isolated SQLite database, stored in a named Docker volume for persistence across container restarts.

### campaigns.db (campaign-management-service)
```
campaigns
├── id                TEXT PRIMARY KEY
├── title             TEXT NOT NULL
├── type              TEXT NOT NULL
├── target_age_min    INTEGER
├── target_age_max    INTEGER
├── target_region     TEXT NOT NULL
├── target_risk_level TEXT
├── start_date        DATE
├── message_template  TEXT NOT NULL
├── status            TEXT DEFAULT 'draft'
├── cost              REAL DEFAULT 0.0
├── population_target INTEGER DEFAULT 0
├── created_at        DATETIME
└── updated_at        DATETIME
```

### risk.db (risk-stratification-service)
```
patients
├── id                TEXT PRIMARY KEY
├── name              TEXT NOT NULL
├── age               INTEGER NOT NULL
├── region            TEXT NOT NULL
├── email             TEXT
├── phone             TEXT
├── preferred_channel TEXT DEFAULT 'email'
├── diabete           BOOLEAN DEFAULT FALSE
├── hypertension      BOOLEAN DEFAULT FALSE
├── vaccine_up_to_date BOOLEAN DEFAULT TRUE
├── risk_score        REAL DEFAULT 0.0
├── risk_level        TEXT DEFAULT 'LOW'
├── created_at        DATETIME
└── updated_at        DATETIME
```

### engagement.db (engagement-tracking-service)
```
engagement_events
├── id           TEXT PRIMARY KEY
├── citizen_id   TEXT NOT NULL  [indexed]
├── campaign_id  TEXT NOT NULL  [indexed]
├── event_type   TEXT NOT NULL
├── channel      TEXT
└── timestamp    DATETIME       [indexed]
```

### communication.db (communication-service)
```
messages
├── id          TEXT PRIMARY KEY
├── citizen_id  TEXT NOT NULL  [indexed]
├── campaign_id TEXT NOT NULL  [indexed]
├── channel     TEXT NOT NULL
├── recipient   TEXT
├── subject     TEXT
├── body        TEXT
├── status      TEXT DEFAULT 'pending'
├── error       TEXT
└── sent_at     DATETIME
```

---

## 9. Risk Scoring Engine

The risk engine (`risk_engine.py`) computes a numerical score between 0.0 and 1.0 for each patient, then classifies them into a risk tier.

### Weights

| Risk Factor | Weight | Source |
|---|---|---|
| Age > 60 | +0.20 | WHO: age as major comorbidity factor |
| Diabetes | +0.30 | HAS: diabetes multiplies infection risk |
| Hypertension | +0.25 | HAS: hypertension comorbidity factor |
| Not vaccinated | +0.25 | Vaccination coverage gap indicator |

### Score Calculation

```python
score = 0.0
if age > 60:            score += 0.20
if diabete:             score += 0.30
if hypertension:        score += 0.25
if not vaccine_up_to_date: score += 0.25

score = min(score, 1.0)   # cap at 1.0
```

### Classification Thresholds

| Score Range | Risk Level | Example Profile |
|---|---|---|
| 0.00 – 0.39 | LOW | Young, healthy, vaccinated |
| 0.40 – 0.69 | MEDIUM | Adult with one comorbidity |
| 0.70 – 1.00 | HIGH | Elderly with multiple comorbidities, unvaccinated |

### Examples

| Age | Diabete | Hypertension | Vaccinated | Score | Level |
|---|---|---|---|---|---|
| 30 | No | No | Yes | 0.00 | LOW |
| 45 | Yes | No | Yes | 0.30 | LOW |
| 55 | No | Yes | No | 0.50 | MEDIUM |
| 65 | Yes | No | Yes | 0.50 | MEDIUM |
| 70 | Yes | Yes | No | 1.00 | HIGH |

---

## 10. ROI & Impact Calculation

The impact analytics service computes economic and public health metrics for each launched campaign.

### Formulas

```
coverage_pct         = (enrolled / population_target) × 100

completion_rate_pct  = (completed / enrolled) × 100

dropout_rate_pct     = (dropped / enrolled) × 100

cost_per_person      = cost_mad / enrolled

cases_avoided        = enrolled × 0.12
                       (12% protection rate — WHO prevention campaign average)

roi_pct              = ((cases_avoided × 500) − cost_mad) / cost_mad × 100
                       (500 MAD per avoided case — DPRF 2023 reference)
```

### Reading the ROI

| ROI value | Interpretation |
|---|---|
| > 0% | Campaign generates more value (in avoided cases) than it costs |
| = 0% | Break-even: cost equals avoided-case value |
| < 0% | Campaign costs more than estimated case-avoidance value |
| `null` | Campaign has no budget set (cost = 0) |

A negative ROI does not mean the campaign failed — prevention value is broader than the single monetary proxy used here. The metric is a comparative tool between campaigns of the same type.

---

## 11. Deployment — Docker Compose

### Services & Ports

| Container | Port (host:container) | Volume | Depends on |
|---|---|---|---|
| `preventhub-campaign` | 8001:8000 | `campaign-data` | — |
| `preventhub-risk` | 8002:8000 | `risk-data` | — |
| `preventhub-engagement` | 8003:8000 | `engagement-data` | — |
| `preventhub-impact` | 8004:8000 | — | campaign + engagement (healthy) |
| `preventhub-communication` | 8005:8000 | `communication-data` | engagement (healthy) |

### Health Checks

Every container runs:
```yaml
healthcheck:
  test: ["CMD-SHELL", "curl -sf http://localhost:8000/health || exit 1"]
  interval: 20s
  timeout: 10s
  retries: 5
  start_period: 15s
```

`impact-analytics` and `communication` only start after their dependencies pass health checks (`condition: service_healthy`).

### Common Dockerfile (all services)
```dockerfile
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p data
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

`curl` is installed explicitly to support the Docker health check command.

### Environment Variables (`.env`)

```bash
# SMTP — only used when MOCK_EMAIL=false
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASS=your-app-password
SMTP_FROM=noreply@preventhub.ma

# Set to false to use real sending
MOCK_EMAIL=true
MOCK_SMS=true
MOCK_PUSH=true

# Internal Docker hostnames
CAMPAIGN_SERVICE_URL=http://campaign-management:8000
RISK_SERVICE_URL=http://risk-stratification:8000
ENGAGEMENT_SERVICE_URL=http://engagement-tracking:8000
COMMUNICATION_SERVICE_URL=http://communication:8000
```

---

## 12. Project File Structure

```
preventhub/
│
├── docker-compose.yml                    # Orchestration of all 5 services
├── .env                                  # Active environment variables (not versioned)
├── .env.example                          # Template for new deployments
│
├── campaign-management-service/
│   ├── app.py                            # FastAPI app — all campaign endpoints
│   ├── models.py                         # Campaign SQLAlchemy model
│   ├── database.py                       # SQLite engine + session factory
│   ├── requirements.txt
│   └── Dockerfile
│
├── risk-stratification-service/
│   ├── app.py                            # FastAPI app — patient registry endpoints
│   ├── risk_engine.py                    # Score computation + classification logic
│   ├── models.py                         # Patient SQLAlchemy model
│   ├── database.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── engagement-tracking-service/
│   ├── app.py                            # FastAPI app — event logging + stats
│   ├── models.py                         # EngagementEvent SQLAlchemy model
│   ├── database.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── impact-analytics-service/
│   ├── app.py                            # FastAPI app — ROI + dashboard (no DB)
│   ├── requirements.txt
│   └── Dockerfile
│
└── communication-service/
    ├── app.py                            # FastAPI app — message dispatch endpoints
    ├── sender.py                         # Email / SMS / push dispatch logic
    ├── models.py                         # Message SQLAlchemy model
    ├── database.py
    ├── requirements.txt
    └── Dockerfile
```

---

## 13. How to Run

### Prerequisites
- Docker Desktop installed and running

### Start the platform
```bash
cd preventhub
docker-compose up --build
```

All 5 services will start. First build takes approximately 2–3 minutes.
Ready when you see `Application startup complete.` for all containers.

### Seed demo data
```bash
curl -X POST http://localhost:8002/seed
```
Creates 30 realistic demo patients across 5 Moroccan regions with varied risk profiles.

### Interactive API docs (Swagger UI)
Open in your browser:
- Campaign Management: http://localhost:8001/docs
- Risk Stratification: http://localhost:8002/docs
- Engagement Tracking: http://localhost:8003/docs
- Impact Analytics: http://localhost:8004/docs
- Communication: http://localhost:8005/docs

### End-to-end test flow

**1. Create a campaign:**
```bash
curl -X POST http://localhost:8001/campaigns \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Campagne Vaccination Casablanca 2026",
    "type": "vaccination",
    "target_region": "Casablanca",
    "target_age_min": 0,
    "target_age_max": 120,
    "target_risk_level": "MEDIUM",
    "start_date": "2026-05-01",
    "message_template": "Bonjour, participez à notre campagne de vaccination gratuite. Protégez-vous et protégez votre communauté.",
    "cost": 50000,
    "population_target": 100
  }'
```

**2. Launch the campaign** (replace `<id>` with the returned `id`):
```bash
curl -X POST http://localhost:8001/campaigns/<id>/launch
```

**3. Simulate citizen engagement** (enroll some citizens):
```bash
curl -X POST http://localhost:8003/events \
  -H "Content-Type: application/json" \
  -d '{"citizen_id": "<patient_id>", "campaign_id": "<campaign_id>", "event_type": "enrolled", "channel": "email"}'
```

**4. View the impact report:**
```bash
curl http://localhost:8004/campaigns/<id>/impact
```

**5. View the platform dashboard:**
```bash
curl http://localhost:8004/dashboard
```

### Stop the platform
```bash
docker-compose down
```

To also delete all data:
```bash
docker-compose down -v
```

---

## 14. API Reference

### Campaign Management — `http://localhost:8001`

| Method | Endpoint | Body / Params | Description |
|---|---|---|---|
| GET | `/health` | — | Health check |
| POST | `/campaigns` | `CampaignCreate` JSON | Create campaign |
| GET | `/campaigns` | `?status=&type=&region=` | List campaigns |
| GET | `/campaigns/{id}` | — | Get campaign |
| PUT | `/campaigns/{id}` | `CampaignUpdate` JSON | Update campaign |
| DELETE | `/campaigns/{id}` | — | Delete campaign |
| POST | `/campaigns/{id}/launch` | — | Launch campaign |
| POST | `/campaigns/{id}/complete` | — | Mark completed |
| POST | `/campaigns/{id}/cancel` | — | Cancel campaign |

### Risk Stratification — `http://localhost:8002`

| Method | Endpoint | Body / Params | Description |
|---|---|---|---|
| GET | `/health` | — | Health check |
| POST | `/patients` | `PatientCreate` JSON | Register patient |
| GET | `/patients` | `?region=&age_min=&age_max=&min_risk_level=` | List patients |
| GET | `/patients/stats` | — | Counts by risk level |
| GET | `/patients/{id}` | — | Get patient |
| PUT | `/patients/{id}` | `PatientUpdate` JSON | Update patient |
| DELETE | `/patients/{id}` | — | Delete (right to erasure) |
| POST | `/patients/{id}/score` | — | Recalculate risk score |
| POST | `/seed` | — | Create 30 demo patients |

### Engagement Tracking — `http://localhost:8003`

| Method | Endpoint | Body / Params | Description |
|---|---|---|---|
| GET | `/health` | — | Health check |
| POST | `/events` | `EventCreate` JSON | Log event |
| GET | `/events` | `?campaign_id=&citizen_id=&event_type=` | List events |
| GET | `/campaigns/{id}/stats` | — | Campaign engagement stats |
| GET | `/citizens/{id}/history` | — | Citizen event history |
| GET | `/stats/global` | — | Platform-wide stats |

### Impact Analytics — `http://localhost:8004`

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/campaigns/{id}/impact` | Full impact + ROI report |
| GET | `/dashboard` | Platform dashboard |

### Communication — `http://localhost:8005`

| Method | Endpoint | Body / Params | Description |
|---|---|---|---|
| GET | `/health` | — | Health check |
| POST | `/send` | `SendRequest` JSON | Send message to citizen |
| GET | `/messages` | `?campaign_id=&status=&channel=` | List messages |
| GET | `/messages/{id}` | — | Get message |
| GET | `/stats` | — | Message stats by status + channel |

---

## 15. Ethics & Data Protection

PreventHub was designed from the ground up with ethical targeting and data minimisation principles.

### Implemented Safeguards

| Principle | Implementation |
|---|---|
| **Pseudonymisation** | Citizens are referenced only by UUID — no personal data crosses service boundaries in unprotected form |
| **Data minimisation** | Only clinically relevant fields (age, comorbidities, vaccination) are stored in the risk service |
| **Explicit consent** | The enrollment event (`event_type: enrolled`) represents a citizen opting in — campaigns should not mark someone as enrolled without their action |
| **Right to erasure** | `DELETE /patients/{id}` permanently removes all patient data from the risk service |
| **Audit trail** | Every engagement event is timestamped and persisted — a complete history of what was sent to whom and when |
| **Aggregated epidemiology** | Impact analytics aggregate at campaign level — no individual health data is exposed through analytics endpoints |
| **Legal compliance** | Architecture respects Morocco's **Loi 09-08** on personal data protection — consent, minimisation, and erasure rights are all supported |

### Data Sources

Risk stratification weights are derived from:
- WHO guidelines on chronic disease comorbidities
- HAS (Haute Autorité de Santé) comorbidity risk factors
- Ministry of Health vaccination coverage data

No individual patient data is sourced externally — all data is entered explicitly by authorised administrators.

---

## 16. Improvements Over the Original PDF

The original report described the architecture conceptually with basic code snippets. This implementation resolves every identified issue:

| Issue in PDF | Resolution |
|---|---|
| In-memory storage (`dict`, `list`) — lost on restart | SQLite + SQLAlchemy with Docker volumes per service |
| `_send_push` not implemented | Fully implemented with mock/stub pattern, plug-in ready for FCM |
| Services never calling each other | Complete async httpx call chain across all 5 services |
| No HTTP 404 responses | All services return proper 404/400/502 with detail messages |
| `payload.dict()` — Pydantic v1 deprecated syntax | Updated to Pydantic v2 `model_dump()` throughout |
| No health checks | `GET /health` endpoint on every service + Docker healthcheck directive |
| No `depends_on` relationships | `impact-analytics` and `communication` wait for dependencies to be healthy |
| ROI constants unexplained | Constants annotated with source references in code and in this document |
| No Docker network isolation | Dedicated `preventhub-net` bridge network |
| No named volumes | Four named volumes with data persistence across restarts |
| Audit log mentioned but not shown | `engagement_events` table serves as the complete audit log |
| No right-to-erasure implementation | `DELETE /patients/{id}` with permanent deletion |
| No pagination on list endpoints | `limit` parameter on all list endpoints |
| No timestamps on events | `timestamp` field on every `EngagementEvent` record |
| No demo data | `POST /seed` creates 30 realistic demo patients |

---

*PreventHub — ENSAM Rabat — Filière INDIA S4 — 2025/2026*
*Es-Saouita Assia & Benzahra Hiba*
