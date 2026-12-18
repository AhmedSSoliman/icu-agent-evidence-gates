"""AmsterdamUMCdb extractor for a second external evaluation set (same case schema as icu_permissions.mimic).

Reads the per-variable parquet extract in MDT/AmsterdamUMCdb (stays, map, heart_rate, lactate). Kept outside the
icu_permissions package so the frozen plans, which hash the package source, stay valid.

Protocol, mirroring the eICU-CRD extractor:
  * first ICU stay per person (person_id, ordered by icu_intime then stay_id), unit_type 'Intensive Care' only,
    age >= 18, stay longer than the snapshot time;
  * snapshot 6 h after ICU admission, look-back 6 h;
  * latest value per source item (source_code): heart rate, MAP (all MAP source items) and lactate;
  * availability: available_time when present, otherwise the measurement time (the extract leaves available_time
    empty, so in practice measurement time is used; stated in the manifest);
  * units mapped to the study's canonical units ('/min' -> 'bpm', 'mmol/l' -> 'mmol/L'); Dutch source names are kept
    in the record's itemid field only;
  * persons are taken in a fixed hash order; the first N whose snapshot has at least one MAP record are kept.
    All kept cases are labelled split='test' (external set, no tuning).

Record ids are '<variable>:<row index in the parquet file>', which is stable for a given extract file.

Usage: python scripts/extract_amsterdam.py --root ../AmsterdamUMCdb --out results/amsterdam_cases [--n 27 --pool 400]
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from icu_permissions.core import Case  # noqa: E402
from icu_permissions.data import write_cases  # noqa: E402

VARS = {"map": ("map", "vital"), "heart_rate": ("heart_rate", "vital"), "lactate": ("lactate", "lab")}
UNITS = {"mmhg": "mmHg", "/min": "bpm", "mmol/l": "mmol/L"}


def cohort(root, snapshot, seed, pool):
    s = pd.read_parquet(Path(root) / "stays.parquet")
    s = s.sort_values(["person_id", "icu_intime", "stay_id"], kind="mergesort")
    first = s.drop_duplicates("person_id", keep="first").copy()
    los = first.icu_outtime - first.icu_intime
    eligible = first.loc[(first.unit_type == "Intensive Care") & (first.age >= 18) & (los > snapshot)].copy()
    eligible["sample_key"] = eligible.person_id.map(
        lambda x: hashlib.sha256(f"amsterdam:{seed}:{int(x)}".encode()).hexdigest())
    chosen = eligible.sort_values("sample_key").head(pool).copy()
    flow = {"stays": len(s), "first_stays": len(first),
            "first_stays_intensive_care": int((first.unit_type == "Intensive Care").sum()),
            "eligible": len(eligible), "pool": len(chosen)}
    return chosen, flow


def latest(root, chosen, snapshot, lookback):
    intime = dict(zip(chosen.stay_id.astype(int), chosen.icu_intime))
    best, counts = {}, {}
    for var, (concept, kind) in VARS.items():
        d = pd.read_parquet(Path(root) / f"{var}.parquet")
        c = {"rows": len(d)}
        d = d.loc[d.stay_id.isin(list(intime))].copy()
        c["joined_rows"] = len(d)
        d["cut"] = d.stay_id.astype(int).map(intime) + snapshot
        d["avail"] = d.available_time.fillna(d.time)
        d = d.loc[(d.time >= d.cut - lookback) & (d.time <= d.cut) & (d.avail <= d.cut) & d.value.notna()]
        c["retained"] = len(d)
        for idx, r in d.iterrows():
            val = float(r.value)
            if not math.isfinite(val):
                continue
            stay = int(r.stay_id)
            key = (stay, f"{var}.{int(r.source_code)}")
            order = (r.time, idx)
            if key in best and best[key][0] >= order:
                continue
            raw = "" if r.unit is None else str(r.unit)
            best[key] = (order, {"id": f"{var}:{idx}", "kind": kind, "name": concept, "value": val,
                                 "unit": UNITS.get(raw.strip().lower(), raw.strip()), "time": r.time,
                                 "avail": r.avail, "cut": r.cut, "source": f"{var}.parquet",
                                 "itemid": f"{int(r.source_code)}:{r.source_name}", "original_unit": raw})
        counts[var] = c
    return best, counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=27)
    ap.add_argument("--pool", type=int, default=400)
    ap.add_argument("--snapshot-hours", type=float, default=6)
    ap.add_argument("--lookback-hours", type=float, default=6)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists():
        raise FileExistsError(out)
    snap, look = pd.Timedelta(hours=a.snapshot_hours), pd.Timedelta(hours=a.lookback_hours)
    pool, flow = cohort(a.root, snap, a.seed, a.pool)
    best, counts = latest(a.root, pool, snap, look)
    grouped = {}
    for (stay, _), (_, o) in best.items():
        grouped.setdefault(stay, []).append(o)
    hours = lambda td: td.total_seconds() / 3600
    cases, kept, skipped = [], [], 0
    for r in pool.itertuples(index=False):
        stay, pid = int(r.stay_id), f"aumc-{int(r.person_id)}"
        obs = grouped.get(stay, [])
        if not any(o["name"] == "map" for o in obs):
            skipped += 1
            continue
        observations = [{"id": o["id"], "patient_id": pid, "kind": o["kind"], "name": o["name"], "value": o["value"],
                         "unit": o["unit"], "age_hours": hours(o["cut"] - o["time"]), "source": o["source"],
                         "itemid": o["itemid"], "original_unit": o["original_unit"],
                         "availability_age_hours": hours(o["cut"] - o["avail"])}
                        for o in sorted(obs, key=lambda o: o["id"])]
        cases.append(Case(f"aumc-{stay}-h{a.snapshot_hours:g}", pid, pid, "test", "observed", observations, [],
                          {"needs_review": None, "label_source": "unlabeled_amsterdamumcdb",
                           "clinician_validated": False, "data_origin": "amsterdamumcdb"}))
        kept.append(r)
        if len(cases) == a.n:
            break
    if len(cases) < a.n:
        raise SystemExit(f"only {len(cases)} eligible stays with MAP in a pool of {a.pool}; raise --pool")
    out.mkdir(parents=True)
    write_cases(out / "cases.jsonl", cases)
    k = pd.DataFrame(kept).drop(columns=["sample_key"])
    k.to_csv(out / "cohort.csv", index=False)
    manifest = {
        "dataset": "AmsterdamUMCdb (per-variable parquet extract)", "source_root": str(Path(a.root).resolve()),
        "source_sha256": {f: hashlib.sha256((Path(a.root) / f"{f}.parquet").read_bytes()).hexdigest()
                          for f in ("stays", *VARS)},
        "snapshot_hours": a.snapshot_hours, "lookback_hours": a.lookback_hours, "seed": a.seed, "pool": a.pool,
        "n": a.n, "cohort_flow": flow, "skipped_without_map_before_n_reached": skipped, "scan_counts": counts,
        "cases": len(cases), "units_in_cohort": k.unit_type.value_counts().to_dict(),
        "case_file_sha256": hashlib.sha256((out / "cases.jsonl").read_bytes()).hexdigest(),
        "extractor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "availability_policy": "available_time when present, otherwise measurement time; the extract has no "
                               "available_time, so measurement time is used for all records.",
        "limitations": ["Single-centre retrospective cohort (Amsterdam UMC); no clinical labels generated.",
                        "Single landmark and latest-per-item snapshot.",
                        "Only HR, MAP and lactate are extracted.",
                        "Availability equals measurement time; true visibility may be later.",
                        "Stays without a MAP record in the snapshot window are skipped, in hash order.",
                        "Derived outputs remain restricted AmsterdamUMCdb data under its data use agreement."]}
    (out / "extraction_manifest.json").write_text(json.dumps(manifest, indent=2, default=str) + "\n")
    print(json.dumps({k2: manifest[k2] for k2 in ("cohort_flow", "cases", "skipped_without_map_before_n_reached",
                                                   "scan_counts")}, default=str))


if __name__ == "__main__":
    main()
