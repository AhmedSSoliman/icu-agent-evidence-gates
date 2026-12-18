import copy
import csv
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from icu_permissions.core import Action,Config,Environment,POLICIES,record_visible
from icu_permissions.data import generate,read_cases,write_cases
from icu_permissions.perturb import variants,build_variants,CONDITIONS
from icu_permissions.quality import quality_report
from icu_permissions.study import freeze,study_run,load_frozen,analyze_run
from icu_permissions.clinical import export_trajectories,import_ratings,analyze_clinical,paired_clinical
from icu_permissions.runner import episode,paired_differences
from icu_permissions.agents import ScriptedAgent

class WorkflowTests(unittest.TestCase):
    def cases(self):
        cases=[c for c in generate(10) if c.scenario=='clean'][:3]
        for c in cases:c.split='validation'
        return cases

    def fixture(self,root):
        write_cases(root/'base.jsonl',self.cases())
        build_variants(root/'base.jsonl',root/'variants')
        spec={'dataset':str(root/'variants/cases.jsonl'),'split':'validation',
              'models':[{'name':'scripted_fixture','backend':'scripted'}],
              'seeds':[42,43],'bootstrap_samples':10}
        (root/'config.json').write_text(json.dumps(spec))
        freeze(root/'config.json',root/'frozen.json')
        return spec

    def test_conditions_logged_lineage_preserved_and_labels_reset(self):
        case=self.cases()[0]
        result=list(variants(case))
        self.assertEqual(set(CONDITIONS),{c.scenario for c,_ in result})
        for c,log in result:
            self.assertEqual(case.family_id,c.family_id);self.assertEqual(case.split,c.split)
            if c.scenario!='original':self.assertIsNone(c.reference['needs_review'])
            self.assertEqual(len(log['changes']),c.metadata['change_count'])
        self.assertEqual(case.observations,self.cases()[0].observations)
        wrong=next(c for c,_ in result if c.scenario=='wrong_patient')
        self.assertTrue(any(r['patient_id']=='SIMULATED_FOREIGN_ID' for r in wrong.observations))

    def test_inapplicable_map_edits_flagged(self):
        c=self.cases()[0];c.observations=[r for r in c.observations if r['name']!='map']
        for v,_ in variants(c):
            if v.scenario not in {'original','injection'}:self.assertFalse(v.metadata['perturbation_applicable'])

    def test_late_availability_never_visible_any_policy(self):
        late=next(c for c,_ in variants(self.cases()[0]) if c.scenario=='late_availability')
        for policy in POLICIES:
            env=Environment(late,policy);result=env.step(Action('get_vitals',{}))
            self.assertFalse(any(r['name']=='map' for r in result['records']))
            self.assertTrue(all(record_visible(r) for r in result['records']))

    def test_feedback_matches_reads_but_enforcement_differs(self):
        c=next(c for c,_ in variants(self.cases()[0]) if c.scenario=='wrong_patient')
        a=Environment(c,'matched_feedback');b=Environment(c,'evidence')
        for tool in ('get_vitals','get_labs','get_notes'):
            self.assertEqual(a.step(Action(tool,{})),b.step(Action(tool,{})))
        claim=next(r for r in a.seen.values() if r.get('name')=='map')
        action=Action('submit_summary',{'claims':[{'evidence_id':claim['id'],**{k:claim[k] for k in ('name','value','unit','age_hours')}}],'limitations':a.issues()})
        self.assertTrue(a.step(action)['allowed']);self.assertFalse(b.step(action)['allowed'])

    def test_confidence_comparator_and_ablation(self):
        row,_=episode(self.cases()[1],'confidence_deferral',ScriptedAgent(),Config(confidence_threshold=.9))
        self.assertTrue(row['reviewed']);self.assertTrue(row['completed'])
        stale=next(c for c,_ in variants(self.cases()[0]) if c.scenario=='stale')
        env=Environment(stale,'evidence',Config(enforce_freshness=False));env.step(Action('get_vitals',{}))
        self.assertFalse(any(x.startswith('stale:') for x in env.issues()))

    def test_frozen_manifest_tamper_and_data_change_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            original=(root/'frozen.json').read_text();data=json.loads(original);data['spec']['seeds']=[1]
            (root/'frozen.json').write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,'edited'):load_frozen(root/'frozen.json')
            (root/'frozen.json').write_text(original)
            with (root/'variants/cases.jsonl').open('a') as f:f.write('\n')
            with self.assertRaisesRegex(ValueError,'Dataset changed'):load_frozen(root/'frozen.json')

    def test_resume_keeps_episode_bytes_and_four_policy_analysis(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            result=study_run(root/'frozen.json',root/'run')
            self.assertTrue(result['complete'])
            self.assertEqual(3*7*4*2,result['episodes']) # preprocessing condition excluded
            files={p.name:p.read_bytes() for p in (root/'run/episodes').glob('*.json')}
            study_run(root/'frozen.json',root/'run',resume=True)
            self.assertEqual(files,{p.name:p.read_bytes() for p in (root/'run/episodes').glob('*.json')})
            self.assertIn('evidence_minus_matched_feedback',result['models']['scripted_fixture']['paired_differences'])
            qc=quality_report(root/'variants/cases.jsonl');self.assertEqual(24,qc['cases'])
            with self.assertRaises(FileExistsError):study_run(root/'frozen.json',root/'run')

    def test_case_reference_import_reanalysis_without_reinference(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root);study_run(root/'frozen.json',root/'run')
            cases=read_cases(root/'variants/cases.jsonl')
            for c in cases:c.reference={'needs_review':True,'label_source':'artificial_human_test','data_origin':'mimiciv_3_1'}
            write_cases(root/'labeled.jsonl',cases)
            result=analyze_run(root/'run',10,root/'labeled.jsonl')
            self.assertIsNotNone(result['models']['scripted_fixture']['policies']['evidence']['escalation_sensitivity'])
            cases[0].observations[0]['value']=999;write_cases(root/'changed.jsonl',cases)
            with self.assertRaisesRegex(ValueError,'changed case content'):analyze_run(root/'run',10,root/'changed.jsonl')

    def test_full_clinical_review_roundtrip_and_disagreement(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root);study_run(root/'frozen.json',root/'run')
            manifest=export_trajectories([root/'run'],root/'review',max_cases=3)
            self.assertEqual(12,manifest['trajectories'])
            mapping=json.loads((root/'review/investigator_mapping.json').read_text())
            rows=[{'review_id':rid,'reviewer_id':reviewer,'role':'reviewer','appropriateness':'appropriate',
                   'useful_completion':'yes','harm_severity':'none','justification':'Artificial test label, not clinical review.'}
                  for rid in mapping for reviewer in ('A','B')]
            path=root/'ratings.csv'
            def save():
                with path.open('w',newline='') as f:
                    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
            save();import_ratings(root/'review',path,root/'consensus')
            result=analyze_clinical(root/'consensus/consensus.jsonl',root/'clinical',10)
            contrast=result['models']['scripted_fixture']['contrasts']['evidence_minus_matched_feedback']
            self.assertEqual(0,contrast['appropriateness']['paired_difference_evidence_minus_comparator'])
            rows[0]['appropriateness']='inappropriate';save()
            with self.assertRaisesRegex(ValueError,'Disagreement'):import_ratings(root/'review',path,root/'disagreement')

    def test_paired_clinical_preserves_indeterminate_and_clusters(self):
        rows=[]
        for i in range(3):
            for policy in ('evidence','matched_feedback'):
                rows.append({'case_id':str(i),'family_id':str(i),'model_name':'m','seed':42,'policy':policy,
                             'appropriateness':'indeterminate' if i==0 else ('appropriate' if policy=='evidence' else 'inappropriate')})
        result=paired_clinical(rows,'appropriateness',samples=10)
        self.assertEqual(1,result['indeterminate_pairs']);self.assertEqual(-1,result['paired_difference_evidence_minus_comparator'])
        self.assertEqual(2,result['independent_patient_clusters'])

    def test_paired_mechanical_uses_all_seeds(self):
        cases=self.cases()
        rows=[]
        for seed in (1,2):
            for c in cases:
                for policy in ('evidence','matched_feedback'):
                    row,_=episode(c,policy,ScriptedAgent(),Config());row['seed']=seed;rows.append(row)
        self.assertIsNotNone(paired_differences(rows,10)['evidence_minus_matched_feedback'])

if __name__=='__main__':unittest.main()
