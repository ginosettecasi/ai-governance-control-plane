"""Risk classification for registered AI systems.

Two independent judgements are produced for every system, and keeping them
separate is the whole point of this module:

  * **Regulatory tier** — what the EU AI Act says you must do. Externally
    imposed, argued with lawyers, non-negotiable.
  * **Operational risk** — how much damage the system can actually do to this
    company. Internally owned, argued with engineering, and frequently
    *inverted* relative to the regulatory tier.

Programs that track only the first ship a compliant system that quietly holds
production credentials. Programs that track only the second get fined. A
security leader is accountable for both, so both belong in the same register.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# --------------------------------------------------------------------------
# EU AI Act classification
# --------------------------------------------------------------------------

# Article 5 — practices banned outright, applicable since February 2025.
PROHIBITED_USE_CASES = {
    "emotion_recognition_workplace": (
        "Art. 5(1)(f) prohibits AI used to infer emotions of natural persons in the "
        "workplace, except for medical or safety reasons."
    ),
    "emotion_recognition_education": (
        "Art. 5(1)(f) prohibits emotion inference in education settings, except for "
        "medical or safety reasons."
    ),
    "social_scoring": (
        "Art. 5(1)(c) prohibits general-purpose social scoring of natural persons "
        "leading to detrimental or disproportionate treatment."
    ),
    "biometric_categorization_sensitive": (
        "Art. 5(1)(g) prohibits biometric categorisation inferring race, political "
        "opinions, union membership, religion, sex life or sexual orientation."
    ),
    "untargeted_facial_scraping": (
        "Art. 5(1)(e) prohibits building facial recognition databases through "
        "untargeted scraping of the internet or CCTV."
    ),
    "predictive_policing_individual": (
        "Art. 5(1)(d) prohibits risk assessments predicting criminal offences based "
        "solely on profiling or personality traits."
    ),
    "subliminal_manipulation": (
        "Art. 5(1)(a) prohibits subliminal or purposefully manipulative techniques "
        "that materially distort behaviour and cause significant harm."
    ),
}

# Annex III — high-risk categories.
HIGH_RISK_USE_CASES = {
    "employment_screening": (
        "Annex III(4)(a): AI intended for recruitment or selection, in particular "
        "to filter applications and evaluate candidates."
    ),
    "employment_decisions": (
        "Annex III(4)(b): AI used for decisions on promotion, termination, task "
        "allocation, or monitoring of performance."
    ),
    "creditworthiness_assessment": (
        "Annex III(5)(b): AI intended to evaluate creditworthiness or establish a "
        "credit score for natural persons."
    ),
    "essential_services_access": (
        "Annex III(5)(a): AI used by authorities to evaluate eligibility for "
        "essential public assistance benefits and services."
    ),
    "life_health_insurance_pricing": (
        "Annex III(5)(c): AI for risk assessment and pricing in life and health "
        "insurance for natural persons."
    ),
    "biometric_identification": (
        "Annex III(1)(a): remote biometric identification systems, excluding "
        "verification whose sole purpose is confirming a person is who they claim."
    ),
    "education_access": (
        "Annex III(3)(a): AI determining access or admission to educational "
        "institutions."
    ),
    "critical_infrastructure": (
        "Annex III(2): AI as a safety component in the management and operation of "
        "critical digital infrastructure, road traffic, or utility supply."
    ),
    "law_enforcement": (
        "Annex III(6): AI used by law enforcement authorities for assessing risk, "
        "evaluating evidence, or profiling."
    ),
    "migration_border_control": (
        "Annex III(7): AI used in migration, asylum, and border control management."
    ),
}

# Article 50 — transparency obligations, without high-risk status.
LIMITED_RISK_USE_CASES = {
    "conversational_assistant": (
        "Art. 50(1): systems intended to interact directly with natural persons must "
        "disclose that the person is interacting with an AI system."
    ),
    "content_generation": (
        "Art. 50(2): providers of systems generating synthetic content must mark "
        "output as artificially generated in a machine-readable format."
    ),
    "deepfake": (
        "Art. 50(4): deployers generating or manipulating image, audio, or video "
        "constituting a deepfake must disclose that the content is artificial."
    ),
    "emotion_recognition_other": (
        "Art. 50(3): deployers of emotion recognition systems must inform the "
        "persons exposed to them."
    ),
}

# Explicit carve-outs. These are the ones a checklist gets wrong, and getting
# them wrong in either direction is expensive: over-classifying burns budget on
# conformity assessment nobody required, under-classifying is a fine.
CARVE_OUTS = {
    "fraud_detection": (
        "Annex III(5)(b) expressly excludes AI systems used to detect financial "
        "fraud from the creditworthiness high-risk category. Not high-risk under "
        "the Act — but see the operational risk score, which is independent."
    ),
    "biometric_verification": (
        "Annex III(1)(a) excludes biometric verification whose sole purpose is "
        "confirming a person is who they claim to be. One-to-one verification is "
        "out; one-to-many identification is in."
    ),
}

TIER_ORDER = ["prohibited", "high", "limited", "minimal", "out_of_scope"]


@dataclass
class Classification:
    system_id: str
    tier: str
    rationale: str
    obligations: list[str] = field(default_factory=list)
    operational_risk: int = 0
    operational_band: str = "low"
    operational_drivers: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)


def classify_regulatory(system: dict, org: dict) -> tuple[str, str, list[str]]:
    """Return (tier, rationale, obligation summary) under the EU AI Act."""
    use_case = system.get("use_case", "")

    # Territorial scope first: no EU market presence, no Act obligations.
    # The system still gets an operational risk score — that is the point of
    # scoring the two things separately.
    in_scope = org.get("eu_market_presence", False) and system.get("eu_market", False)

    if use_case in PROHIBITED_USE_CASES:
        # Prohibited practices are reported even when out of territorial scope:
        # a practice banned in the EU is a governance decision worth escalating
        # regardless of where it runs.
        note = "" if in_scope else " (no EU market placement declared, but reported regardless)"
        return (
            "prohibited",
            PROHIBITED_USE_CASES[use_case] + note,
            ["Cease deployment or establish a documented exemption with counsel."],
        )

    if not in_scope:
        return (
            "out_of_scope",
            "No EU market placement declared for this system; EU AI Act obligations "
            "do not attach. Operational risk is assessed independently.",
            [],
        )

    if use_case in CARVE_OUTS:
        return "minimal", CARVE_OUTS[use_case], []

    if use_case in HIGH_RISK_USE_CASES:
        return (
            "high",
            HIGH_RISK_USE_CASES[use_case],
            [
                "Art. 9 risk management system",
                "Art. 10 data governance",
                "Art. 11 technical documentation",
                "Art. 12 record-keeping",
                "Art. 13 transparency to deployers",
                "Art. 14 human oversight",
                "Art. 15 accuracy, robustness, cybersecurity",
                "Art. 17 quality management system",
                "Art. 43 conformity assessment before market placement",
            ],
        )

    if use_case in LIMITED_RISK_USE_CASES:
        return "limited", LIMITED_RISK_USE_CASES[use_case], ["Art. 50 transparency obligations"]

    return (
        "minimal",
        "No Annex III category or Art. 50 trigger identified. Voluntary codes of "
        "conduct apply; Art. 4 AI literacy still applies to staff.",
        [],
    )


# --------------------------------------------------------------------------
# Operational risk — independent of the regulator
# --------------------------------------------------------------------------

_AUTONOMY_SCORE = {
    "advisory": 1,
    "human_in_loop": 2,
    "supervised_autonomous": 4,
    "fully_autonomous": 6,
}

_AUTONOMY_PHRASE = {
    "supervised_autonomous": "acts semi-autonomously",
    "fully_autonomous": "acts fully autonomously",
}

_DEPLOYMENT_SCORE = {
    "internal": 1,
    "embedded_in_product": 3,
    "customer_facing": 4,
}

_DATA_SCORE = {
    "biometric": 4,
    "customer_pii": 3,
    "candidate_pii": 3,
    "employee_pii": 3,
    "financial": 3,
    "proprietary": 2,
    "public": 0,
}

_MODEL_SOURCE_SCORE = {
    "third_party_api": 2,
    "self_hosted_oss": 1,
    "fine_tuned": 1,
    "trained_in_house": 0,
}


def score_operational_risk(system: dict) -> tuple[int, str, list[str]]:
    """Score how much damage this system can do, ignoring what the law says.

    Deliberately simple and additive. A transparent score an engineering VP can
    argue with beats an opaque one they have to accept, and the ranking is what
    drives the work.
    """
    score = 0
    drivers: list[str] = []

    autonomy = system.get("autonomy", "advisory")
    pts = _AUTONOMY_SCORE.get(autonomy, 1)
    score += pts
    if pts >= 4:
        drivers.append(_AUTONOMY_PHRASE[autonomy])

    deployment = system.get("deployment", "internal")
    pts = _DEPLOYMENT_SCORE.get(deployment, 1)
    score += pts
    if pts >= 3:
        drivers.append(
            "customer-facing" if deployment == "customer_facing" else "embedded in the product"
        )

    data_classes = system.get("data_classes", [])
    data_pts = max((_DATA_SCORE.get(d, 1) for d in data_classes), default=0)
    score += data_pts
    sensitive = [d.replace("_", " ") for d in data_classes if _DATA_SCORE.get(d, 0) >= 3]
    if sensitive:
        drivers.append("processes " + ", ".join(sorted(sensitive)))

    score += _MODEL_SOURCE_SCORE.get(system.get("model_source", ""), 1)

    if not system.get("human_oversight", False):
        score += 3
        drivers.append("no human oversight in the loop")

    if system.get("affects_individuals", False):
        score += 2
        drivers.append("decisions affect individuals directly")

    # The combination that produces the incidents: autonomous action, no human
    # checking it, reachable from outside.
    if (
        _AUTONOMY_SCORE.get(autonomy, 1) >= 4
        and not system.get("human_oversight", False)
        and _DEPLOYMENT_SCORE.get(deployment, 1) >= 3
    ):
        score += 3
        drivers.append("autonomous, unsupervised, and externally reachable")

    if score >= 16:
        band = "critical"
    elif score >= 12:
        band = "high"
    elif score >= 8:
        band = "moderate"
    else:
        band = "low"

    return score, band, drivers


# --------------------------------------------------------------------------

def classify(system: dict, org: dict) -> Classification:
    tier, rationale, obligations = classify_regulatory(system, org)
    score, band, drivers = score_operational_risk(system)

    flags: list[str] = []
    if tier == "prohibited":
        flags.append("PROHIBITED PRACTICE — requires an immediate decision, not a remediation plan.")
    # The divergence worth surfacing to an executive: the regulator does not
    # care about this system, and it is one of the most dangerous things running.
    if tier in ("minimal", "out_of_scope") and band in ("high", "critical"):
        flags.append(
            "Regulatory tier is low but operational risk is "
            f"{band} — this system will not appear in an AI Act gap analysis and still "
            "warrants controls."
        )
    if tier == "high" and band == "low":
        flags.append(
            "High regulatory burden against low operational risk — a candidate for "
            "the Art. 6(3) derogation if the use is genuinely narrow and procedural."
        )
    if system.get("autonomy") == "fully_autonomous" and not system.get("human_oversight"):
        flags.append("Fully autonomous with no declared human oversight.")

    return Classification(
        system_id=system["id"],
        tier=tier,
        rationale=rationale,
        obligations=obligations,
        operational_risk=score,
        operational_band=band,
        operational_drivers=drivers,
        flags=flags,
    )


def classify_all(systems: list[dict], org: dict) -> dict[str, Classification]:
    return {s["id"]: classify(s, org) for s in systems}
