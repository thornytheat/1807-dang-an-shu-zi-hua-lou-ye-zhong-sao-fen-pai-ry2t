from dataclasses import replace
import pytest
from scanproof.rescan_assignment.service import rescan_build_plan,rescan_affected,rescan_demand_and_limits
from scanproof.profile import rescan_BASE_CAPACITY,rescan_AREA_NAMES


def test_default_reservation_reconciles(session):
    # TRAP-24
    plan=rescan_build_plan(session.candidates,rescan_BASE_CAPACITY)
    rescan_used=sum(rescan_entry.units for rescan_entry in plan.queue)
    assert rescan_used>0
    assert rescan_used+plan.remaining==rescan_BASE_CAPACITY
    assert rescan_used==sum(value for _,value in plan.area_usage)
    assert all(rescan_entry.units in (0,rescan_entry.candidate.request) for rescan_entry in plan.queue)


def test_zero_capacity_has_no_phantom_reservations(session):
    rescan_result=rescan_build_plan(session.candidates,0)
    assert rescan_result.remaining==0 and rescan_result.summary()['used']==0
    assert 'scheduled' not in rescan_result.summary()['states']
    assert rescan_result.summary()['total']==len(session.candidates)


def test_rule_order_is_explicit_when_failures_overlap(session):
    # TRAP-19
    rescan_force=replace(session.candidates[0],reasons=('HARD_REVIEW','SECOND_REASON'),prediction=0.)
    rescan_item=rescan_build_plan([rescan_force],0,[rescan_force.area]).queue[0]
    assert rescan_item.state=='manual'
    assert rescan_item.resolution==('HARD_REVIEW','SECOND_REASON')


def test_scope_changes_preserve_other_singletons(session):
    area=rescan_AREA_NAMES[0]
    rescan_narrow=rescan_build_plan(session.candidates,rescan_BASE_CAPACITY,[area])
    assert 'held' in rescan_narrow.summary()['states']
    assert all(rescan_entry.candidate.area!=area for rescan_entry in rescan_narrow.queue if rescan_entry.state=='scheduled')


def test_reordering_does_not_reassign_capacity(session):
    rescan_standard=rescan_build_plan(session.candidates,rescan_BASE_CAPACITY)
    rescan_reversed_result=rescan_build_plan(reversed(session.candidates),rescan_BASE_CAPACITY)
    assert rescan_standard==rescan_reversed_result
    assert rescan_affected(rescan_standard,rescan_reversed_result)==[]


def test_invalid_capacity_or_zone_fails_closed(session):
    for rescan_bad in (-1,True,5001,3.5):
        with pytest.raises(ValueError,match='容量'):
            rescan_build_plan(session.candidates,rescan_bad)
    with pytest.raises(ValueError,match='分区'):
        rescan_build_plan(session.candidates,0,['不存在'])


def test_domain_fixture_crosses_hold_rule(session):
    rescan_checked=[rescan_demand_and_limits(rescan_item.readings,10.,(3.,18.)) for rescan_item in session.replay.live]
    assert all(request>0 and rescan_deadline>0 for request,rescan_deadline,_,_,_ in rescan_checked)
    assert any(rescan_reasons for _,_,_,_,rescan_reasons in rescan_checked)


def test_capacity_sensitivity_matches_exact_counterfactual(session):
    from scanproof.rescan_assignment.service import rescan_reserve_sensitivity
    rescan_checkpoints=rescan_reserve_sensitivity(session.candidates,rescan_BASE_CAPACITY,())
    assert rescan_checkpoints[0]['capacity']==0 and rescan_checkpoints[0]['routed']==[]
    for before,after in zip(rescan_checkpoints,rescan_checkpoints[1:]):
        assert before['capacity']<after['capacity']
        assert after['used']+after['remaining']==after['capacity']
        assert len(set(after['routed']))==len(after['routed'])
        assert set(after['gained'])==set(after['routed'])-set(before['routed'])
        assert set(after['lost'])==set(before['routed'])-set(after['routed'])


def test_area_impact_accounts_for_reallocation(session):
    from scanproof.rescan_assignment.service import rescan_availability_impact
    rescan_default=rescan_build_plan(session.candidates,rescan_BASE_CAPACITY)
    for rescan_result in rescan_availability_impact(session.candidates,rescan_BASE_CAPACITY):
        assert rescan_result['released_from_area']==dict(rescan_default.area_usage)[rescan_result['area']]
        after=rescan_build_plan(session.candidates,rescan_BASE_CAPACITY,[rescan_result['area']])
        assert rescan_result['released']==rescan_default.remaining-after.remaining
        assert rescan_result['affected']==len(rescan_affected(rescan_default,after))
