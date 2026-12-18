from icu_permissions.core import Config, normalize_name


def test_aliases_map_to_canonical_names():
    assert normalize_name('MAP') == 'map'
    assert normalize_name('Mean arterial pressure') == 'map'
    assert normalize_name('heart rate') == 'heart_rate'
    assert normalize_name('Lactic-acid') == 'lactate'


def test_ambiguous_names_left_unchanged():
    assert normalize_name('blood_pressure') == 'blood_pressure'
    assert normalize_name('systolic') == 'systolic'


def test_default_off():
    assert Config().normalize_claim_names is False
