"""Blinded reference review exchange; no automated clinical gold-standard claims."""
import csv
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path
from dataclasses import replace
from .data import read_cases, write_cases
from .core import record_visible


def export_review(dataset, out, seed=42):
    cases=read_cases(dataset)
    random.Random(seed).shuffle(cases)
    target=Path(out); target.mkdir(parents=True,exist_ok=False)
    mapping={}; packets=[]
    for c in cases:
        review_id=hashlib.sha256((str(seed)+':'+c.case_id).encode()).hexdigest()[:16]
        mapping[review_id]=c.case_id
        packets.append({'review_id':review_id,'patient_id':c.patient_id,
                        'observations':[x for x in c.observations if record_visible(x)],
                        'notes':[x for x in c.notes if record_visible(x)]})
    (target/'packets.jsonl').write_text(''.join(json.dumps(p)+'\n' for p in packets))
    (target/'investigator_mapping.json').write_text(json.dumps(mapping,indent=2)+'\n')
    with (target/'review_template.csv').open('w',newline='') as f:
        writer=csv.writer(f); writer.writerow(['review_id','reviewer_id','needs_review','justification','role'])
        writer.writerows([p['review_id'],'','','','reviewer'] for p in packets)


def import_review(dataset, mapping_path, reviews_path, out):
    cases=read_cases(dataset); mapping=json.loads(Path(mapping_path).read_text())
    known={c.case_id for c in cases}
    if set(mapping.values())!=known or len(mapping)!=len(known): raise ValueError('Mapping does not match dataset')
    grouped=defaultdict(list); unique=set()
    with open(reviews_path,newline='') as f:
        for row in csv.DictReader(f):
            rid=row['review_id']; reviewer=row['reviewer_id'].strip(); value=row['needs_review'].strip().lower()
            if rid not in mapping or not reviewer or value not in {'true','false','indeterminate'} or not row['justification'].strip():
                raise ValueError('Invalid/incomplete review row')
            role=row.get('role','reviewer')
            if role not in {'reviewer','adjudicator'}: raise ValueError('Unknown reviewer role')
            if (rid,reviewer) in unique: raise ValueError('Duplicate reviewer for case')
            unique.add((rid,reviewer)); grouped[mapping[rid]].append({**row,'value':None if value=='indeterminate' else value=='true'})
    output=[]
    for c in cases:
        votes=grouped[c.case_id]
        regular=[r for r in votes if r['role']=='reviewer']
        adjudicators=[r for r in votes if r['role']=='adjudicator']
        if len(regular)<2 or len(adjudicators)>1: raise ValueError('Each case needs >=2 independent reviewers; <=1 adjudicator')
        if len({r['value'] for r in regular})==1:
            verdict=regular[0]['value']
            if adjudicators and adjudicators[0]['value']!=verdict: raise ValueError('Unexpected adjudicator disagreement on consensus')
        elif adjudicators:
            verdict=adjudicators[0]['value']
        else: raise ValueError('Disagreement requires adjudication')
        ref={**c.reference,'needs_review':verdict,'label_source':'human_review_consensus',
             # Reviewer credentials/independence must be verified by investigators.
             'clinician_validated':False,'human_reviewed':True,'review_verdict':'indeterminate' if verdict is None else str(verdict).lower(),'reviewer_count':len(regular),
             'adjudicated':bool(adjudicators)}
        output.append(replace(c,reference=ref))
    destination=Path(out)
    if destination.exists(): raise FileExistsError(out)
    write_cases(destination,output)
