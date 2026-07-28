"""Tests for EU AI Act classification and operational risk scoring.

The classification rules encode legal judgements. Tests are how those judgements
stay visible and reviewable instead of drifting silently when someone edits a
dictionary — including the carve-outs, which are the ones a checklist gets wrong.
"""

import json
import pathlib

from aigcp.classify import (
    HIGH_RISK_USE_CASES,
    LIMITED_RISK_USE_CASES,
    PROHIBITED_USE_CASES,
    classify,
    classify_all,
    classify_regulatory,
    score_operational_risk,
)

DATA = pathlib.Path(__file__).parent.parent / "data"

ORG = {"eu_market_presence": True, "role_under_eu_ai_act": ["provider", "deployer"]}


def _system(**kw):
    base = {
        "id": "SYS-X",
        "name": "test",
        "use_case": "information_retrieval",
        "deployment": "internal",
        "model_source": "third_party_api",
        "autonomy": "advisory",
        "human_oversight": True,
        "affects_individuals": False,
        "data_classes": ["public"],
        "eu_market": True,
    }
    base.update(kw)
    return base


# --- regulatory tiering ----------------------------------------------------

def test_prohibited_practice_is_flagged():
    tier, rationale, obligations = classify_regulatory(
        _system(use_case="emotion_recognition_workplace"), ORG
    )
    assert tier == "prohibited"
    assert "Art. 5" in rationale
    assert obligations


def test_prohibited_is_reported_even_outside_eu_market():
    """A practice banned in the EU is an escalation regardless of where it runs."""
    tier, rationale, _ = classify_regulatory(
        _system(use_case="social_scoring", eu_market=False), ORG
    )
    assert tier == "prohibited"
    assert "reported regardless" in rationale


def test_annex_iii_use_case_is_high_risk_with_full_obligations():
    tier, rationale, obligations = classify_regulatory(
        _system(use_case="creditworthiness_assessment"), ORG
    )
    assert tier == "high"
    assert "Annex III" in rationale
    assert any("Art. 9" in o for o in obligations)
    assert any("Art. 43" in o for o in obligations)


def test_article_50_use_case_is_limited_risk():
    tier, _, obligations = classify_regulatory(
        _system(use_case="conversational_assistant"), ORG
    )
    assert tier == "limited"
    assert any("Art. 50" in o for o in obligations)


def test_fraud_detection_carve_out_is_not_high_risk():
    """Annex III(5)(b) expressly excludes financial fraud detection.

    Getting this wrong in either direction is expensive: over-classifying burns
    budget on a conformity assessment nobody required.
    """
    tier, rationale, _ = classify_regulatory(_system(use_case="fraud_detection"), ORG)
    assert tier == "minimal"
    assert "excludes" in rationale


def test_biometric_verification_carve_out_is_not_high_risk():
    tier, rationale, _ = classify_regulatory(_system(use_case="biometric_verification"), ORG)
    assert tier == "minimal"
    assert "one-to-one" in rationale.lower() or "verification" in rationale.lower()


def test_biometric_identification_remains_high_risk():
    """One-to-many identification is in scope even though verification is not."""
    tier, _, _ = classify_regulatory(_system(use_case="biometric_identification"), ORG)
    assert tier == "high"


def test_no_eu_market_placement_is_out_of_scope():
    tier, rationale, obligations = classify_regulatory(
        _system(use_case="creditworthiness_assessment", eu_market=False), ORG
    )
    assert tier == "out_of_scope"
    assert obligations == []
    assert "independently" in rationale


def test_org_without_eu_presence_puts_everything_out_of_scope():
    tier, _, _ = classify_regulatory(
        _system(use_case="employment_screening"), {"eu_market_presence": False}
    )
    assert tier == "out_of_scope"


def test_unrecognized_use_case_defaults_to_minimal():
    tier, rationale, _ = classify_regulatory(_system(use_case="something_new"), ORG)
    assert tier == "minimal"
    assert "Art. 4" in rationale


# --- operational risk ------------------------------------------------------

def test_autonomy_increases_operational_risk_monotonically():
    scores = [
        score_operational_risk(_system(autonomy=a))[0]
        for a in ("advisory", "human_in_loop", "supervised_autonomous", "fully_autonomous")
    ]
    assert scores == sorted(scores)
    assert len(set(scores)) == 4


def test_missing_human_oversight_raises_risk():
    with_oversight = score_operational_risk(_system(human_oversight=True))[0]
    without = score_operational_risk(_system(human_oversight=False))[0]
    assert without > with_oversight


def test_sensitive_data_raises_risk_and_is_named_as_a_driver():
    score, _, drivers = score_operational_risk(_system(data_classes=["biometric"]))
    baseline = score_operational_risk(_system(data_classes=["public"]))[0]
    assert score > baseline
    assert any("biometric" in d for d in drivers)


def test_data_class_score_uses_the_most_sensitive_class_not_the_sum():
    """Holding PII twice is not twice the exposure of holding it once."""
    one = score_operational_risk(_system(data_classes=["customer_pii"]))[0]
    two = score_operational_risk(_system(data_classes=["customer_pii", "financial"]))[0]
    assert one == two


def test_dangerous_combination_gets_an_explicit_penalty():
    combo = score_operational_risk(
        _system(autonomy="fully_autonomous", human_oversight=False,
                deployment="customer_facing")
    )
    assert combo[1] == "critical"
    assert any("autonomous, unsupervised" in d for d in combo[2])


def test_benign_internal_system_scores_low():
    _, band, _ = score_operational_risk(
        _system(autonomy="advisory", deployment="internal", data_classes=["public"],
                model_source="trained_in_house", human_oversight=True)
    )
    assert band == "low"


def test_bands_are_ordered_by_score():
    seen = {}
    for autonomy in ("advisory", "human_in_loop", "supervised_autonomous", "fully_autonomous"):
        for oversight in (True, False):
            score, band, _ = score_operational_risk(
                _system(autonomy=autonomy, human_oversight=oversight,
                        deployment="customer_facing", data_classes=["customer_pii"])
            )
            seen.setdefault(band, []).append(score)
    order = ["low", "moderate", "high", "critical"]
    present = [b for b in order if b in seen]
    for lower, higher in zip(present, present[1:]):
        assert max(seen[lower]) < min(seen[higher])


# --- divergence flagging ---------------------------------------------------

def test_low_tier_high_operational_risk_is_flagged_as_a_blind_spot():
    """The finding this whole model exists to surface."""
    result = classify(
        _system(use_case="fraud_detection", autonomy="fully_autonomous",
                human_oversight=False, deployment="embedded_in_product",
                data_classes=["customer_pii"], affects_individuals=True),
        ORG,
    )
    assert result.tier == "minimal"
    assert result.operational_band in ("high", "critical")
    assert any("will not appear" in f for f in result.flags)


def test_prohibited_system_carries_a_decision_flag():
    result = classify(_system(use_case="emotion_recognition_workplace"), ORG)
    assert any("PROHIBITED" in f for f in result.flags)


def test_high_tier_low_risk_suggests_the_derogation():
    result = classify(
        _system(use_case="education_access", autonomy="advisory", deployment="internal",
                data_classes=["public"], model_source="trained_in_house",
                human_oversight=True, affects_individuals=False),
        ORG,
    )
    assert result.tier == "high"
    assert any("6(3)" in f for f in result.flags)


# --- shipped inventory -----------------------------------------------------

def test_shipped_inventory_classifies_cleanly():
    raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    results = classify_all(raw["systems"], raw["organization"])
    assert len(results) == len(raw["systems"])
    for c in results.values():
        assert c.tier in ("prohibited", "high", "limited", "minimal", "out_of_scope")
        assert c.rationale
        assert c.operational_band in ("low", "moderate", "high", "critical")


def test_shipped_inventory_exercises_every_tier():
    """The sample estate has to actually test the classifier, not just pass through it."""
    raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    tiers = {c.tier for c in classify_all(raw["systems"], raw["organization"]).values()}
    assert {"prohibited", "high", "limited", "out_of_scope"} <= tiers


def test_use_case_tables_do_not_overlap():
    """A use case in two tables would make classification order-dependent."""
    tables = [set(PROHIBITED_USE_CASES), set(HIGH_RISK_USE_CASES), set(LIMITED_RISK_USE_CASES)]
    for i, a in enumerate(tables):
        for b in tables[i + 1:]:
            assert not (a & b), f"use case appears in two tables: {a & b}"
