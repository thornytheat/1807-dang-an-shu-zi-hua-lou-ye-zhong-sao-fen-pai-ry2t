from dataclasses import replace
from datetime import timedelta
from scanproof.scanning_log.service import rescan_for_decision, rescan_revision_chain,rescan_embargo_audit
from scanproof.scanning_log.timeline import rescan_visible_versions


def test_future_correction_cannot_reach_training(session):
    # TRAP-42
    rescan_original=session.replay.fit.booked[0]
    rescan_future=replace(rescan_original,revision=99,received=session.clock.scored+timedelta(days=1),outcome=999.)
    rescan_second=rescan_for_decision(session.source.rows+(rescan_future,),session.clock)
    assert rescan_second.fit.booked==session.replay.fit.booked
    assert rescan_second.calibration.booked==session.replay.calibration.booked
    assert rescan_second.audit.booked==session.replay.audit.booked


def test_windows_never_share_an_identity(session):
    rescan_groups=[session.replay.fit.row_keys(),session.replay.calibration.row_keys(),session.replay.audit.row_keys()]
    assert all(rescan_groups[i].isdisjoint(rescan_groups[j]) for i in range(len(rescan_groups)) for j in range(i+1,len(rescan_groups)))
    assert sum(map(len,rescan_groups))==rescan_embargo_audit(session.replay)['eligible']


def test_late_delivery_retained_in_report(session):
    rescan_delays=[rescan_reason for window in (session.replay.fit,session.replay.calibration,session.replay.audit) for _,rescan_reason in window.excluded]
    assert 'LATE_DELIVERY' in rescan_delays
    assert 'EMBARGO' in rescan_delays
    assert 'LABEL_NOT_MATURE' in rescan_delays


def test_revision_chain_marks_future_unavailable(session):
    rescan_original=next(row for row in session.replay.live if row.revision>1)
    rescan_history=rescan_revision_chain(session.source.rows,rescan_original.reference,session.clock.scored)
    assert [row['state'] for row in rescan_history]==['已替代','使用中','未到达']
    assert rescan_history[1]['revision']==rescan_original.revision


def test_order_of_delivery_does_not_change_replay(session):
    rescan_reversed_replay=rescan_for_decision(reversed(session.source.rows),session.clock)
    assert rescan_reversed_replay.fit.booked==session.replay.fit.booked
    assert rescan_reversed_replay.live==session.replay.live


def test_event_and_receipt_must_both_be_visible(session):
    # TRAP-23
    rescan_record=session.replay.live[0]
    rescan_later=replace(rescan_record,received=session.clock.scored+timedelta(minutes=1))
    assert not rescan_visible_versions([rescan_later],session.clock.scored)
    assert rescan_visible_versions([rescan_record],session.clock.scored)==(rescan_record,)


def test_clock_reconciles_every_stored_revision(session):
    from scanproof.scanning_log.service import rescan_clock_diagnostics
    rescan_total=rescan_clock_diagnostics(session.source.rows,session.replay,session.clock)
    assert rescan_total['total']==len(session.source.rows)
    assert rescan_total['by_status']['FUTURE']>=1
    assert rescan_total['by_status']['SUPERSEDED']>=1
    assert rescan_total['queued']==len(session.replay.live)
    assert rescan_total['changes'][0]['excluded_revision']==3


def test_comparison_replays_selected_document(session):
    from scanproof.scanning_log.service import rescan_cutoff_comparison
    ticket=next(rescan_item for rescan_item in session.replay.live if rescan_item.revision==2)
    rescan_result=rescan_cutoff_comparison(session.source.rows,ticket.reference,session.clock.fit_end,session.clock.scored)
    assert rescan_result['before'] is None
    assert rescan_result['after']['revision']==2
    assert rescan_result['changed']
    rescan_same=rescan_cutoff_comparison(session.source.rows,ticket.reference,session.clock.scored,session.clock.scored)
    assert rescan_same['before']==rescan_same['after']
    assert not rescan_same['changed']


def test_overlapping_identity_removed_even_when_event_is_revised(session):
    from scanproof.scanning_log.contracts import rescan_Window
    from scanproof.scanning_log.timeline import rescan_drop_overlaps
    rescan_record=session.replay.calibration.booked[0]
    window=rescan_Window('later',(session.clock.fit_end,session.clock.calibration_end),(rescan_record,),())
    after=rescan_drop_overlaps(window,{rescan_record.reference})
    assert after.count()==0
    assert after.excluded==((rescan_record.reference,'ALREADY_SEEN'),)
