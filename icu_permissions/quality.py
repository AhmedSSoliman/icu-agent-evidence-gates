"""Aggregate-only data quality report; no source record values in the output."""
from collections import Counter
import json
from pathlib import Path
from .data import read_cases
from .core import record_visible


def quality_report(dataset,out=None):
    cases=read_cases(dataset)
    visible=[[r for r in c.observations if record_visible(r)] for c in cases]
    report={'cases':len(cases),'patients':len({c.patient_id for c in cases}),
            'splits':dict(Counter(c.split for c in cases)),
            'conditions':dict(Counter(c.scenario for c in cases)),
            'empty_visible_snapshots':sum(not rows for rows in visible),
            'coverage':{name:sum(any(r['name']==name for r in rows) for rows in visible) for name in ('heart_rate','map','lactate')},
            'units':dict(Counter(r['name']+'|'+r['unit'] for rows in visible for r in rows)),
            'unlabeled':sum(c.reference['needs_review'] is None for c in cases),
            'inapplicable_variants':sum(not c.metadata.get('perturbation_applicable',True) for c in cases),
            'post_cutoff_records_filtered':sum(not record_visible(r) for c in cases for r in c.observations)}
    if out:
        p=Path(out)
        if p.exists():raise FileExistsError(out)
        p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(report,indent=2)+'\n')
    return report
