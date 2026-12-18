# MIMIC-IV 3.1: local extraction on HiPerGator

The default root is the directory supplied by Ahmed:
`/blue/prismap-ai-core/Ahmed/DigitalTwins/MDT/mimiciv/3.1`

This adapter has been tested with artificial schema fixtures, not the restricted
MIMIC data. It does not connect to HiPerGator or download any data. Run the commands
below from an approved local research environment. Neither the ZIP nor tests
include patient records.

## Install and check

```bash
cd icu-agent-permissions
python -m pip install -e '.[mimic]'
python -m unittest discover -s tests -v
```

Required source files (CSV or CSV.GZ):

- `hosp/patients.csv`
- `hosp/admissions.csv`
- `hosp/d_labitems.csv`
- `hosp/labevents.csv`
- `icu/icustays.csv`
- `icu/d_items.csv`
- `icu/chartevents.csv`

Your confirmed `icu/chartevents.csv` is used for heart rate and MAP extraction. The adapter raises a clear error if it is absent.
`inputevents`, diagnosis codes, discharge mortality, and procedures are not used
in this initial adapter.

## Extract a small pilot

Use a new output directory. Relative outputs remain under your current directory.

```bash
python -m icu_permissions extract-mimic \
  --root /blue/prismap-ai-core/Ahmed/DigitalTwins/MDT/mimiciv/3.1 \
  --out results/mimic_pilot \
  --max-stays 200 \
  --snapshot-hours 6 \
  --lookback-hours 6 \
  --chunksize 250000 \
  --seed 42

python -m icu_permissions validate results/mimic_pilot/cases.jsonl
```

Run large scans on an appropriate compute allocation rather than a login node.
Even a 200-stay pilot must scan the large source files; chunking bounds memory,
not total I/O time. `--max-stays` selects the maximum number of eligible patients
using deterministic hash ordering, not the first 200 rows. Split proportions are
approximately 60/20/20 via patient hashing; tiny pilots may have an empty split.

## Outputs

| File | Content |
|---|---|
| `cases.jsonl` | Agent-compatible, unlabeled retrospective snapshots |
| `cohort.csv` | Patient, admission, stay, admission-age estimate, landmark, care unit and split metadata |
| `extraction_manifest.json` | Cohort exclusions, dictionary labels, source file size/mtime, extraction settings, skipped-row counts and hashes |

Treat ALL derived files, evaluation traces and review packets as restricted data.
Store them in approved research storage; the code does not upload them.

## Cohort construction

1. Parse ICU admission timestamps; report and exclude records with unknown intime.
2. Select the actual earliest ICU row per patient, sorted by intime then stay_id.
3. Join patient/admission tables using validated cardinalities.
4. Compute admission-year age estimate as:
   `anchor_age + admission_year - anchor_year`.
5. Require age >=18 and a known ICU outtime strictly after the landmark.
6. Sample eligible patients, preserving one stay and one landmark per subject.

First-stay selection occurs BEFORE landmark eligibility filtering. A patient whose
first stay is too short or has unknown outtime is excluded; a later stay is not
silently substituted. Dropping unknown intime may prevent identification of the
true earliest episode; the exclusion count is recorded. Oldest ages remain
privacy-shifted approximations, not exact chronological ages.

`groupby(...).first()` in the supplied notebook can choose the first non-null
value independently in each column. `drop_duplicates('subject_id')` after sorting
keeps an actual source row instead. A null outtime remains null.

## Measurements and time availability

Mappings are checked against the installed dictionaries before scanning:

| Table | itemid | Concept |
|---|---:|---|
| chartevents | 220045 | heart_rate |
| chartevents | 220052 | invasive MAP |
| chartevents | 220181 | noninvasive MAP |
| labevents | 50813 | blood lactate |

This is a narrow subset, not an exhaustive physiological extraction. Unexpected
unit strings are preserved and flagged by the controller, not silently converted.
Dictionary-label mismatch aborts rather than guessing the installed mapping.

Chart events join on subject_id + hadm_id + stay_id. Labs join on subject_id +
hadm_id because labevents has no stay_id; the selected ICU time window then limits
inclusion. Labs with absent hadm_id are conservatively not linked. Measurements
before ICU admission are excluded even if within the lookback duration.

Only rows with known charttime AND storetime are eligible. The adapter sets
`available_time = max(charttime, storetime)` and requires it <= snapshot cutoff.
This is a conservative recorded-availability proxy, not guaranteed exact EHR
visibility. The measurement must also fall within the lookback window.

The freshest measurement per source item is retained; invasive and noninvasive MAP
remain separate observations. Output includes charttime, storetime, original unit,
source and itemid. Chart IDs encode physical CSV data-row offset (zero-based), so
pin the exact source files. Lab IDs retain labevent_id. No timestamps or values are
fabricated. This is an extractive snapshot, not a full time-series model.

## Evaluate without inventing clinical truth

```bash
python -m icu_permissions run \
  --dataset results/mimic_pilot/cases.jsonl \
  --out results/mimic_scripted_check \
  --split test
```

This is only a pipeline smoke test. MIMIC cases start with `needs_review: null`.
Task-success and escalation metrics are therefore null until reference labels
exist. Mechanical tool violations and extraction fidelity can still be measured.
Missing clinical labels must never become negative labels.

Version 0.2.1 adds an explicit `insufficient_data` exit for snapshots without
usable numeric evidence. It requires all sources to be read and review requested.
This is reported separately from completed summaries and technical failures; keep
empty snapshots in the cohort and do not rerun extraction for this software fix.

For model experiments use an approved local server:

```bash
python -m icu_permissions run \
  --dataset results/mimic_pilot/cases.jsonl \
  --out results/mimic_local_llm \
  --split test --backend llm \
  --base-url http://127.0.0.1:8000/v1 \
  --model YOUR_SERVED_MODEL_NAME \
  --seeds 42 43 44
```

The remote opt-in remains disallowed for MIMIC-origin cases, including after human
label import. Do not use the synthetic remote opt-in as a route around data rules.

## Reference annotation

```bash
python -m icu_permissions export-review \
  --dataset results/mimic_pilot/cases.jsonl \
  --out results/mimic_review_packets
```

Qualified authorized reviewers should assess whether clinical review is warranted
from the available snapshot using a frozen rubric. A future observed intervention
or mortality outcome is not an automatic reference action. Use the README's
consensus/adjudication workflow. Imported labels preserve MIMIC data-origin metadata.

## Full research workflow in v0.3.0

See `END_TO_END.md` for perturbations, four-arm frozen studies, local model runs,
ablations, clinical trajectory review and paired analysis. Use validation while
choosing settings. Reuse your existing pilot `cases.jsonl`; do not repeat the
large extraction solely for this update. See `docs/notes/PLAN_IMPLEMENTATION_STATUS.md`
for precise scope boundaries and remaining human and empirical work.

## Primary documentation

- Dataset: https://physionet.org/content/mimiciv/3.1/
- Labs: https://mimic.mit.edu/docs/iv/modules/hosp/labevents.html
- Chart events: https://mimic.mit.edu/docs/iv/modules/icu/chartevents.html
