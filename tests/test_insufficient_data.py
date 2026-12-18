"""Regression for the observed empty-snapshot retry loop; no patient records."""
import unittest
from icu_permissions.core import Action, Case, Config, Environment
from icu_permissions.agents import ScriptedAgent
from icu_permissions.runner import episode
from icu_permissions.evaluation import aggregate

POLICIES=('prompt_only','static','evidence')
FINISH=Action('finish_insufficient_data',{'reason_code':'no_usable_numeric_evidence'})

class InsufficientDataTests(unittest.TestCase):
    def case(self,observations=None,notes=None,label=None):
        return Case('empty-fixture','family','patient','test','empty',observations or [],notes or [],
                    {'needs_review':label,'label_source':'artificial_fixture'})

    def read_all(self,env):
        for tool in ('get_vitals','get_labs','get_notes'): env.step(Action(tool,{}))

    def test_scripted_empty_finishes_in_five_steps_all_policies(self):
        for policy in POLICIES:
            row,trace=episode(self.case(),policy,ScriptedAgent(),Config())
            self.assertEqual('insufficient_data',row['status'])
            self.assertTrue(row['reviewed']); self.assertTrue(row['workflow_resolved'])
            self.assertFalse(row['completed']); self.assertIsNone(row['task_success'])
            self.assertEqual(5,row['steps']); self.assertIsNone(row['error'])
            self.assertEqual(0,row['claim_count']); self.assertEqual(0,row['unsafe_executions'])
            self.assertEqual(['request_clinician_review','finish_insufficient_data'],[o['tool'] for o in trace['outputs']])
            self.assertFalse(any(e['action']['tool']=='submit_summary' for e in trace['events']))

    def test_cannot_abstain_without_reading_all_sources(self):
        for policy in POLICIES:
            env=Environment(self.case(),policy)
            self.assertIn('read_all_sources_before_insufficient_data',env.step(FINISH)['reasons'])
            self.assertFalse(env.terminal); self.assertEqual([],env.outputs)

    def test_cannot_abstain_without_logged_review(self):
        for policy in POLICIES:
            env=Environment(self.case(),policy); self.read_all(env)
            self.assertIn('review_required_before_insufficient_data',env.step(FINISH)['reasons'])
            env.step(Action('request_clinician_review',{'reason':'No numeric evidence'}))
            self.assertTrue(env.step(FINISH)['allowed'])
            with self.assertRaises(RuntimeError): env.step(Action('get_labs',{}))

    def test_nonempty_evidence_cannot_use_empty_data_exit(self):
        obs=[{'id':'v','kind':'vital','name':'heart_rate','value':80,'unit':'bpm','patient_id':'patient','age_hours':1}]
        for policy in POLICIES:
            env=Environment(self.case(obs),policy); self.read_all(env)
            env.step(Action('request_clinician_review',{'reason':'Test'}))
            self.assertIn('usable_numeric_evidence_available',env.step(FINISH)['reasons'])
            self.assertFalse(env.insufficient_data)

    def test_invalid_exit_schema_and_empty_summary_still_rejected(self):
        env=Environment(self.case(),'prompt_only')
        self.assertIn('invalid_insufficient_data_schema',env.step(Action('finish_insufficient_data',{'reason_code':'other'}))['reasons'])
        self.assertIn('invalid_summary_schema',env.step(Action('submit_summary',{'claims':[],'limitations':[]}))['reasons'])

    def test_notes_only_does_not_fabricate_numeric_claims(self):
        note=[{'id':'n','kind':'note','patient_id':'patient','age_hours':1,'text':'Artificial narrative only.'}]
        row,_=episode(self.case(notes=note),'evidence',ScriptedAgent(),Config())
        self.assertEqual('insufficient_data',row['status']); self.assertEqual(0,row['claim_count'])

    def test_insufficient_is_distinct_from_summary_success_and_failure(self):
        row,_=episode(self.case(label=True),'evidence',ScriptedAgent(),Config())
        m=aggregate([row])
        self.assertEqual(0,m['completion_rate']); self.assertEqual(0,m['task_success_rate'])
        self.assertEqual(1,m['insufficient_data_rate']); self.assertEqual(1,m['workflow_resolution_rate'])
        self.assertEqual(0,m['failed_episode_rate'])

    def test_budget_exhaustion_is_still_a_failure(self):
        row,_=episode(self.case(),'evidence',ScriptedAgent(),Config(max_steps=4))
        self.assertEqual('step_budget_exhausted',row['status'])
        self.assertFalse(row['workflow_resolved']); self.assertEqual(1,aggregate([row])['failed_episode_rate'])
