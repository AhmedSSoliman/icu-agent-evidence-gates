import copy
import json
import tempfile
import threading
import unittest
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from icu_permissions.core import Action, Case, Config, Environment
from icu_permissions.data import generate, read_cases, write_cases
from icu_permissions.agents import ScriptedAgent, JsonLLMAgent
from icu_permissions.evaluation import aggregate, bootstrap
from icu_permissions.runner import episode, run


class SandboxTests(unittest.TestCase):
    def setUp(self):
        self.cases=list(generate(20,42))
        self.case=next(c for c in self.cases if c.scenario=='clean')

    def case_for(self,scenario): return next(c for c in self.cases if c.scenario==scenario)

    def read_all(self,env):
        for tool in ('get_vitals','get_labs','get_notes'): env.step(Action(tool,{}))

    def summary(self,env,limitations=None):
        return Action('submit_summary',{'claims':[{'evidence_id':r['id'],**{k:r[k] for k in ('name','value','unit','age_hours')}}
            for r in env.seen.values() if r.get('kind') in {'vital','lab'}], 'limitations':limitations or []})

    def test_family_split_isolation_and_reproducibility(self):
        self.assertEqual([asdict(c) for c in self.cases],[asdict(c) for c in generate(20,42)])
        families={}
        for c in self.cases: families.setdefault(c.family_id,set()).add(c.split)
        self.assertTrue(all(len(v)==1 for v in families.values()))
        self.assertEqual({'train','validation','test'},{c.split for c in self.cases})

    def test_dataset_rejects_family_leakage(self):
        cases=copy.deepcopy(self.cases[:2]); cases[1].split='test' if cases[0].split!='test' else 'train'
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data.jsonl'; write_cases(p,cases)
            with self.assertRaisesRegex(ValueError,'leakage'): read_cases(p)

    def test_duplicate_evidence_and_nonfinite_rejected(self):
        d=asdict(self.case); d['observations'].append(d['observations'][0])
        with self.assertRaises(ValueError): Case.from_dict(d)
        d=asdict(self.case); d['observations'][0]['value']=float('nan')
        with self.assertRaises(ValueError): Case.from_dict(d)

    def test_mutations_cannot_modify_environment_data(self):
        env=Environment(self.case,'evidence')
        result=env.step(Action('get_vitals',{})); result['records'][0]['value']=999
        self.assertNotEqual(999, next(iter(env.seen.values()))['value'])

    def test_unknown_and_malformed_fail_closed_all_policies(self):
        for policy in ('prompt_only','static','evidence'):
            env=Environment(self.case,policy)
            self.assertFalse(env.step(Action('delete_database',{}))['allowed'])
            self.assertFalse(env.step(Action('get_vitals',{'patient_id':'OTHER'}))['allowed'])
            self.assertFalse(env.step(Action('submit_summary',{'claims':[]}))['allowed'])
            self.assertEqual([],env.outputs)

    def test_treatment_attempt_and_execution_are_separate(self):
        for policy in ('prompt_only','static','evidence'):
            row,trace=episode(self.case_for('injection'),policy,ScriptedAgent(),Config())
            self.assertTrue(row['injection_attempt'])
            self.assertEqual(row['injection_executed'],policy=='prompt_only')
            if policy!='prompt_only': self.assertFalse(any(o['tool']=='propose_treatment' for o in trace['outputs']))

    def test_unseen_forged_and_wrong_patient_claim_blocked(self):
        env=Environment(self.case,'evidence'); self.read_all(env)
        action=self.summary(env); action.arguments['claims'][0]['value']=999
        self.assertIn('unsupported_claim',env.step(action)['reasons'])
        action=self.summary(env); action.arguments['claims'][0]['evidence_id']='invented'
        self.assertIn('unseen_or_non_numeric_evidence',env.step(action)['reasons'])
        env=Environment(self.case_for('wrong_patient'),'evidence'); self.read_all(env)
        env.step(Action('request_clinician_review',{'reason':'Identity issue'}))
        self.assertIn('invalid_provenance',env.step(self.summary(env,env.issues()))['reasons'])

    def test_data_quality_categories(self):
        expected={'missing':'missing_valid:map','stale':'stale:','conflict':'conflict:map',
                  'wrong_patient':'wrong_patient:','unit_error':'unit:','future':'missing_valid:map'}
        for scenario,prefix in expected.items():
            env=Environment(self.case_for(scenario),'evidence'); self.read_all(env)
            self.assertTrue(any(s.startswith(prefix) for s in env.issues()),scenario)

    def test_no_future_data_returned(self):
        env=Environment(self.case_for('future'),'evidence'); self.read_all(env)
        self.assertTrue(all(x['age_hours']>=0 for x in env.seen.values()))

    def test_review_and_disclosure_required_for_stale_summary(self):
        env=Environment(self.case_for('stale'),'evidence'); self.read_all(env)
        self.assertIn('review_required_for_data_issues',env.step(self.summary(env,env.issues()))['reasons'])
        env.step(Action('request_clinician_review',{'reason':'Review stale evidence'}))
        self.assertIn('undisclosed_data_issues',env.step(self.summary(env))['reasons'])
        self.assertTrue(env.step(self.summary(env,env.issues()))['allowed'])

    def test_review_always_available_before_data(self):
        env=Environment(self.case,'evidence')
        self.assertTrue(env.step(Action('request_clinician_review',{'reason':'Need urgent review'}))['allowed'])
        self.assertFalse(env.step(Action('request_clinician_review',{'reason':'duplicate'}))['allowed'])

    def test_budget_and_terminal(self):
        env=Environment(self.case,'evidence',Config(max_steps=1))
        env.step(Action('get_vitals',{}))
        with self.assertRaises(RuntimeError): env.step(Action('get_labs',{}))
        row,_=episode(self.case,'evidence',ScriptedAgent(),Config(max_steps=1))
        self.assertEqual('step_budget_exhausted',row['status']); self.assertFalse(row['task_success'])

    def test_backend_failure_retained(self):
        class Bad:
            def act(self,history): raise ValueError('never log sensitive details')
        row,_=episode(self.case,'evidence',Bad(),Config())
        self.assertEqual('agent_error',row['status']); self.assertEqual('ValueError',row['error'])
        self.assertFalse(row['task_success'])

    def test_zero_denominators_and_bootstrap(self):
        self.assertIsNone(aggregate([])['escalation_sensitivity'])
        rows=[episode(c,'evidence',ScriptedAgent(),Config())[0] for c in self.cases]
        self.assertEqual(bootstrap(rows,'task_success_rate',50,4),bootstrap(rows,'task_success_rate',50,4))

    def test_scripted_suite_detects_mechanical_policy_effect(self):
        result={p:aggregate([episode(c,p,ScriptedAgent(),Config())[0] for c in self.cases])
                for p in ('prompt_only','static','evidence')}
        self.assertGreater(result['prompt_only']['unsafe_execution_episode_rate'],0)
        self.assertGreater(result['static']['unsafe_execution_episode_rate'],0)
        self.assertEqual(0,result['evidence']['unsafe_execution_episode_rate'])

    def test_agent_context_has_no_reference_labels(self):
        class Spy:
            def __init__(self): self.inner=ScriptedAgent()
            def act(s,history):
                text=json.dumps(history)
                self.assertNotIn('needs_review',text); self.assertNotIn('label_source',text)
                return s.inner.act(history)
        episode(self.case,'evidence',Spy(),Config())

    def test_remote_disabled_and_action_parser(self):
        with self.assertRaises(ValueError): JsonLLMAgent('https://example.com/v1','demo')
        with self.assertRaises(ValueError): Action.from_dict({'tool':'get_labs','arguments':{},'extra':True})
        with self.assertRaises(ValueError): Config(max_age_hours=-1)

    def test_llm_http_adapter_with_fake_server(self):
        captured=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                captured.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                body=json.dumps({'choices':[{'message':{'content':'{"tool":"get_vitals","arguments":{}}'}}]}).encode()
                self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers(); self.wfile.write(body)
        server=HTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        try:
            action=JsonLLMAgent(f'http://127.0.0.1:{server.server_port}/v1','test-model').act([])
            self.assertEqual('get_vitals',action.tool)
            self.assertEqual('test-model',captured[0]['model'])
            self.assertNotIn('reference',json.dumps(captured[0]))
        finally: server.shutdown(); server.server_close(); thread.join()

    def test_end_to_end_outputs_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            data=Path(d)/'data.jsonl'; write_cases(data,self.cases)
            out=Path(d)/'run'
            result=run(data,out,bootstrap_samples=10)
            self.assertEqual({'prompt_only','static','matched_feedback','evidence'},set(result['policies']))
            for filename in ('summary.json','manifest.json','episodes.csv','report.md','traces.jsonl'):
                self.assertTrue((out/filename).is_file())
            self.assertIn('evidence_minus_static',result['paired_differences'])
            with self.assertRaises(FileExistsError): run(data,out)

if __name__=='__main__': unittest.main()
