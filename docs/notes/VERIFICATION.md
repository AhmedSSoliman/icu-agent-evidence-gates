# Verification of version 0.3.0

Executed in the development environment on 2026-11-16:

- `python -m unittest discover -s tests -v`: **45 tests passed**.
- `scripts/demo.py`: **260/260** planned artificial episodes completed across the
  four arms; export/import of **16** trajectories with two MOCK ratings each,
  followed by clinical-analysis code execution.
- Refreshed the legacy synthetic demo with all four policy arms.
- Parsed the notebook JSON and compiled every Python code cell.
- Checked both Slurm templates using `bash -n`.

Tests cover artificial extraction schemas and availability, family isolation,
provenance denials, insufficient-data exits, paired seeds, variant lineage,
frozen-manifest tampering, resume, reference-only reanalysis, clinical adjudication,
indeterminate judgments, bootstrap calculations, and fake-local-HTTP inference.
These are engineering checks, not measurements of clinical or model performance.

The executed example freezes contain absolute development paths and are retained
as execution records. Regenerate the demonstration in a new directory on your
machine; do not try to resume the bundled run at those development paths. Timing
and runtime metadata differ between executions. The underlying synthetic fixtures
and randomization rules are reproducible.

Not executed here: actual restricted MIMIC extraction, GPU-backed model serving,
HiPerGator Slurm submission, independent clinician annotation, final held-out
model experiments, external or prospective validation. No patient-derived data
or real clinical ratings are included.
