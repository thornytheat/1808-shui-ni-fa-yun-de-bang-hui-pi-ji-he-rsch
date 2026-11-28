import math
from tareproof.lane_drift.service import tare_fit_breaks,tare_hist_counts,tare_psi,tare_watch,tare_largest_contributors
from tareproof.tare_features.service import tare_signal_row


def test_constant_baseline_keeps_off_center_buckets():
    reference=[12.]*20
    cuts=tare_fit_breaks(reference)
    assert len(cuts)==2
    assert tare_hist_counts(reference,cuts).tolist()==[0,20,0]
    assert tare_hist_counts([11.,12.,15.],cuts).tolist()==[1,1,1]


def test_psi_empty_live_is_defined():
    assert tare_psi([0,15,5],[0,0,0])==0
    assert tare_psi([0,15,5],[0,15,5])==0


def test_psi_compares_known_distribution():
    expected=(8.5/10-1.5/10)*math.log(8.5/1.5)+(1.5/10-8.5/10)*math.log(1.5/8.5)
    assert math.isclose(tare_psi([1,8],[8,1]),expected)


def test_area_totals_are_reconciled(session):
    report=session.shift.public()
    assert sum(row['current'] for row in report['areas'])==report['live_count']
    assert sum(row['outside'] for row in report['areas'])==report['outside']
    assert all(sum(tare_entry['current_buckets'])==report['live_count'] for tare_entry in report['features'])


def test_missing_live_batch_does_not_raise_alarm(session):
    reference=[tare_signal_row(row) for row in session.replay.fit.booked]
    tare_empty=tare_watch(reference,(),session.geometry)
    assert tare_empty.level=='EMPTY' and tare_empty.reviewed==0
    assert all(value.divergence==0 for value in tare_empty.features)


def test_report_preserves_training_fences(session):
    reference=[tare_signal_row(row) for row in session.replay.fit.booked]
    tare_empty=tare_watch(reference,(),session.geometry)
    tare_full=tare_largest_contributors(session.shift,take=8)
    tare_limits={tare_entry.column:tare_entry.cuts for tare_entry in tare_empty.features}
    assert all(tuple(tare_entry['cuts'])==tare_limits[tare_entry['feature']] for tare_entry in tare_full)


def test_area_drill_down_preserves_only_same_work_area(session):
    from tareproof.lane_drift.service import tare_conditional_population
    reference=session.training
    live=tuple(session.live_signals.values())
    report=tare_conditional_population(session.shift,reference,live)
    assert sum(row['source'] for row in report)==len(reference)
    assert sum(row['present'] for row in report)==len(live)
    for tare_subset in report:
        assert len(tare_subset['variables'])==8
        for tare_variable in tare_subset['variables']:
            assert tare_variable['excess']==tare_variable['conditional_psi']-tare_variable['global_psi']


def test_composition_variation_has_exact_limit(session):
    from tareproof.lane_drift.service import tare_isolate_mix
    tare_full=session.training
    tare_left=tare_full[0].area
    tare_first=[tare_part for tare_part in tare_full if tare_part.area==tare_left]
    tare_rest=[tare_part for tare_part in tare_full if tare_part.area!=tare_left]
    assert tare_isolate_mix(tare_first,tare_rest)['balance']>0.999
    assert tare_isolate_mix(tare_first,tare_first)['balance']==0.
    assert tare_isolate_mix(tare_first,[])['focus'] is None


def test_reason_counters_match_ood_gate(session):
    from tareproof.lane_drift.service import tare_paired_historical_reasons
    live=tuple(session.live_signals.values())
    values=tare_paired_historical_reasons(live,session.geometry,session.training)
    expected=session.shift.abnormal
    assert values['items']==len(live) and values['review']==expected
    assert values['furthest']>1
    assert sum(values['reasons'].values())>=expected
