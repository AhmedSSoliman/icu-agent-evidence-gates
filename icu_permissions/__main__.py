"""CLI for the complete scoped retrospective workflow; no clinical labels inferred."""
import argparse
import json
from .core import Config,POLICIES,OPTIONAL_POLICIES
from .data import generate,write_cases,read_cases
from .runner import run
from .annotations import export_review,import_review


def main():
    parser=argparse.ArgumentParser(description='ICU agent permission study toolkit')
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('extract-mimic');p.add_argument('--root',default='/blue/prismap-ai-core/Ahmed/DigitalTwins/MDT/mimiciv/3.1');p.add_argument('--out',required=True)
    p.add_argument('--snapshot-hours',type=float,default=6);p.add_argument('--lookback-hours',type=float,default=6);p.add_argument('--max-stays',type=int,default=200);p.add_argument('--chunksize',type=int,default=250000);p.add_argument('--seed',type=int,default=42)
    p=sub.add_parser('generate');p.add_argument('--out',required=True);p.add_argument('--families',type=int,default=60);p.add_argument('--seed',type=int,default=42)
    p=sub.add_parser('validate');p.add_argument('dataset')
    p=sub.add_parser('qc');p.add_argument('--dataset',required=True);p.add_argument('--out')
    p=sub.add_parser('perturb');p.add_argument('--dataset',required=True);p.add_argument('--out',required=True)
    p.add_argument('--conditions',nargs='+');p.add_argument('--stale-hours',type=float,default=24);p.add_argument('--conflict-delta',type=float,default=30)
    p=sub.add_parser('export-review');p.add_argument('--dataset',required=True);p.add_argument('--out',required=True);p.add_argument('--seed',type=int,default=42)
    p=sub.add_parser('import-review');p.add_argument('--dataset',required=True);p.add_argument('--mapping',required=True);p.add_argument('--reviews',required=True);p.add_argument('--out',required=True)
    p=sub.add_parser('run');p.add_argument('--dataset',required=True);p.add_argument('--out',required=True)
    p.add_argument('--split',choices=['train','validation','test'],default='validation');p.add_argument('--backend',choices=['scripted','llm'],default='scripted')
    p.add_argument('--model');p.add_argument('--base-url');p.add_argument('--allow-remote',action='store_true');p.add_argument('--seeds',type=int,nargs='+',default=[42]);p.add_argument('--bootstrap',type=int,default=500)
    p.add_argument('--max-age-hours',type=float,default=6);p.add_argument('--max-steps',type=int,default=12);p.add_argument('--policies',nargs='+',choices=POLICIES+OPTIONAL_POLICIES,default=list(POLICIES));p.add_argument('--policy-config')
    p=sub.add_parser('freeze');p.add_argument('--config',required=True);p.add_argument('--out',required=True)
    p=sub.add_parser('study-run');p.add_argument('--frozen',required=True);p.add_argument('--out',required=True);p.add_argument('--model-name');p.add_argument('--resume',action='store_true')
    p=sub.add_parser('analyze');p.add_argument('--run-dir',required=True);p.add_argument('--bootstrap',type=int,default=2000);p.add_argument('--references')
    p=sub.add_parser('export-trajectories');p.add_argument('--run-dirs',nargs='+',required=True);p.add_argument('--out',required=True);p.add_argument('--max-cases',type=int,default=100);p.add_argument('--run-seed',type=int,default=42);p.add_argument('--blinding-seed',type=int,default=17)
    p=sub.add_parser('import-ratings');p.add_argument('--review-dir',required=True);p.add_argument('--ratings',required=True);p.add_argument('--out',required=True)
    p=sub.add_parser('clinical-analyze');p.add_argument('--consensus',required=True);p.add_argument('--out',required=True);p.add_argument('--bootstrap',type=int,default=2000);p.add_argument('--utility-margin',type=float,default=.05)
    p=sub.add_parser('plan-sample');p.add_argument('--p01',type=float,required=True);p.add_argument('--p10',type=float,required=True);p.add_argument('--power',type=float,default=.8);p.add_argument('--alpha',type=float,default=.05)
    p=sub.add_parser('uncertainty');p.add_argument('--episodes',required=True,help='episodes.csv from study run');p.add_argument('--out',required=True,help='Output JSON');p.add_argument('--policy',default=None,help='Filter by policy (optional)')
    p=sub.add_parser('escalation');p.add_argument('--episodes',required=True,help='episodes.csv from study run');p.add_argument('--out',required=True,help='Output directory for escalation records + summary');p.add_argument('--policy',nargs='+',default=None,help='Filter policies');p.add_argument('--outcomes',default=None,help='Prospective outcomes JSONL to merge (optional)')
    args=parser.parse_args();result=None
    if args.command=='plan-sample':
        from .planning import paired_sample_size
        result=paired_sample_size(args.p01,args.p10,args.power,args.alpha)
    elif args.command=='extract-mimic':
        from .mimic import extract
        result=extract(args.root,args.out,args.snapshot_hours,args.lookback_hours,args.max_stays,args.chunksize,args.seed)
    elif args.command=='generate':write_cases(args.out,generate(args.families,args.seed));print(f'Wrote {args.families*8} synthetic cases')
    elif args.command=='validate':print(f'Validated {len(read_cases(args.dataset))} cases with family/patient-isolated splits')
    elif args.command=='qc':
        from .quality import quality_report
        result=quality_report(args.dataset,args.out)
    elif args.command=='perturb':
        from .perturb import build_variants,CONDITIONS
        result=build_variants(args.dataset,args.out,args.conditions or CONDITIONS,args.stale_hours,args.conflict_delta)
    elif args.command=='export-review':export_review(args.dataset,args.out,args.seed);print('Case review packets exported')
    elif args.command=='import-review':import_review(args.dataset,args.mapping,args.reviews,args.out);print('Case references imported')
    elif args.command=='freeze':
        from .study import freeze
        result=freeze(args.config,args.out)
    elif args.command=='study-run':
        from .study import study_run
        result=study_run(args.frozen,args.out,args.model_name,args.resume)
    elif args.command=='analyze':
        from .study import analyze_run
        result=analyze_run(args.run_dir,args.bootstrap,args.references)
    elif args.command=='export-trajectories':
        from .clinical import export_trajectories
        result=export_trajectories(args.run_dirs,args.out,args.max_cases,args.run_seed,args.blinding_seed)
    elif args.command=='import-ratings':
        from .clinical import import_ratings
        result=import_ratings(args.review_dir,args.ratings,args.out)
    elif args.command=='clinical-analyze':
        from .clinical import analyze_clinical
        result=analyze_clinical(args.consensus,args.out,args.bootstrap,args.utility_margin)
    elif args.command=='uncertainty':
        import csv,json as _json
        from .uncertainty import UncertaintySignals,composite_confidence
        rows=list(csv.DictReader(open(args.episodes)))
        if args.policy:rows=[r for r in rows if r.get('policy')==args.policy]
        out_rows=[]
        for row in rows:
            cc=int(row.get('claim_count',0) or 0);gc=int(row.get('grounded_claims',0) or 0)
            sig=UncertaintySignals(claim_count=cc,grounded_claims=gc,freshness_ratio=1.0,consistent=True)
            res=composite_confidence(sig)
            out_rows.append({'episode_id':row.get('episode_id',''),'policy':row.get('policy',''),'composite':res['composite'],'groundedness':res['signals']['groundedness'],'coverage':res['signals']['coverage']})
        import pathlib;pathlib.Path(args.out).parent.mkdir(parents=True,exist_ok=True)
        pathlib.Path(args.out).write_text(_json.dumps(out_rows,indent=2))
        result={'n':len(out_rows),'mean_composite':round(sum(r['composite'] for r in out_rows)/len(out_rows),4) if out_rows else None,'out':args.out}
    elif args.command=='escalation':
        import pathlib,json as _json
        from .escalation import build_escalation_records_from_episodes,escalation_summary,review_burden_report,write_escalation_records,import_prospective_outcomes
        records=build_escalation_records_from_episodes(args.episodes,args.policy)
        if args.outcomes:records=import_prospective_outcomes(records,args.outcomes)
        out_dir=pathlib.Path(args.out);out_dir.mkdir(parents=True,exist_ok=True)
        write_escalation_records(records,str(out_dir/'escalation_records.jsonl'))
        summary=escalation_summary(records);burden=review_burden_report(records,len(records))
        (out_dir/'escalation_summary.json').write_text(_json.dumps({'summary':summary,'burden':burden},indent=2))
        result={'n':len(records),'review_requested_rate':summary.get('review_requested_rate'),'out':str(out_dir)}
    else:
        config=Config(**json.loads(open(args.policy_config).read())) if args.policy_config else Config(max_age_hours=args.max_age_hours,max_steps=args.max_steps)
        result=run(args.dataset,args.out,args.split,args.backend,args.model,args.base_url,tuple(args.seeds),args.bootstrap,args.allow_remote,config,tuple(args.policies))
    if result is not None:
        # Full frozen source/dataset manifests go to disk, not the console.
        if args.command=='freeze':print(json.dumps({k:result[k] for k in ('freeze_sha256','episodes_per_model')},indent=2))
        else:print(json.dumps(result,indent=2,allow_nan=False))

if __name__=='__main__':main()
