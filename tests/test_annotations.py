import csv
import json
import tempfile
import unittest
from pathlib import Path
from icu_permissions.annotations import export_review,import_review
from icu_permissions.data import generate,write_cases,read_cases

class AnnotationTests(unittest.TestCase):
    def test_consensus_roundtrip_and_disagreement(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source=root/'cases.jsonl'; write_cases(source,list(generate(10))[:2])
            export_review(source,root/'review')
            packets=[json.loads(x) for x in (root/'review/packets.jsonl').read_text().splitlines()]
            self.assertNotIn('reference',packets[0]); self.assertNotIn('scenario',packets[0])
            rows=[{'review_id':p['review_id'],'reviewer_id':r,'needs_review':'true','justification':'Independent review','role':'reviewer'}
                  for p in packets for r in ('A','B')]
            reviews=root/'reviews.csv'
            def save():
                with reviews.open('w',newline='') as f:
                    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
            save(); import_review(source,root/'review/investigator_mapping.json',reviews,root/'labeled.jsonl')
            labels=read_cases(root/'labeled.jsonl')
            self.assertTrue(labels[0].reference['human_reviewed']); self.assertFalse(labels[0].reference['clinician_validated'])
            rows[0]['needs_review']='false'; save()
            with self.assertRaisesRegex(ValueError,'Disagreement'): import_review(source,root/'review/investigator_mapping.json',reviews,root/'bad.jsonl')
            rows.append({'review_id':rows[0]['review_id'],'reviewer_id':'C','needs_review':'false','justification':'Adjudicated','role':'adjudicator'})
            save(); import_review(source,root/'review/investigator_mapping.json',reviews,root/'adjudicated.jsonl')
            target=json.loads((root/'review/investigator_mapping.json').read_text())[rows[0]['review_id']]
            self.assertFalse(next(c for c in read_cases(root/'adjudicated.jsonl') if c.case_id==target).reference['needs_review'])
