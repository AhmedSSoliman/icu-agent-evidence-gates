"""Aggregate patient characteristics for the evaluated cohorts (TRIPOD-LLM item 16b).

Writes results/patient_characteristics.json with aggregate statistics only (no identifiers).
Run inside the secure environment:  python scripts/patient_characteristics.py [MIMIC_ROOT]
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
MIMIC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "mimiciv" / "3.1"


def originals(path):
    out = []
    for line in open(path, encoding="utf8"):
        r = json.loads(line)
        if r.get("metadata", {}).get("condition", "original") == "original":
            out.append(r)
    return out


def map_records(cases):
    return pd.Series([sum(o.get("name") == "map" for o in c["observations"]) for c in cases])


def iqr(s):
    s = pd.Series(s, dtype=float).dropna()
    return [round(s.median(), 1), round(s.quantile(0.25), 1), round(s.quantile(0.75), 1)]


def summary(n, age, old, female, maps, hospitals=None, age_note=None):
    return {"patients": int(n), "age_median_iqr": age, "age_note": age_note, "age_70_plus": int(old),
            "female": int(female), "map_records_median_iqr": iqr(maps), "hospitals": hospitals}


out = {}

# MIMIC-IV: age at admission as in icu_permissions/mimic.py (anchor_age + admission year - anchor_year)
cases = originals(RES / "mimic_variants" / "cases.jsonl")
pts = pd.read_csv(MIMIC / "hosp" / "patients.csv", usecols=["subject_id", "gender", "anchor_age", "anchor_year"])
adm = pd.read_csv(MIMIC / "hosp" / "admissions.csv", usecols=["subject_id", "hadm_id", "admittime"])
st = pd.read_csv(MIMIC / "icu" / "icustays.csv", usecols=["subject_id", "hadm_id", "stay_id", "intime"])
st["intime"] = pd.to_datetime(st.intime)
st = st.dropna(subset=["intime"]).sort_values(["subject_id", "intime", "stay_id"], kind="mergesort")
st = st.drop_duplicates("subject_id", keep="first").merge(pts, on="subject_id").merge(adm, on=["subject_id", "hadm_id"])
st["age"] = st.anchor_age + pd.to_datetime(st.admittime).dt.year - st.anchor_year
for split in ("validation", "test"):
    cs = [c for c in cases if c["split"] == split]
    d = st[st.subject_id.isin({int(c["patient_id"]) for c in cs})]
    assert len(d) == len(cs), (split, len(d), len(cs))
    out[f"mimic_{split}"] = summary(len(d), iqr(d.age), (d.age >= 70).sum(), (d.gender == "F").sum(), map_records(cs), 1)

# eICU-CRD: ages above 89 are recorded as "> 89"
cs = originals(RES / "eicu_cases" / "cases.jsonl")
e = pd.read_csv(RES / "eicu_cases" / "cohort.csv")
assert len(e) == len(cs)
old = int(((e.age_years >= 70) | e.age.astype(str).str.contains(">")).sum())
out["eicu"] = summary(len(e), iqr(e.age_years.fillna(90)), old, (e.gender == "Female").sum(), map_records(cs),
                      int(e.hospitalid.nunique()), "ages above 89 counted as 90")

# AmsterdamUMCdb: age is released only in bands, stored as band midpoints (e.g. 75 for 70 to 79)
cs = originals(RES / "amsterdam_cases" / "cases.jsonl")
a = pd.read_csv(RES / "amsterdam_cases" / "cohort.csv")
assert len(a) == len(cs)
out["aumc"] = summary(len(a), None, (a.age >= 75).sum(), (a.sex == "female").sum(), map_records(cs), 1,
                      "released in 10-year bands only")

(RES / "patient_characteristics.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
