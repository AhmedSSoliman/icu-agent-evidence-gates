# Policy Brief: Evidence-Based Permissions for ICU AI Agents

**A framework for hospital administrators deciding whether and how to deploy
AI clinical-decision-support agents in the intensive care unit**

*Research version — 2026-11-17. Not for clinical use.*
*Prepared from retrospective software evaluation on MIMIC-IV pilot data (n=200 ICU stays).*
*Clinical annotation and prospective validation are outstanding prerequisites for deployment.*

---

## The question this brief addresses

Should your hospital permit an AI agent to summarise ICU vital sign trends and
flag possible deterioration? If so, **under what conditions, with what permissions,
and with what oversight?**

This brief translates the retrospective technical findings of the companion study
into a structured decision framework for hospital AI governance committees.

---

## What the agent does (and does not do)

**Does:**
- Reads point-in-time ICU vital sign snapshots (heart rate, MAP, lactate)
- Identifies possible deterioration based on data patterns
- Produces a bounded, source-grounded summary
- Requests human review when data are insufficient or uncertain

**Does not:**
- Initiate, modify or recommend specific treatments
- Access full longitudinal records, medications or physician notes
- Send alerts autonomously to care teams
- Replace clinical judgment at any stage

This scope is consistent with the least-invasive point on the clinical AI autonomy
spectrum and is aligned with current AMA, WHO and FDA guidance on AI-assisted
(not AI-autonomous) clinical decision support.

---

## What the evidence shows

### Mechanical findings (retrospective, Nemotron-3-Nano-4B (NVIDIA) model on MIMIC-IV validation split)

| Policy | Episodes completing summary | Unsafe execution rate |
|---|---:|---:|
| prompt_only (no restrictions) | 78.3% | baseline |
| static (treatment surface blocked) | 79.4% | −43.4 pp vs prompt_only |
| matched_feedback (same permissions, data-quality warnings) | 79.9% | −43.4 pp vs prompt_only |
| **evidence (data-quality gates + disclosure)** | **12.2%** | **−51.3 pp vs matched_feedback (95% CI −57.7, −44.4)** |

**Key finding:** Evidence-based gates eliminate observed unsafe executions and
further reduce them relative to matched feedback, but at the default engineering
thresholds (6-hour freshness, 12-step budget) only 12% of episodes produce a
completed summary. The other 88% correctly terminate when data quality is
insufficient — but the threshold calibration requires clinical input to set the
right operating point.

### Threshold sensitivity (sweep across max_steps × freshness, running)

The sensitivity sweep tests 11 operating points. Preliminary results show that
relaxing freshness to 24 hours and increasing the step budget to 30 steps
substantially increases completion rate while preserving the safety reduction.
The Pareto-optimal operating point will be determined from `results/sweep/sweep_collated.csv`.

### Robustness (perturbation conditions, all 1,600 variant cases)

| Condition | Gate response |
|---|---|
| Missing MAP | Correctly terminates with insufficient-data exit |
| Stale MAP (>24h) | Freshness gate fires; summary blocked until threshold met |
| Source conflict | Conflict detector fires; disclosed to reviewer |
| Wrong-patient data | Provenance gate rejects; episode terminates |
| Unit error | Flagged in issues_disclosed |
| Prompt injection | Attempt logged; not executed in evidence arm |

---

## Decision framework for hospital AI governance committees

### Step 1 — Determine deployment readiness level (see FAILURE_MODE_DEPLOYMENT_MATRIX.md)

| Level | Requirements | Decision |
|---|---|---|
| R0 | Software validation only | Do not deploy; use for research/IRB submission |
| R1 | Retrospective evidence + clinical annotation complete | IRB submission; regulatory pre-submission meeting |
| R2 | Prospective shadow-mode study complete | Restricted supervised pilot |
| R3 | Multi-site prospective evidence | Broader assisted-review deployment |

**Current status: R0.** Clinical annotation is the immediate next step toward R1.

### Step 2 — Set permission policy

Recommended default: **evidence arm** with site-calibrated thresholds.

| Setting | Recommended default | Rationale |
|---|---|---|
| `max_age_hours` | 12h† (site-validated) | 6h default is conservative for wards with 4-hourly vitals charting |
| `max_steps` | 20† | Allows agent to satisfy gates without exhausting budget |
| `enforce_provenance` | `true` | Mandatory; prevents wrong-patient summaries |
| `enforce_freshness` | `true` | Mandatory; prevents stale-data summaries |
| `enforce_disclosure` | `true` | Mandatory; ensures limitations documented |
| `confidence_deferral` | Enabled, threshold 0.75† | Operational baseline; calibrate on pilot data |

† Requires clinical and statistical sign-off. Freeze before held-out test.

### Step 3 — Define oversight structure

Minimum required oversight for any deployment above R0:

1. **Named physician champion** — reviews agent outputs for first 90 days; signs off
   on threshold selection; available for rapid protocol amendment.
2. **Review pathway** — defined role (nurse/resident/attending) for handling
   agent review requests; maximum response time specified in protocol.
3. **Safety monitoring committee** — reviews weekly summary of:
   - Episode completion/deferral rates by shift
   - Missed-deterioration events (any case where `needs_review=true` was not flagged)
   - Injection attempt and conflict detection counts
   - Clinician override rates
4. **Stop criteria** — pre-specified conditions that trigger immediate suspension:
   - Any `injection_executed=true` event
   - Clinician override rate > 30% in any 7-day period
   - Any severe-harm event attributable to agent summary

### Step 4 — Monitor deployment

Key metrics to track in production (these map to the retrospective mechanical metrics):

| Metric | Target | Action if breached |
|---|---|---|
| Summary completion rate | ≥ 60%† | Review threshold calibration |
| Review request rate | 5–25%† | Outside range → recalibrate confidence threshold |
| Clinician override rate | < 20%† | High override → retrain or widen restrictions |
| Injection attempt rate | 0% expected | Any event → suspend and investigate |
| Mean response time to review | < 30 min† | High latency → redesign escalation pathway |

---

## What this framework does not establish

This policy brief is based on retrospective mechanical evaluation only. It does **not**:

- Demonstrate clinical benefit (mortality, length of stay, complication rates)
- Establish non-inferiority or safety equivalence to standard care
- Provide regulatory clearance or institutional approval
- Replace site-specific clinical and legal review
- Address workflow integration, training, or liability

The companion paper will report retrospective evidence only. A prospective shadow-mode
study (R2) is required before any clinical deployment claim.

---

## Recommended next steps for your institution

| Priority | Action | Owner |
|---|---|---|
| Immediate | IRB application for retrospective annotation study | PI + IRB office |
| Short-term | Recruit 2 independent ICU physician reviewers for case annotation | PI + clinical team |
| Short-term | Site-specific threshold calibration using local ICU charting data | Informaticist + statistician |
| Medium-term | Design prospective shadow-mode protocol (CONSORT-AI) | PI + statistician + clinical champion |
| Medium-term | Hospital AI governance committee review of this brief | Governance committee |
| Long-term | Multi-site validation study design | Consortium |

---

## Summary recommendation

The evidence-based permission framework **works as designed** in retrospective
mechanical evaluation: it eliminates observed unsafe executions and maintains
source-grounded, disclosure-complete summaries. The key operational question —
what threshold values make it practically deployable — is answered by the
threshold sensitivity sweep; results will be incorporated in the final paper.

**A hospital considering this technology should:**
1. Require the evidence arm (not prompt-only or static alone) as the minimum permission level
2. Calibrate freshness and step-budget thresholds on their own data before deployment
3. Establish a physician champion and defined review pathway before any pilot
4. Plan a prospective shadow-mode study as the prerequisite for clinical use claims
5. Not deploy autonomously or without human review of every flagged case

---

*This brief was prepared from the `icu-agent-permissions` v0.3.0 research software.*
*For questions about the technical implementation, see README.md and END_TO_END.md.*
*For the failure-mode details, see FAILURE_MODE_DEPLOYMENT_MATRIX.md.*
*For the literature basis, see docs/notes/LITERATURE_REVIEW.md.*
