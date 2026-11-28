from dataclasses import replace
import numpy as np
import pytest
from scanproof.scan_scorecard.service import rescan_calibrate,rescan_evaluate,rescan_average_precision,rescan_benchmark,rescan_residual_radius
from scanproof.scan_scorecard.calibration import rescan_stable_probability


def test_empty_calibration_signals_manual_review(session):
    rescan_rule=rescan_calibrate([],session.model.classification)
    assert rescan_rule.status=='NO_LABELS' and rescan_rule.count==0
    rescan_result=rescan_evaluate([],rescan_rule,0.,session.model.classification)
    assert rescan_result.model is None and rescan_result.baseline is None and rescan_result.count==0


def test_class_prior_never_explodes():
    # TRAP-43
    assert rescan_average_precision([(.9,0),(.2,0)]) is None
    assert rescan_average_precision([(.9,1),(.2,0)])==1.
    assert rescan_average_precision([(.9,1),(.9,0)])==.5


def test_probability_extremes_against_reference():
    values=rescan_stable_probability([-500.,0.,500.])
    assert np.isfinite(values).all()
    assert values[0]==pytest.approx(7.124576406741286e-218,rel=1e-12,abs=0.)
    assert values[1:].tolist()==[.5,1.]


def test_quantile_rank_preserves_ties():
    assert rescan_residual_radius([3,1,7,2,2])==7.
    assert rescan_residual_radius([.5])==.5
    assert rescan_residual_radius([])==0.


def test_benchmark_uses_median_or_probability():
    assert rescan_benchmark([1,1,100],False)==1
    assert rescan_benchmark([0,1,1],True)==pytest.approx(2/3)
    with pytest.raises(ValueError,match='成熟'):
        rescan_benchmark([],False)


def test_audit_compares_same_eligible_people(session):
    row=session.validation.public()
    assert row['count']>25
    assert row['model']>=0 and row['baseline']>0
    assert sum(rescan_group['n'] for rescan_group in row['strata'])==row['count']
    assert sum(rescan_group['covered'] for rescan_group in row['strata'])==row['covered']


def test_censoring_excludes_truth_from_audit(session):
    rescan_anchor=next(iter(session.live_signals.values()))
    rescan_pair=[(.9,replace(rescan_anchor,target=1.,censored=True))]
    assert rescan_evaluate(rescan_pair,session.calibration,.5,session.model.classification).count==0


def test_residual_bias_respects_cutoff_and_censor(session):
    from scanproof.scan_scorecard.service import rescan_audit_residuals
    rescan_anchor=next(iter(session.live_signals.values()))
    rescan_known=replace(rescan_anchor,target=.8,censored=False)
    pairs=[(.5,rescan_known),(.9,replace(rescan_known,censored=True))]
    report=rescan_audit_residuals(pairs,session.calibration)
    assert report['bias']==session.calibration.apply(.5)-.8
    assert report['bands'][0]['observed']==1
    assert report['coverage'] in (0.,1.)


def test_reliability_bins_preserve_octet_counts(session):
    from scanproof.scan_scorecard.service import rescan_reliability_points
    rescan_anchor=next(iter(session.live_signals.values()))
    rescan_given=[(p,replace(rescan_anchor,target=float(i%2))) for i,p in enumerate([0.,.08,.19,.2,.5,.73,.95,1.])]
    rescan_output=rescan_reliability_points(rescan_given,session.calibration)
    if session.model.classification:
        assert sum(x['n'] for x in rescan_output)==len(rescan_given)
        assert rescan_output[-1]['bounds']==[.8,1.]
        assert all(rescan_item['predicted'] is None for rescan_item in rescan_output if rescan_item['n']==0)
    else:
        assert rescan_output==[]


def test_threshold_grid_scores_instead_of_guessing(session):
    from scanproof.scan_scorecard.service import rescan_choose_operating_threshold
    rescan_anchor=next(iter(session.live_signals.values()))
    rescan_measured=[(.1,replace(rescan_anchor,target=0.)),(.7,replace(rescan_anchor,target=1.))]
    with pytest.raises(ValueError,match='正'):
        rescan_choose_operating_threshold(rescan_measured,session.calibration,missed_cost=0)
    rescan_result=rescan_choose_operating_threshold(rescan_measured,session.calibration)
    if session.model.classification:
        rescan_best=rescan_result['minimum']
        assert rescan_best['dispatch_loss']==min(rescan_item['dispatch_loss'] for rescan_item in rescan_result['grid'])
    else:
        assert rescan_result is None
