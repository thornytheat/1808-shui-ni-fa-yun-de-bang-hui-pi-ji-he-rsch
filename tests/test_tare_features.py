from dataclasses import replace
import numpy as np
import pytest
from tareproof.tare_features.service import tare_signal_row,tare_learn_geometry,tare_as_matrix,tare_support_check,tare_feature_facts,tare_FEATURE_NAMES,tare_to_standard


def test_zero_spread_is_well_defined(session):
    # TRAP-32
    tare_position=tare_signal_row(session.replay.fit.booked[0])
    tare_shape=tare_learn_geometry([tare_position]*15)
    assert tuple(tare_shape.scales)==(1.,)*8
    assert set(tare_shape.constant)==set(tare_FEATURE_NAMES)
    assert np.array_equal(tare_to_standard(tare_position.number,tare_shape), np.zeros(8))


def test_domain_signals_attach_numeric_evidence(session):
    ticket=session.replay.live[0]
    signal=tare_signal_row(ticket)
    tare_facts=tare_feature_facts(ticket.readings)
    assert len(signal.number)==8 and len(tare_facts)==4
    assert [tare_fact['raw'] for tare_fact in tare_facts]==list(ticket.readings)
    assert tare_facts[0]['derived']==round(signal.number[4],5)


def test_ood_can_veto_a_high_point_forecast(session):
    # TRAP-44
    signal=tare_signal_row(replace(session.replay.live[0],readings=(1e3,)*4))
    report=tare_support_check(signal,session.geometry,{signal.area})
    assert 'OUTSIDE_READING_ENVELOPE' in report.reasons
    assert report.novelty>4.2
    assert tare_FEATURE_NAMES[0] in report.contributing


def test_no_training_peek_into_candidates(session):
    tare_fit=[tare_signal_row(row) for row in session.replay.fit.booked]
    assert tare_learn_geometry(tare_fit)==session.geometry
    tare_extended=tare_learn_geometry(tare_fit+[replace(tare_fit[0],number=(9000.,)*8)]*len(tare_fit))
    assert tare_extended.centers!=session.geometry.centers


def test_unknown_area_requires_review(session):
    row=tare_signal_row(session.replay.live[0])
    tare_result=tare_support_check(row,session.geometry,set())
    assert not tare_result.accepted and 'AREA_WITHOUT_HISTORY' in tare_result.reasons


def test_empty_and_nonfinite_matrix_rejected(session):
    with pytest.raises(ValueError,match='非空'):
        tare_as_matrix([])
    row=tare_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='非有限'):
        tare_as_matrix([replace(row,number=(float('nan'),)*8)])


def test_physical_probe_updates_dependent_features(session):
    from tareproof.tare_features.service import tare_perturbation_paths
    ticket=session.replay.live[0]
    tare_details=tare_perturbation_paths(ticket,session.geometry)
    assert len(tare_details)==4
    assert tuple(row['original'] for row in tare_details)==ticket.readings
    for tare_index,tare_check in enumerate(tare_details):
        assert tare_check['upper_input'][tare_index]>tare_check['lower_input'][tare_index]
        assert tare_check['field'] in tare_check['affected']
        assert tare_check['span_movement']>0
    assert any(len(row['affected'])>1 for row in tare_details)


def test_perturbation_reads_physical_lower_bound(session):
    from tareproof.tare_features.service import tare_perturbation_paths
    tare_original=session.replay.live[0]
    tare_at_zero=replace(tare_original,readings=(0.,*tare_original.readings[1:]))
    tare_first=tare_perturbation_paths(tare_at_zero,session.geometry)[0]
    assert tare_first['low']==0.
    assert tare_first['low']==tare_first['original']<tare_first['high']
    assert tare_first['lower_input']==tare_signal_row(tare_at_zero).number


def test_quality_flags_shift_without_refitting(session):
    from tareproof.tare_features.service import tare_feature_quality
    tare_roster=list(session.training)
    tare_standard=tare_feature_quality(tare_roster,session.geometry)
    tare_addition=replace(tare_roster[0],number=(1000.,)*8)
    tare_modified=tare_feature_quality(tare_roster+[tare_addition],session.geometry)
    assert all(tare_new['max_robust_distance']>tare_prior['max_robust_distance'] for tare_new,tare_prior in zip(tare_modified,tare_standard,strict=True))
    assert [row['feature'] for row in tare_standard]==list(tare_FEATURE_NAMES)
