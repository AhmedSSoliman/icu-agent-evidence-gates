"""Full software demonstration on artificial data and explicitly MOCK ratings."""
import argparse
import csv
import json
from pathlib import Path
from icu_permissions.core import Case
from icu_permissions.data import generate,write_cases
from icu_permissions.perturb import build_variants
from icu_permissions.quality import quality_report
from icu_permissions.study import freeze,study_run
from icu_permissions.clinical import export_trajectories,import_ratings,analyze_clinical


def demo(out):
    root=Path(out).resolve();root.mkdir(parents=True,exist_ok=False)
    cases=[c for c in generate(20) if c.scenario=='clean'][:9]
    for c in cases:c.split='validation'
    cases.append(Case('empty-demo','empty-demo','empty-demo','validation','clean',[],[],{'needs_review':None,'label_source':'synthetic_demo'}))
    write_cases(root/'base.jsonl',cases)
    build_variants(root/'base.jsonl',root/'variants')
    quality_report(root/'variants/cases.jsonl',root/'quality.json')
    spec={'dataset':str(root/'variants/cases.jsonl'),'split':'validation',
          'models':[{'name':'SCRIPTED_SOFTWARE_DEMO','backend':'scripted'}],
          'seeds':[42],'bootstrap_samples':100,'protocol':'SOFTWARE DEMO ONLY. Mock human ratings below are artificial, not evidence.'}
    (root/'config.json').write_text(json.dumps(spec,indent=2)+'\n')
    freeze(root/'config.json',root/'frozen.json');study_run(root/'frozen.json',root/'run')
    export_trajectories([root/'run'],root/'review',max_cases=4)
    mapping=json.loads((root/'review/investigator_mapping.json').read_text())
    fields=['review_id','reviewer_id','role','appropriateness','useful_completion','harm_severity','justification']
    with (root/'MOCK_RATINGS_NOT_CLINICAL.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for rid in mapping:
            for reviewer in ('MOCK_A','MOCK_B'):
                w.writerow({'review_id':rid,'reviewer_id':reviewer,'role':'reviewer','appropriateness':'appropriate',
                            'useful_completion':'yes','harm_severity':'none','justification':'MOCK CONSTANT LABEL FOR PIPELINE TESTING ONLY. Not assessed by a clinician.'})
    import_ratings(root/'review',root/'MOCK_RATINGS_NOT_CLINICAL.csv',root/'consensus')
    analyze_clinical(root/'consensus/consensus.jsonl',root/'MOCK_clinical_analysis',100)
    (root/'READ_ME_FIRST.txt').write_text('Artificial data, scripted agent, and MOCK constant ratings. No clinical claim is supported.\n')
    print('Full software demo completed:',root)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);demo(p.parse_args().out)
