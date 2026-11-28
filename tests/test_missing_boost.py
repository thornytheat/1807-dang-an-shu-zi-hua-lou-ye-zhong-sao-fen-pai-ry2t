from dataclasses import replace
import numpy as np
import pytest
from scanproof.missing_boost.service import rescan_fit,rescan_paired,rescan_local_sensitivity
from scanproof.missing_boost.diagnosis import rescan_stable_slice,rescan_error_band
from scanproof.page_probes.service import rescan_signal_row


def test_batch_and_singleton_agree(session):
    # TRAP-53
    rescan_result=rescan_stable_slice(session.model,list(session.live_signals.values())[::2])
    assert rescan_result['passed'] and rescan_result['samples']>=10


def test_shape_validation_rejects_ragged_projection(session):
    with pytest.raises(ValueError,match='列数'):
        session.model.batch(np.ones((7,4)))
    with pytest.raises(ValueError,match='非有限'):
        session.model.batch(np.full((7,8), np.inf))
    assert session.model.batch(np.empty((0,8))).shape==(0,)


def test_model_parameter_signature_has_no_holdout(session):
    rescan_matured=tuple(rescan_signal_row(row) for row in session.replay.fit.booked)
    assert rescan_fit(rescan_matured).describe()==session.model.describe()
    rescan_modified=replace(rescan_matured[0],target=1.-rescan_matured[0].target if session.model.classification else rescan_matured[0].target+4)
    assert rescan_fit((rescan_modified,)+rescan_matured[1:]).parameters['fit_sha256']!=session.model.parameters['fit_sha256']


def test_duplicate_fit_cannot_silently_change_weight(session):
    row=rescan_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='重复'):
        rescan_fit([row]*13)


def test_sensitivity_matches_independent_probe(session):
    ticket=next(iter(session.live_signals.values()))
    rescan_base=session.model.predict(ticket.number)
    rescan_facts=rescan_local_sensitivity(session.model,ticket)
    rescan_revised=list(ticket.number)
    rescan_revised[0]+=.04
    assert rescan_facts[0]['difference']==pytest.approx(session.model.predict(rescan_revised)-rescan_base,abs=1e-8)
    assert len(rescan_facts)==8


def test_training_error_summary_matches_paired_projection(session):
    rows=tuple(rescan_signal_row(row) for row in session.replay.fit.booked)
    rescan_actual=rescan_error_band(session.model,rows)
    rescan_comparison=[abs(rescan_estimate-row.target) for rescan_estimate,row in rescan_paired(session.model,rows) if not row.censored]
    assert rescan_actual['count']==len(rescan_comparison)
    assert rescan_actual['maximum']==max(rescan_comparison)


def test_grouped_effects_match_raw_training(session):
    from scanproof.missing_boost.service import rescan_grouped_fit_effects
    rescan_groups=rescan_grouped_fit_effects(session.model,session.training)
    expected=sum(not rescan_record.censored for rescan_record in session.training)
    assert sum(rescan_group['votes'] for rescan_group in rescan_groups)==expected
    for rescan_group in rescan_groups:
        assert rescan_group['prediction_min']<=rescan_group['prediction_max']
        assert rescan_group['underestimate_count']+rescan_group['overestimate_count']<=rescan_group['votes']


def test_physical_bounds_equal_direct_scoring(session):
    from scanproof.missing_boost.service import rescan_measurement_uncertainty
    from scanproof.page_probes.service import rescan_perturbation_paths
    rescan_paths=rescan_perturbation_paths(session.replay.live[0],session.geometry)
    rescan_reported=rescan_measurement_uncertainty(session.model,rescan_paths)
    for rescan_item,expected in zip(rescan_reported,rescan_paths,strict=True):
        rescan_estimate=session.model.predict(expected['upper_input'])
        assert rescan_item['forecast_at_high']==pytest.approx(rescan_estimate,abs=1e-8)
        assert rescan_item['forecast_at_high']-rescan_item['forecast_at_low']==rescan_item['marginal_difference']
    assert not rescan_measurement_uncertainty(session.model,[])


def test_attribution_shares_reconcile(session):
    from scanproof.missing_boost.service import rescan_attribution_breakdown
    row=next(iter(session.live_signals.values()))
    rescan_facts=rescan_attribution_breakdown(session.model,row)
    rescan_magnitudes=[abs(rescan_item['difference']) for rescan_item in rescan_facts]
    assert rescan_magnitudes==sorted(rescan_magnitudes,reverse=True)
    expected=1 if any(rescan_magnitudes) else 0
    assert sum(row['share'] for row in rescan_facts)==pytest.approx(expected)
