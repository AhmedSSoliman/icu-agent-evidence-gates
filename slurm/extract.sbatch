#!/bin/bash
#SBATCH --job-name=icu_extract
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --output=icu_extract_%j.log

export PIP_CACHE_DIR="/blue/prismap-ai-core/Ahmed/.cache/pip"
export HF_HUB_CACHE="/blue/prismap-ai-core/Ahmed/.cache/huggingface"
set -euo pipefail
# Submit with your actual --account and --qos. Activate your environment BEFORE sbatch.
cd "${SLURM_SUBMIT_DIR}"
: "${MIMIC_ROOT:=/blue/prismap-ai-core/Ahmed/DigitalTwins/MDT/mimiciv/3.1}"
: "${ICU_EXTRACT_OUT:=results/mimic_pilot}"
python -m icu_permissions extract-mimic --root "$MIMIC_ROOT" --out "$ICU_EXTRACT_OUT" --max-stays "${ICU_MAX_STAYS:-200}"
