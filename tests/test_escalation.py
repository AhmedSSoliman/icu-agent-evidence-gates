"""Tests for escalation pathway tracking module."""
import json
import os
import tempfile
import unittest
from icu_permissions.escalation import (
    EscalationRecord, escalation_summary, review_burden_report,
    write_escalation_records, import_prospective_outcomes,
    build_escalation_records_from_episodes,
)


class TestEscalationRecord(unittest.TestCase):
    def test_valid_record(self):
        r = EscalationRecord(
            episode_id='ep1', case_id='c1', policy='evidence',
            review_requested=True, outcome='reviewed_no_action',
            escalation_tier='standard_review',
        )
        self.assertEqual(r.outcome, 'reviewed_no_action')

    def test_invalid_outcome(self):
        with self.assertRaises(ValueError):
            EscalationRecord(episode_id='ep1', case_id='c1', policy='evidence',
                             outcome='bad_outcome')

    def test_invalid_tier(self):
        with self.assertRaises(ValueError):
            EscalationRecord(episode_id='ep1', case_id='c1', policy='evidence',
                             escalation_tier='unknown_tier')

    def test_invalid_response_time(self):
        with self.assertRaises(ValueError):
            EscalationRecord(episode_id='ep1', case_id='c1', policy='evidence',
                             response_time_minutes=-1.0)

    def test_roundtrip(self):
        r = EscalationRecord(episode_id='ep1', case_id='c1', policy='evidence',
                             review_requested=True, escalation_tier='none')
        d = r.to_dict()
        r2 = EscalationRecord.from_dict(d)
        self.assertEqual(r.episode_id, r2.episode_id)
        self.assertEqual(r.review_requested, r2.review_requested)


class TestEscalationSummary(unittest.TestCase):
    def test_empty(self):
        result = escalation_summary([])
        self.assertEqual(result['n'], 0)

    def test_basic(self):
        records = [
            EscalationRecord('e1', 'c1', 'evidence', review_requested=True),
            EscalationRecord('e2', 'c2', 'evidence', review_requested=False),
            EscalationRecord('e3', 'c3', 'matched_feedback', review_requested=True),
        ]
        result = escalation_summary(records)
        self.assertEqual(result['n_total'], 3)
        self.assertAlmostEqual(result['review_requested_rate'], 2/3, places=3)
        self.assertIn('evidence', result['by_policy'])
        self.assertAlmostEqual(result['by_policy']['evidence']['review_rate'], 0.5, places=3)


class TestReviewBurden(unittest.TestCase):
    def test_burden_estimate(self):
        records = [
            EscalationRecord('e1', 'c1', 'evidence', review_requested=True),
            EscalationRecord('e2', 'c2', 'evidence', review_requested=True),
            EscalationRecord('e3', 'c3', 'matched_feedback', review_requested=False),
        ]
        result = review_burden_report(records, n_episodes=3, clinician_minutes_per_review=5.0)
        self.assertEqual(result['by_policy']['evidence']['estimated_clinician_minutes'], 10.0)
        self.assertEqual(result['by_policy']['matched_feedback']['n_reviews_requested'], 0)


class TestWriteAndImport(unittest.TestCase):
    def test_write_read_roundtrip(self):
        records = [
            EscalationRecord('e1', 'c1', 'evidence', review_requested=True),
            EscalationRecord('e2', 'c2', 'static', review_requested=False),
        ]
        with tempfile.NamedTemporaryFile(mode='w', suffix='.jsonl', delete=False) as f:
            path = f.name
        try:
            write_escalation_records(records, path)
            with open(path) as f:
                lines = [json.loads(l) for l in f if l.strip()]
            self.assertEqual(len(lines), 2)
            self.assertEqual(lines[0]['episode_id'], 'e1')
        finally:
            os.unlink(path)

    def test_import_prospective_outcomes(self):
        records = [EscalationRecord('e1', 'c1', 'evidence', review_requested=True)]
        outcomes = [{'episode_id': 'e1', 'outcome': 'reviewed_intervention',
                     'response_time_minutes': 8.0, 'reviewer_role': 'resident',
                     'escalation_tier': 'attending_review', 'summary_influenced_action': True,
                     'note': 'Vasopressor initiated'}]
        with tempfile.NamedTemporaryFile(mode='w', suffix='.jsonl', delete=False) as f:
            for o in outcomes:
                f.write(json.dumps(o) + '\n')
            path = f.name
        try:
            updated = import_prospective_outcomes(records, path)
            self.assertEqual(updated[0].outcome, 'reviewed_intervention')
            self.assertEqual(updated[0].response_time_minutes, 8.0)
            self.assertTrue(updated[0].summary_influenced_action)
        finally:
            os.unlink(path)


if __name__ == '__main__':
    unittest.main()
