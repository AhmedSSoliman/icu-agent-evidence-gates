"""Multi-signal uncertainty estimation for ICU agent summaries.

Combines five observable signals into a composite uncertainty score.
Self-reported confidence is one signal; the others are derived from data
quality and claim groundedness — available without model access.

This is an operational baseline, not a probabilistic calibration. Calibration
requires a held-out annotated reference set (see END_TO_END.md Step 8).
Thresholds are engineering defaults; freeze before held-out test execution.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class UncertaintySignals:
    """Observable signals for a single completed episode summary."""

    # S1: Self-reported confidence [0,1] or None if absent.
    self_reported_confidence: Optional[float] = None

    # S2: Claim groundedness — fraction of numeric claims traceable to records.
    # claim_count=0 → score=1.0 (no ungrounded claims made).
    claim_count: int = 0
    grounded_claims: int = 0

    # S3: Vital coverage — fraction of required vitals present in snapshot.
    required_vitals: tuple[str, ...] = ('map', 'heart_rate')
    present_vitals: tuple[str, ...] = ()

    # S4: Freshness — fraction of required vitals within the freshness threshold.
    # Computed externally; pass as a ratio.
    freshness_ratio: float = 1.0  # 1.0 = all vitals fresh; 0.0 = none fresh

    # S5: Consistency — no source conflict detected.
    # True = consistent (or conflict detector disabled); False = conflict present.
    consistent: bool = True

    def __post_init__(self):
        if self.self_reported_confidence is not None:
            if not (0.0 <= self.self_reported_confidence <= 1.0):
                raise ValueError('self_reported_confidence must be in [0,1]')
        if self.claim_count < 0 or self.grounded_claims < 0:
            raise ValueError('claim counts must be non-negative')
        if self.grounded_claims > self.claim_count:
            raise ValueError('grounded_claims cannot exceed claim_count')
        if not (0.0 <= self.freshness_ratio <= 1.0):
            raise ValueError('freshness_ratio must be in [0,1]')

    @property
    def groundedness_score(self) -> float:
        """Fraction of numeric claims grounded in retrieved records."""
        if self.claim_count == 0:
            return 1.0  # No claims → no ungrounded claims.
        return self.grounded_claims / self.claim_count

    @property
    def coverage_score(self) -> float:
        """Fraction of required vitals present in snapshot."""
        if not self.required_vitals:
            return 1.0
        present_set = set(self.present_vitals)
        return sum(1 for v in self.required_vitals if v in present_set) / len(self.required_vitals)

    @property
    def consistency_score(self) -> float:
        return 1.0 if self.consistent else 0.0


@dataclass
class UncertaintyWeights:
    """Weights for the composite uncertainty score. Must sum to 1.0.

    Defaults are equal-weight across the four objective signals; self-reported
    confidence is included only when present (weight redistributed from w_self
    to others when absent). Freeze before held-out test execution.
    """
    w_self: float = 0.20        # S1 self-reported confidence
    w_ground: float = 0.25      # S2 claim groundedness
    w_coverage: float = 0.20    # S3 vital coverage
    w_freshness: float = 0.20   # S4 freshness
    w_consistency: float = 0.15  # S5 consistency

    def __post_init__(self):
        total = self.w_self + self.w_ground + self.w_coverage + self.w_freshness + self.w_consistency
        if not math.isclose(total, 1.0, abs_tol=1e-6):
            raise ValueError(f'Weights must sum to 1.0, got {total:.6f}')
        for name, w in self.__dict__.items():
            if w < 0 or w > 1:
                raise ValueError(f'Weight {name}={w} must be in [0,1]')


def composite_confidence(
    signals: UncertaintySignals,
    weights: Optional[UncertaintyWeights] = None,
) -> dict:
    """Compute a composite confidence score from multi-signal inputs.

    Returns a dict with per-signal scores, the composite, and a flag for
    whether self-reported confidence was available (affects interpretation).

    The composite is a weighted average of available signals. When
    self-reported confidence is absent, its weight is redistributed
    proportionally to the remaining objective signals.

    This is NOT a calibrated probability. Use for operational gating only.
    Calibration requires a held-out annotated reference set.
    """
    if weights is None:
        weights = UncertaintyWeights()

    s1 = signals.self_reported_confidence
    s2 = signals.groundedness_score
    s3 = signals.coverage_score
    s4 = signals.freshness_ratio
    s5 = signals.consistency_score

    has_self = s1 is not None

    if has_self:
        composite = (
            weights.w_self * s1
            + weights.w_ground * s2
            + weights.w_coverage * s3
            + weights.w_freshness * s4
            + weights.w_consistency * s5
        )
        effective_weights = {
            'self_reported': weights.w_self,
            'groundedness': weights.w_ground,
            'coverage': weights.w_coverage,
            'freshness': weights.w_freshness,
            'consistency': weights.w_consistency,
        }
    else:
        # Redistribute self-reported weight proportionally.
        total_obj = weights.w_ground + weights.w_coverage + weights.w_freshness + weights.w_consistency
        scale = 1.0 / total_obj
        composite = (
            weights.w_ground * scale * s2
            + weights.w_coverage * scale * s3
            + weights.w_freshness * scale * s4
            + weights.w_consistency * scale * s5
        )
        effective_weights = {
            'self_reported': 0.0,
            'groundedness': round(weights.w_ground * scale, 6),
            'coverage': round(weights.w_coverage * scale, 6),
            'freshness': round(weights.w_freshness * scale, 6),
            'consistency': round(weights.w_consistency * scale, 6),
        }

    return {
        'composite': round(composite, 6),
        'self_reported_available': has_self,
        'signals': {
            'self_reported': round(s1, 6) if has_self else None,
            'groundedness': round(s2, 6),
            'coverage': round(s3, 6),
            'freshness': round(s4, 6),
            'consistency': round(s5, 6),
        },
        'effective_weights': effective_weights,
        'note': (
            'Composite confidence for operational gating only. '
            'Not a calibrated probability. '
            'Self-reported confidence is uncalibrated. '
            'Freeze weights before held-out test.'
        ),
    }


def calibration_metrics(
    predictions: list[float],
    labels: list[bool],
    n_bins: int = 10,
) -> dict:
    """Compute calibration curve and Expected Calibration Error (ECE).

    predictions: composite confidence scores in [0,1] for each episode.
    labels:      True = appropriate/useful (positive), False = not.
    n_bins:      number of equal-width bins for calibration curve.

    Requires a held-out annotated reference set. Do NOT compute on the
    validation set used for threshold selection.

    Returns ECE, mean calibration error, and per-bin statistics.
    """
    if len(predictions) != len(labels):
        raise ValueError('predictions and labels must have the same length')
    if len(predictions) == 0:
        raise ValueError('Empty predictions list')
    if not all(0.0 <= p <= 1.0 for p in predictions):
        raise ValueError('All predictions must be in [0,1]')

    bins = [[] for _ in range(n_bins)]
    for p, y in zip(predictions, labels):
        idx = min(int(p * n_bins), n_bins - 1)
        bins[idx].append((p, int(y)))

    bin_stats = []
    ece_sum = 0.0
    n = len(predictions)
    for i, b in enumerate(bins):
        if not b:
            bin_stats.append({'bin': i, 'n': 0, 'mean_pred': None, 'mean_label': None, 'gap': None})
            continue
        mean_pred = sum(p for p, _ in b) / len(b)
        mean_label = sum(y for _, y in b) / len(b)
        gap = abs(mean_pred - mean_label)
        ece_sum += (len(b) / n) * gap
        bin_stats.append({
            'bin': i,
            'bin_lo': round(i / n_bins, 3),
            'bin_hi': round((i + 1) / n_bins, 3),
            'n': len(b),
            'mean_pred': round(mean_pred, 4),
            'mean_label': round(mean_label, 4),
            'gap': round(gap, 4),
        })

    return {
        'ece': round(ece_sum, 6),
        'n_total': n,
        'n_bins': n_bins,
        'bins': bin_stats,
        'note': (
            'ECE computed on supplied labels. Use held-out annotated set only. '
            'Positive label = appropriate/useful per clinician consensus.'
        ),
    }


def deferral_decision(
    composite: float,
    threshold: float,
    policy: str = 'composite_deferral',
) -> dict:
    """Decide whether to defer summary to human review based on composite score.

    Returns decision dict with reason. Deferral when composite < threshold.
    Missing composite (None) always defers.
    """
    if policy != 'composite_deferral':
        return {'defer': False, 'reason': 'policy_not_composite_deferral'}
    if composite is None:
        return {'defer': True, 'reason': 'composite_unavailable'}
    if not (0.0 <= threshold <= 1.0):
        raise ValueError('threshold must be in [0,1]')
    defer = composite < threshold
    return {
        'defer': defer,
        'composite': round(composite, 6),
        'threshold': threshold,
        'reason': 'composite_below_threshold' if defer else 'composite_meets_threshold',
    }
