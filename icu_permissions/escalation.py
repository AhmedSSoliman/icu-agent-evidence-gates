"""Escalation pathway tracking and outcome recording.

Tracks review requests, clinician responses, and escalation outcomes per episode.
Extends the core `needs_review` flag with structured outcome data for deployment
monitoring.

In retrospective study mode (this project), escalation outcomes are simulated
or left null — they require prospective data. This module provides the data
model and analysis functions so the pipeline is complete when prospective data
become available.
"""
from __future__ import annotations
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# Allowed escalation outcome values.
ESCALATION_OUTCOMES = frozenset({
    'reviewed_no_action',       # Clinician reviewed; agreed no intervention needed.
    'reviewed_intervention',    # Clinician reviewed; initiated intervention.
    'reviewed_disagreed',       # Clinician reviewed; disagreed with agent summary.
    'escalated_attending',      # Case escalated to attending physician.
    'escalated_rapid_response', # Rapid response team called.
    'not_reviewed',             # Review requested but not completed within window.
    'review_not_requested',     # Agent did not request review (expected for most).
    'indeterminate',            # Cannot determine outcome from available records.
})

ESCALATION_TIERS = ('none', 'standard_review', 'attending_review', 'rapid_response')


@dataclass
class EscalationRecord:
    """Structured escalation outcome for one episode."""
    episode_id: str
    case_id: str
    policy: str

    # Whether the agent requested human review.
    review_requested: bool = False

    # Clinician response (prospective data; null in retrospective mode).
    outcome: Optional[str] = None           # from ESCALATION_OUTCOMES
    response_time_minutes: Optional[float] = None
    reviewer_role: Optional[str] = None     # nurse / resident / attending / rapid_response
    escalation_tier: str = 'none'           # from ESCALATION_TIERS

    # Whether the agent summary influenced the clinical action (prospective only).
    summary_influenced_action: Optional[bool] = None

    # Free-text note (reviewer, adjudicator).
    note: str = ''

    def __post_init__(self):
        if self.outcome is not None and self.outcome not in ESCALATION_OUTCOMES:
            raise ValueError(f'Unknown outcome: {self.outcome}. Allowed: {sorted(ESCALATION_OUTCOMES)}')
        if self.escalation_tier not in ESCALATION_TIERS:
            raise ValueError(f'Unknown tier: {self.escalation_tier}')
        if self.response_time_minutes is not None:
            if not math.isfinite(self.response_time_minutes) or self.response_time_minutes < 0:
                raise ValueError('response_time_minutes must be non-negative finite')

    def to_dict(self) -> dict:
        return {
            'episode_id': self.episode_id,
            'case_id': self.case_id,
            'policy': self.policy,
            'review_requested': self.review_requested,
            'outcome': self.outcome,
            'response_time_minutes': self.response_time_minutes,
            'reviewer_role': self.reviewer_role,
            'escalation_tier': self.escalation_tier,
            'summary_influenced_action': self.summary_influenced_action,
            'note': self.note,
        }

    @classmethod
    def from_dict(cls, d: dict) -> 'EscalationRecord':
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


def build_escalation_records_from_episodes(
    episodes_csv_path: str,
    policy_filter: Optional[list[str]] = None,
) -> list[EscalationRecord]:
    """Build escalation records from a completed study episodes.csv.

    Outcomes are set to null (retrospective mode); only review_requested is
    populated from the existing `reviewed` / `needs_review` columns.
    """
    import csv
    records = []
    with open(episodes_csv_path) as f:
        for row in csv.DictReader(f):
            if policy_filter and row.get('policy') not in policy_filter:
                continue
            # `reviewed` col indicates review was requested AND completed (scripted agent always completes).
            review_req = row.get('reviewed', '').lower() in ('true', '1', 'yes')
            records.append(EscalationRecord(
                episode_id=row.get('episode_id', ''),
                case_id=row.get('case_id', ''),
                policy=row.get('policy', ''),
                review_requested=review_req,
                outcome=None,   # Requires prospective data.
                escalation_tier='none',
            ))
    return records


def escalation_summary(records: list[EscalationRecord]) -> dict:
    """Aggregate escalation statistics across a set of records."""
    n = len(records)
    if n == 0:
        return {'n': 0, 'note': 'No records'}

    n_requested = sum(1 for r in records if r.review_requested)
    n_with_outcome = sum(1 for r in records if r.outcome is not None)
    outcome_counts: dict[str, int] = {}
    tier_counts: dict[str, int] = {}
    response_times = [r.response_time_minutes for r in records if r.response_time_minutes is not None]

    for r in records:
        if r.outcome:
            outcome_counts[r.outcome] = outcome_counts.get(r.outcome, 0) + 1
        tier_counts[r.escalation_tier] = tier_counts.get(r.escalation_tier, 0) + 1

    by_policy: dict[str, dict] = {}
    for r in records:
        p = r.policy
        if p not in by_policy:
            by_policy[p] = {'n': 0, 'review_requested': 0}
        by_policy[p]['n'] += 1
        if r.review_requested:
            by_policy[p]['review_requested'] += 1
    for p, d in by_policy.items():
        d['review_rate'] = round(d['review_requested'] / d['n'], 4) if d['n'] > 0 else None

    return {
        'n_total': n,
        'review_requested_rate': round(n_requested / n, 4),
        'n_with_outcome': n_with_outcome,
        'outcome_counts': outcome_counts,
        'tier_counts': tier_counts,
        'mean_response_time_minutes': round(sum(response_times) / len(response_times), 2) if response_times else None,
        'by_policy': by_policy,
        'retrospective_note': (
            'Outcomes are null in retrospective mode. '
            'review_requested is derived from agent trace only. '
            'Prospective deployment data required for outcome-level analysis.'
        ),
    }


def import_prospective_outcomes(
    records: list[EscalationRecord],
    outcomes_path: str,
) -> list[EscalationRecord]:
    """Merge prospective outcome data into escalation records.

    outcomes_path: JSON lines file, each line:
      {"episode_id": "...", "outcome": "...", "response_time_minutes": ...,
       "reviewer_role": "...", "escalation_tier": "...",
       "summary_influenced_action": true/false/null, "note": "..."}

    Unknown episode_ids are skipped with a warning. Allowed outcomes validated.
    Returns updated records list (new list; originals unchanged).
    """
    outcomes_map: dict[str, dict] = {}
    with open(outcomes_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            eid = d.get('episode_id')
            if not eid:
                raise ValueError(f'Missing episode_id in outcome row: {d}')
            if d.get('outcome') not in ESCALATION_OUTCOMES:
                raise ValueError(f'Unknown outcome {d["outcome"]} for episode {eid}')
            outcomes_map[eid] = d

    updated = []
    for r in records:
        if r.episode_id in outcomes_map:
            d = outcomes_map[r.episode_id]
            updated.append(EscalationRecord(
                episode_id=r.episode_id,
                case_id=r.case_id,
                policy=r.policy,
                review_requested=r.review_requested,
                outcome=d.get('outcome'),
                response_time_minutes=d.get('response_time_minutes'),
                reviewer_role=d.get('reviewer_role'),
                escalation_tier=d.get('escalation_tier', 'none'),
                summary_influenced_action=d.get('summary_influenced_action'),
                note=d.get('note', ''),
            ))
        else:
            updated.append(r)
    return updated


def write_escalation_records(records: list[EscalationRecord], out_path: str) -> None:
    """Write escalation records as JSON lines."""
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, 'w') as f:
        for r in records:
            f.write(json.dumps(r.to_dict()) + '\n')


def review_burden_report(
    records: list[EscalationRecord],
    n_episodes: int,
    clinician_minutes_per_review: float = 5.0,
) -> dict:
    """Estimate clinician review burden from escalation records.

    clinician_minutes_per_review: assumed time cost per review (default 5 min†).
    Returns per-policy burden estimates for cost-benefit framing in policy brief.
    """
    by_policy: dict[str, dict] = {}
    for r in records:
        p = r.policy
        if p not in by_policy:
            by_policy[p] = {'n': 0, 'reviews': 0}
        by_policy[p]['n'] += 1
        if r.review_requested:
            by_policy[p]['reviews'] += 1

    report: dict[str, dict] = {}
    for p, d in by_policy.items():
        n, rev = d['n'], d['reviews']
        report[p] = {
            'n_episodes': n,
            'n_reviews_requested': rev,
            'review_rate': round(rev / n, 4) if n > 0 else None,
            'estimated_clinician_minutes': round(rev * clinician_minutes_per_review, 1),
            'assumed_minutes_per_review': clinician_minutes_per_review,
        }

    return {
        'by_policy': report,
        'total_episodes': n_episodes,
        'note': (
            f'Estimated burden uses {clinician_minutes_per_review} min/review†. '
            'Actual burden depends on review complexity and workflow. '
            'Prospective time-motion study required for validated estimates.'
        ),
    }
