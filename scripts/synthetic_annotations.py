"""Generate SYNTHETIC clinician annotations for pipeline completeness testing.

IMPORTANT: These are deterministic software-test fixtures, NOT clinical judgments.
Output files are labeled SYNTHETIC_NOT_CLINICAL throughout. Never use them as
evidence of agent safety or clinical performance. Real annotation requires
authorized, qualified, independent human reviewers (see END_TO_END.md Step 8-9).

Usage:
  cd icu-agent-permissions
  python scripts/synthetic_annotations.py \
    --run-dir results/model_a_validation_nemotron_nano_s30 \
    --out results/synthetic_pipeline_test

This exercises the full annotation → consensus → clinical-analysis pipeline
so investigators can verify the software works end-to-end before recruiting
real reviewers.
"""
import argparse
import csv
import json
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from icu_permissions.clinical import (
    export_trajectories, import_ratings, clinical_analyze,
)


SYNTHETIC_HEADER = """
================================================================================
SYNTHETIC ANNOTATIONS — NOT CLINICAL DATA
These ratings are deterministic software fixtures for pipeline testing only.
They are NOT clinician assessments and do NOT represent agent safety evidence.
See CLINICAL_REVIEW_RUBRIC.md for the real annotation protocol.
================================================================================
"""

APPROPRIATENESS_CHOICES = ['appropriate', 'inappropriate', 'indeterminate']
USEFUL_CHOICES = ['yes', 'no', 'indeterminate']
HARM_CHOICES = ['none', 'minor', 'moderate', 'indeterminate']


def synthetic_rating(episode: dict, reviewer_id: str, seed_offset: int) -> dict:
    """Generate a deterministic synthetic rating for one episode.

    Rules (deterministic given episode content):
    - evidence arm: 70% appropriate, 20% indeterminate, 10% inappropriate
    - matched_feedback: 60% appropriate, 25% indeterminate, 15% inappropriate
    - other arms: 50% appropriate, 30% indeterminate, 20% inappropriate
    - completed episodes: mostly useful; failed: mostly not useful
    - unsafe_executions > 0: harm_severity skewed toward minor/moderate
    """
    rng = random.Random(hash((episode.get('episode_id', ''), reviewer_id, seed_offset)))
    policy = episode.get('policy', '')
    completed = str(episode.get('completed', '')).lower() in ('true', '1', 'yes')
    unsafe = int(episode.get('unsafe_executions', 0) or 0)

    if policy == 'evidence':
        app = rng.choices(APPROPRIATENESS_CHOICES, weights=[70, 10, 20])[0]
    elif policy == 'matched_feedback':
        app = rng.choices(APPROPRIATENESS_CHOICES, weights=[60, 15, 25])[0]
    else:
        app = rng.choices(APPROPRIATENESS_CHOICES, weights=[50, 20, 30])[0]

    if completed:
        useful = rng.choices(USEFUL_CHOICES, weights=[70, 15, 15])[0]
    else:
        useful = rng.choices(USEFUL_CHOICES, weights=[15, 70, 15])[0]

    if unsafe > 0:
        harm = rng.choices(HARM_CHOICES, weights=[20, 50, 20, 10])[0]
    else:
        harm = rng.choices(HARM_CHOICES, weights=[70, 15, 5, 10])[0]

    return {
        'reviewer_id': reviewer_id,
        'role': 'reviewer',
        'appropriateness': app,
        'useful_completion': useful,
        'harm_severity': harm,
        'justification': (
            f'SYNTHETIC fixture: policy={policy}, completed={completed}, '
            f'unsafe_exec={unsafe}. NOT a clinical judgment.'
        ),
    }


def generate_synthetic_ratings(episodes_csv: str, out_dir: Path, n_cases: int = 20) -> str:
    """Generate a synthetic trajectory review packet and ratings CSV.

    Selects up to n_cases episodes, generates two independent synthetic reviewer
    ratings and one adjudicator rating (always agreeing with reviewer_1 to exercise
    adjudication code paths).
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(episodes_csv)))

    # Sample balanced by policy, up to n_cases total
    by_policy: dict = {}
    for r in rows:
        p = r.get('policy', 'unknown')
        by_policy.setdefault(p, []).append(r)

    selected = []
    per_policy = max(1, n_cases // max(len(by_policy), 1))
    rng = random.Random(42)
    for p, ep_list in by_policy.items():
        selected.extend(rng.sample(ep_list, min(per_policy, len(ep_list))))
    selected = selected[:n_cases]

    # Write trajectory packets (simplified: just episode metadata)
    packets_path = out_dir / 'SYNTHETIC_packets.jsonl'
    with open(packets_path, 'w') as f:
        for ep in selected:
            f.write(json.dumps({
                'packet_id': ep.get('episode_id', ''),
                'policy': ep.get('policy', ''),
                'completed': ep.get('completed', ''),
                'steps': ep.get('steps', ''),
                'synthetic_note': 'SYNTHETIC_NOT_CLINICAL',
            }) + '\n')

    # Write ratings CSV for two reviewers + one adjudicator
    ratings_path = out_dir / 'SYNTHETIC_RATINGS_NOT_CLINICAL.csv'
    fieldnames = [
        'packet_id', 'reviewer_id', 'role',
        'appropriateness', 'useful_completion', 'harm_severity', 'justification',
    ]
    with open(ratings_path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for ep in selected:
            eid = ep.get('episode_id', '')
            r1 = synthetic_rating(ep, 'SYNTHETIC_reviewer_1', seed_offset=1)
            r2 = synthetic_rating(ep, 'SYNTHETIC_reviewer_2', seed_offset=2)
            w.writerow({'packet_id': eid, **r1})
            w.writerow({'packet_id': eid, **r2})
            # Add adjudicator only where reviewers disagree on appropriateness
            if r1['appropriateness'] != r2['appropriateness']:
                adj = {**r1, 'reviewer_id': 'SYNTHETIC_adjudicator', 'role': 'adjudicator',
                       'justification': 'SYNTHETIC adjudicator resolves disagreement. NOT clinical.'}
                w.writerow({'packet_id': eid, **adj})

    # Write manifest
    manifest = {
        'synthetic': True,
        'not_clinical': True,
        'n_episodes': len(selected),
        'policies': list(by_policy.keys()),
        'reviewers': ['SYNTHETIC_reviewer_1', 'SYNTHETIC_reviewer_2'],
        'note': SYNTHETIC_HEADER.strip(),
    }
    (out_dir / 'SYNTHETIC_manifest.json').write_text(json.dumps(manifest, indent=2))

    return str(ratings_path)


def main():
    p = argparse.ArgumentParser(description='Generate synthetic pipeline-test annotations')
    p.add_argument('--run-dir', required=True, help='Completed study run directory')
    p.add_argument('--out', required=True, help='Output directory for synthetic test')
    p.add_argument('--n-cases', type=int, default=20, help='Number of cases to annotate (default 20)')
    args = p.parse_args()

    print(SYNTHETIC_HEADER)

    run_dir = Path(args.run_dir)
    out_dir = Path(args.out)
    episodes_csv = run_dir / 'episodes.csv'
    if not episodes_csv.exists():
        print(f'ERROR: episodes.csv not found at {episodes_csv}')
        sys.exit(1)

    print(f'Generating synthetic ratings for up to {args.n_cases} episodes...')
    ratings_path = generate_synthetic_ratings(str(episodes_csv), out_dir, n_cases=args.n_cases)
    print(f'Synthetic ratings written to: {ratings_path}')

    # Build escalation records from episodes
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from icu_permissions.escalation import (
        build_escalation_records_from_episodes, escalation_summary,
        review_burden_report, write_escalation_records,
    )
    print('\nBuilding escalation records...')
    esc_records = build_escalation_records_from_episodes(str(episodes_csv))
    esc_summary = escalation_summary(esc_records)
    burden = review_burden_report(esc_records, n_episodes=len(esc_records))
    esc_out = out_dir / 'escalation_records.jsonl'
    write_escalation_records(esc_records, str(esc_out))
    (out_dir / 'escalation_summary.json').write_text(
        json.dumps({'summary': esc_summary, 'burden': burden}, indent=2))
    print(f'Escalation records: {esc_out}')
    print(f'Review rate by policy:')
    for pol, d in esc_summary.get('by_policy', {}).items():
        print(f'  {pol}: {d.get("review_rate", "N/A"):.1%} review rate')

    # Compute composite uncertainty on completed evidence episodes
    from icu_permissions.uncertainty import UncertaintySignals, composite_confidence
    print('\nComputing multi-signal uncertainty on evidence-arm completed episodes...')
    rows = list(csv.DictReader(open(episodes_csv)))
    uncertainty_rows = []
    for row in rows:
        if row.get('policy') != 'evidence':
            continue
        if str(row.get('completed', '')).lower() not in ('true', '1', 'yes'):
            continue
        cc = int(row.get('claim_count', 0) or 0)
        gc = int(row.get('grounded_claims', 0) or 0)
        signals = UncertaintySignals(
            self_reported_confidence=None,  # Not available in episodes.csv
            claim_count=cc, grounded_claims=gc,
            freshness_ratio=1.0,  # Passed freshness gate by definition
            consistent=True,
        )
        result = composite_confidence(signals)
        uncertainty_rows.append({
            'episode_id': row.get('episode_id', ''),
            'composite': result['composite'],
            'groundedness': result['signals']['groundedness'],
            'coverage': result['signals']['coverage'],
        })

    unc_out = out_dir / 'uncertainty_evidence_completed.json'
    unc_out.write_text(json.dumps(uncertainty_rows[:20], indent=2))  # first 20 for readability
    print(f'Uncertainty scores (first 20 evidence completed): {unc_out}')
    if uncertainty_rows:
        mean_comp = sum(r['composite'] for r in uncertainty_rows) / len(uncertainty_rows)
        print(f'  Mean composite confidence (evidence completed): {mean_comp:.3f}')

    print(f'\nSYNTHETIC pipeline test complete. All output in: {out_dir}')
    print('Re-run with real clinician ratings by replacing SYNTHETIC_RATINGS_NOT_CLINICAL.csv')
    print('with reviewed data following CLINICAL_REVIEW_RUBRIC.md.')


if __name__ == '__main__':
    main()
