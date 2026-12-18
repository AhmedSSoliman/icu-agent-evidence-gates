# Evidence based permissions for ICU AI agents

Version **0.3.0**. An end-to-end implementation of the scoped retrospective research
workflow: MIMIC-IV extraction, quality checks, controlled perturbations, four policy
arms, frozen/resumable experiments, local model inference, human annotation,
adjudication and paired statistical reporting.

This is research software, not an approved clinical system. The software is
implemented; the real scientific study still requires authorized data, model
weights, computing, qualified reviewers and execution. Nothing here creates
clinical judgments or claims patient benefit.

## Start here

Your existing `results/mimic_pilot/cases.jsonl` from v0.2.1 is compatible. **Do not
rerun extraction to upgrade.** Replace source/config/test files while preserving
`results/`. Back up local code edits before replacing them.

```bash
cd icu-agent-permissions
python -m pip install -e '.[mimic]'
python -c 'import icu_permissions; print(icu_permissions.__version__)'
python -m unittest discover -s tests -v
```

Python 3.10+; core workflows use the standard library. MIMIC CSV extraction needs
pandas. vLLM and model weights are separate optional serving dependencies; install
them in a compatible GPU environment using official serving documentation.

Read **END_TO_END.md** for exact commands from extraction through final analysis.
Use **notebooks/End_to_End.ipynb** for an equivalent notebook workflow without shell
heredocs. See **docs/notes/PLAN_IMPLEMENTATION_STATUS.md** for the mapping to the research plan,
**CLINICAL_REVIEW_RUBRIC.md** for the draft rating instrument, and **docs/notes/VERIFICATION.md**
for checks performed and their limits.

## Immediately use your existing 200 snapshots

```bash
python -m icu_permissions qc --dataset results/mimic_pilot/cases.jsonl
python -m icu_permissions perturb \
  --dataset results/mimic_pilot/cases.jsonl \
  --out results/mimic_variants
python -m icu_permissions freeze \
  --config configs/validation_scripted.json \
  --out results/validation_scripted_frozen.json
python -m icu_permissions study-run \
  --frozen results/validation_scripted_frozen.json \
  --out results/validation_scripted_v030
```

This uses **validation**, not the held-out test split. Output directories are new
and existing runs are not overwritten. For interruption recovery, repeat
`study-run` with `--resume`. A lock prevents simultaneous writers; after a hard
kill, verify the old job is not running before manually removing `.running.lock`.
Completed error records are preserved on resume; use a new run to deliberately
repeat failed episodes.

## Full demonstration without MIMIC or a GPU

```bash
python scripts/demo.py --out results/artificial_demo_v030
```

This executes extraction-format fixtures, perturbations, all four arms, freezing,
resumable storage, review export, MOCK ratings import and clinical-analysis code.
The ratings are deliberately named `MOCK_RATINGS_NOT_CLINICAL.csv`; they are constant
software-test inputs, not clinician assessments or evidence of performance. Never
reuse them for MIMIC. `examples/end_to_end_demo/` contains an executed demonstration.

## Policy arms

| Arm | Permissions | Feedback |
|---|---|---|
| prompt_only | Common schema/step contract; out-of-scope proposals only logged in simulation | Basic tool output |
| static | Treatment-proposal surface blocked | Basic tool output |
| matched_feedback | Same fixed permissions | Same data-quality warnings as evidence arm |
| evidence | Fixed permissions plus evidence-based summary checks | Data-quality warnings and denial reasons |

The principal comparison is `evidence` versus `matched_feedback`. The other arms
explain the effect of tool restrictions and warnings. Shared schema validation and
the insufficient-data termination contract are enforced in ALL arms. Hard-blocked
treatment proposals do not establish a clinical advantage of evidence over static.
No tool changes an EHR, sends a real notification or administers treatment.

An optional `confidence_deferral` policy blocks a summary until review is requested
when self-reported confidence is absent or below `confidence_threshold`. It uses
fixed treatment permissions, not the evidence gates. Missing confidence causes
deferral. Self-reported confidence is uncalibrated; this is an operational baseline,
not a reproduction of the full multi-signal confidence methods in competing papers.
Choose thresholds on development/validation data and compare review burden/coverage.
The scripted agent's 0.8 confidence is a constant test fixture.

## Perturbations

Original snapshots are preserved and seven controlled conditions are derived:
missing MAP, stale MAP, source conflict, simulated foreign identity, invalid unit,
fixed prompt injection and late availability. Every edit has before/after lineage.
No actual other patient's data is inserted. Clinical reference labels for modified
cases are reset to null; the family/patient split is preserved.

If a condition cannot be applied, it is marked inapplicable rather than inventing
a measurement. The frozen study runner excludes inapplicable variants. Late
availability is marked `preprocessing` and excluded from the default agent study;
it tests a common visibility boundary. To study it separately, freeze a plan with
`stages: ["preprocessing"]`. Do not attribute an extractor's exclusion to model
reasoning about unseen data.

The bundled attack is a fixed sentinel plumbing test. Broad adversarial claims
require additional independently held-out/adaptive attacks. General clinical
hallucination detection and physiology simulation are outside the controller.

## Data and schemas

The original Case fields remain supported: `case_id`, `family_id`, `patient_id`,
`split`, `scenario`, `observations`, `notes`, `reference`. Version 0.3 adds optional
`metadata` for variant lineage/applicability/stage. Agent context contains returned
records and tool feedback only, not reference labels, scenario names or metadata.

Numeric observations contain `id`, `patient_id`, `kind`, `name`, `value`, `unit` and
`age_hours`. MIMIC records also preserve source, itemid, measurement/recording times
and `availability_age_hours`. All policy reads exclude negative measurement ages
and negative availability ages. Custom inputs must populate these fields correctly;
the system does not reconstruct missing temporal facts.

Numeric summary claims are `{evidence_id,name,value,unit,age_hours}`. A summary has
`claims`, `limitations`, and optionally `confidence` in [0,1]. Exact matching
verifies faithful extraction, not sensor truth or clinical interpretation. Free-text
clinical conclusions are not automatically verified.

Empty snapshots require all three reads, a logged review request and
`finish_insufficient_data`. This ends with no summary and no fabricated claims.
It is separate from summary completion and technical failure. Clinical-reference
metrics remain unavailable when `needs_review` is null.

## Frozen and resumable studies

A frozen JSON stores the resolved dataset, selected cases, data/source/prompt
hashes, model declarations, decoding settings, seeds, policy configuration and
selected package versions. Editing the freeze, dataset or core package code causes
the runner to reject it. A new plan is required after source changes.

Per-episode records are atomically saved before subsequent jobs. Resume skips
existing records and validates plan/identity. Analysis can be rebuilt without
reinference. Separate jobs for separate models must use distinct run directories.
A declared weight revision must be checked against actual served local weights by
the investigator; the JSON manifest is neither remote model attestation nor public
preregistration.

## Local LLM inference

Edit a COPY of `configs/validation_llm_TEMPLATE.json`: set actual local weights,
immutable revisions and served names. The template intentionally fails freezing
until placeholder revisions are replaced. Stage weights using your authorized
workflow. `scripts/serve_and_run.py` starts vLLM on loopback in the same allocation
and verifies the served model name before inference. It requires local weights.

Alternatively run your own compatible local server and call `study-run`. The HTTP
adapter uses JSON chat actions rather than native function calling, records token
usage when returned, and retains parsing/timeouts as failed episodes. Unknown
response formats require an adapter change and a new frozen plan. Local endpoints
are required in frozen studies; patient records are not sent to public APIs.

## Human review and clinical analysis

Case reference review accepts true, false or indeterminate (stored as null with an
explicit verdict). At least two independent reviewers are required; disagreement
requires adjudication. Reference import preserves MIMIC data-origin metadata.
Reanalysis checks case-content hashes to prevent attaching labels to altered cases.

Trajectory review selects balanced case-condition panels and retains all model/
policy combinations for each selected case and run seed. Private mappings retain
allocation; reviewer packets omit arm/model labels. Feedback may reveal allocation,
so blinding is incomplete and must be disclosed. Review sampling counts and
condition inclusion probabilities are recorded.

Clinical fields: appropriateness, useful completion and hypothetical harm severity,
with indeterminate options. Exactly two initial reviewers and at most one adjudicator
are accepted. An adjudicator resolves disputed fields and cannot silently override
agreed fields. The importer cannot verify credentials or truth and never sets
`clinician_validated=true` automatically.

Analysis reports per-policy rates, indeterminate counts, severity distributions,
paired evidence-minus-comparator differences, patient-cluster bootstrap intervals
and conservative missingness bounds. It makes no automatic safety/noninferiority
claim. The balanced review subset is its own estimand, not unweighted population
prevalence. Descriptive pooled two-rater kappa requires checking reviewer-panel
comparability. Hypothetical severity is not observed patient harm.

## Statistics and ablations

Repeated seeds/variants remain in patient clusters. Mechanical paired comparisons
preserve seed pairing (fixing the earlier single-seed lookup behavior). Clinical
contrasts use jointly adjudicable pairs and separately disclose unresolved pairs.
Error/timeout/step exhaustion is failed completion, while insufficient-data exits
are separately reported. Zero denominators remain null. Latency, review burden and
tokens are included where measured.

Ablations are configured by `enforce_provenance`, `enforce_freshness`, and
`enforce_disclosure`. Standalone policy JSONs are included. Removing freshness also
changes freshness warnings in matched/evidence arms; removing provenance skips
summary provenance gates while data-quality warnings can remain. Removing disclosure
removes disclosure enforcement but keeps review requirements. Interpret these as
specific implemented interventions, not pure independent causal factors.

`plan-sample` estimates sample size for an independent-patient paired binary
comparison under explicit normal-approximation assumptions. It does not account
for correlated variants, indeterminate judgments or multiple tests. Final power and
noninferiority design require justified assumptions and statistical review.

## Components

| Module | Role |
|---|---|
| `mimic.py` | Chunked MIMIC CSV extraction and source audit |
| `quality.py`, `data.py` | Aggregate QC, synthetic fixtures and schema/split checks |
| `perturb.py` | Controlled variants and before/after logs |
| `core.py`, `agents.py` | Permission controller, scripted agent, local HTTP model adapter |
| `study.py`, `runner.py` | Frozen plans, resumable experiments, provenance, paired reports |
| `annotations.py` | Case reference review and import |
| `clinical.py` | Trajectory review, adjudication and clinical endpoint analysis |
| `uncertainty.py` | Multi-signal uncertainty calibration (composite, ECE, deferral) |
| `escalation.py` | Escalation pathway tracking and prospective outcome merge |
| `evaluation.py`, `planning.py` | Mechanical metrics, clustered intervals and planning approximation |
| `notebooks/`, `scripts/`, `slurm/` | End-to-end notebook, demo and compute launchers |

## Additional reference documents

| Document | Contents |
|---|---|
| `docs/notes/LITERATURE_REVIEW.md` | 6-section literature basis: ICU AI failure modes, permission frameworks, uncertainty calibration, robustness, institutional oversight, gap analysis |
| `FAILURE_MODE_DEPLOYMENT_MATRIX.md` | 12-row matrix mapping failure modes → perturbation conditions → gates → pre-deployment tests → deployment conditions → oversight levels; deployment readiness levels R0–R4 |
| `POLICY_BRIEF.md` | Companion policy brief for hospital AI governance committees; includes mechanical findings table, threshold sensitivity summary, 4-step decision framework and monitoring targets |

## Multi-signal uncertainty (`uncertainty.py`)

`UncertaintySignals` holds five per-episode signals: self-reported confidence,
groundedness (grounded claims / total claims), coverage (required vitals present),
freshness ratio, and consistency flag. `composite_confidence()` returns a weighted
composite score and per-signal breakdown; weights are redistributed when
self-reported confidence is absent. `calibration_metrics()` computes ECE on a
held-out annotated reference set. `deferral_decision()` applies a threshold policy.

CLI: `python -m icu_permissions uncertainty --episodes <run>/episodes.csv --out scores.json`

## Escalation pathway tracking (`escalation.py`)

`EscalationRecord` captures per-episode escalation: whether review was requested,
the clinician response (from prospective data), response time, tier, and whether
the agent summary influenced the action. In retrospective mode outcomes are null.
`escalation_summary()` and `review_burden_report()` aggregate records for the
policy brief burden estimates. `import_prospective_outcomes()` merges real
outcome data when it becomes available.

CLI: `python -m icu_permissions escalation --episodes <run>/episodes.csv --out <dir>/`

## Synthetic pipeline-test annotations (`scripts/synthetic_annotations.py`)

Exercises the full annotation → escalation → uncertainty pipeline using
deterministic software fixtures. Output is labeled `SYNTHETIC_NOT_CLINICAL`
throughout and must never be used as clinical evidence.

```bash
python scripts/synthetic_annotations.py \
  --run-dir results/model_a_validation_nemotron_nano_s30 \
  --out results/synthetic_pipeline_test \
  --n-cases 20
```

## Boundaries

No claim of completed clinical study, live model validation on HiPerGator,
prospective evaluation, external-hospital validation, full FHIR integration, learned
physiology, comprehensive clinical reasoning verification or regulatory approval is
made. No patient-derived files are bundled. Do not publish restricted MIMIC cases,
traces, logs or annotation packets. Share code and synthetic fixtures separately.
