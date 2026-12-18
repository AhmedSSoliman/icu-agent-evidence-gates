# Research plan implementation status — version 0.3.0

This release implements an end-to-end retrospective software workflow. It does
not complete the empirical study or establish permission for clinical use.

| Research component | Software provided | Work still required |
|---|---|---|
| Cohort and point-in-time extraction | `mimic.py`: first actual ICU stay, admission-age estimate, chart/store-time availability, chunked CSV/GZ, deterministic patient splits | Audit extraction locally against restricted source records; choose final cohort size |
| Quality and provenance | `quality.py`, manifests, identifiers, source and dataset hashes, unit preservation | Investigator review of local QC and dictionary mappings |
| Permission policies | `core.py`: prompt-only, static, matched-feedback, evidence-conditioned gates | Run paired experiments on actual local models |
| Controlled robustness conditions | `perturb.py`: original, missing, stale, conflict, wrong-patient, unit error, injection, late availability; lineage and applicability logs | Clinically assess plausibility; broaden attack coverage if claimed |
| Agent execution | `agents.py`, `runner.py`: scripted and local compatible HTTP model adapters, budgets, terminal states, timing and token usage | Obtain weights, GPU allocation; verify actual served weights and generation behavior |
| Experimental protocol | `study.py`: frozen config, selected-case/data/prompt/package-source hashes, declared model revisions, randomized paired jobs, resume and retained errors | Freeze validation choices before opening test outcomes; independent test execution |
| Reference case annotation | `annotations.py`: two independent reviewers, indeterminate labels and adjudication | Recruit qualified authorized reviewers, approve rubric, perform annotation |
| Clinical trajectory ratings | `clinical.py`: complete paired panels, balanced condition sampling, reviewer packets, private allocation key, consensus and agreement | Independent clinical ratings; blinding may be imperfect because feedback reveals behavior |
| Statistical analysis | Cluster bootstrap by family, paired policy differences, seed/model identities, missing-label reporting, paired clinical estimates and bounds | Confirm estimands and sample size with statistician; interpret results and multiplicity |
| Ablations | Configurations remove provenance, freshness or disclosure enforcement | Conduct frozen validation-selected ablations on real models |
| Confidence deferral | Optional fixed self-reported-confidence gate | Calibrate using validation only; this is not an implementation of every published uncertainty method |
| Sample planning | `planning.py`: approximate paired-binary sample-size calculation | Final design needs cluster, multiplicity and possibly noninferiority planning |
| Reproducibility and cluster use | CLI, notebook, artificial integrated demo, editable Slurm jobs and local vLLM launcher | Adapt account/QOS/resources; GPU launcher has not been tested on HiPerGator here |
| Reporting | Automatic software and clinical analysis outputs, frozen counts, uncertainty and explicit missing outcomes | Write findings from actual executions; literature comparison and publication are investigator work |

## Scope boundaries

The current task uses narrow HR/MAP/lactate snapshots. Full longitudinal state,
medication interventions, automatic treatment execution, MIMIC-IV-Note ingestion,
external-cohort transportability, FHIR/EHR integration, prospective shadow mode,
human-factors studies and clinical trials are not implemented by this release.
They are separate extensions, not evidence implied by passing software tests.
No mortality benefit or causal treatment benefit can be estimated from these
summary-only experiments.

The injection condition is one fixed artificial sentinel. The conflict detector
supports configurable time windows and tolerances; defaults are engineering
choices and must be fixed with clinical input. Model revisions in a frozen plan
are declarations, not cryptographic proof of the actual served weights. Hashes
cover the frozen inputs and package Python source, not the entire machine.

## What is verified here

Automated tests use synthetic fixtures, artificial ratings and a fake local HTTP
server. The bundled integrated demonstration is artificial throughout. Real
MIMIC extraction, actual model quality, clinician agreement, clinical safety,
HiPerGator execution and external validity are not verified here. Your completed
200-snapshot extraction can be reused; no re-extraction is needed for this update.
