#!/bin/bash
#SBATCH --job-name=icu_norm_aumc_medgemma
#SBATCH --account=prismap-ai-core
#SBATCH --qos=prismap-ai-core
#SBATCH --partition=hwgui
#SBATCH --cpus-per-task=8
#SBATCH --mem=24G
#SBATCH --gres=gpu:l4:1
#SBATCH --time=08:00:00
#SBATCH --output=logs/icu_norm_aumc_medgemma_%j.log

export PIP_CACHE_DIR="/blue/prismap-ai-core/Ahmed/.cache/pip"
export HF_HUB_CACHE="/blue/prismap-ai-core/Ahmed/.cache/huggingface"
set -euo pipefail

# ICU agent permissions validation run — MedGemma-4B-IT (bf16).
# Serves google/medgemma-4b-it via vLLM on loopback and runs the frozen
# four-arm validation plan with scripts/serve_and_run.py.
#
# Prerequisites:
#   1. stage_medgemma_bf16.sbatch must have completed successfully.
#   2. Update REVISION below to the actual git hash printed by the staging job.
#
# Submit from the repo root:
#   cd /blue/prismap-ai-core/Ahmed/DigitalTwins/MDT/icu-agent-permissions
#   sbatch slurm/model_medgemma_bf16.sbatch

cd "${SLURM_SUBMIT_DIR}"

REPO="${SLURM_SUBMIT_DIR}"
# Use an isolated venv for MedGemma (vLLM 0.34.0 + Gemma3 support).
# Isolated to avoid touching mdt_backbones_env (older vLLM pin).
VENV="${REPO}/envs/medgemma_vllm_env"
VENV_PY="${VENV}/bin/python"
export PYTHONPATH="${REPO}${PYTHONPATH:+:$PYTHONPATH}"

MODEL_NAME="medgemma_4b"
WEIGHTS="${REPO}/model_weights/MedGemma-4B-IT"
FROZEN="${REPO}/results/external_aumc_norm_medgemma_frozen.json"
RUN_OUT="${REPO}/results/external_aumc_norm_medgemma_s30"

# Keep HF fully offline during inference.
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export HF_HOME="${REPO}/model_weights/.hf_home"
export VLLM_CACHE_ROOT="${REPO}/model_weights/.vllm_cache"
mkdir -p "$HF_HOME" "$VLLM_CACHE_ROOT"

echo "=== Node / GPU ==="
hostname
nvidia-smi || { echo "No GPU visible"; exit 1; }

echo "=== Build isolated MedGemma venv (skipped if already exists) ==="
if [ ! -f "${VENV_PY}" ]; then
    echo "Creating isolated venv at ${VENV} (no system-site-packages) ..."
    /blue/prismap-ai-core/Ahmed/envs/mdt_backbones_env/bin/python -m venv "${VENV}"
    HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0 \
        "${VENV_PY}" -m pip install --no-input --upgrade pip
    HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0 \
        "${VENV_PY}" -m pip install --no-input \
        "vllm==0.34.0" \
        "nvidia-nccl-cu13"
    # Install the icu_permissions package into the isolated venv
    "${VENV_PY}" -m pip install --no-input -e "${REPO}"
fi
# Ensure torch finds its own bundled NCCL, not the system one
NCCL_LIB=$(find "${VENV}" -name "libnccl.so.2" 2>/dev/null | head -1)
if [ -n "${NCCL_LIB}" ]; then
    export LD_LIBRARY_PATH="$(dirname ${NCCL_LIB}):${LD_LIBRARY_PATH:-}"
    echo "Using NCCL: ${NCCL_LIB}"
fi
"${VENV_PY}" -c "import vllm; print('vllm', vllm.__version__)"
export PATH="$(dirname "${VENV_PY}"):$PATH"
which vllm

echo "=== Verify staged weights ==="
"${VENV_PY}" - <<'PY'
import json, pathlib

frozen = json.load(open("results/external_aumc_norm_medgemma_frozen.json"))
m = [x for x in frozen["spec"]["models"] if x["name"] == "medgemma_4b"][0]
wp = pathlib.Path(m["weights_path"])

assert wp.is_dir(), f"weights dir missing: {wp}"
assert (wp / "config.json").exists(), "config.json missing in weights dir"

cfg = json.load(open(wp / "config.json"))
print("weights ok:", wp)
print("model_type:", cfg.get("model_type"))
print("torch_dtype:", cfg.get("torch_dtype") or cfg.get("text_config", {}).get("torch_dtype"))
PY

echo "=== Launch vLLM + run frozen plan ==="
# MedGemma-4B-IT (Gemma3ForConditionalGeneration) — 34 hidden layers, bf16.
# L4 has 24 GB VRAM; 4B bf16 model fits with room to spare.
"${VENV_PY}" scripts/serve_and_run.py \
    --frozen "${FROZEN}" \
    --model-name "${MODEL_NAME}" \
    --out "${RUN_OUT}" \
    --max-model-len 8192 \
    --tensor-parallel-size 1 \
    --resume

echo "=== Analyze MedGemma results ==="
"${VENV_PY}" -m icu_permissions analyze \
    --run-dir "${RUN_OUT}" --bootstrap 2000 || \
"${VENV_PY}" -m icu_permissions analyze \
    --run-dir "${RUN_OUT}" --bootstrap 2000

echo "=== DONE: results in ${RUN_OUT} ==="
