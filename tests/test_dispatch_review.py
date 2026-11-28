from dataclasses import replace
import pytest
from tareproof.dispatch_review.service import tare_build_plan,tare_affected,tare_demand_and_limits
from tareproof.profile import tare_BASE_CAPACITY,tare_AREA_NAMES


def test_default_reservation_reconciles(session):
    # TRAP-24
    plan=tare_build_plan(session.candidates,tare_BASE_CAPACITY)
    tare_used=sum(tare_entry.units for tare_entry in plan.queue)
    assert tare_used>0
    assert tare_used+plan.remaining==tare_BASE_CAPACITY
    assert tare_used==sum(value for _,value in plan.area_usage)
    assert all(tare_entry.units in (0,tare_entry.candidate.request) for tare_entry in plan.queue)


def test_zero_capacity_has_no_phantom_reservations(session):
    tare_result=tare_build_plan(session.candidates,0)
    assert tare_result.remaining==0 and tare_result.summary()['used']==0
    assert 'scheduled' not in tare_result.summary()['states']
    assert tare_result.summary()['total']==len(session.candidates)


def test_rule_order_is_explicit_when_failures_overlap(session):
    # TRAP-19
    tare_force=replace(session.candidates[0],reasons=('HARD_REVIEW','SECOND_REASON'),prediction=0.)
    item=tare_build_plan([tare_force],0,[tare_force.area]).queue[0]
    assert item.state=='manual'
    assert item.resolution==('HARD_REVIEW','SECOND_REASON')


def test_scope_changes_preserve_other_singletons(session):
    area=tare_AREA_NAMES[0]
    tare_narrow=tare_build_plan(session.candidates,tare_BASE_CAPACITY,[area])
    assert 'held' in tare_narrow.summary()['states']
    assert all(tare_entry.candidate.area!=area for tare_entry in tare_narrow.queue if tare_entry.state=='scheduled')


def test_reordering_does_not_reassign_capacity(session):
    tare_standard=tare_build_plan(session.candidates,tare_BASE_CAPACITY)
    tare_reversed_result=tare_build_plan(reversed(session.candidates),tare_BASE_CAPACITY)
    assert tare_standard==tare_reversed_result
    assert tare_affected(tare_standard,tare_reversed_result)==[]


def test_invalid_capacity_or_zone_fails_closed(session):
    for tare_bad in (-1,True,5001,3.5):
        with pytest.raises(ValueError,match='容量'):
            tare_build_plan(session.candidates,tare_bad)
    with pytest.raises(ValueError,match='分区'):
        tare_build_plan(session.candidates,0,['不存在'])


def test_domain_fixture_crosses_hold_rule(session):
    tare_checked=[tare_demand_and_limits(item.readings,10.,(3.,18.)) for item in session.replay.live]
    assert all(request>0 and tare_deadline>0 for request,tare_deadline,_,_,_ in tare_checked)
    assert any(tare_reasons for _,_,_,_,tare_reasons in tare_checked)


def test_capacity_sensitivity_matches_exact_counterfactual(session):
    from tareproof.dispatch_review.service import tare_reserve_sensitivity
    tare_checkpoints=tare_reserve_sensitivity(session.candidates,tare_BASE_CAPACITY,())
    assert tare_checkpoints[0]['capacity']==0 and tare_checkpoints[0]['routed']==[]
    for before,after in zip(tare_checkpoints,tare_checkpoints[1:]):
        assert before['capacity']<after['capacity']
        assert after['used']+after['remaining']==after['capacity']
        assert len(set(after['routed']))==len(after['routed'])
        assert set(after['gained'])==set(after['routed'])-set(before['routed'])
        assert set(after['lost'])==set(before['routed'])-set(after['routed'])


def test_area_impact_accounts_for_reallocation(session):
    from tareproof.dispatch_review.service import tare_availability_impact
    tare_default=tare_build_plan(session.candidates,tare_BASE_CAPACITY)
    for tare_result in tare_availability_impact(session.candidates,tare_BASE_CAPACITY):
        assert tare_result['released_from_area']==dict(tare_default.area_usage)[tare_result['area']]
        after=tare_build_plan(session.candidates,tare_BASE_CAPACITY,[tare_result['area']])
        assert tare_result['released']==tare_default.remaining-after.remaining
        assert tare_result['affected']==len(tare_affected(tare_default,after))
