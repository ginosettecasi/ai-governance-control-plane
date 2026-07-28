#!/usr/bin/env python3
"""Classify the AI estate, compute framework readiness, and emit the brief.

    python run.py                 # full assessment, all outputs
    python run.py --plan-size 8   # longer sequenced plan
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

from aigcp.classify import classify_all
from aigcp.crosswalk import (
    Control,
    build_status,
    coverage_if_closed,
    leverage_ranking,
    readiness_by_framework,
)
from aigcp.report import dashboard_html, readiness_brief

ROOT = pathlib.Path(__file__).parent
DATA = ROOT / "data"
DOCS = ROOT / "docs"


def load():
    systems_raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    controls_raw = json.loads((DATA / "controls.json").read_text(encoding="utf-8"))
    evidence_raw = json.loads((DATA / "evidence.json").read_text(encoding="utf-8"))
    return systems_raw, controls_raw, evidence_raw


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--plan-size", type=int, default=6,
                    help="How many controls to put in the sequenced plan (default 6)")
    args = ap.parse_args()

    systems_raw, controls_raw, evidence_raw = load()
    org = systems_raw["organization"]
    systems = systems_raw["systems"]
    framework_labels = controls_raw["meta"]["frameworks"]
    controls = [Control.from_json(c) for c in controls_raw["controls"]]
    assessment_date = evidence_raw["assessment"]["date"]

    print(f"Classifying {len(systems)} registered AI systems...")
    classifications = classify_all(systems, org)
    tiers: dict[str, int] = {}
    for c in classifications.values():
        tiers[c.tier] = tiers.get(c.tier, 0) + 1
    for tier, count in sorted(tiers.items()):
        print(f"  {tier:<14} {count}")

    prohibited = [c for c in classifications.values() if c.tier == "prohibited"]
    for c in prohibited:
        name = next(s["name"] for s in systems if s["id"] == c.system_id)
        print(f"  !! PROHIBITED PRACTICE: {name}")

    divergent = [
        c for c in classifications.values()
        if c.tier in ("minimal", "out_of_scope") and c.operational_band in ("high", "critical")
    ]
    for c in divergent:
        name = next(s["name"] for s in systems if s["id"] == c.system_id)
        print(f"  !  blind spot: {name} — {c.tier} tier, {c.operational_band} operational risk")

    print(f"\nMapping {len(controls)} controls across {len(framework_labels)} frameworks...")
    statuses = build_status(controls, evidence_raw["controls"], classifications)
    readiness = readiness_by_framework(statuses, framework_labels)
    for r in readiness:
        print(f"  {r.framework:<14} {r.percent:5.1f}%  "
              f"({r.controls_implemented} implemented, {r.controls_missing} open)")

    leverage = leverage_ranking(statuses, classifications, framework_labels)
    plan_ids = [item.control_id for item in leverage[: args.plan_size]]
    projected = coverage_if_closed(statuses, framework_labels, plan_ids)

    print(f"\nTop {len(plan_ids)} controls by cross-framework leverage:")
    for i, item in enumerate(leverage[: args.plan_size], 1):
        print(f"  {i}. {item.control_id} {item.name} "
              f"({item.frameworks_touched} frameworks, "
              f"{item.obligations_unlocked:.0f} obligations)")

    print("\nProjected readiness after the plan:")
    now = {r.framework: r.percent for r in readiness}
    for r in projected:
        print(f"  {r.framework:<14} {now[r.framework]:5.1f}% -> {r.percent:5.1f}%")

    (ROOT / "READINESS_BRIEF.md").write_text(
        readiness_brief(org, systems, classifications, statuses, readiness,
                        leverage, plan_ids, projected, assessment_date),
        encoding="utf-8",
    )
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(
        dashboard_html(org, systems, classifications, statuses, readiness,
                       leverage, plan_ids, projected, assessment_date),
        encoding="utf-8",
    )
    (ROOT / "results.json").write_text(
        json.dumps(
            {
                "assessment_date": assessment_date,
                "systems": [
                    {
                        "id": c.system_id,
                        "tier": c.tier,
                        "rationale": c.rationale,
                        "obligations": c.obligations,
                        "operational_risk": c.operational_risk,
                        "operational_band": c.operational_band,
                        "operational_drivers": c.operational_drivers,
                        "flags": c.flags,
                    }
                    for c in classifications.values()
                ],
                "readiness": [
                    {
                        "framework": r.framework,
                        "percent": round(r.percent, 1),
                        "obligations_total": r.obligations_total,
                        "controls_implemented": r.controls_implemented,
                        "controls_partial": r.controls_partial,
                        "controls_missing": r.controls_missing,
                    }
                    for r in readiness
                ],
                "plan": plan_ids,
                "projected_readiness": [
                    {"framework": r.framework, "percent": round(r.percent, 1)} for r in projected
                ],
                "leverage": [
                    {
                        "control_id": i.control_id,
                        "name": i.name,
                        "frameworks_touched": i.frameworks_touched,
                        "obligations_unlocked": round(i.obligations_unlocked, 1),
                        "priority_score": round(i.priority_score, 2),
                        "breakdown": i.breakdown,
                    }
                    for i in leverage
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\nWrote READINESS_BRIEF.md, results.json, docs/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
