"""Tests for the framework crosswalk, readiness maths, and leverage ranking."""

import json
import pathlib

from aigcp.classify import classify_all
from aigcp.crosswalk import (
    Control,
    ControlStatus,
    build_status,
    coverage_if_closed,
    leverage_ranking,
    readiness_by_framework,
)

DATA = pathlib.Path(__file__).parent.parent / "data"

LABELS = {"F1": "Framework One", "F2": "Framework Two"}


def _control(cid, tiers=("high", "minimal"), mappings=None):
    return Control(
        id=cid, name=f"control {cid}", domain="Test", objective="obj",
        applies_to_tiers=list(tiers),
        mappings=mappings or {"F1": ["a", "b"], "F2": ["x"]},
    )


def _status(control, status="not_started", in_scope=True, driving=()):
    return ControlStatus(control=control, status=status, in_scope=in_scope,
                         driving_systems=list(driving))


# --- readiness maths -------------------------------------------------------

def test_all_implemented_is_full_readiness():
    statuses = {"C1": _status(_control("C1"), "implemented")}
    for r in readiness_by_framework(statuses, LABELS):
        assert r.percent == 100.0


def test_nothing_started_is_zero_readiness():
    statuses = {"C1": _status(_control("C1"), "not_started")}
    for r in readiness_by_framework(statuses, LABELS):
        assert r.percent == 0.0


def test_partial_counts_as_half():
    statuses = {"C1": _status(_control("C1"), "partial")}
    for r in readiness_by_framework(statuses, LABELS):
        assert r.percent == 50.0


def test_readiness_weights_by_obligation_not_control_count():
    """A control closing nine obligations is not equal progress to one closing one."""
    heavy = _control("HEAVY", mappings={"F1": ["a", "b", "c", "d", "e", "f", "g", "h", "i"]})
    light = _control("LIGHT", mappings={"F1": ["z"]})
    statuses = {
        "HEAVY": _status(heavy, "implemented"),
        "LIGHT": _status(light, "not_started"),
    }
    result = {r.framework: r for r in readiness_by_framework(statuses, LABELS)}["F1"]
    assert result.obligations_total == 10
    assert result.percent == 90.0  # not 50%, which control-counting would give


def test_out_of_scope_controls_are_excluded():
    statuses = {
        "C1": _status(_control("C1"), "implemented", in_scope=True),
        "C2": _status(_control("C2"), "not_started", in_scope=False),
    }
    result = {r.framework: r for r in readiness_by_framework(statuses, LABELS)}["F1"]
    assert result.controls_total == 1
    assert result.percent == 100.0


def test_readiness_is_sorted_worst_first():
    statuses = {
        "C1": _status(_control("C1", mappings={"F1": ["a"]}), "not_started"),
        "C2": _status(_control("C2", mappings={"F2": ["b"]}), "implemented"),
    }
    results = readiness_by_framework(statuses, LABELS)
    assert results[0].percent <= results[-1].percent


# --- scoping ---------------------------------------------------------------

def test_control_is_in_scope_only_when_a_system_triggers_its_tier():
    raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    classifications = classify_all(raw["systems"], raw["organization"])

    only_prohibited = _control("P", tiers=["prohibited"])
    nothing = _control("N", tiers=["nonexistent_tier"])
    statuses = build_status([only_prohibited, nothing], {}, classifications)

    assert statuses["P"].in_scope, "a prohibited system exists in the sample estate"
    assert not statuses["N"].in_scope
    assert statuses["N"].driving_systems == []


def test_build_status_defaults_to_not_started_when_evidence_is_missing():
    raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    classifications = classify_all(raw["systems"], raw["organization"])
    statuses = build_status([_control("C1")], {}, classifications)
    assert statuses["C1"].status == "not_started"
    assert statuses["C1"].weight == 0.0


# --- leverage --------------------------------------------------------------

def test_leverage_excludes_fully_implemented_controls():
    raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    classifications = classify_all(raw["systems"], raw["organization"])
    statuses = build_status([_control("DONE")], {"DONE": {"status": "implemented"}}, classifications)
    assert leverage_ranking(statuses, classifications, LABELS) == []


def test_leverage_prefers_broader_cross_framework_coverage():
    raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    classifications = classify_all(raw["systems"], raw["organization"])
    broad = _control("BROAD", mappings={"F1": ["a", "b"], "F2": ["c", "d"]})
    narrow = _control("NARROW", mappings={"F1": ["a", "b", "c", "d"]})
    statuses = build_status([broad, narrow], {}, classifications)

    ranked = leverage_ranking(statuses, classifications, LABELS)
    by_id = {i.control_id: i for i in ranked}
    assert by_id["BROAD"].obligations_unlocked == by_id["NARROW"].obligations_unlocked
    assert by_id["BROAD"].priority_score > by_id["NARROW"].priority_score


def test_partial_control_unlocks_less_than_an_untouched_one():
    raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    classifications = classify_all(raw["systems"], raw["organization"])
    statuses = build_status(
        [_control("A"), _control("B")],
        {"A": {"status": "partial"}, "B": {"status": "not_started"}},
        classifications,
    )
    by_id = {i.control_id: i for i in leverage_ranking(statuses, classifications, LABELS)}
    assert by_id["A"].obligations_unlocked < by_id["B"].obligations_unlocked


def test_leverage_is_sorted_by_priority_descending():
    raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    controls_raw = json.loads((DATA / "controls.json").read_text(encoding="utf-8"))
    evidence_raw = json.loads((DATA / "evidence.json").read_text(encoding="utf-8"))
    classifications = classify_all(raw["systems"], raw["organization"])
    controls = [Control.from_json(c) for c in controls_raw["controls"]]
    statuses = build_status(controls, evidence_raw["controls"], classifications)

    ranked = leverage_ranking(statuses, classifications, controls_raw["meta"]["frameworks"])
    scores = [i.priority_score for i in ranked]
    assert scores == sorted(scores, reverse=True)


# --- projection ------------------------------------------------------------

def test_closing_controls_never_lowers_readiness():
    raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    controls_raw = json.loads((DATA / "controls.json").read_text(encoding="utf-8"))
    evidence_raw = json.loads((DATA / "evidence.json").read_text(encoding="utf-8"))
    labels = controls_raw["meta"]["frameworks"]

    classifications = classify_all(raw["systems"], raw["organization"])
    controls = [Control.from_json(c) for c in controls_raw["controls"]]
    statuses = build_status(controls, evidence_raw["controls"], classifications)

    before = {r.framework: r.percent for r in readiness_by_framework(statuses, labels)}
    plan = [i.control_id for i in leverage_ranking(statuses, classifications, labels)[:6]]
    after = {r.framework: r.percent for r in coverage_if_closed(statuses, labels, plan)}

    for fw, pct in before.items():
        assert after[fw] >= pct


def test_closing_everything_reaches_full_readiness():
    raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    controls_raw = json.loads((DATA / "controls.json").read_text(encoding="utf-8"))
    evidence_raw = json.loads((DATA / "evidence.json").read_text(encoding="utf-8"))
    labels = controls_raw["meta"]["frameworks"]

    classifications = classify_all(raw["systems"], raw["organization"])
    controls = [Control.from_json(c) for c in controls_raw["controls"]]
    statuses = build_status(controls, evidence_raw["controls"], classifications)

    everything = [c.id for c in controls]
    for r in coverage_if_closed(statuses, labels, everything):
        assert r.percent == 100.0


def test_projection_does_not_mutate_the_original_statuses():
    raw = json.loads((DATA / "ai_systems.json").read_text(encoding="utf-8"))
    classifications = classify_all(raw["systems"], raw["organization"])
    statuses = build_status([_control("C1")], {"C1": {"status": "not_started"}}, classifications)
    coverage_if_closed(statuses, LABELS, ["C1"])
    assert statuses["C1"].status == "not_started"


# --- shipped control set ---------------------------------------------------

def test_shipped_controls_are_well_formed():
    controls_raw = json.loads((DATA / "controls.json").read_text(encoding="utf-8"))
    known_frameworks = set(controls_raw["meta"]["frameworks"])
    valid_tiers = {"prohibited", "high", "limited", "minimal", "out_of_scope"}

    controls = [Control.from_json(c) for c in controls_raw["controls"]]
    assert len({c.id for c in controls}) == len(controls), "duplicate control id"

    for c in controls:
        assert c.objective, f"{c.id} has no objective"
        assert c.applies_to_tiers, f"{c.id} applies to no tier"
        assert set(c.applies_to_tiers) <= valid_tiers, f"{c.id} references an unknown tier"
        assert c.mappings, f"{c.id} maps to nothing"
        assert set(c.mappings) <= known_frameworks, f"{c.id} maps to an undeclared framework"
        for framework, refs in c.mappings.items():
            assert refs, f"{c.id} has an empty mapping list for {framework}"
            assert len(refs) == len(set(refs)), f"{c.id}/{framework} has duplicate references"


def test_every_control_has_evidence_recorded():
    controls_raw = json.loads((DATA / "controls.json").read_text(encoding="utf-8"))
    evidence_raw = json.loads((DATA / "evidence.json").read_text(encoding="utf-8"))
    valid = set(evidence_raw["assessment"]["scale"])

    for c in controls_raw["controls"]:
        assert c["id"] in evidence_raw["controls"], f"{c['id']} has no evidence entry"
        entry = evidence_raw["controls"][c["id"]]
        assert entry["status"] in valid, f"{c['id']} has an unknown status"
        if entry["status"] != "implemented":
            assert entry.get("gap"), f"{c['id']} is not implemented but records no gap"


def test_every_framework_is_covered_by_several_controls():
    controls_raw = json.loads((DATA / "controls.json").read_text(encoding="utf-8"))
    for framework in controls_raw["meta"]["frameworks"]:
        hits = sum(1 for c in controls_raw["controls"] if c["mappings"].get(framework))
        assert hits >= 5, f"{framework} is mapped by only {hits} controls"
