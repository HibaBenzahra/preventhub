import os
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException

app = FastAPI(title="Impact Analytics Service", version="1.0")

CAMPAIGN_URL = os.getenv("CAMPAIGN_SERVICE_URL", "http://campaign-management:8000")
ENGAGEMENT_URL = os.getenv("ENGAGEMENT_SERVICE_URL", "http://engagement-tracking:8000")

# Protection rate: average across WHO prevention campaign types (vaccination/screening)
PROTECTION_RATE = 0.12
# Cost per avoided case in MAD (Moroccan health economics reference, DPRF 2023)
COST_PER_AVOIDED_CASE_MAD = 500.0


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "impact-analytics"}


@app.get("/campaigns/{campaign_id}/impact")
async def campaign_impact(campaign_id: str):
    async with httpx.AsyncClient(timeout=15.0) as client:
        camp_resp = await client.get(f"{CAMPAIGN_URL}/campaigns/{campaign_id}")
        if camp_resp.status_code == 404:
            raise HTTPException(status_code=404, detail="Campaign not found")
        if camp_resp.status_code != 200:
            raise HTTPException(status_code=502, detail="Campaign service unavailable")
        campaign = camp_resp.json()

        eng_resp = await client.get(f"{ENGAGEMENT_URL}/campaigns/{campaign_id}/stats")
        if eng_resp.status_code != 200:
            raise HTTPException(status_code=502, detail="Engagement service unavailable")
        stats = eng_resp.json()

    enrolled = stats.get("by_event_type", {}).get("enrolled", 0)
    completed = stats.get("by_event_type", {}).get("completed", 0)
    dropped = stats.get("by_event_type", {}).get("dropped", 0)
    population_target = campaign.get("population_target", 0)
    cost = campaign.get("cost", 0.0)

    coverage_pct = round(enrolled / population_target * 100, 2) if population_target > 0 else 0.0
    completion_rate_pct = round(completed / enrolled * 100, 2) if enrolled > 0 else 0.0
    dropout_rate_pct = round(dropped / enrolled * 100, 2) if enrolled > 0 else 0.0
    cost_per_person = round(cost / enrolled, 2) if enrolled > 0 else None

    cases_avoided = round(enrolled * PROTECTION_RATE, 1)
    roi_pct = (
        round(((cases_avoided * COST_PER_AVOIDED_CASE_MAD) - cost) / cost * 100, 2)
        if cost > 0
        else None
    )

    return {
        "campaign_id": campaign_id,
        "campaign_title": campaign.get("title"),
        "campaign_type": campaign.get("type"),
        "campaign_status": campaign.get("status"),
        "population_target": population_target,
        "enrolled": enrolled,
        "completed": completed,
        "dropped": dropped,
        "coverage_pct": coverage_pct,
        "completion_rate_pct": completion_rate_pct,
        "dropout_rate_pct": dropout_rate_pct,
        "cost_mad": cost,
        "cost_per_person_mad": cost_per_person,
        "cases_avoided_estimate": cases_avoided,
        "roi_pct": roi_pct,
        "engagement_breakdown": stats.get("by_event_type", {}),
        "channel_breakdown": stats.get("by_channel", {}),
        "unique_citizens_engaged": stats.get("unique_citizens", 0),
        "notes": {
            "protection_rate": f"{PROTECTION_RATE * 100}% (WHO average for prevention campaigns)",
            "cost_per_case_reference": f"{COST_PER_AVOIDED_CASE_MAD} MAD (DPRF 2023)",
        },
    }


@app.get("/dashboard")
async def dashboard():
    async with httpx.AsyncClient(timeout=15.0) as client:
        camps_resp = await client.get(f"{CAMPAIGN_URL}/campaigns")
        global_resp = await client.get(f"{ENGAGEMENT_URL}/stats/global")

        campaigns = camps_resp.json() if camps_resp.status_code == 200 else []
        global_stats = global_resp.json() if global_resp.status_code == 200 else {}

    status_counts: dict = {}
    type_counts: dict = {}
    total_cost = 0.0
    total_target = 0

    for c in campaigns:
        status_counts[c["status"]] = status_counts.get(c["status"], 0) + 1
        type_counts[c["type"]] = type_counts.get(c["type"], 0) + 1
        total_cost += c.get("cost", 0.0)
        total_target += c.get("population_target", 0)

    return {
        "total_campaigns": len(campaigns),
        "campaigns_by_status": status_counts,
        "campaigns_by_type": type_counts,
        "total_budget_mad": round(total_cost, 2),
        "total_population_targeted": total_target,
        "engagement": global_stats,
    }
