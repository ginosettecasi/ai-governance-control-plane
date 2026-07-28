"""Executive reporting for the AI governance control plane.

Emits a readiness brief and a self-contained dashboard. Same constraint as the
rest of this repo: no CDN, no build step, renders in a locked-down conference
room and in an auditor's browser.
"""

from __future__ import annotations

import html
from typing import Sequence

from .classify import Classification
from .crosswalk import ControlStatus, FrameworkReadiness, LeverageItem

TIER_LABEL = {
    "prohibited": "Prohibited",
    "high": "High-risk",
    "limited": "Limited",
    "minimal": "Minimal",
    "out_of_scope": "Out of scope",
}

BAND_LABEL = {"critical": "Critical", "high": "High", "moderate": "Moderate", "low": "Low"}


# --------------------------------------------------------------------------
# Markdown brief
# --------------------------------------------------------------------------

def readiness_brief(
    org: dict,
    systems: Sequence[dict],
    classifications: dict[str, Classification],
    statuses: dict[str, ControlStatus],
    readiness: Sequence[FrameworkReadiness],
    leverage: Sequence[LeverageItem],
    plan_ids: Sequence[str],
    projected: Sequence[FrameworkReadiness],
    assessment_date: str,
) -> str:
    by_id = {s["id"]: s for s in systems}
    tiers: dict[str, list[str]] = {}
    for sid, c in classifications.items():
        tiers.setdefault(c.tier, []).append(sid)

    prohibited = tiers.get("prohibited", [])
    high = tiers.get("high", [])
    divergent = [
        sid for sid, c in classifications.items()
        if c.tier in ("minimal", "out_of_scope") and c.operational_band in ("high", "critical")
    ]

    lines = [
        "# AI Governance Readiness",
        "",
        f"**Organization:** {org.get('profile', 'n/a')}  ",
        f"**Assessment date:** {assessment_date}  ",
        f"**Scope:** {len(systems)} registered AI systems against a "
        f"{len(statuses)}-control unified control set",
        "",
        "---",
        "",
        "## What the board needs to know",
        "",
    ]

    if prohibited:
        names = ", ".join(f"**{by_id[s]['name']}**" for s in prohibited)
        lines += [
            f"1. **We are running {len(prohibited)} prohibited practice"
            f"{'s' if len(prohibited) > 1 else ''}.** {names}. Article 5 has been in force "
            "since February 2025. This is a decision to make this quarter, not a "
            "remediation item to schedule.",
        ]
    else:
        lines += ["1. **No prohibited practices identified** in the current estate."]

    lines += [
        f"2. **{len(high)} system{'s' if len(high) != 1 else ''} fall into Annex III high-risk**, "
        f"which pulls in conformity assessment, technical documentation, and post-market "
        f"monitoring obligations we do not currently meet.",
    ]

    if divergent:
        names = ", ".join(f"**{by_id[s]['name']}**" for s in divergent)
        lines += [
            f"3. **{len(divergent)} system{'s' if len(divergent) > 1 else ''} the regulator does "
            f"not care about {'are' if len(divergent) > 1 else 'is'} among our highest "
            f"operational risk.** {names}. These will not appear in any AI Act gap analysis. "
            "They are where an incident is most likely to originate.",
        ]

    lines += [
        "",
        "## Framework readiness",
        "",
        "Weighted by obligations discharged, not by controls counted — a control mapping to "
        "nine Act articles is not equal progress to one mapping to a single criterion.",
        "",
        "| Framework | Readiness | Implemented | Partial | Not started |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in readiness:
        lines.append(
            f"| {r.label} | **{r.percent:.0f}%** | {r.controls_implemented} | "
            f"{r.controls_partial} | {r.controls_missing} |"
        )

    lines += [
        "",
        "## System register",
        "",
        "Regulatory tier and operational risk are scored independently. Where they diverge, "
        "the divergence is the finding.",
        "",
        "| System | Owner | Regulatory tier | Operational risk | Note |",
        "|---|---|---|---|---|",
    ]
    ordered = sorted(
        classifications.values(),
        key=lambda c: (-{"prohibited": 4, "high": 3, "limited": 2, "minimal": 1,
                         "out_of_scope": 0}[c.tier], -c.operational_risk),
    )
    for c in ordered:
        s = by_id[c.system_id]
        note = c.flags[0] if c.flags else ""
        lines.append(
            f"| {s['name']} | {s['owner']} | {TIER_LABEL[c.tier]} | "
            f"{BAND_LABEL[c.operational_band]} ({c.operational_risk}) | {note} |"
        )

    lines += [
        "",
        "## Sequenced plan",
        "",
        f"The {len(plan_ids)} controls below are ranked by obligations closed across all four "
        "frameworks, weighted for breadth and for whether a high-risk system depends on them. "
        "This is deliberately not the full gap list — it is the subset that moves every "
        "framework at once.",
        "",
        "| # | Control | Owner | Frameworks | Obligations closed |",
        "|---|---|---|---:|---:|",
    ]
    lev_by_id = {l.control_id: l for l in leverage}
    for i, cid in enumerate(plan_ids, 1):
        item = lev_by_id[cid]
        lines.append(
            f"| {i} | {item.name} | {item.owner} | {item.frameworks_touched} | "
            f"{item.obligations_unlocked:.0f} |"
        )

    lines += [
        "",
        "**Projected readiness once those are closed:**",
        "",
        "| Framework | Now | After | Change |",
        "|---|---:|---:|---:|",
    ]
    now_by_fw = {r.framework: r.percent for r in readiness}
    for r in projected:
        before = now_by_fw.get(r.framework, 0.0)
        lines.append(
            f"| {r.label} | {before:.0f}% | **{r.percent:.0f}%** | +{r.percent - before:.0f} pts |"
        )

    lines += [
        "",
        "## The pattern in the gaps",
        "",
        "Every control inherited from the existing information security program is green. "
        "Every control unique to AI is not. That is the ordinary starting position for a "
        "company with a mature ISMS, and it means the work ahead is governance design rather "
        "than security engineering — a different team, a different budget line, and a "
        "different set of skills than the ones that got the SOC 2 done.",
        "",
        "## Method and limits",
        "",
        "- Framework mappings are **interpretive**. A real program would have them reviewed by "
        "its certification body and its counsel before relying on them for an audit.",
        "- Readiness is a self-assessment against evidence on file, not an audit result.",
        "- Operational risk scoring is deliberately simple and additive. A transparent score an "
        "engineering VP can argue with beats an opaque one they have to accept.",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Dashboard
# --------------------------------------------------------------------------

_CSS = """
:root{--bg:#fbfbfa;--fg:#1a1a19;--muted:#6b6b68;--line:#e4e4e1;--card:#fff;
--accent:#1f6feb;--accent-soft:rgba(31,111,235,.12);
--red:#c0392b;--amber:#b4551d;--green:#1d7a4d;--slate:#5a6b7a}
@media (prefers-color-scheme:dark){:root{--bg:#151513;--fg:#eeeeec;--muted:#a1a19d;
--line:#2c2c29;--card:#1d1d1b;--accent:#61a0ff;--accent-soft:rgba(97,160,255,.15);
--red:#e8705f;--amber:#e08b52;--green:#5cc38d;--slate:#93a6b5}}
:root[data-theme=dark]{--bg:#151513;--fg:#eeeeec;--muted:#a1a19d;--line:#2c2c29;--card:#1d1d1b;
--accent:#61a0ff;--accent-soft:rgba(97,160,255,.15);--red:#e8705f;--amber:#e08b52;
--green:#5cc38d;--slate:#93a6b5}
:root[data-theme=light]{--bg:#fbfbfa;--fg:#1a1a19;--muted:#6b6b68;--line:#e4e4e1;--card:#fff;
--accent:#1f6feb;--accent-soft:rgba(31,111,235,.12);--red:#c0392b;--amber:#b4551d;
--green:#1d7a4d;--slate:#5a6b7a}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--fg);font:16px/1.6 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;
margin:0;padding:2.5rem 1.25rem 4rem}
.wrap{max-width:940px;margin:0 auto}
h1{font-size:1.75rem;line-height:1.25;margin:0 0 .4rem;letter-spacing:-.02em}
h2{font-size:1.15rem;margin:2.75rem 0 .5rem;letter-spacing:-.01em}
.sub{color:var(--muted);margin:0 0 1.75rem;font-size:.95rem}
.note{color:var(--muted);font-size:.88rem;margin:.4rem 0 1rem}
.alert{background:var(--card);border:1px solid var(--red);border-left:4px solid var(--red);
border-radius:8px;padding:.9rem 1.1rem;margin:1rem 0}
.alert .h{font-weight:660;color:var(--red);margin-bottom:.2rem}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:.9rem;margin:1.25rem 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:1rem 1.1rem}
.card .label{font-size:.74rem;text-transform:uppercase;letter-spacing:.07em;color:var(--muted)}
.card .value{font-size:1.7rem;font-weight:640;letter-spacing:-.02em;margin-top:.25rem}
.card .foot{font-size:.8rem;color:var(--muted);margin-top:.15rem}
.bar-track{height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin-top:.5rem}
.bar-fill{height:100%;border-radius:4px}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:.89rem;min-width:600px}
th,td{padding:.55rem .7rem;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font-size:.73rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-weight:600}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.pill{display:inline-block;padding:.1rem .5rem;border-radius:20px;font-size:.74rem;
font-weight:600;white-space:nowrap;border:1px solid currentColor}
.t-prohibited{color:var(--red)}.t-high{color:var(--amber)}.t-limited{color:var(--accent)}
.t-minimal{color:var(--green)}.t-out_of_scope{color:var(--slate)}
.b-critical{color:var(--red)}.b-high{color:var(--amber)}.b-moderate{color:var(--accent)}
.b-low{color:var(--green)}
.flag{font-size:.82rem;color:var(--amber);display:block;margin-top:.25rem}
.chart{width:100%;height:auto;display:block}
.grid{stroke:var(--line);stroke-width:1}
.axis{font-size:11px;fill:var(--muted)}
.axis-title{font-size:10px;fill:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.zone{fill:var(--accent-soft)}
footer{margin-top:3rem;padding-top:1.25rem;border-top:1px solid var(--line);color:var(--muted);font-size:.85rem}
a{color:var(--accent)}
"""


def _readiness_color(pct: float) -> str:
    if pct >= 75:
        return "var(--green)"
    if pct >= 45:
        return "var(--amber)"
    return "var(--red)"


def _matrix_svg(
    classifications: dict[str, Classification],
    systems: Sequence[dict],
    width=680,
    height=380,
) -> str:
    """Regulatory tier against operational risk.

    The chart exists to make one point visible: the two axes are not correlated,
    and the bottom-right quadrant — low regulatory burden, high operational risk —
    is the one nobody is looking at.
    """
    by_id = {s["id"]: s for s in systems}
    pad_l, pad_r, pad_t, pad_b = 108, 24, 24, 52
    plot_w, plot_h = width - pad_l - pad_r, height - pad_t - pad_b

    tier_rows = ["prohibited", "high", "limited", "minimal", "out_of_scope"]
    max_score = max((c.operational_risk for c in classifications.values()), default=1) + 3

    parts = [
        f'<rect x="{pad_l + plot_w * 0.55:.0f}" y="{pad_t + plot_h * 0.55:.0f}" '
        f'width="{plot_w * 0.45:.0f}" height="{plot_h * 0.45:.0f}" class="zone" rx="4"/>'
    ]

    for i, tier in enumerate(tier_rows):
        y = pad_t + (i + 0.5) * (plot_h / len(tier_rows))
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{pad_l + plot_w}" y2="{y:.1f}" class="grid"/>'
            f'<text x="{pad_l - 10}" y="{y + 4:.1f}" class="axis" text-anchor="end">'
            f'{TIER_LABEL[tier]}</text>'
        )

    for i in range(5):
        frac = i / 4
        x = pad_l + frac * plot_w
        parts.append(
            f'<text x="{x:.1f}" y="{pad_t + plot_h + 20}" class="axis" text-anchor="middle">'
            f'{max_score * frac:.0f}</text>'
        )

    placed: dict[tuple[int, int], int] = {}
    for c in classifications.values():
        row = tier_rows.index(c.tier)
        y = pad_t + (row + 0.5) * (plot_h / len(tier_rows))
        x = pad_l + (c.operational_risk / max_score) * plot_w
        key = (row, int(x // 26))
        nudge = placed.get(key, 0)
        placed[key] = nudge + 1
        y += nudge * 15

        color = {"critical": "var(--red)", "high": "var(--amber)",
                 "moderate": "var(--accent)", "low": "var(--green)"}[c.operational_band]
        label = by_id[c.system_id]["name"]
        short = label if len(label) <= 22 else label[:20] + "…"
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.5" fill="{color}"/>'
            f'<text x="{x + 10:.1f}" y="{y + 4:.1f}" class="axis">{html.escape(short)}</text>'
        )

    parts.append(
        f'<text x="{pad_l + plot_w / 2:.0f}" y="{height - 8}" class="axis-title" '
        f'text-anchor="middle">Operational risk score &rarr;</text>'
    )
    parts.append(
        f'<text x="{pad_l + plot_w * 0.78:.0f}" y="{pad_t + plot_h * 0.62:.0f}" '
        f'class="axis-title" text-anchor="middle" style="fill:var(--accent)">'
        f'blind spot: low burden, high risk</text>'
    )

    return (
        f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" '
        f'aria-label="AI systems plotted by regulatory tier against operational risk score">'
        f'{"".join(parts)}</svg>'
    )


def dashboard_html(
    org: dict,
    systems: Sequence[dict],
    classifications: dict[str, Classification],
    statuses: dict[str, ControlStatus],
    readiness: Sequence[FrameworkReadiness],
    leverage: Sequence[LeverageItem],
    plan_ids: Sequence[str],
    projected: Sequence[FrameworkReadiness],
    assessment_date: str,
) -> str:
    by_id = {s["id"]: s for s in systems}
    prohibited = [c for c in classifications.values() if c.tier == "prohibited"]
    high = [c for c in classifications.values() if c.tier == "high"]
    divergent = [
        c for c in classifications.values()
        if c.tier in ("minimal", "out_of_scope") and c.operational_band in ("high", "critical")
    ]
    open_gaps = [s for s in statuses.values() if s.in_scope and s.is_gap]

    alerts = ""
    for c in prohibited:
        alerts += (
            f'<div class="alert"><div class="h">Prohibited practice — '
            f'{html.escape(by_id[c.system_id]["name"])}</div>{html.escape(c.rationale)}</div>'
        )
    for c in divergent:
        alerts += (
            f'<div class="alert" style="border-color:var(--amber)">'
            f'<div class="h" style="color:var(--amber)">Governance blind spot — '
            f'{html.escape(by_id[c.system_id]["name"])}</div>'
            f'{TIER_LABEL[c.tier]} under the AI Act, {BAND_LABEL[c.operational_band].lower()} '
            f'operational risk ({c.operational_risk}). '
            f'{html.escape("; ".join(c.operational_drivers))}.</div>'
        )

    readiness_cards = "".join(
        f'<div class="card"><div class="label">{html.escape(r.framework.replace("_", " "))}</div>'
        f'<div class="value" style="color:{_readiness_color(r.percent)}">{r.percent:.0f}%</div>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{r.percent:.0f}%;'
        f'background:{_readiness_color(r.percent)}"></div></div>'
        f'<div class="foot">{r.controls_implemented} implemented &middot; '
        f'{r.controls_partial} partial &middot; {r.controls_missing} open</div></div>'
        for r in readiness
    )

    tier_rank = {"prohibited": 4, "high": 3, "limited": 2, "minimal": 1, "out_of_scope": 0}
    system_rows = "".join(
        f'<tr><td><strong>{html.escape(by_id[c.system_id]["name"])}</strong><br>'
        f'<span style="color:var(--muted);font-size:.83rem">{html.escape(by_id[c.system_id]["owner"])}</span></td>'
        f'<td><span class="pill t-{c.tier}">{TIER_LABEL[c.tier]}</span></td>'
        f'<td><span class="pill b-{c.operational_band}">{BAND_LABEL[c.operational_band]} '
        f'({c.operational_risk})</span></td>'
        f'<td>{html.escape(c.rationale)}'
        + "".join(f'<span class="flag">{html.escape(f)}</span>' for f in c.flags)
        + '</td></tr>'
        for c in sorted(classifications.values(),
                        key=lambda c: (-tier_rank[c.tier], -c.operational_risk))
    )

    lev_by_id = {l.control_id: l for l in leverage}
    plan_rows = "".join(
        f'<tr><td class="num">{i}</td>'
        f'<td><strong>{html.escape(lev_by_id[cid].name)}</strong><br>'
        f'<span style="color:var(--muted);font-size:.83rem">{html.escape(lev_by_id[cid].gap or "")}</span></td>'
        f'<td>{html.escape(lev_by_id[cid].owner)}</td>'
        f'<td class="num">{lev_by_id[cid].frameworks_touched}</td>'
        f'<td class="num">{lev_by_id[cid].obligations_unlocked:.0f}</td></tr>'
        for i, cid in enumerate(plan_ids, 1)
    )

    now_by_fw = {r.framework: r.percent for r in readiness}
    proj_rows = "".join(
        f'<tr><td>{html.escape(r.label)}</td>'
        f'<td class="num">{now_by_fw.get(r.framework, 0):.0f}%</td>'
        f'<td class="num" style="color:{_readiness_color(r.percent)};font-weight:640">'
        f'{r.percent:.0f}%</td>'
        f'<td class="num">+{r.percent - now_by_fw.get(r.framework, 0):.0f} pts</td></tr>'
        for r in projected
    )

    gap_rows = "".join(
        f'<tr><td>{html.escape(s.control.id)}</td><td>{html.escape(s.control.name)}</td>'
        f'<td>{html.escape(s.status.replace("_", " "))}</td>'
        f'<td>{html.escape(s.owner)}</td>'
        f'<td>{html.escape(s.gap or "")}</td></tr>'
        for s in sorted(open_gaps, key=lambda s: (s.weight, s.control.id))
    )

    return f"""<title>AI Governance Control Plane</title>
<style>{_CSS}</style>
<div class="wrap">
<h1>AI governance readiness</h1>
<p class="sub">{html.escape(org.get('profile', ''))} &middot; {len(systems)} registered AI systems
&middot; {len(statuses)}-control unified set &middot; assessed {html.escape(assessment_date)}</p>

{alerts}

<div class="cards">
  <div class="card"><div class="label">Registered systems</div>
    <div class="value">{len(systems)}</div>
    <div class="foot">{len(high)} high-risk &middot; {len(prohibited)} prohibited</div></div>
  <div class="card"><div class="label">Open control gaps</div>
    <div class="value">{len(open_gaps)}</div>
    <div class="foot">of {sum(1 for s in statuses.values() if s.in_scope)} in scope</div></div>
  <div class="card"><div class="label">Governance blind spots</div>
    <div class="value" style="color:var(--amber)">{len(divergent)}</div>
    <div class="foot">low regulatory tier, high operational risk</div></div>
  <div class="card"><div class="label">Plan length</div>
    <div class="value">{len(plan_ids)}</div>
    <div class="foot">controls that move every framework</div></div>
</div>

<h2>Framework readiness</h2>
<p class="note">Weighted by obligations discharged, not controls counted. A control mapping to
nine Act articles is not equal progress to one mapping to a single criterion.</p>
<div class="cards">{readiness_cards}</div>

<h2>Regulatory tier is not operational risk</h2>
<p class="note">Each system scored twice, independently. The shaded quadrant is the one that
does not appear in any AI Act gap analysis and is where an incident is most likely to start.</p>
<div class="card">{_matrix_svg(classifications, systems)}</div>

<h2>System register</h2>
<div class="card scroll"><table>
<thead><tr><th>System</th><th>Regulatory tier</th><th>Operational risk</th><th>Basis</th></tr></thead>
<tbody>{system_rows}</tbody></table></div>

<h2>Sequenced plan</h2>
<p class="note">Ranked by obligations closed across all four frameworks, weighted for breadth
and for whether a high-risk system depends on the control. Not the full gap list &mdash; the
subset that moves every framework at once.</p>
<div class="card scroll"><table>
<thead><tr><th class="num">#</th><th>Control</th><th>Owner</th>
<th class="num">Frameworks</th><th class="num">Obligations closed</th></tr></thead>
<tbody>{plan_rows}</tbody></table></div>

<h2>Projected readiness</h2>
<div class="card scroll"><table>
<thead><tr><th>Framework</th><th class="num">Now</th><th class="num">After plan</th>
<th class="num">Change</th></tr></thead>
<tbody>{proj_rows}</tbody></table></div>

<h2>Full gap register</h2>
<div class="card scroll"><table>
<thead><tr><th>ID</th><th>Control</th><th>Status</th><th>Owner</th><th>Gap</th></tr></thead>
<tbody>{gap_rows}</tbody></table></div>

<footer>
Framework mappings are interpretive and would be reviewed by a certification body and counsel
before being relied on for an audit. Readiness is a self-assessment against evidence on file,
not an audit result. Control set, mappings, classification logic, and tests are open in the
repository.
</footer>
</div>"""
