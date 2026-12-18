#!/bin/bash
#SBATCH --job-name=stage_medgemma_bf16
#SBATCH --account=prismap-ai-core
#SBATCH --qos=prismap-ai-core
#SBATCH --partition=hpg-default
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=stage_medgemma_bf16_%j.log

export PIP_CACHE_DIR="/blue/prismap-ai-core/Ahmed/.cache/pip"
export HF_HUB_CACHE="/blue/prismap-ai-core/Ahmed/.cache/huggingface"
set -euo pipefail

# Download google/medgemma-4b-it (bf16) weights to a local directory so the
# subsequent validation job can run fully offline (HF_HUB_OFFLINE=1).
#
# Prerequisites:
#   1. Accept the MedGemma license at https://huggingface.co/google/medgemma-4b-it
#   2. Set HUGGING_FACE_HUB_TOKEN in your environment before submitting:
#        export HUGGING_FACE_HUB_TOKEN=hf_...
#        sbatch slurm/stage_medgemma_bf16.sbatch
#
# Submit from the repo root:
#   cd /blue/prismap-ai-core/Ahmed/DigitalTwins/MDT/icu-agent-permissions
#   export HUGGING_FACE_HUB_TOKEN=hf_...
#   sbatch slurm/stage_medgemma_bf16.sbatch

cd "${SLURM_SUBMIT_DIR}"

BACKBONES_PY="/blue/prismap-ai-core/Ahmed/envs/mdt_backbones_env/bin/python"
DEST="${SLURM_SUBMIT_DIR}/model_weights/MedGemma-4B-IT"
HF_REPO="google/medgemma-4b-it"

: "${HUGGING_FACE_HUB_TOKEN:?ERROR: HUGGING_FACE_HUB_TOKEN is not set. Export it before sbatch.}"

echo "=== Staging ${HF_REPO} → ${DEST} ==="
mkdir -p "${DEST}"

"${BACKBONES_PY}" - <<PY
import os, pathlib
from huggingface_hub import snapshot_download

dest = pathlib.Path("${DEST}")
repo = "${HF_REPO}"
token = os.environ["HUGGING_FACE_HUB_TOKEN"]

print(f"Downloading {repo} (bf16) ...")
local_dir = snapshot_download(
    repo_id=repo,
    local_dir=str(dest),
    token=token,
    ignore_patterns=["*.msgpack", "flax_model*", "tf_model*", "rust_model*"],
)
print(f"Done: {local_dir}")

# Print revision hash from the downloaded refs
import subprocess, sys
result = subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"],
                       capture_output=True, text=True)
if result.returncode == 0:
    print("revision:", result.stdout.strip())
else:
    # snapshot_download stores commit hash in refs/
    refs = list(dest.glob("refs/main"))
    if refs:
        print("revision:", refs[0].read_text().strip())
    else:
        cfg = dest / "config.json"
        print("config.json exists:", cfg.exists())
PY

echo "=== Verify config.json ==="
"${BACKBONES_PY}" -c "
import json, pathlib
cfg = json.load(open('${DEST}/config.json'))
print('model_type:', cfg.get('model_type'))
print('torch_dtype:', cfg.get('torch_dtype') or cfg.get('text_config',{}).get('torch_dtype'))
q = cfg.get('quantization_config')
print('quantization:', q.get('quant_method') if q else 'none (bf16 clean)')
"

echo "=== DONE: weights at ${DEST} ==="
echo "Next step: sbatch slurm/model_medgemma_bf16.sbatch"
