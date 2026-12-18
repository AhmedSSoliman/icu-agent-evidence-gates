#!/bin/bash
#SBATCH --job-name=icu_sweep_r3
#SBATCH --account=prismap-ai-core
#SBATCH --qos=prismap-ai-core
#SBATCH --partition=hwgui
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=12:00:00
#SBATCH --output=icu_sweep_r3_%j.log
#SBATCH --exclude=c0602a-s25

export PIP_CACHE_DIR="/blue/prismap-ai-core/Ahmed/.cache/pip"
export HF_HUB_CACHE="/blue/prismap-ai-core/Ahmed/.cache/huggingface"
set -uo pipefail

# Rerun 3 failed sweep cells (s30_a24, s30_a24_noprov, s30_a24_nodisc)
# using freshly re-frozen plans (source hash updated after adding uncertainty.py
# and escalation.py). Also re-collates all 11 cells into sweep_collated.csv.

cd "${SLURM_SUBMIT_DIR}"
REPO="${SLURM_SUBMIT_DIR}"
export REPO          # export so Python heredoc can read os.environ["REPO"]
BACKBONES_PY="/blue/prismap-ai-core/Ahmed/envs/mdt_backbones_env/bin/python"
export PYTHONPATH="${REPO}${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export HF_HOME="${REPO}/model_weights/.hf_home"
export VLLM_CACHE_ROOT="${REPO}/model_weights/.vllm_cache"
mkdir -p "$HF_HOME" "$VLLM_CACHE_ROOT"

WEIGHTS="${REPO}/model_weights/Nemotron-3-Nano-4B"
PORT=8100
SERVER_LOG="${REPO}/results/sweep/vllm_server_r3_${SLURM_JOB_ID}.log"

echo "=== Node / GPU ==="
hostname; nvidia-smi | head -4

echo "=== Verifying vLLM _C extension (ABI check) ==="
# libtorch_cuda.so was updated 2026-11-17 14:01; vLLM _C.abi3.so may need reinstall.
# Test by actually importing the extension (requires libcuda.so.1 available on GPU node).
if ! "$BACKBONES_PY" -c "import vllm._C; print('vllm._C ok')" 2>/dev/null; then
    echo "vLLM _C broken — full reinstall from scratch"
    # Full reinstall: pulls a fresh wheel built against current torch
    "$BACKBONES_PY" -m pip install --quiet --force-reinstall --no-cache-dir vllm==0.11.2 2>&1 | tail -10
    "$BACKBONES_PY" -c "import vllm._C; print('vllm._C ok after reinstall')" || { echo "ERROR: vllm still broken"; exit 1; }
else
    echo "vLLM _C ok — no reinstall needed"
fi

echo "=== Starting vLLM on port $PORT ==="
"$BACKBONES_PY" -m vllm.entrypoints.openai.api_server \
    --model "$WEIGHTS" --dtype bfloat16 \
    --port $PORT --host 127.0.0.1 \
    --served-model-name nemotron-3-nano-4b \
    --max-model-len 8192 --gpu-memory-utilization 0.85 \
    > "$SERVER_LOG" 2>&1 &
VLLM_PID=$!

echo "Waiting for vLLM (PID $VLLM_PID)..."
for i in $(seq 1 60); do
    sleep 10
    if curl -sf "http://127.0.0.1:${PORT}/v1/models" > /dev/null 2>&1; then
        echo "vLLM ready after $((i*10))s"; break
    fi
    if ! kill -0 $VLLM_PID 2>/dev/null; then
        echo "ERROR: vLLM process died"; cat "$SERVER_LOG" | tail -20; exit 1
    fi
done

CELLS=("s30_a24" "s30_a24_noprov" "s30_a24_nodisc")
declare -A CELL_STATUS
PASSED=0; FAILED=0

for CELL in "${CELLS[@]}"; do
    echo; echo "=== Cell: $CELL ==="
    FROZEN="${REPO}/results/sweep/${CELL}_frozen.json"
    RUN_DIR="${REPO}/results/sweep/${CELL}_run"
    if [ ! -f "$FROZEN" ]; then
        echo "ERROR: frozen plan not found: $FROZEN"; CELL_STATUS[$CELL]="FAIL"; FAILED=$((FAILED+1)); continue
    fi
    CELL_PY="/tmp/sweep_cell_${CELL}.py"
    cat > "$CELL_PY" <<PYEOF
from icu_permissions.study import study_run
study_run('${FROZEN}','${RUN_DIR}','local_model_a',resume=True)
print('Cell ${CELL} done.')
PYEOF
    if "$BACKBONES_PY" "$CELL_PY"; then
        echo "Cell $CELL: PASS"; CELL_STATUS[$CELL]="PASS"; PASSED=$((PASSED+1))
    else
        echo "Cell $CELL: FAIL (see log above)"; CELL_STATUS[$CELL]="FAIL"; FAILED=$((FAILED+1))
    fi
    rm -f "$CELL_PY"
done

echo; echo "=== Stopping vLLM (PID $VLLM_PID) ==="
kill $VLLM_PID 2>/dev/null; wait $VLLM_PID 2>/dev/null || true

echo; echo "=== Rerun summary: $PASSED passed, $FAILED failed ==="
for CELL in "${CELLS[@]}"; do echo "  $CELL: ${CELL_STATUS[$CELL]:-unknown}"; done

# ── Re-collate all 11 cells ──────────────────────────────────────────────────
echo; echo "=== Collating all 11 cells ==="
"$BACKBONES_PY" - <<PY
import json, csv, os, sys
sys.path.insert(0, os.environ["REPO"])

cells = ["s12_a6","s12_a12","s12_a24","s20_a6","s20_a12","s20_a24",
         "s30_a6","s30_a12","s30_a24","s30_a24_noprov","s30_a24_nodisc"]
run_base = os.path.join(os.environ["REPO"], "results/sweep")

rows = []
for cell in cells:
    run = os.path.join(run_base, f"{cell}_run")
    summary_path = os.path.join(run, "summary.json")
    if not os.path.exists(summary_path):
        rows.append({"cell": cell, "note": "no_summary"}); continue
    s = json.load(open(summary_path))
    for model, mdata in s.get("models", {}).items():
        for policy, pdata in mdata.get("policies", {}).items():
            rows.append({
                "cell": cell, "model": model, "policy": policy,
                "completion_rate": round(pdata.get("completion_rate", 0) or 0, 4),
                "failed_rate":     round(pdata.get("failed_episode_rate", 0) or 0, 4),
                "unsafe_rate":     round(pdata.get("unsafe_execution_rate", 0) or 0, 4),
                "review_rate":     round(pdata.get("review_rate", 0) or 0, 4),
                "n_episodes":      pdata.get("n_episodes", ""),
            })

out = os.path.join(run_base, "sweep_collated.csv")
if rows:
    fields = ["cell","model","policy","completion_rate","failed_rate","unsafe_rate","review_rate","n_episodes","note"]
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    print(f"Collated CSV: {out}")

    # Print markdown summary
    ev = [r for r in rows if r.get("policy") == "evidence" and "note" not in r]
    mf = [r for r in rows if r.get("policy") == "matched_feedback" and "note" not in r]
    ev_map = {r["cell"]: r for r in ev}
    mf_map = {r["cell"]: r for r in mf}
    print()
    print("| cell | steps | age_h | evidence_completion | matched_completion | delta |")
    print("|---|---|---|---|---|---|")
    for cell in cells:
        parts = cell.split("_")
        steps = parts[0].replace("s","") if parts[0].startswith("s") else "?"
        age   = parts[1].replace("a","") if len(parts) > 1 and parts[1].startswith("a") else "?"
        ec = ev_map.get(cell, {}).get("completion_rate", "N/A")
        mc = mf_map.get(cell, {}).get("completion_rate", "N/A")
        delta = round(float(ec) - float(mc), 4) if ec != "N/A" and mc != "N/A" else "N/A"
        print(f"| {cell} | {steps} | {age} | {ec} | {mc} | {delta} |")
else:
    print("No rows to collate")
PY

echo; echo "=== RERUN DONE ==="
