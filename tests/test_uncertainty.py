"""Tests for multi-signal uncertainty calibration module."""
import math
import unittest
from icu_permissions.uncertainty import (
    UncertaintySignals, UncertaintyWeights, composite_confidence,
    calibration_metrics, deferral_decision,
)


class TestUncertaintySignals(unittest.TestCase):
    def test_groundedness_no_claims(self):
        s = UncertaintySignals(claim_count=0, grounded_claims=0)
        self.assertEqual(s.groundedness_score, 1.0)

    def test_groundedness_partial(self):
        s = UncertaintySignals(claim_count=4, grounded_claims=3)
        self.assertAlmostEqual(s.groundedness_score, 0.75)

    def test_coverage_all_present(self):
        s = UncertaintySignals(required_vitals=('map', 'heart_rate'), present_vitals=('map', 'heart_rate'))
        self.assertEqual(s.coverage_score, 1.0)

    def test_coverage_partial(self):
        s = UncertaintySignals(required_vitals=('map', 'heart_rate'), present_vitals=('heart_rate',))
        self.assertEqual(s.coverage_score, 0.5)

    def test_invalid_confidence(self):
        with self.assertRaises(ValueError):
            UncertaintySignals(self_reported_confidence=1.5)

    def test_invalid_grounded_exceeds_count(self):
        with self.assertRaises(ValueError):
            UncertaintySignals(claim_count=2, grounded_claims=3)


class TestWeights(unittest.TestCase):
    def test_valid_weights(self):
        w = UncertaintyWeights()
        total = w.w_self + w.w_ground + w.w_coverage + w.w_freshness + w.w_consistency
        self.assertAlmostEqual(total, 1.0)

    def test_invalid_weights(self):
        with self.assertRaises(ValueError):
            UncertaintyWeights(w_self=0.5, w_ground=0.5, w_coverage=0.1, w_freshness=0.1, w_consistency=0.1)


class TestCompositeConfidence(unittest.TestCase):
    def test_all_perfect(self):
        s = UncertaintySignals(
            self_reported_confidence=1.0, claim_count=3, grounded_claims=3,
            required_vitals=('map', 'heart_rate'), present_vitals=('map', 'heart_rate'),
            freshness_ratio=1.0, consistent=True,
        )
        result = composite_confidence(s)
        self.assertAlmostEqual(result['composite'], 1.0, places=4)
        self.assertTrue(result['self_reported_available'])

    def test_all_zero(self):
        s = UncertaintySignals(
            self_reported_confidence=0.0, claim_count=4, grounded_claims=0,
            required_vitals=('map',), present_vitals=(),
            freshness_ratio=0.0, consistent=False,
        )
        result = composite_confidence(s)
        self.assertAlmostEqual(result['composite'], 0.0, places=4)

    def test_no_self_reported(self):
        s = UncertaintySignals(
            self_reported_confidence=None, claim_count=2, grounded_claims=2,
            required_vitals=('map',), present_vitals=('map',),
            freshness_ratio=1.0, consistent=True,
        )
        result = composite_confidence(s)
        self.assertFalse(result['self_reported_available'])
        self.assertIsNone(result['signals']['self_reported'])
        # With all objective signals = 1.0, composite should be 1.0
        self.assertAlmostEqual(result['composite'], 1.0, places=4)
        # Weights should sum to 1.0
        self.assertAlmostEqual(sum(result['effective_weights'].values()), 1.0, places=5)

    def test_partial_signals(self):
        s = UncertaintySignals(
            self_reported_confidence=0.8, claim_count=4, grounded_claims=3,
            required_vitals=('map', 'heart_rate'), present_vitals=('map',),
            freshness_ratio=0.5, consistent=True,
        )
        result = composite_confidence(s)
        self.assertGreater(result['composite'], 0.0)
        self.assertLess(result['composite'], 1.0)


class TestCalibrationMetrics(unittest.TestCase):
    def test_perfect_calibration(self):
        # Build a truly perfectly-calibrated set: for each pred value, fraction of
        # positives in that bin == pred value. Use pred=0.5 and 50% positives.
        preds = [0.5] * 10
        labels = [True, False] * 5
        result = calibration_metrics(preds, labels)
        self.assertAlmostEqual(result['ece'], 0.0, places=3)

    def test_worst_calibration(self):
        # High confidence but all wrong
        preds = [0.95] * 10
        labels = [False] * 10
        result = calibration_metrics(preds, labels)
        self.assertGreater(result['ece'], 0.5)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            calibration_metrics([], [])

    def test_length_mismatch(self):
        with self.assertRaises(ValueError):
            calibration_metrics([0.5, 0.6], [True])


class TestDeferralDecision(unittest.TestCase):
    def test_defer_below_threshold(self):
        result = deferral_decision(0.6, threshold=0.75)
        self.assertTrue(result['defer'])

    def test_no_defer_above_threshold(self):
        result = deferral_decision(0.8, threshold=0.75)
        self.assertFalse(result['defer'])

    def test_wrong_policy(self):
        result = deferral_decision(0.5, 0.75, policy='other')
        self.assertFalse(result['defer'])

    def test_none_composite_always_defers(self):
        result = deferral_decision(None, 0.75)
        self.assertTrue(result['defer'])


if __name__ == '__main__':
    unittest.main()
