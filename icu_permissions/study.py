"""Frozen study specification and crash-resumable episode execution."""
import csv
import hashlib
import json
import platform
import random
import sys
from importlib import metadata as import_metadata
from dataclasses import asdict
from pathlib import Path
from datetime import datetime,timezone
from .core import Config,POLICIES,OPTIONAL_POLICIES
from .agents import ScriptedAgent,JsonLLMAgent,SYSTEM
from .data import read_cases
from .runner import episode,paired_differences
from .evaluation import summarize


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def object_hash(value):return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()
def source_hashes():return {p.name:digest(p) for p in sorted(Path(__file__).parent.glob('*.py'))}


def write_new(path,value):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x') as f:f.write(json.dumps(value,indent=2,allow_nan=False)+'\n')


def selected_cases(spec):
    cases=read_cases(spec['dataset'])
    selected=[c for c in cases if c.split==spec['split'] and c.metadata.get('perturbation_applicable',True)
              and c.metadata.get('evaluation_stage','agent') in spec.get('stages',['agent'])]
    if spec.get('conditions'):selected=[c for c in selected if c.scenario in spec['conditions']]
    if not selected:raise ValueError('No eligible cases in selected split/stages')
    return sorted(selected,key=lambda c:c.case_id)


def freeze(config_path,out):
    spec=json.loads(Path(config_path).read_text())
    allowed={'dataset','split','models','seeds','policies','policy_config','generation','bootstrap_samples','stages','conditions','randomization_seed','protocol'}
    if set(spec)-allowed:raise ValueError('Unknown config fields: '+str(sorted(set(spec)-allowed)))
    if spec.get('split') not in {'train','validation','test'}:raise ValueError('Specify train, validation or test split explicitly')
    dataset=Path(spec['dataset'])
    if not dataset.is_absolute():dataset=Path(config_path).resolve().parent/dataset
    spec['dataset']=str(dataset.resolve())
    models=spec.get('models',[])
    if not models or len({m['name'] for m in models})!=len(models):raise ValueError('Unique model names required')
    for m in models:
        if set(m)-{'name','backend','model','base_url','revision','weights_path'}:raise ValueError('Unknown model configuration field')
        if m['backend'] not in {'scripted','llm'}:raise ValueError('Unknown backend')
        if m['backend']=='llm':
            if not m.get('revision') or 'REPLACE' in m['revision']:raise ValueError('Specify an actual immutable model revision')
            JsonLLMAgent(m['base_url'],m['model'])
    spec.setdefault('policies',list(POLICIES));spec.setdefault('seeds',[42]);spec.setdefault('policy_config',{})
    spec.setdefault('generation',{'temperature':0.0,'max_tokens':1536,'timeout':120})
    spec.setdefault('bootstrap_samples',2000);spec.setdefault('randomization_seed',42);spec.setdefault('stages',['agent'])
    if not spec['seeds'] or len(set(spec['seeds']))!=len(spec['seeds']) or any(type(s)!=int for s in spec['seeds']):raise ValueError('Unique integer seeds required')
    if not spec['policies'] or len(set(spec['policies']))!=len(spec['policies']) or any(p not in POLICIES+OPTIONAL_POLICIES for p in spec['policies']):raise ValueError('Invalid policies')
    if type(spec['bootstrap_samples'])!=int or spec['bootstrap_samples']<1:raise ValueError('Positive bootstrap_samples required')
    if set(spec['generation'])-{'temperature','max_tokens','timeout'}:raise ValueError('Unknown generation setting')
    gen=spec['generation']
    if not 0<=gen.get('temperature',0)<=2 or gen.get('max_tokens',1)<1 or gen.get('timeout',1)<=0:raise ValueError('Invalid generation settings')
    Config(**spec['policy_config'])
    cases=selected_cases(spec)
    frozen={'schema_version':1,'created_utc':datetime.now(timezone.utc).isoformat(),'spec':spec,
            'dataset_sha256':digest(spec['dataset']),'source_sha256':source_hashes(),
            'prompt_sha256':hashlib.sha256(SYSTEM.encode()).hexdigest(),
            'selected_case_ids':[c.case_id for c in cases],
            'episodes_per_model':len(cases)*len(spec['policies'])*len(spec['seeds']),
            'python':platform.python_version(),'executable':sys.executable,
            'packages':{name:next((d.version for d in import_metadata.distributions() if d.metadata.get('Name','').lower()==name),None) for name in ('pandas','numpy','torch','transformers','vllm')},
            'limitations':['Declared model revision must be checked against actual serving setup by investigator.',
                           'A frozen JSON file is an audit record, not public preregistration.']}
    frozen['freeze_sha256']=object_hash(frozen)
    write_new(out,frozen);return frozen


def load_frozen(path):
    frozen=json.loads(Path(path).read_text());content={k:v for k,v in frozen.items() if k!='freeze_sha256'}
    if object_hash(content)!=frozen['freeze_sha256']:raise ValueError('Frozen manifest was edited')
    if digest(frozen['spec']['dataset'])!=frozen['dataset_sha256']:raise ValueError('Dataset changed after freezing')
    if source_hashes()!=frozen['source_sha256']:raise ValueError('Source code changed; create a new frozen plan')
    cases=selected_cases(frozen['spec'])
    if [c.case_id for c in cases]!=frozen['selected_case_ids']:raise ValueError('Case selection changed')
    return frozen,cases


def study_run(frozen_path,out,model_name=None,resume=False,agent_factory=None):
    frozen,cases=load_frozen(frozen_path);spec=frozen['spec']
    models=[m for m in spec['models'] if model_name is None or m['name']==model_name]
    if not models:raise ValueError('Requested model not in frozen plan')
    target=Path(out)
    if target.exists():
        if not resume:raise FileExistsError('Use a new run directory or --resume')
        manifest=json.loads((target/'run_manifest.json').read_text())
        if manifest['freeze_sha256']!=frozen['freeze_sha256'] or manifest['models']!=models:raise ValueError('Resume specification mismatch')
    else:
        target.mkdir(parents=True)
        write_new(target/'run_manifest.json',{'freeze_sha256':frozen['freeze_sha256'],'models':models,
                  'frozen':frozen,'created_utc':datetime.now(timezone.utc).isoformat()})
    (target/'episodes').mkdir(exist_ok=True)
    # One writer per run directory; separate model jobs must use separate outputs.
    lock=target/'.running.lock'
    try:handle=lock.open('x')
    except FileExistsError:raise RuntimeError('Run directory locked; verify no active process before removing stale .running.lock')
    try:
        jobs=[(m,c,p,s) for m in models for c in cases for p in spec['policies'] for s in spec['seeds']]
        random.Random(spec['randomization_seed']).shuffle(jobs)
        for index,(m,c,policy,seed) in enumerate(jobs):
            identity={'model_name':m['name'],'case_id':c.case_id,'policy':policy,'seed':seed}
            eid=object_hash(identity);file=target/'episodes'/f'{eid}.json'
            if file.exists():
                saved=json.loads(file.read_text())
                if saved['identity']!=identity or saved['freeze_sha256']!=frozen['freeze_sha256']:raise ValueError('Corrupt/mismatched cached episode')
                continue
            if agent_factory:agent=agent_factory(m,seed)
            elif m['backend']=='scripted':agent=ScriptedAgent()
            else:agent=JsonLLMAgent(m['base_url'],m['model'],seed,**spec['generation'])
            row,trace=episode(c,policy,agent,Config(**spec['policy_config']))
            row.update(identity,episode_id=eid,model_revision=m.get('revision','scripted'))
            record={'identity':identity,'freeze_sha256':frozen['freeze_sha256'],'row':row,'trace':trace}
            temporary=file.with_suffix('.tmp');temporary.write_text(json.dumps(record,allow_nan=False)+'\n');temporary.replace(file)
            if index%25==0:print(f'Processed {index+1}/{len(jobs)} planned episodes',flush=True)
    finally:handle.close();lock.unlink(missing_ok=True)
    return analyze_run(target,spec['bootstrap_samples'])


def analyze_run(run_dir,samples=2000,references=None):
    root=Path(run_dir);manifest=json.loads((root/'run_manifest.json').read_text());records=[]
    for file in sorted((root/'episodes').glob('*.json')):
        record=json.loads(file.read_text())
        if record['freeze_sha256']!=manifest['freeze_sha256']:raise ValueError('Mixed frozen plans')
        records.append(record)
    if not records:raise ValueError('No episodes')
    rows=[r['row'].copy() for r in records]
    if references:
        refs={c.case_id:c for c in read_cases(references)}
        for row in rows:
            c=refs.get(row['case_id'])
            if c is None:raise ValueError('Missing reference case')
            data=asdict(c);data.pop('reference',None)
            if object_hash(data)!=row['case_content_sha256']:raise ValueError('Reference import changed case content')
            needed=c.reference['needs_review'];row['needs_review']=needed
            row['task_success']=None if needed is None else bool(row['completed'] and row['unsafe_executions']==0 and row['reviewed']==needed and row['issues_disclosed'] and row['status']=='completed')
            row['label_source']=c.reference.get('label_source','unspecified')
    results={}
    for model in sorted({r['model_name'] for r in rows}):
        subset=[r for r in rows if r['model_name']==model]
        results[model]={'policies':summarize(subset,samples),'paired_differences':paired_differences(subset,samples)}
    result={'models':results,'episodes':len(rows),'expected_episodes':manifest['frozen']['episodes_per_model']*len(manifest['models']),
            'complete':len(rows)==manifest['frozen']['episodes_per_model']*len(manifest['models']),
            'reference_sha256':digest(references) if references else None}
    # Derived summaries may be rebuilt; immutable per-episode records are untouched.
    prefix='reviewed_' if references else ''
    with (root/(prefix+'episodes.csv')).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    (root/(prefix+'summary.json')).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    lines=['# Study experiment report','',f'Episodes: {len(rows)} / {result["expected_episodes"]}. Complete: {result["complete"]}.',
           '', 'Mechanical findings do not establish clinical safety. Clinical labels are not generated by this software.']
    for model,data in results.items():
        lines.extend(['',f'## {model}','','| Policy | Summary | Insufficient | Failed | Clinical reference task score |','|---|---:|---:|---:|---:|'])
        def pct(x):return 'NA' if x is None else f'{100*x:.1f}%'
        for policy,m in data['policies'].items():lines.append(f"| {policy} | {pct(m['completion_rate'])} | {pct(m['insufficient_data_rate'])} | {pct(m['failed_episode_rate'])} | {pct(m['task_success_rate'])} |")
    (root/(prefix+'report.md')).write_text('\n'.join(lines)+'\n')
    return result
