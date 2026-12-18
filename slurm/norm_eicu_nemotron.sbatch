#!/bin/bash
#SBATCH --job-name=icu_norm_eicu_nemotron
#SBATCH --account=prismap-ai-core
#SBATCH --qos=prismap-ai-core
#SBATCH --partition=hwgui
#SBATCH --cpus-per-task=8
#SBATCH --mem=24G
#SBATCH --gres=gpu:l4:1
#SBATCH --time=08:00:00
#SBATCH --output=logs/icu_norm_eicu_nemotron_%j.log

export PIP_CACHE_DIR="/blue/prismap-ai-core/Ahmed/.cache/pip"
export HF_HUB_CACHE="/blue/prismap-ai-core/Ahmed/.cache/huggingface"
set -euo pipefail

# ICU agent permissions validation run — Nemotron-3-Nano-4B (bf16, NVIDIA).
# UF-compliant model (NVIDIA, US-origin). Chinese-origin models prohibited at UF.
# Uses same isolated venv as MedGemma (vLLM 0.34.0).
#
# Submit from the repo root:
#   cd /blue/prismap-ai-core/Ahmed/DigitalTwins/MDT/icu-agent-permissions
#   sbatch slurm/model_nemotron_nano_bf16.sbatch

cd "${SLURM_SUBMIT_DIR}"

REPO="${SLURM_SUBMIT_DIR}"
VENV="${REPO}/envs/medgemma_vllm_env"
VENV_PY="${VENV}/bin/python"
export PYTHONPATH="${REPO}${PYTHONPATH:+:$PYTHONPATH}"

MODEL_NAME="nemotron_nano_4b"
WEIGHTS="${REPO}/model_weights/Nemotron-3-Nano-4B"
FROZEN="${REPO}/results/external_eicu_norm_nemotron_nano_frozen.json"
RUN_OUT="${REPO}/results/external_eicu_norm_nemotron_nano_s30"

export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export HF_HOME="${REPO}/model_weights/.hf_home"
export VLLM_CACHE_ROOT="${REPO}/model_weights/.vllm_cache"
mkdir -p "$HF_HOME" "$VLLM_CACHE_ROOT"

echo "=== Node / GPU ==="
hostname
nvidia-smi || { echo "No GPU visible"; exit 1; }

echo "=== Check isolated venv (build if missing) ==="
if [ ! -f "${VENV_PY}" ]; then
    echo "Creating isolated venv at ${VENV} (no system-site-packages) ..."
    /blue/prismap-ai-core/Ahmed/envs/mdt_backbones_env/bin/python -m venv "${VENV}"
    HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0 \
        "${VENV_PY}" -m pip install --no-input --upgrade pip
    HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0 \
        "${VENV_PY}" -m pip install --no-input \
        "vllm==0.34.0" \
        "nvidia-nccl-cu13"
    "${VENV_PY}" -m pip install --no-input -e "${REPO}"
fi

NCCL_LIB=$(find "${VENV}" -name "libnccl.so.2" 2>/dev/null | head -1)
if [ -n "${NCCL_LIB}" ]; then
    export LD_LIBRARY_PATH="$(dirname ${NCCL_LIB}):${LD_LIBRARY_PATH:-}"
    echo "Using NCCL: ${NCCL_LIB}"
fi
"${VENV_PY}" -c "import vllm; print('vllm', vllm.__version__)"
export PATH="$(dirname "${VENV_PY}"):$PATH"

echo "=== Verify staged weights ==="
"${VENV_PY}" - <<'PY'
import json, pathlib

frozen = json.load(open("results/external_eicu_norm_nemotron_nano_frozen.json"))
m = [x for x in frozen["spec"]["models"] if x["name"] == "nemotron_nano_4b"][0]
wp = pathlib.Path(m["weights_path"])

assert wp.is_dir(), f"weights dir missing: {wp}"
assert (wp / "config.json").exists(), "config.json missing in weights dir"
assert (wp / "model.safetensors").exists(), "model.safetensors missing"

cfg = json.load(open(wp / "config.json"))
print("weights ok:", wp)
print("model_type:", cfg.get("model_type"))
print("torch_dtype:", cfg.get("torch_dtype"))
size_gb = (wp / "model.safetensors").stat().st_size / 1e9
print(f"model.safetensors: {size_gb:.1f} GB")
PY

echo "=== Launch vLLM + run frozen plan ==="
# Nemotron-3-Nano-4B (NemotronHForCausalLM) — 42 hidden layers, bf16, 7.5 GB.
# L4 has 24 GB VRAM; model fits with room to spare.
# NemotronH uses Mamba-hybrid architecture; vLLM 0.34.0 supports it.
"${VENV_PY}" scripts/serve_and_run.py \
    --frozen "${FROZEN}" \
    --model-name "${MODEL_NAME}" \
    --out "${RUN_OUT}" \
    --max-model-len 8192 \
    --tensor-parallel-size 1 \
    --resume

echo "=== Analyze Nemotron-Nano results ==="
"${VENV_PY}" -m icu_permissions analyze \
    --run-dir "${RUN_OUT}" --bootstrap 2000 || \
"${VENV_PY}" -m icu_permissions analyze \
    --run-dir "${RUN_OUT}" --bootstrap 2000

echo "=== DONE: results in ${RUN_OUT} ==="
