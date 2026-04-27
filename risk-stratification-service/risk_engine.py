# Risk weights derived from WHO/HAS comorbidity guidelines
RISK_WEIGHTS = {
    "age_over_60": 0.20,
    "diabete": 0.30,
    "hypertension": 0.25,
    "non_vaccine": 0.25,
}

RISK_THRESHOLDS = {"HIGH": 0.70, "MEDIUM": 0.40}

RISK_LEVEL_ORDER = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}


def compute_score(patient: dict) -> float:
    score = 0.0
    if patient.get("age", 0) > 60:
        score += RISK_WEIGHTS["age_over_60"]
    if patient.get("diabete"):
        score += RISK_WEIGHTS["diabete"]
    if patient.get("hypertension"):
        score += RISK_WEIGHTS["hypertension"]
    if not patient.get("vaccine_up_to_date", True):
        score += RISK_WEIGHTS["non_vaccine"]
    return round(min(score, 1.0), 2)


def classify(score: float) -> str:
    if score >= RISK_THRESHOLDS["HIGH"]:
        return "HIGH"
    if score >= RISK_THRESHOLDS["MEDIUM"]:
        return "MEDIUM"
    return "LOW"


def meets_minimum_level(patient_level: str, min_level: str) -> bool:
    return RISK_LEVEL_ORDER.get(patient_level, 0) >= RISK_LEVEL_ORDER.get(min_level, 0)
