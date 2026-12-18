#!/bin/bash
#SBATCH --job-name=icu_eicu_prepare
#SBATCH --account=prismap-ai-core
#SBATCH --qos=prismap-ai-core
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=03:00:00
#SBATCH --output=logs/icu_eicu_prepare_%j.log

export PIP_CACHE_DIR="/blue/prismap-ai-core/Ahmed/.cache/pip"
export HF_HUB_CACHE="/blue/prismap-ai-core/Ahmed/.cache/huggingface"
set -euo pipefail
# Build the eICU external set (27 patients x 7 agent-stage conditions), freeze the plans and run the scripted check.
# CPU only. Submit from the repo root: sbatch slurm/eicu_prepare.sbatch
cd "${SLURM_SUBMIT_DIR}"
PY=/blue/prismap-ai-core/Ahmed/envs/prismap_digitaltwin_env/bin/python
export PYTHONPATH="${SLURM_SUBMIT_DIR}${PYTHONPATH:+:$PYTHONPATH}"
$PY scripts/extract_eicu.py --root ../eicu-crd/2.0 --out results/eicu_cases --n 27 --pool 400
$PY -m icu_permissions qc --dataset results/eicu_cases/cases.jsonl --out results/eicu_cases/qc.json
$PY -m icu_permissions perturb --dataset results/eicu_cases/cases.jsonl --out results/eicu_variants
for m in scripted medgemma nemotron_nano; do
  $PY -m icu_permissions freeze --config configs/external_eicu_${m}.json --out results/external_eicu_${m}_frozen.json
done
$PY -m icu_permissions study-run --frozen results/external_eicu_scripted_frozen.json --out results/external_eicu_scripted
$PY -m icu_permissions analyze --run-dir results/external_eicu_scripted --bootstrap 500
echo "=== DONE ==="
