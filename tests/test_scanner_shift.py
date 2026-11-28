import math
from scanproof.scanner_shift.service import rescan_fit_breaks,rescan_hist_counts,rescan_psi,rescan_watch,rescan_largest_contributors
from scanproof.page_probes.service import rescan_signal_row


def test_constant_baseline_keeps_off_center_buckets():
    reference=[12.]*20
    cuts=rescan_fit_breaks(reference)
    assert len(cuts)==2
    assert rescan_hist_counts(reference,cuts).tolist()==[0,20,0]
    assert rescan_hist_counts([11.,12.,15.],cuts).tolist()==[1,1,1]


def test_psi_empty_live_is_defined():
    assert rescan_psi([0,15,5],[0,0,0])==0
    assert rescan_psi([0,15,5],[0,15,5])==0


def test_psi_compares_known_distribution():
    expected=(8.5/10-1.5/10)*math.log(8.5/1.5)+(1.5/10-8.5/10)*math.log(1.5/8.5)
    assert math.isclose(rescan_psi([1,8],[8,1]),expected)


def test_area_totals_are_reconciled(session):
    report=session.shift.public()
    assert sum(row['current'] for row in report['areas'])==report['live_count']
    assert sum(row['outside'] for row in report['areas'])==report['outside']
    assert all(sum(rescan_entry['current_buckets'])==report['live_count'] for rescan_entry in report['features'])


def test_missing_live_batch_does_not_raise_alarm(session):
    reference=[rescan_signal_row(row) for row in session.replay.fit.booked]
    rescan_empty=rescan_watch(reference,(),session.geometry)
    assert rescan_empty.level=='EMPTY' and rescan_empty.reviewed==0
    assert all(value.divergence==0 for value in rescan_empty.features)


def test_report_preserves_training_fences(session):
    reference=[rescan_signal_row(row) for row in session.replay.fit.booked]
    rescan_empty=rescan_watch(reference,(),session.geometry)
    rescan_full=rescan_largest_contributors(session.shift,take=8)
    rescan_limits={rescan_entry.column:rescan_entry.cuts for rescan_entry in rescan_empty.features}
    assert all(tuple(rescan_entry['cuts'])==rescan_limits[rescan_entry['feature']] for rescan_entry in rescan_full)


def test_area_drill_down_preserves_only_same_work_area(session):
    from scanproof.scanner_shift.service import rescan_conditional_population
    reference=session.training
    live=tuple(session.live_signals.values())
    report=rescan_conditional_population(session.shift,reference,live)
    assert sum(row['source'] for row in report)==len(reference)
    assert sum(row['present'] for row in report)==len(live)
    for rescan_subset in report:
        assert len(rescan_subset['variables'])==8
        for rescan_variable in rescan_subset['variables']:
            assert rescan_variable['excess']==rescan_variable['conditional_psi']-rescan_variable['global_psi']


def test_composition_variation_has_exact_limit(session):
    from scanproof.scanner_shift.service import rescan_isolate_mix
    rescan_full=session.training
    rescan_left=rescan_full[0].area
    rescan_first=[rescan_part for rescan_part in rescan_full if rescan_part.area==rescan_left]
    rescan_rest=[rescan_part for rescan_part in rescan_full if rescan_part.area!=rescan_left]
    assert rescan_isolate_mix(rescan_first,rescan_rest)['balance']>0.999
    assert rescan_isolate_mix(rescan_first,rescan_first)['balance']==0.
    assert rescan_isolate_mix(rescan_first,[])['focus'] is None


def test_reason_counters_match_ood_gate(session):
    from scanproof.scanner_shift.service import rescan_paired_historical_reasons
    live=tuple(session.live_signals.values())
    values=rescan_paired_historical_reasons(live,session.geometry,session.training)
    expected=session.shift.abnormal
    assert values['items']==len(live) and values['review']==expected
    assert values['furthest']>1
    assert sum(values['reasons'].values())>=expected
