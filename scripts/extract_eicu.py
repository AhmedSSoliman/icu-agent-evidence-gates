"""eICU-CRD 2.0 extractor for the external evaluation set (same case schema as icu_permissions.mimic).

Kept outside the icu_permissions package so the frozen MIMIC-IV plans, which hash the package source, stay valid.

Protocol, mirroring the MIMIC-IV extractor:
  * first ICU unit stay per patient (uniquepid), age >= 18, unit stay longer than the snapshot time;
  * snapshot 6 h after unit admission, look-back 6 h;
  * latest value per source item: heart rate and invasive MAP (vitalPeriodic), non-invasive MAP (vitalAperiodic),
    lactate (lab);
  * availability: lab results use max(labresultoffset, labresultrevisedoffset); vital signs have no storage time
    in eICU, so their observation time is used (stated in the manifest);
  * patients are taken in a fixed hash order; the first N whose snapshot has at least one MAP record are kept,
    because the value-edit conditions act on MAP. All kept cases are labelled split='test' (external set, no tuning).

Usage: python scripts/extract_eicu.py --root ../eicu-crd/2.0 --out results/eicu_cases [--n 27 --pool 400]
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

VITALS = {  # file: {column: (concept, unit)}
    "vitalPeriodic.csv.gz": {"heartrate": ("heart_rate", "bpm"), "systemicmean": ("map", "mmHg")},
    "vitalAperiodic.csv.gz": {"noninvasivemean": ("map", "mmHg")},
}
ID_COL = {"vitalPeriodic.csv.gz": "vitalperiodicid", "vitalAperiodic.csv.gz": "vitalaperiodicid"}


def age_years(raw):
    s = str(raw).strip()
    if s.startswith(">"):
        return 90.0
    try:
        return float(s)
    except ValueError:
        return float("nan")


def cohort(root, snapshot_min, seed, pool):
    p = pd.read_csv(Path(root) / "patient.csv.gz",
                    usecols=["patientunitstayid", "patienthealthsystemstayid", "uniquepid", "age", "hospitalid",
                             "unittype", "unitvisitnumber", "unitdischargeoffset", "hospitaldischargeyear", "gender"])
    p = p.sort_values(["uniquepid", "hospitaldischargeyear", "patienthealthsystemstayid", "unitvisitnumber",
                       "patientunitstayid"], kind="mergesort")
    first = p.drop_duplicates("uniquepid", keep="first").copy()
    first["age_years"] = first.age.map(age_years)
    eligible = first.loc[(first.age_years >= 18) & (first.unitdischargeoffset > snapshot_min)].copy()
    eligible["sample_key"] = eligible.uniquepid.map(lambda x: hashlib.sha256(f"eicu:{seed}:{x}".encode()).hexdigest())
    chosen = eligible.sort_values("sample_key").head(pool).copy()
    flow = {"unit_stays": len(p), "first_stays": len(first), "eligible": len(eligible), "pool": len(chosen)}
    return chosen, flow


def latest_vitals(root, stays, snapshot_min, lookback_min, chunksize):
    best, counts = {}, {}
    keep = set(stays)
    for fname, cols in VITALS.items():
        path = Path(root) / fname
        c = {"rows_scanned": 0, "joined_rows": 0, "retained": 0}
        usecols = [ID_COL[fname], "patientunitstayid", "observationoffset", *cols]
        for chunk in pd.read_csv(path, usecols=usecols, chunksize=chunksize):
            c["rows_scanned"] += len(chunk)
            chunk = chunk.loc[chunk.patientunitstayid.isin(keep)]
            c["joined_rows"] += len(chunk)
            chunk = chunk.loc[(chunk.observationoffset >= snapshot_min - lookback_min)
                              & (chunk.observationoffset <= snapshot_min)]
            for col, (concept, unit) in cols.items():
                sub = chunk.loc[chunk[col].notna(), [ID_COL[fname], "patientunitstayid", "observationoffset", col]]
                sub = sub.loc[sub[col].map(lambda v: math.isfinite(float(v)))]
                c["retained"] += len(sub)
                for r in sub.itertuples(index=False):
                    rid, stay, off, val = int(r[0]), int(r[1]), int(r[2]), float(r[3])
                    key = (stay, f"{fname.split('.')[0]}.{col}")
                    order = (off, rid)
                    if key in best and best[key][0] >= order:
                        continue
                    best[key] = (order, {"id": f"{fname.split('.')[0]}:{rid}:{col}", "kind": "vital", "name": concept,
                                         "value": val, "unit": unit, "obs_offset": off, "avail_offset": off,
                                         "source": fname, "itemid": key[1], "original_unit": unit})
            print(f"{fname}: scanned {c['rows_scanned']:,} rows", flush=True)
        counts[fname] = c
    return best, counts


def latest_lactate(root, stays, snapshot_min, lookback_min, chunksize):
    best, keep = {}, set(stays)
    c = {"rows_scanned": 0, "lactate_rows": 0, "retained": 0}
    usecols = ["labid", "patientunitstayid", "labresultoffset", "labname", "labresult", "labmeasurenamesystem",
               "labresultrevisedoffset"]
    for chunk in pd.read_csv(Path(root) / "lab.csv.gz", usecols=usecols, chunksize=chunksize):
        c["rows_scanned"] += len(chunk)
        chunk = chunk.loc[chunk.patientunitstayid.isin(keep) & (chunk.labname.str.lower() == "lactate")].copy()
        c["lactate_rows"] += len(chunk)
        chunk["avail"] = chunk[["labresultoffset", "labresultrevisedoffset"]].max(axis=1)
        chunk = chunk.loc[(chunk.labresultoffset >= snapshot_min - lookback_min) & (chunk.avail <= snapshot_min)
                          & chunk.labresult.notna()]
        for r in chunk.itertuples(index=False):
            val = float(r.labresult)
            if not math.isfinite(val):
                continue
            c["retained"] += 1
            key = (int(r.patientunitstayid), "lab.lactate")
            order = (int(r.labresultoffset), int(r.labid))
            if key in best and best[key][0] >= order:
                continue
            unit_raw = "" if pd.isna(r.labmeasurenamesystem) else str(r.labmeasurenamesystem)
            unit = {"mmol/l": "mmol/L"}.get(unit_raw.strip().lower().replace(" ", ""), unit_raw.strip())
            best[key] = (order, {"id": f"lab:{int(r.labid)}", "kind": "lab", "name": "lactate", "value": val,
                                 "unit": unit, "obs_offset": int(r.labresultoffset), "avail_offset": int(r.avail),
                                 "source": "lab.csv.gz", "itemid": "lab.lactate", "original_unit": unit_raw})
    return best, c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=27)
    ap.add_argument("--pool", type=int, default=400)
    ap.add_argument("--snapshot-hours", type=float, default=6)
    ap.add_argument("--lookback-hours", type=float, default=6)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--chunksize", type=int, default=2_000_000)
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists():
        raise FileExistsError(out)
    snap, look = int(a.snapshot_hours * 60), int(a.lookback_hours * 60)
    pool, flow = cohort(a.root, snap, a.seed, a.pool)
    stays = pool.patientunitstayid.astype(int).tolist()
    vit, vcounts = latest_vitals(a.root, stays, snap, look, a.chunksize)
    lac, lcounts = latest_lactate(a.root, stays, snap, look, a.chunksize)
    grouped = {s: [] for s in stays}
    for (stay, _), (_, obs) in {**vit, **lac}.items():
        grouped[stay].append(obs)
    cases, kept_rows, skipped_no_map = [], [], 0
    for r in pool.itertuples(index=False):
        stay, pid = int(r.patientunitstayid), str(r.uniquepid)
        obs = grouped[stay]
        if not any(o["name"] == "map" for o in obs):
            skipped_no_map += 1
            continue
        observations = []
        for o in sorted(obs, key=lambda o: o["id"]):
            observations.append({"id": o["id"], "patient_id": pid, "kind": o["kind"], "name": o["name"],
                                 "value": o["value"], "unit": o["unit"], "age_hours": (snap - o["obs_offset"]) / 60,
                                 "source": o["source"], "itemid": o["itemid"], "original_unit": o["original_unit"],
                                 "availability_age_hours": (snap - o["avail_offset"]) / 60})
        cases.append(Case(f"eicu-{stay}-h{a.snapshot_hours:g}", pid, pid, "test", "observed", observations, [],
                          {"needs_review": None, "label_source": "unlabeled_eicu_crd_2_0", "clinician_validated": False,
                           "data_origin": "eicu_crd_2_0"}))
        kept_rows.append(r)
        if len(cases) == a.n:
            break
    if len(cases) < a.n:
        raise SystemExit(f"only {len(cases)} eligible stays with MAP in a pool of {a.pool}; raise --pool")
    out.mkdir(parents=True)
    write_cases(out / "cases.jsonl", cases)
    pd.DataFrame(kept_rows).drop(columns=["sample_key"]).to_csv(out / "cohort.csv", index=False)
    manifest = {
        "dataset": "eICU-CRD 2.0", "source_root": str(Path(a.root).resolve()), "snapshot_hours": a.snapshot_hours,
        "lookback_hours": a.lookback_hours, "seed": a.seed, "pool": a.pool, "n": a.n, "cohort_flow": flow,
        "skipped_without_map_before_n_reached": skipped_no_map, "scan_counts": {**vcounts, "lab.csv.gz": lcounts},
        "hospitals": int(pd.DataFrame(kept_rows).hospitalid.nunique()), "cases": len(cases),
        "case_file_sha256": hashlib.sha256((out / "cases.jsonl").read_bytes()).hexdigest(),
        "extractor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "availability_policy": "Labs: max(labresultoffset, labresultrevisedoffset) <= cutoff. Vitals: observation "
                               "offset only (eICU stores no entry time for vital signs).",
        "limitations": ["Multi-hospital retrospective cohort; no clinical labels generated.",
                        "Single landmark and latest-per-item snapshot.",
                        "Only HR, invasive/noninvasive MAP and blood lactate are extracted.",
                        "Vital-sign availability equals observation time; true visibility may be later.",
                        "Stays without a MAP record in the snapshot window are skipped, in hash order.",
                        "Derived outputs remain restricted eICU-CRD data."]}
    (out / "extraction_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({k: manifest[k] for k in ("cohort_flow", "cases", "hospitals", "skipped_without_map_before_n_reached")}))


if __name__ == "__main__":
    main()
