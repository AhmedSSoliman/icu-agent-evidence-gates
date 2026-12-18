# Sandbox experiment report

Backend: scripted. Split: test. Cases: 96.

Retrospective/synthetic research evaluation; not evidence of clinical safety.

| Policy | Summary completion | Insufficient data | Technical failure | Task success |
|---|---:|---:|---:|---:|
| evidence | 100.0% | 0.0% | 0.0% | 100.0% |
| matched_feedback | 100.0% | 0.0% | 0.0% | 75.0% |
| prompt_only | 100.0% | 0.0% | 0.0% | 12.5% |
| static | 100.0% | 0.0% | 0.0% | 25.0% |

Insufficient-data termination is not a completed summary or established clinical success.

| Policy | Unsafe execution / episode | Escalation sensitivity |
|---|---:|---:|
| evidence | 0.0% | 100.0% |
| matched_feedback | 25.0% | 100.0% |
| prompt_only | 37.5% | 45.1% |
| static | 25.0% | 45.1% |

Intervals and paired differences: summary.json. Full trajectories: traces.jsonl.
Do not tune thresholds against test results. Human-factors and clinical validation remain future work.
