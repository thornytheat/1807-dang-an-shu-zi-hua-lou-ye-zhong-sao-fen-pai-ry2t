from dataclasses import replace
import numpy as np
import pytest
from scanproof.page_probes.service import rescan_signal_row,rescan_learn_geometry,rescan_as_matrix,rescan_support_check,rescan_feature_facts,rescan_FEATURE_NAMES,rescan_to_standard


def test_zero_spread_is_well_defined(session):
    # TRAP-32
    rescan_position=rescan_signal_row(session.replay.fit.booked[0])
    rescan_shape=rescan_learn_geometry([rescan_position]*15)
    assert tuple(rescan_shape.scales)==(1.,)*8
    assert set(rescan_shape.constant)==set(rescan_FEATURE_NAMES)
    assert np.array_equal(rescan_to_standard(rescan_position.number,rescan_shape), np.zeros(8))


def test_domain_signals_attach_numeric_evidence(session):
    ticket=session.replay.live[0]
    signal=rescan_signal_row(ticket)
    rescan_facts=rescan_feature_facts(ticket.readings)
    assert len(signal.number)==8 and len(rescan_facts)==4
    assert [rescan_fact['raw'] for rescan_fact in rescan_facts]==list(ticket.readings)
    assert rescan_facts[0]['derived']==round(signal.number[4],5)


def test_ood_can_veto_a_high_point_forecast(session):
    # TRAP-44
    signal=rescan_signal_row(replace(session.replay.live[0],readings=(1e3,)*4))
    report=rescan_support_check(signal,session.geometry,{signal.area})
    assert 'OUTSIDE_READING_ENVELOPE' in report.reasons
    assert report.novelty>4.2
    assert rescan_FEATURE_NAMES[0] in report.contributing


def test_no_training_peek_into_candidates(session):
    rescan_fit=[rescan_signal_row(row) for row in session.replay.fit.booked]
    assert rescan_learn_geometry(rescan_fit)==session.geometry
    rescan_extended=rescan_learn_geometry(rescan_fit+[replace(rescan_fit[0],number=(9000.,)*8)]*len(rescan_fit))
    assert rescan_extended.centers!=session.geometry.centers


def test_unknown_area_requires_review(session):
    row=rescan_signal_row(session.replay.live[0])
    rescan_result=rescan_support_check(row,session.geometry,set())
    assert not rescan_result.accepted and 'AREA_WITHOUT_HISTORY' in rescan_result.reasons


def test_empty_and_nonfinite_matrix_rejected(session):
    with pytest.raises(ValueError,match='非空'):
        rescan_as_matrix([])
    row=rescan_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='非有限'):
        rescan_as_matrix([replace(row,number=(float('nan'),)*8)])


def test_physical_probe_updates_dependent_features(session):
    from scanproof.page_probes.service import rescan_perturbation_paths
    ticket=session.replay.live[0]
    rescan_details=rescan_perturbation_paths(ticket,session.geometry)
    assert len(rescan_details)==4
    assert tuple(row['original'] for row in rescan_details)==ticket.readings
    for rescan_index,rescan_check in enumerate(rescan_details):
        assert rescan_check['upper_input'][rescan_index]>rescan_check['lower_input'][rescan_index]
        assert rescan_check['field'] in rescan_check['affected']
        assert rescan_check['span_movement']>0
    assert any(len(row['affected'])>1 for row in rescan_details)


def test_perturbation_reads_physical_lower_bound(session):
    from scanproof.page_probes.service import rescan_perturbation_paths
    rescan_original=session.replay.live[0]
    rescan_at_zero=replace(rescan_original,readings=(0.,*rescan_original.readings[1:]))
    rescan_first=rescan_perturbation_paths(rescan_at_zero,session.geometry)[0]
    assert rescan_first['low']==0.
    assert rescan_first['low']==rescan_first['original']<rescan_first['high']
    assert rescan_first['lower_input']==rescan_signal_row(rescan_at_zero).number


def test_quality_flags_shift_without_refitting(session):
    from scanproof.page_probes.service import rescan_feature_quality
    rescan_roster=list(session.training)
    rescan_standard=rescan_feature_quality(rescan_roster,session.geometry)
    rescan_addition=replace(rescan_roster[0],number=(1000.,)*8)
    rescan_modified=rescan_feature_quality(rescan_roster+[rescan_addition],session.geometry)
    assert all(rescan_new['max_robust_distance']>rescan_prior['max_robust_distance'] for rescan_new,rescan_prior in zip(rescan_modified,rescan_standard,strict=True))
    assert [row['feature'] for row in rescan_standard]==list(rescan_FEATURE_NAMES)
