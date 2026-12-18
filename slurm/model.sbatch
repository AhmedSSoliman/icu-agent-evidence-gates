#!/bin/bash
#SBATCH --job-name=icu_agent_llm
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --gres=gpu:1
#SBATCH --time=08:00:00
#SBATCH --output=icu_llm_%j.log

export PIP_CACHE_DIR="/blue/prismap-ai-core/Ahmed/.cache/pip"
export HF_HUB_CACHE="/blue/prismap-ai-core/Ahmed/.cache/huggingface"
set -euo pipefail
# Resource requests are starting examples, not verified requirements for your model.
# sbatch --account=YOUR_ACCOUNT --qos=YOUR_QOS slurm/model.sbatch
# Export ICU_FROZEN, ICU_MODEL_NAME and ICU_RUN_OUT before submitting.
cd "${SLURM_SUBMIT_DIR}"
: "${ICU_FROZEN:?Set path to frozen plan}"
: "${ICU_MODEL_NAME:?Set frozen model name}"
: "${ICU_RUN_OUT:?Set NEW run output directory}"
python scripts/serve_and_run.py --frozen "$ICU_FROZEN" --model-name "$ICU_MODEL_NAME" --out "$ICU_RUN_OUT" --resume
