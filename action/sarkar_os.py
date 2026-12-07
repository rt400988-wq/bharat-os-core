"""Sarkar OS: privacy-first public-service action primitives."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any


PII_PATTERNS = {
    "aadhaar": re.compile(r"(?<!\d)(?:\d{4}[ -]?){3}(?!\d)"),
    "phone": re.compile(r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{9}(?!\d)"),
    "bank_account": re.compile(r"(?<!\d)\d{9,18}(?!\d)"),
    "ifsc": re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", re.I),
    "pan": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.I),
}


@dataclass
class RedactionResult:
    redacted_text: str
    entities: list[dict[str, str]]
    external_call_safe: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def redact_pii(text: str) -> RedactionResult:
    """Mask high-risk identifiers locally before any external API boundary."""
    redacted = text
    entities: list[dict[str, str]] = []
    # Long/specific formats first; bank account is intentionally last.
    for entity_type in ("aadhaar", "ifsc", "pan", "phone", "bank_account"):
        pattern = PII_PATTERNS[entity_type]

        def replace(match: re.Match[str]) -> str:
            entities.append({"type": entity_type, "masked": f"<{entity_type.upper()}_REDACTED>"})
            return f"<{entity_type.upper()}_REDACTED>"

        redacted = pattern.sub(replace, redacted)
    return RedactionResult(redacted, entities)


SCHEMES = [
    {
        "id": "pm-kisan",
        "name": "PM-KISAN Samman Nidhi",
        "jurisdiction": "Central",
        "benefit": "Income support for eligible landholding farmer families.",
        "criteria": {"farmer": True, "landholding": True, "government_employee": False},
    },
    {
        "id": "ayushman-bharat",
        "name": "Ayushman Bharat PM-JAY",
        "jurisdiction": "Central",
        "benefit": "Cashless hospital cover for eligible households.",
        "criteria": {"low_income": True},
    },
    {
        "id": "ujjwala",
        "name": "PM Ujjwala Yojana",
        "jurisdiction": "Central",
        "benefit": "LPG connection support for eligible women-led households.",
        "criteria": {"woman_headed_household": True, "low_income": True},
    },
    {
        "id": "kanya-sumangala-up",
        "name": "Mukhyamantri Kanya Sumangala",
        "jurisdiction": "Uttar Pradesh",
        "benefit": "Milestone-linked support for daughters in eligible UP families.",
        "criteria": {"state": "Uttar Pradesh", "girl_child": True, "annual_income_max": 300000},
    },
    {
        "id": "up-farmer-accident",
        "name": "UP Mukhyamantri Kisan Durghatna Kalyan",
        "jurisdiction": "Uttar Pradesh",
        "benefit": "Accident assistance for eligible farmer families in UP.",
        "criteria": {"state": "Uttar Pradesh", "farmer": True, "accident": True},
    },
]


def _criterion_match(profile: dict[str, Any], criteria: dict[str, Any]) -> tuple[bool, list[str]]:
    missing: list[str] = []
    for key, expected in criteria.items():
        actual = profile.get("annual_income") if key == "annual_income_max" else profile.get(key, False) if isinstance(expected, bool) else profile.get(key)
        if key == "annual_income_max":
            if actual is None or float(actual) > float(expected):
                missing.append(f"annual_income <= ₹{expected:,}")
        elif isinstance(expected, bool):
            if bool(actual) != expected:
                missing.append(key.replace("_", " "))
        elif str(actual).lower() != str(expected).lower():
            missing.append(f"{key.replace('_', ' ')} = {expected}")
    return not missing, missing


def match_schemes(profile: dict[str, Any]) -> list[dict[str, Any]]:
    """Return ranked matches without transmitting the profile anywhere."""
    results = []
    for scheme in SCHEMES:
        matched, missing = _criterion_match(profile, scheme["criteria"])
        satisfied = len(scheme["criteria"]) - len(missing)
        results.append({
            "id": scheme["id"],
            "name": scheme["name"],
            "jurisdiction": scheme["jurisdiction"],
            "benefit": scheme["benefit"],
            "eligible": matched,
            "match_score": round(satisfied / max(1, len(scheme["criteria"])), 2),
            "next_steps": ["Verify documents with the official portal or local help desk."] if matched else [f"Check: {item}" for item in missing],
        })
    return sorted(results, key=lambda item: (item["eligible"], item["match_score"]), reverse=True)


KCC_SCHEME_TOPICS = {
    "pm-kisan": {
        "query_terms": ("pm-kisan", "pm kisan", "सम्मान निधि", "samman nidhi"),
        "answer_terms": ("pm-kisan", "pm kisan", "सम्मान निधि", "portal", "land", "bank"),
    },
    "crop-insurance": {
        "query_terms": ("insurance", "crop insurance", "fasal bima", "फसल बीमा", "बीमा"),
        "answer_terms": ("insurance", "bima", "बीमा", "official", "नुकसान", "claim"),
    },
    "state-subsidy": {
        "query_terms": ("subsidy", "subsidies", "अनुदान", "सब्सिडी", "state scheme", "राज्य योजना"),
        "answer_terms": ("subsidy", "अनुदान", "सब्सिडी", "horticulture", "district", "जिला", "official"),
    },
}


def evaluate_kcc_scheme_queries(kcc_slice: Any | None = None) -> dict[str, Any]:
    """Measure whether KCC answers address common scheme/subsidy query topics."""
    if kcc_slice is None:
        from datasets.aikosh_adapter import load_kcc_slice
        kcc_slice = load_kcc_slice(limit=128, download=False)
    by_topic: dict[str, dict[str, Any]] = {topic: {"queries": 0, "answer_signal": 0} for topic in KCC_SCHEME_TOPICS}
    examples: list[dict[str, Any]] = []
    for record in kcc_slice.records:
        query = record.query.lower()
        answer = record.answer.lower()
        for topic, vocabulary in KCC_SCHEME_TOPICS.items():
            if not any(term in query for term in vocabulary["query_terms"]):
                continue
            by_topic[topic]["queries"] += 1
            addressed = int(any(term in answer for term in vocabulary["answer_terms"]))
            by_topic[topic]["answer_signal"] += addressed
            if len(examples) < 12:
                examples.append({"topic": topic, "record_id": record.record_id, "district": record.district, "query": record.query, "answer_signal": bool(addressed)})
    for metrics in by_topic.values():
        metrics["coverage"] = round(metrics["answer_signal"] / metrics["queries"], 3) if metrics["queries"] else None
    return {
        "dataset_id": kcc_slice.dataset_id,
        "license": kcc_slice.license,
        "source": kcc_slice.source,
        "evaluated_records": len(kcc_slice.records),
        "by_topic": by_topic,
        "examples": examples,
    }


SCAM_TERMS = {
    "otp": 18,
    "one time password": 18,
    "kyc": 12,
    "urgent": 10,
    "immediately": 10,
    "account blocked": 18,
    "send money": 22,
    "transfer fee": 20,
    "video call": 8,
    "voice clone": 12,
    "deepfake": 15,
    "police case": 16,
    "arrest": 14,
    "gift card": 22,
}


def score_transcript(text: str) -> dict[str, Any]:
    normalized = text.lower()
    hits = []
    score = 0
    for term, weight in SCAM_TERMS.items():
        if term in normalized:
            hits.append({"term": term, "weight": weight})
            score += weight
    if re.search(r"\b\d{4,6}\b", normalized) and any(term in normalized for term in ("otp", "password", "kyc")):
        score += 20
        hits.append({"term": "numeric-secret-request", "weight": 20})
    score = min(score, 100)
    level = "high" if score >= 55 else "medium" if score >= 28 else "low"
    guidance = {
        "high": "Do not share OTP, PIN, Aadhaar, or money. End the call and verify through the official bank or government number.",
        "medium": "Pause before acting. A pressure tactic or identity request is present; independently verify the sender.",
        "low": "No strong scam pattern detected, but never share secrets or transfer money based only on an unsolicited message.",
    }[level]
    return {"risk_score": score, "risk_level": level, "matched_signals": hits, "guidance": guidance, "local_only": True}


if __name__ == "__main__":
    print(redact_pii("Call 9876543210 and share Aadhaar 1234 5678 9012").to_dict())
    print(score_transcript("Urgent KYC: tell me your OTP or your account will be blocked."))
