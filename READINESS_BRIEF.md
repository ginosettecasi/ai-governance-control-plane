# AI Governance Readiness

**Organization:** Northwind Ledger, Inc. — B2B SaaS payments platform  
**Assessment date:** 2026-07-15  
**Scope:** 10 registered AI systems against a 22-control unified control set

---

## What the board needs to know

1. **We are running 1 prohibited practice.** **Employee Sentiment Analytics**. Article 5 has been in force since February 2025. This is a decision to make this quarter, not a remediation item to schedule.
2. **3 systems fall into Annex III high-risk**, which pulls in conformity assessment, technical documentation, and post-market monitoring obligations we do not currently meet.
3. **2 systems the regulator does not care about are among our highest operational risk.** **Transaction Fraud Detection**, **Autonomous Reconciliation Agent**. These will not appear in any AI Act gap analysis. They are where an incident is most likely to originate.

## Framework readiness

Weighted by obligations discharged, not by controls counted — a control mapping to nine Act articles is not equal progress to one mapping to a single criterion.

| Framework | Readiness | Implemented | Partial | Not started |
|---|---:|---:|---:|---:|
| NIST AI Risk Management Framework 1.0 | **31%** | 3 | 9 | 10 |
| ISO/IEC 42001:2023 — AI Management System (Annex A) | **34%** | 3 | 9 | 10 |
| AICPA Trust Services Criteria (2017, rev. 2022) | **34%** | 3 | 9 | 10 |
| Regulation (EU) 2024/1689 — Artificial Intelligence Act | **36%** | 3 | 9 | 10 |

## System register

Regulatory tier and operational risk are scored independently. Where they diverge, the divergence is the finding.

| System | Owner | Regulatory tier | Operational risk | Note |
|---|---|---|---|---|
| Employee Sentiment Analytics | Chief People Officer | Prohibited | Moderate (9) | PROHIBITED PRACTICE — requires an immediate decision, not a remediation plan. |
| Identity Verification Biometrics | Head of Compliance | High-risk | High (15) |  |
| Underwriting Risk Scorer | VP Credit Risk | High-risk | High (12) |  |
| Candidate Screening Assistant | Director of Talent | High-risk | Moderate (10) |  |
| Customer Support Copilot | VP Customer Experience | Limited | Moderate (10) |  |
| Marketing Content Generator | Director of Demand Gen | Limited | Low (5) |  |
| Transaction Fraud Detection | Head of Fraud | Minimal | Critical (20) | Regulatory tier is low but operational risk is critical — this system will not appear in an AI Act gap analysis and still warrants controls. |
| Autonomous Reconciliation Agent | Controller | Out of scope | High (15) | Regulatory tier is low but operational risk is high — this system will not appear in an AI Act gap analysis and still warrants controls. |
| Engineering Code Assistant | VP Engineering | Out of scope | Low (7) |  |
| Internal Knowledge Search | Director of IT | Out of scope | Low (5) |  |

## Sequenced plan

The 6 controls below are ranked by obligations closed across all four frameworks, weighted for breadth and for whether a high-risk system depends on them. This is deliberately not the full gap list — it is the subset that moves every framework at once.

| # | Control | Owner | Frameworks | Obligations closed |
|---|---|---|---:|---:|
| 1 | AI risk management process across the lifecycle | Director of Risk | 4 | 11 |
| 2 | AI system impact assessment on individuals and groups | Privacy Counsel | 4 | 11 |
| 3 | Post-market monitoring and serious incident reporting | VP Engineering | 4 | 11 |
| 4 | AI governance body with named accountability | CISO | 4 | 9 |
| 5 | Transparency disclosure to affected persons | VP Customer Experience | 4 | 9 |
| 6 | Internal audit of the AI management system | Director of Risk | 4 | 9 |

**Projected readiness once those are closed:**

| Framework | Now | After | Change |
|---|---:|---:|---:|
| Regulation (EU) 2024/1689 — Artificial Intelligence Act | 36% | **61%** | +25 pts |
| AICPA Trust Services Criteria (2017, rev. 2022) | 34% | **63%** | +29 pts |
| ISO/IEC 42001:2023 — AI Management System (Annex A) | 34% | **66%** | +32 pts |
| NIST AI Risk Management Framework 1.0 | 31% | **67%** | +36 pts |

## The pattern in the gaps

Every control inherited from the existing information security program is green. Every control unique to AI is not. That is the ordinary starting position for a company with a mature ISMS, and it means the work ahead is governance design rather than security engineering — a different team, a different budget line, and a different set of skills than the ones that got the SOC 2 done.

## Method and limits

- Framework mappings are **interpretive**. A real program would have them reviewed by its certification body and its counsel before relying on them for an audit.
- Readiness is a self-assessment against evidence on file, not an audit result.
- Operational risk scoring is deliberately simple and additive. A transparent score an engineering VP can argue with beats an opaque one they have to accept.
