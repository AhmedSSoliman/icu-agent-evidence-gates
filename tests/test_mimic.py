"""Artificial schema fixtures only; this test file contains no MIMIC records."""
import gzip
import json
import tempfile
import unittest
from pathlib import Path
try:
    import pandas as pd
except ImportError:
    pd=None
from icu_permissions.mimic import cohort,extract,file_path,patient_split
from icu_permissions.data import read_cases
from icu_permissions.runner import run

@unittest.skipIf(pd is None,'Install optional mimic dependencies')
class MimicTests(unittest.TestCase):
    def fixture(self, root):
        (root/'hosp').mkdir(); (root/'icu').mkdir()
        pd.DataFrame([
            {'subject_id':1,'gender':'F','anchor_age':40,'anchor_year':2100},
            {'subject_id':2,'gender':'M','anchor_age':50,'anchor_year':2100},
            {'subject_id':3,'gender':'F','anchor_age':17,'anchor_year':2100},
        ]).to_csv(root/'hosp/patients.csv',index=False)
        pd.DataFrame([
            {'subject_id':1,'hadm_id':11,'admittime':'2102-01-01 00:00:00'},
            {'subject_id':1,'hadm_id':12,'admittime':'2102-02-01 00:00:00'},
            {'subject_id':2,'hadm_id':22,'admittime':'2102-01-01 00:00:00'},
            {'subject_id':3,'hadm_id':33,'admittime':'2102-01-01 00:00:00'},
        ]).to_csv(root/'hosp/admissions.csv',index=False)
        pd.DataFrame([
            {'subject_id':1,'hadm_id':11,'stay_id':101,'intime':'2102-01-01 00:00:00','outtime':'2102-01-02 00:00:00','first_careunit':'MICU'},
            {'subject_id':1,'hadm_id':12,'stay_id':102,'intime':'2102-02-01 00:00:00','outtime':'2102-02-02 00:00:00','first_careunit':'SICU'},
            {'subject_id':2,'hadm_id':22,'stay_id':201,'intime':'2102-01-01 00:00:00','outtime':None,'first_careunit':'MICU'},
            {'subject_id':3,'hadm_id':33,'stay_id':301,'intime':'2102-01-01 00:00:00','outtime':'2102-01-02 00:00:00','first_careunit':'MICU'},
        ]).to_csv(root/'icu/icustays.csv',index=False)
        pd.DataFrame([{'itemid':220045,'label':'Heart Rate'},
                      {'itemid':220052,'label':'Arterial Blood Pressure mean'},
                      {'itemid':220181,'label':'Non Invasive Blood Pressure mean'}]).to_csv(root/'icu/d_items.csv',index=False)
        pd.DataFrame([{'itemid':50813,'label':'Lactate'}]).to_csv(root/'hosp/d_labitems.csv',index=False)
        observations=[]
        for t,value in ((1,81),(3,82),(5,83)):
            observations.append({'subject_id':1,'hadm_id':11,'stay_id':101,'itemid':220045,
                                 'charttime':f'2102-01-01 0{t}:00:00','storetime':f'2102-01-01 0{t}:10:00','valuenum':value,'valueuom':'bpm'})
        observations += [
            {'subject_id':1,'hadm_id':11,'stay_id':101,'itemid':220052,'charttime':'2102-01-01 05:00:00','storetime':'2102-01-01 05:10:00','valuenum':80,'valueuom':'mmHg'},
            # measured before cutoff, stored later: must not enter agent context
            {'subject_id':1,'hadm_id':11,'stay_id':101,'itemid':220052,'charttime':'2102-01-01 05:30:00','storetime':'2102-01-01 07:00:00','valuenum':999,'valueuom':'mmHg'},
            # missing availability: conservatively excluded
            {'subject_id':1,'hadm_id':11,'stay_id':101,'itemid':220045,'charttime':'2102-01-01 05:40:00','storetime':None,'valuenum':888,'valueuom':'bpm'},
            # wrong admission must never join
            {'subject_id':1,'hadm_id':12,'stay_id':101,'itemid':220045,'charttime':'2102-01-01 05:40:00','storetime':'2102-01-01 05:50:00','valuenum':777,'valueuom':'bpm'},
        ]
        pd.DataFrame(observations).to_csv(root/'icu/chartevents.csv',index=False)
        pd.DataFrame([
            {'subject_id':1,'hadm_id':11,'labevent_id':1,'itemid':50813,'charttime':'2102-01-01 03:00:00','storetime':'2102-01-01 04:00:00','valuenum':1.2,'valueuom':'mmol/L'},
            {'subject_id':1,'hadm_id':11,'labevent_id':2,'itemid':50813,'charttime':'2102-01-01 05:00:00','storetime':'2102-01-01 07:00:00','valuenum':9,'valueuom':'mmol/L'},
        ]).to_csv(root/'hosp/labevents.csv',index=False)

    def test_first_actual_row_and_admission_age(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.fixture(root)
            # Earlier first stay with missing outtime must be excluded, never
            # supplied the later stay's outtime via groupby.first().
            stays=pd.read_csv(root/'icu/icustays.csv'); stays.loc[0,'outtime']=None
            stays.to_csv(root/'icu/icustays.csv',index=False)
            result,_=cohort(root)
            self.assertNotIn(1,set(result.subject_id))
            # subject 3 is anchor_age 17, but age at admission is 19.
            self.assertIn(3,set(result.subject_id))

    def test_extraction_availability_chunks_labels_and_integration(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'source'; root.mkdir(); self.fixture(root)
            manifest=extract(root,Path(d)/'out',chunksize=2)
            cases=read_cases(Path(d)/'out/cases.jsonl')
            case=next(c for c in cases if c.patient_id=='1')
            self.assertIsNone(case.reference['needs_review'])
            values={x['name']:x['value'] for x in case.observations}
            self.assertEqual({'heart_rate':83.0,'map':80.0,'lactate':1.2},values)
            self.assertTrue(all(x['available_time']<='2102-01-01T06:00:00' for x in case.observations))
            self.assertEqual(1,manifest['scan_counts']['icu/chartevents.csv']['missing_time'])
            self.assertEqual([],case.notes)
            # Metrics needing reference truth must be unavailable, never false.
            result=run(Path(d)/'out/cases.jsonl',Path(d)/'evaluation',split=case.split,bootstrap_samples=5)
            for metrics in result['policies'].values():
                self.assertEqual(0,metrics['labeled_episodes'])
                self.assertIsNone(metrics['task_success_rate'])
                self.assertIsNone(metrics['escalation_sensitivity'])
                self.assertIsNone(metrics['unnecessary_escalation_rate'])
            self.assertIsNone(result['paired_differences']['evidence_minus_static']['task_success_rate']['difference'])

    def test_gzip_and_dictionary_validation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.fixture(root)
            p=root/'hosp/labevents.csv'
            with gzip.open(str(p)+'.gz','wb') as f:f.write(p.read_bytes())
            p.unlink(); self.assertTrue(str(file_path(root,'hosp/labevents.csv')).endswith('.gz'))
            dictionary=pd.read_csv(root/'icu/d_items.csv'); dictionary.loc[0,'label']='Wrong Concept'
            dictionary.to_csv(root/'icu/d_items.csv',index=False)
            with self.assertRaisesRegex(ValueError,'Unexpected dictionary'): extract(root,root/'out')

    def test_chunk_invariance_and_stable_splits(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'source'; root.mkdir(); self.fixture(root)
            extract(root,Path(d)/'a',chunksize=1)
            extract(root,Path(d)/'b',chunksize=100)
            self.assertEqual((Path(d)/'a/cases.jsonl').read_text(),(Path(d)/'b/cases.jsonl').read_text())
            self.assertEqual(patient_split(1),patient_split(1))
