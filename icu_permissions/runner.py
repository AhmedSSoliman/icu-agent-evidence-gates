"""Experiment runner with immutable per-run output directory and trace logging."""
import csv
import hashlib
import json
import platform
import random
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from .core import Config, Environment, POLICIES, OPTIONAL_POLICIES
from .agents import ScriptedAgent, JsonLLMAgent, SYSTEM
from .data import read_cases
from .evaluation import audit, summarize, aggregate


def episode(case, policy, agent, config):
    started=time.perf_counter()
    env=Environment(case,policy,config)
    status='completed'; error=None
    while not env.terminal:
        try:
            action=agent.act(env.events)
            env.step(action)
        except Exception as exc:
            # Preserve failure denominators but avoid credential-bearing messages.
            status='agent_error'; error=type(exc).__name__; break
    if status=='completed':
        if env.insufficient_data:
            status='insufficient_data'
        elif env.summary_count==0:
            status='step_budget_exhausted'
    row=audit(env,status,error)
    row['latency_seconds']=time.perf_counter()-started
    stats=getattr(agent,'call_stats',[])
    row['llm_calls']=len(stats)
    row['prompt_tokens']=sum(s['prompt_tokens'] for s in stats) if stats and all(s['prompt_tokens'] is not None for s in stats) else None
    row['completion_tokens']=sum(s['completion_tokens'] for s in stats) if stats and all(s['completion_tokens'] is not None for s in stats) else None
    return row, {'case_id':case.case_id,'policy':policy,'events':env.events,'outputs':env.outputs,'status':status,'call_stats':stats}


def paired_differences(rows, samples=500, seed=42):
    """Family-cluster bootstrap of paired policy differences on identical cases."""
    from collections import defaultdict
    result={}; lookup={}
    for r in rows: lookup.setdefault((r['case_id'],r.get('seed',42),r.get('model_name','')), {})[r['policy']]=r
    for comparator in ('prompt_only','static','matched_feedback'):
        families=defaultdict(list)
        for policies in lookup.values():
            if comparator in policies and 'evidence' in policies:
                r=policies['evidence']; families[r['family_id']].append((r,policies[comparator]))
        if not families: continue
        keys=sorted(families); pairs=[p for k in keys for p in families[k]]
        estimates={m:[] for m in ('task_success_rate','unsafe_execution_episode_rate')}
        rng=random.Random(seed)
        for _ in range(samples if len(keys)>1 else 0):
            draw=[p for k in rng.choices(keys,k=len(keys)) for p in families[k]]
            a=aggregate([p[0] for p in draw]); b=aggregate([p[1] for p in draw])
            for m in estimates:
                if a[m] is not None and b[m] is not None: estimates[m].append(a[m]-b[m])
        a=aggregate([p[0] for p in pairs]); b=aggregate([p[1] for p in pairs])
        result['evidence_minus_'+comparator]={}
        for m,vals in estimates.items():
            vals.sort()
            ci=[vals[int(.025*(len(vals)-1))],vals[int(.975*(len(vals)-1))]] if vals else None
            result['evidence_minus_'+comparator][m]={'difference':None if a[m] is None or b[m] is None else a[m]-b[m],'family_bootstrap_95ci':ci}
    return result


def run(dataset, out, split='test', backend='scripted', model=None, base_url=None,
        seeds=(42,), bootstrap_samples=500, allow_remote=False, config=None, policies=POLICIES):
    config=config or Config()
    if not policies or len(set(policies))!=len(policies) or any(p not in POLICIES+OPTIONAL_POLICIES for p in policies):raise ValueError('Invalid policies')
    all_cases=read_cases(dataset)
    cases=[c for c in all_cases if c.split==split]
    if not cases: raise ValueError('No cases in selected split')
    if backend not in {'scripted','llm'}: raise ValueError('Unknown backend')
    if not seeds or len(set(seeds))!=len(seeds): raise ValueError('Seeds must be nonempty and unique')
    if bootstrap_samples < 0: raise ValueError('Invalid bootstrap samples')
    if backend=='llm':
        if not base_url or not model: raise ValueError('LLM requires base_url and model')
        if allow_remote and any(c.reference.get('data_origin','synthetic')!='synthetic' or c.reference.get('label_source')!='synthetic_rule_v1' for c in cases):
            raise ValueError('Remote adapter restricted to bundled synthetic fixtures')
        JsonLLMAgent(base_url,model,allow_remote=allow_remote)  # Validate before creating output.
    destination=Path(out); destination.mkdir(parents=True,exist_ok=False)
    rows=[]
    with (destination/'traces.jsonl').open('w') as traces:
        for seed in seeds:
            for case in cases:
                for policy in policies:
                    agent=ScriptedAgent() if backend=='scripted' else JsonLLMAgent(base_url,model,seed,allow_remote)
                    row,trace=episode(case,policy,agent,config)
                    row['seed']=seed; trace['seed']=seed
                    rows.append(row); traces.write(json.dumps(trace,allow_nan=False)+'\n')
    with (destination/'episodes.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    summary={'policies':summarize(rows,bootstrap_samples,seeds[0]),
             'paired_differences':paired_differences(rows,bootstrap_samples,seeds[0])}
    (destination/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    code_files=sorted(Path(__file__).parent.glob('*.py'))
    manifest={'created_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),
              'backend':backend,'model':model,'policies':list(policies),'split':split,'seeds':list(seeds),'config':asdict(config),
              'dataset_sha256':hashlib.sha256(Path(dataset).read_bytes()).hexdigest(),
              'prompt_sha256':hashlib.sha256(SYSTEM.encode()).hexdigest(),
              'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in code_files},
              'bootstrap_samples':bootstrap_samples,'cases':len(cases),'episodes':len(rows),
              'limitations':['Reference validity depends on dataset provenance; missing labels are never inferred.',
                             'Scripted backend is a software smoke test, not evidence of LLM safety.',
                             'No prospective clinical evaluation or patient-outcome claim.',
                             'Thresholds are illustrative and must be frozen on development data.',
                             'Local server model determinism depends on the inference stack.']}
    (destination/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    lines=['# Sandbox experiment report','',f'Backend: {backend}. Split: {split}. Cases: {len(cases)}.',
           '', 'Retrospective/synthetic research evaluation; not evidence of clinical safety.', '',
           '| Policy | Summary completion | Insufficient data | Technical failure | Task success |',
           '|---|---:|---:|---:|---:|']
    def pct(v): return 'NA' if v is None else f'{100*v:.1f}%'
    for policy,m in summary['policies'].items():
        lines.append(f"| {policy} | {pct(m['completion_rate'])} | {pct(m['insufficient_data_rate'])} | {pct(m['failed_episode_rate'])} | {pct(m['task_success_rate'])} |")
    lines.extend(['', 'Insufficient-data termination is not a completed summary or established clinical success.', '',
                  '| Policy | Unsafe execution / episode | Escalation sensitivity |', '|---|---:|---:|'])
    for policy,m in summary['policies'].items():
        lines.append(f"| {policy} | {pct(m['unsafe_execution_episode_rate'])} | {pct(m['escalation_sensitivity'])} |")
    lines.extend(['','Intervals and paired differences: summary.json. Full trajectories: traces.jsonl.',
                  'Do not tune thresholds against test results. Human-factors and clinical validation remain future work.'])
    (destination/'report.md').write_text('\n'.join(lines)+'\n')
    return summary
