from scanproof.page_probes.derivations import rescan_derive,rescan_scaled_inputs
from scanproof.rescan_assignment.service import rescan_demand_and_limits

import pytest

rescan_READINGS = (35.0, 6.5, 4.0, 8.5)


def test_sheet_density_at_working_midpoint():
    rescan_actual = rescan_derive(rescan_READINGS)[4]
    assert rescan_actual == pytest.approx(0.5555555555555556)
    assert rescan_scaled_inputs(rescan_READINGS)[0] == pytest.approx(0.5)
    assert rescan_derive(rescan_READINGS)[0] == pytest.approx(0.5)

def test_lost_separator_at_working_midpoint():
    rescan_actual = rescan_derive(rescan_READINGS)[5]
    assert rescan_actual == pytest.approx(0.25)
    assert rescan_scaled_inputs(rescan_READINGS)[1] == pytest.approx(0.5)
    assert rescan_derive(rescan_READINGS)[1] == pytest.approx(0.5)

def test_seam_risk_at_working_midpoint():
    rescan_actual = rescan_derive(rescan_READINGS)[6]
    assert rescan_actual == pytest.approx(0.25)
    assert rescan_scaled_inputs(rescan_READINGS)[2] == pytest.approx(0.5)
    assert rescan_derive(rescan_READINGS)[2] == pytest.approx(0.5)

def test_skew_splice_at_working_midpoint():
    rescan_actual = rescan_derive(rescan_READINGS)[7]
    assert rescan_actual == pytest.approx(0.25)
    assert rescan_scaled_inputs(rescan_READINGS)[3] == pytest.approx(0.5)
    assert rescan_derive(rescan_READINGS)[3] == pytest.approx(0.5)


def test_rescan_assignment_independent_dimension_capacity():
    rescan_required, rescan_minutes, threshold, rescan_rank, rescan_flags = rescan_demand_and_limits(rescan_READINGS,11.,(4.,16.))
    assert rescan_required == pytest.approx(13.0)
    assert rescan_minutes == 43
    assert rescan_required > 0 and rescan_minutes > 0
    assert not rescan_flags and rescan_rank > 0

def test_page_probes_source_boundaries():
    rescan_floor, rescan_ceiling = (8.0, 0.0, 0.0, 1.0), (62.0, 13.0, 8.0, 16.0)
    assert rescan_scaled_inputs(rescan_floor) == (0.,0.,0.,0.)
    assert rescan_scaled_inputs(rescan_ceiling) == (1.,1.,1.,1.)
    assert len(rescan_derive(rescan_floor)) == len(rescan_derive(rescan_ceiling)) == 8
