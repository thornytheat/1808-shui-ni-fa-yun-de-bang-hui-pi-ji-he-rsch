from dataclasses import replace
from datetime import timedelta
from tareproof.axle_snap.service import tare_for_decision, tare_revision_chain,tare_embargo_audit
from tareproof.axle_snap.timeline import tare_visible_versions


def test_future_correction_cannot_reach_training(session):
    # TRAP-42
    tare_original=session.replay.fit.booked[0]
    tare_future=replace(tare_original,revision=99,received=session.clock.scored+timedelta(days=1),outcome=999.)
    tare_second=tare_for_decision(session.source.rows+(tare_future,),session.clock)
    assert tare_second.fit.booked==session.replay.fit.booked
    assert tare_second.calibration.booked==session.replay.calibration.booked
    assert tare_second.audit.booked==session.replay.audit.booked


def test_windows_never_share_an_identity(session):
    tare_groups=[session.replay.fit.row_keys(),session.replay.calibration.row_keys(),session.replay.audit.row_keys()]
    assert all(tare_groups[i].isdisjoint(tare_groups[j]) for i in range(len(tare_groups)) for j in range(i+1,len(tare_groups)))
    assert sum(map(len,tare_groups))==tare_embargo_audit(session.replay)['eligible']


def test_late_delivery_retained_in_report(session):
    tare_delays=[tare_reason for window in (session.replay.fit,session.replay.calibration,session.replay.audit) for _,tare_reason in window.excluded]
    assert 'LATE_DELIVERY' in tare_delays
    assert 'EMBARGO' in tare_delays
    assert 'LABEL_NOT_MATURE' in tare_delays


def test_revision_chain_marks_future_unavailable(session):
    tare_original=next(row for row in session.replay.live if row.revision>1)
    tare_history=tare_revision_chain(session.source.rows,tare_original.reference,session.clock.scored)
    assert [row['state'] for row in tare_history]==['已替代','使用中','未到达']
    assert tare_history[1]['revision']==tare_original.revision


def test_order_of_delivery_does_not_change_replay(session):
    tare_reversed_replay=tare_for_decision(reversed(session.source.rows),session.clock)
    assert tare_reversed_replay.fit.booked==session.replay.fit.booked
    assert tare_reversed_replay.live==session.replay.live


def test_event_and_receipt_must_both_be_visible(session):
    # TRAP-23
    tare_record=session.replay.live[0]
    tare_later=replace(tare_record,received=session.clock.scored+timedelta(minutes=1))
    assert not tare_visible_versions([tare_later],session.clock.scored)
    assert tare_visible_versions([tare_record],session.clock.scored)==(tare_record,)


def test_clock_reconciles_every_stored_revision(session):
    from tareproof.axle_snap.service import tare_clock_diagnostics
    tare_total=tare_clock_diagnostics(session.source.rows,session.replay,session.clock)
    assert tare_total['total']==len(session.source.rows)
    assert tare_total['by_status']['FUTURE']>=1
    assert tare_total['by_status']['SUPERSEDED']>=1
    assert tare_total['queued']==len(session.replay.live)
    assert tare_total['changes'][0]['excluded_revision']==3


def test_comparison_replays_selected_document(session):
    from tareproof.axle_snap.service import tare_cutoff_comparison
    ticket=next(item for item in session.replay.live if item.revision==2)
    tare_result=tare_cutoff_comparison(session.source.rows,ticket.reference,session.clock.fit_end,session.clock.scored)
    assert tare_result['before'] is None
    assert tare_result['after']['revision']==2
    assert tare_result['changed']
    tare_same=tare_cutoff_comparison(session.source.rows,ticket.reference,session.clock.scored,session.clock.scored)
    assert tare_same['before']==tare_same['after']
    assert not tare_same['changed']


def test_overlapping_identity_removed_even_when_event_is_revised(session):
    from tareproof.axle_snap.contracts import tare_Window
    from tareproof.axle_snap.timeline import tare_drop_overlaps
    tare_record=session.replay.calibration.booked[0]
    window=tare_Window('later',(session.clock.fit_end,session.clock.calibration_end),(tare_record,),())
    after=tare_drop_overlaps(window,{tare_record.reference})
    assert after.count()==0
    assert after.excluded==((tare_record.reference,'ALREADY_SEEN'),)
