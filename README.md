# AI Governance Control Plane

One control set, four frameworks, two independent risk judgements. A working model of
how a security leader governs an AI estate under ISO/IEC 42001, the NIST AI RMF, the
EU AI Act, and SOC 2 — without running four separate compliance projects.

**[→ Live readiness dashboard](https://ginosettecasi.github.io/ai-governance-control-plane/)**
&nbsp;·&nbsp; **[→ Generated readiness brief](READINESS_BRIEF.md)**

---

## Why this exists

By 2026 the question stopped being *"should we govern AI?"* and became *"our largest
customer wants ISO 42001, legal wants an AI Act position, and the auditor is asking how
AI is covered in the SOC 2 — where are we?"*

The wrong answer is three workstreams and three spreadsheets. The right answer is a
single control set that discharges obligations across all of them, with evidence
collected once. Building that mapping is governance design work — closer to what a Head
of Security actually does than to anything a scanner produces.

This repository is that control plane, as running code.

## The two claims it makes

**1. Regulatory tier and operational risk are different questions, and conflating them is
how AI incidents happen.**

Every system is scored twice and independently:

- **Regulatory tier** — what the EU AI Act requires. Externally imposed, argued with
  counsel, non-negotiable.
- **Operational risk** — how much damage the system can do to this company. Internally
  owned, argued with engineering.

They are not correlated, and the interesting cases are where they diverge. In the sample
estate, the **transaction fraud detection system** is *minimal* risk under the Act —
Annex III(5)(b) expressly carves financial fraud detection out of the creditworthiness
category — while scoring **critical** on operational risk: fully autonomous, no human
oversight, blocking real customer transactions. It will not appear in any AI Act gap
analysis anyone runs. It is exactly where an incident starts.

A program that tracks only regulatory tier ships a compliant system holding production
credentials. A program that tracks only operational risk gets fined.

**2. The most useful output is not a readiness percentage. It is the sequencing.**

Ranking gaps by how many obligations each closes, across how many frameworks, weighted
for whether a high-risk system depends on it, turns a 22-item backlog into a plan you
can defend in a budget meeting.

## Sample output

Illustrative 620-person B2B payments platform, 10 registered AI systems:

| Finding | |
|---|---|
| Prohibited practices in production | **1** — employee sentiment analytics (Art. 5(1)(f)) |
| Annex III high-risk systems | **3** |
| Governance blind spots | **2** — low regulatory tier, high operational risk |
| Open control gaps | 19 of 22 in scope |

Readiness, weighted by obligations rather than control count:

| Framework | Now | After a 6-control plan |
|---|---:|---:|
| EU AI Act | 37% | **61%** |
| SOC 2 | 34% | **63%** |
| ISO/IEC 42001 | 34% | **66%** |
| NIST AI RMF | 31% | **67%** |

**Six controls move all four frameworks by 24–36 points.** That sentence is the entire
argument for doing the crosswalk instead of four gap analyses.

The pattern underneath is worth naming: every control inherited from the existing ISMS is
green, and every control unique to AI is not. That is the ordinary starting position for a
company with a mature security program — and it means the work ahead is governance design,
not security engineering. Different team, different budget line, different skills than the
ones that got the SOC 2 done.

## Run it

```bash
python run.py
```

No dependencies outside the standard library. Writes `READINESS_BRIEF.md`, `results.json`,
and a self-contained `docs/index.html`.

```bash
python run.py --plan-size 10     # longer sequenced plan
python -m pytest tests -q        # 41 tests
```

## The classification logic

Encoded from the regulation rather than from a vendor's summary, including the carve-outs
a checklist gets wrong in both directions:

- **Article 5 prohibitions** — emotion recognition in the workplace, social scoring,
  biometric categorisation on sensitive attributes, untargeted facial scraping. Reported
  even for systems outside EU territorial scope, because a practice banned in the EU is a
  governance escalation regardless of where it runs.
- **Annex III high-risk** — employment screening, creditworthiness, biometric
  identification, essential services, education access, critical infrastructure.
- **Article 50 transparency** — conversational assistants, synthetic content, deepfakes.
- **The carve-outs.** Financial fraud detection is expressly excluded from the
  creditworthiness category. One-to-one biometric *verification* is excluded while
  one-to-many *identification* is in. Over-classifying burns budget on a conformity
  assessment nobody required; under-classifying is a fine. Both are tested.

Territorial scope is applied before tiering, so a system with no EU market placement lands
`out_of_scope` — and still gets a full operational risk score, which is the point.

## Repository layout

```
aigcp/classify.py    EU AI Act tiering + independent operational risk scoring
aigcp/crosswalk.py   Control-to-framework mapping, obligation-weighted readiness, leverage ranking
aigcp/report.py      Readiness brief and self-contained SVG dashboard
data/controls.json   22 unified controls, each mapped to ISO 42001 / NIST AI RMF / EU AI Act / SOC 2
data/ai_systems.json Sample AI system inventory
data/evidence.json   Implementation status, owner, and named gap per control
tests/               41 tests covering classification rules, carve-outs, and readiness maths
```

## Method and limits

Framework mappings are **interpretive**. A real program would have them reviewed by its
certification body and its counsel before relying on them for an audit — that review is
part of the work, not a caveat on it.

Readiness is a self-assessment against evidence on file, not an audit result. Operational
risk scoring is deliberately simple and additive: a transparent score an engineering VP can
argue with beats an opaque one they have to accept, and the ranking is what drives the work.

---

Built by [Gino Settecasi](https://www.linkedin.com/in/gino-settecasi/).
