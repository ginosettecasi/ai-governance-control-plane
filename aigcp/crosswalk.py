"""Framework crosswalk and readiness computation.

The premise: an organization does not run four AI compliance projects. It runs
one control set, and reports it four ways. This module holds the machinery that
makes that true — mapping each control to the obligations it discharges across
ISO 42001, NIST AI RMF, the EU AI Act, and SOC 2, then computing readiness per
framework from a single evidence base.

The most useful output here is not the readiness percentage. It is the leverage
ranking: which unimplemented control closes the most obligations across the most
frameworks per unit of effort. That ranking is what turns a 22-item gap list
into a sequenced plan a security leader can defend in a budget meeting.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

STATUS_WEIGHT = {
    "implemented": 1.0,
    "partial": 0.5,
    "planned": 0.15,
    "not_started": 0.0,
}

# Tiers ordered by regulatory burden, used to decide which controls a given
# system actually pulls into scope.
TIER_SEVERITY = {"prohibited": 4, "high": 3, "limited": 2, "minimal": 1, "out_of_scope": 0}


@dataclass
class Control:
    id: str
    name: str
    domain: str
    objective: str
    applies_to_tiers: list[str]
    mappings: dict[str, list[str]]

    @classmethod
    def from_json(cls, raw: dict) -> "Control":
        return cls(
            id=raw["id"],
            name=raw["name"],
            domain=raw.get("domain", ""),
            objective=raw.get("objective", ""),
            applies_to_tiers=raw.get("applies_to_tiers", []),
            mappings=raw.get("mappings", {}),
        )

    def obligation_count(self) -> int:
        return sum(len(v) for v in self.mappings.values())

    def framework_count(self) -> int:
        return sum(1 for v in self.mappings.values() if v)


@dataclass
class ControlStatus:
    control: Control
    status: str
    owner: str = ""
    evidence: str = ""
    gap: str | None = None
    last_reviewed: str | None = None
    in_scope: bool = True
    driving_systems: list[str] = field(default_factory=list)

    @property
    def weight(self) -> float:
        return STATUS_WEIGHT.get(self.status, 0.0)

    @property
    def is_gap(self) -> bool:
        return self.weight < 1.0


def build_status(
    controls: Iterable[Control],
    evidence: dict,
    classifications: dict,
) -> dict[str, ControlStatus]:
    """Join the control set to the evidence base and to what is actually deployed.

    A control is in scope only if some registered system's risk tier pulls it in.
    Reporting readiness against controls nothing in the estate triggers is how
    programs manufacture a gap list nobody can prioritize.
    """
    tiers_present: dict[str, list[str]] = {}
    for system_id, classification in classifications.items():
        tiers_present.setdefault(classification.tier, []).append(system_id)

    out: dict[str, ControlStatus] = {}
    for control in controls:
        raw = evidence.get(control.id, {})
        driving = sorted(
            system_id
            for tier in control.applies_to_tiers
            for system_id in tiers_present.get(tier, [])
        )
        out[control.id] = ControlStatus(
            control=control,
            status=raw.get("status", "not_started"),
            owner=raw.get("owner", ""),
            evidence=raw.get("evidence", ""),
            gap=raw.get("gap"),
            last_reviewed=raw.get("last_reviewed"),
            in_scope=bool(driving),
            driving_systems=driving,
        )
    return out


# --------------------------------------------------------------------------
# Readiness
# --------------------------------------------------------------------------

@dataclass
class FrameworkReadiness:
    framework: str
    label: str
    obligations_total: int
    obligations_covered: float
    controls_total: int
    controls_implemented: int
    controls_partial: int
    controls_missing: int

    @property
    def percent(self) -> float:
        if not self.obligations_total:
            return 0.0
        return self.obligations_covered / self.obligations_total * 100


def readiness_by_framework(
    statuses: dict[str, ControlStatus],
    framework_labels: dict[str, str],
) -> list[FrameworkReadiness]:
    """Coverage per framework, weighted by obligations rather than control count.

    Weighting by obligation matters: a control mapping to nine Act articles and
    a control mapping to one are not equal progress, and counting controls makes
    them look equal.
    """
    results = []
    for framework, label in framework_labels.items():
        total = covered = 0.0
        implemented = partial = missing = 0
        control_count = 0

        for status in statuses.values():
            refs = status.control.mappings.get(framework, [])
            if not refs or not status.in_scope:
                continue
            control_count += 1
            total += len(refs)
            covered += len(refs) * status.weight
            if status.status == "implemented":
                implemented += 1
            elif status.status == "partial":
                partial += 1
            else:
                missing += 1

        results.append(
            FrameworkReadiness(
                framework=framework,
                label=label,
                obligations_total=int(total),
                obligations_covered=covered,
                controls_total=control_count,
                controls_implemented=implemented,
                controls_partial=partial,
                controls_missing=missing,
            )
        )
    results.sort(key=lambda r: r.percent)
    return results


# --------------------------------------------------------------------------
# Leverage — the sequencing answer
# --------------------------------------------------------------------------

@dataclass
class LeverageItem:
    control_id: str
    name: str
    domain: str
    status: str
    owner: str
    gap: str | None
    obligations_unlocked: float
    frameworks_touched: int
    high_risk_systems: list[str]
    priority_score: float
    breakdown: dict[str, int]


def leverage_ranking(
    statuses: dict[str, ControlStatus],
    classifications: dict,
    framework_labels: dict[str, str],
) -> list[LeverageItem]:
    """Rank open gaps by how much obligation each one closes.

    Priority is obligations-still-open, multiplied by a factor for breadth
    across frameworks and a factor for whether a high-risk or prohibited system
    depends on it. One control that closes twelve obligations across four
    frameworks and unblocks an Annex III system outranks six that close one each.
    """
    items = []
    for status in statuses.values():
        if not status.in_scope or not status.is_gap:
            continue

        remaining = 1.0 - status.weight
        breakdown = {
            fw: len(status.control.mappings.get(fw, []))
            for fw in framework_labels
            if status.control.mappings.get(fw)
        }
        obligations_unlocked = sum(breakdown.values()) * remaining
        frameworks_touched = len(breakdown)

        elevated = sorted(
            sid
            for sid in status.driving_systems
            if classifications[sid].tier in ("high", "prohibited")
            or classifications[sid].operational_band in ("high", "critical")
        )

        breadth_factor = 1.0 + 0.25 * (frameworks_touched - 1)
        risk_factor = 1.0 + 0.15 * min(len(elevated), 4)

        items.append(
            LeverageItem(
                control_id=status.control.id,
                name=status.control.name,
                domain=status.control.domain,
                status=status.status,
                owner=status.owner,
                gap=status.gap,
                obligations_unlocked=obligations_unlocked,
                frameworks_touched=frameworks_touched,
                high_risk_systems=elevated,
                priority_score=obligations_unlocked * breadth_factor * risk_factor,
                breakdown=breakdown,
            )
        )

    items.sort(key=lambda i: i.priority_score, reverse=True)
    return items


def coverage_if_closed(
    statuses: dict[str, ControlStatus],
    framework_labels: dict[str, str],
    control_ids: Iterable[str],
) -> list[FrameworkReadiness]:
    """Readiness after fully implementing a specific set of controls.

    Lets a plan be stated as "these six controls move us from 41% to 78% on the
    Act" rather than "we have twenty-two open items", which is the difference
    between a roadmap and a backlog.
    """
    target = set(control_ids)
    simulated = {
        cid: ControlStatus(
            control=s.control,
            status="implemented" if cid in target else s.status,
            owner=s.owner,
            evidence=s.evidence,
            gap=s.gap,
            last_reviewed=s.last_reviewed,
            in_scope=s.in_scope,
            driving_systems=s.driving_systems,
        )
        for cid, s in statuses.items()
    }
    return readiness_by_framework(simulated, framework_labels)
