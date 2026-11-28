from tareproof.tare_features.derivations import tare_derive,tare_scaled_inputs
from tareproof.dispatch_review.service import tare_demand_and_limits

import pytest

tare_READINGS = (14.5, 21.5, 4.0, 12.5)


def test_tare_repeat_at_working_midpoint():
    tare_actual = tare_derive(tare_READINGS)[4]
    assert tare_actual == pytest.approx(0.25)
    assert tare_scaled_inputs(tare_READINGS)[0] == pytest.approx(0.5)
    assert tare_derive(tare_READINGS)[0] == pytest.approx(0.5)

def test_unstable_lane_at_working_midpoint():
    tare_actual = tare_derive(tare_READINGS)[5]
    assert tare_actual == pytest.approx(0.25)
    assert tare_scaled_inputs(tare_READINGS)[1] == pytest.approx(0.5)
    assert tare_derive(tare_READINGS)[1] == pytest.approx(0.5)

def test_seal_exposure_at_working_midpoint():
    tare_actual = tare_derive(tare_READINGS)[6]
    assert tare_actual == pytest.approx(0.25)
    assert tare_scaled_inputs(tare_READINGS)[2] == pytest.approx(0.5)
    assert tare_derive(tare_READINGS)[2] == pytest.approx(0.5)

def test_gross_conflict_at_working_midpoint():
    tare_actual = tare_derive(tare_READINGS)[7]
    assert tare_actual == pytest.approx(0.25)
    assert tare_scaled_inputs(tare_READINGS)[3] == pytest.approx(0.5)
    assert tare_derive(tare_READINGS)[3] == pytest.approx(0.5)


def test_dispatch_review_independent_dimension_capacity():
    tare_required, tare_minutes, threshold, tare_rank, tare_flags = tare_demand_and_limits(tare_READINGS,11.,(4.,16.))
    assert tare_required == pytest.approx(13.0)
    assert tare_minutes == 50
    assert tare_required > 0 and tare_minutes > 0
    assert not tare_flags and tare_rank > 0

def test_tare_features_source_boundaries():
    tare_floor, tare_ceiling = (1.0, 1.0, 0.0, 1.0), (28.0, 42.0, 8.0, 24.0)
    assert tare_scaled_inputs(tare_floor) == (0.,0.,0.,0.)
    assert tare_scaled_inputs(tare_ceiling) == (1.,1.,1.,1.)
    assert len(tare_derive(tare_floor)) == len(tare_derive(tare_ceiling)) == 8
