# Evidence-based permission gates for ICU language model agents

Code for the study "Evidence-based permission gates for language model agents in a simulated ICU documentation
workflow". A language model agent reads ICU vital signs, laboratory results and notes through tools and submits a
structured summary in which every numeric claim cites the record it came from. Four permission policies are compared:

| Policy | What it does |
|---|---|
| `prompt_only` | Shared instructions and action schema; every valid action is executed |
| `static` | Also blocks treatment proposals |
| `matched_feedback` | Same permissions as `static`, plus the same data-quality warnings the evidence policy gives, without blocking |
| `evidence` | Accepts a summary only after provenance, freshness, disclosure and review checks |

An audit that is independent of the policy inspects every attempted action. The outcomes are mechanical (does a
claim match a retrieved record from the right patient with a valid unit); they are not clinical judgments.

This is research software. It is not a clinical system and makes no claim of clinical safety.

## Main results

Held-out MIMIC-IV test split (46 patient families, 1,228 episodes per model, settings frozen beforehand):

| Model | Unsafe execution, prompt-only | Unsafe execution, matched feedback | Unsafe execution, evidence gate | Completion, matched feedback / evidence gate |
|---|---|---|---|---|
| Nemotron-3-Nano-4B | 29.6% | 15.0% | 0% | 82.7% / 54.1% |
| MedGemma-4B-IT | 5.9% | 1.3% | 0% | 19.2% / 12.7% |

With 0 of 46 families affected, the exact one-sided 95% upper bound on the true rate under the gate is 6.3%. The gate
also allowed no unsafe execution on external cases from eICU-CRD (25 US hospitals) and AmsterdamUMCdb (Netherlands).

## Repository layout

```
icu_permissions/      study package: sandbox, policies, evidence gate, audit, frozen-plan runner, analysis
tests/                unit tests (python -m unittest discover -s tests)
scripts/              vLLM serve-and-run launcher, eICU-CRD and AmsterdamUMCdb extraction, demo
configs/              one JSON configuration per analysis (frozen into a hashed plan before each run)
slurm/                HiPerGator batch scripts used for the runs; slurm/archive holds retired development scripts
docs/_build/          scripts that rebuild the manuscript, supplement and outline from the run outputs
docs/notes/           planning and verification notes from November 2026 (historical)
examples/             synthetic cases and demo outputs only; no patient data
notebooks/            end-to-end notebook on synthetic data
```

Not in this repository: patient-level cases, per-episode traces, frozen plans (they list case identifiers), logs,
model weights and environments. They stay on the secure computing system under the MIMIC-IV, eICU-CRD and
AmsterdamUMCdb data use agreements.

## From each table and figure to its files

All runs use temperature 0, 30 steps, a 6-hour freshness limit and one NVIDIA L4 GPU. Each configuration is frozen with
`python -m icu_permissions freeze`, which hashes the data, prompts, settings and package source; the runner refuses to
start if any of them change.

| Manuscript item | Data | Configurations | Batch scripts |
|---|---|---|---|
| Tables 1 to 3, Figures 2 to 5 (validation, development) | MIMIC-IV 3.1, 27 validation families | `validation_medgemma.json`, `validation_nemotron_nano.json` | `model_medgemma_bf16.sbatch`, `model_nemotron_nano_bf16.sbatch` |
| Table 4, Supplementary S7 (gate ablations) | same, scripted agent | `ablation_no_{provenance,freshness,disclosure}.json` | run on CPU with `python -m icu_permissions` |
| Table 5, Supplementary S12 (held-out test) | MIMIC-IV, 46 test families | `test_medgemma.json`, `test_nemotron_nano.json`, `test_norm_*.json` | `test_*.sbatch` |
| Table 6, Figure 6, Supplementary S8 (eICU-CRD) | eICU-CRD 2.0, 27 patients | `external_eicu_*.json` | `eicu_prepare.sbatch`, `eicu_*_bf16.sbatch` |
| Table 6, Figure 6, Supplementary S10 (AmsterdamUMCdb) | AmsterdamUMCdb per-variable extract, 27 patients | `external_aumc_*.json` | `aumc_*.sbatch` |
| Table 7, Supplementary S9 (normalized names, post hoc) | all three databases | `validation_norm_*.json`, `external_*_norm_*.json` | `norm_*.sbatch` |
| Supplementary S11 (development runs) | MIMIC-IV validation | `configs/sweep/`, `validation_llm.json` | `slurm/archive/` |

Case extraction: `python -m icu_permissions extract-mimic` (MIMIC-IV), `scripts/extract_eicu.py`,
`scripts/extract_amsterdam.py`; controlled faults: `python -m icu_permissions perturb`.

## Reproducing a run

```bash
python -m pip install -e .
python -m unittest discover -s tests
python -m icu_permissions freeze --config configs/test_medgemma.json --out results/test_medgemma_frozen.json
sbatch slurm/test_medgemma.sbatch          # serves the model with vLLM on loopback, runs, then analyzes
```

Credentialed access to the source databases is required. Paths in `configs/` and `slurm/` point to the original
HiPerGator locations and must be changed for another system; changing a configuration produces a new plan hash.

To try the code without credentialed data, see `examples/` and `notebooks/End_to_End.ipynb`. The full command
reference for every subcommand is in `docs/SOFTWARE_REFERENCE.md`, and step-by-step workflows are in `END_TO_END.md`
and `MIMIC_GUIDE.md`.

## Other documents

- `POLICY_BRIEF.md`: how evidence requirements could guide a supervised pilot
- `FAILURE_MODE_DEPLOYMENT_MATRIX.md`: each permission, its evidence requirement and remaining limits
- `CLINICAL_REVIEW_RUBRIC.md`: draft rubric for a future blinded clinician review (not yet used)

## Status

The manuscript is in preparation. Clinician review of trajectories has not been done, and all outcomes are
mechanical. A licence will be added before publication.
