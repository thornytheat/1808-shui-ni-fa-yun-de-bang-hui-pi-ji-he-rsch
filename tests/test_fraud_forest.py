from dataclasses import replace
import numpy as np
import pytest
from tareproof.fraud_forest.service import tare_fit,tare_paired,tare_local_sensitivity
from tareproof.fraud_forest.diagnosis import tare_stable_slice,tare_error_band
from tareproof.tare_features.service import tare_signal_row


def test_batch_and_singleton_agree(session):
    # TRAP-53
    tare_result=tare_stable_slice(session.model,list(session.live_signals.values())[::2])
    assert tare_result['passed'] and tare_result['samples']>=10


def test_shape_validation_rejects_ragged_projection(session):
    with pytest.raises(ValueError,match='列数'):
        session.model.batch(np.ones((7,4)))
    with pytest.raises(ValueError,match='非有限'):
        session.model.batch(np.full((7,8), np.inf))
    assert session.model.batch(np.empty((0,8))).shape==(0,)


def test_model_parameter_signature_has_no_holdout(session):
    tare_matured=tuple(tare_signal_row(row) for row in session.replay.fit.booked)
    assert tare_fit(tare_matured).describe()==session.model.describe()
    tare_modified=replace(tare_matured[0],target=1.-tare_matured[0].target if session.model.classification else tare_matured[0].target+4)
    assert tare_fit((tare_modified,)+tare_matured[1:]).parameters['fit_sha256']!=session.model.parameters['fit_sha256']


def test_duplicate_fit_cannot_silently_change_weight(session):
    row=tare_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='重复'):
        tare_fit([row]*13)


def test_sensitivity_matches_independent_probe(session):
    ticket=next(iter(session.live_signals.values()))
    tare_base=session.model.predict(ticket.number)
    tare_facts=tare_local_sensitivity(session.model,ticket)
    tare_revised=list(ticket.number)
    tare_revised[0]+=.04
    assert tare_facts[0]['difference']==pytest.approx(session.model.predict(tare_revised)-tare_base,abs=1e-8)
    assert len(tare_facts)==8


def test_training_error_summary_matches_paired_projection(session):
    rows=tuple(tare_signal_row(row) for row in session.replay.fit.booked)
    tare_actual=tare_error_band(session.model,rows)
    tare_comparison=[abs(tare_estimate-row.target) for tare_estimate,row in tare_paired(session.model,rows) if not row.censored]
    assert tare_actual['count']==len(tare_comparison)
    assert tare_actual['maximum']==max(tare_comparison)


def test_grouped_effects_match_raw_training(session):
    from tareproof.fraud_forest.service import tare_grouped_fit_effects
    tare_groups=tare_grouped_fit_effects(session.model,session.training)
    expected=sum(not tare_record.censored for tare_record in session.training)
    assert sum(tare_group['votes'] for tare_group in tare_groups)==expected
    for tare_group in tare_groups:
        assert tare_group['prediction_min']<=tare_group['prediction_max']
        assert tare_group['underestimate_count']+tare_group['overestimate_count']<=tare_group['votes']


def test_physical_bounds_equal_direct_scoring(session):
    from tareproof.fraud_forest.service import tare_measurement_uncertainty
    from tareproof.tare_features.service import tare_perturbation_paths
    tare_paths=tare_perturbation_paths(session.replay.live[0],session.geometry)
    tare_reported=tare_measurement_uncertainty(session.model,tare_paths)
    for item,expected in zip(tare_reported,tare_paths,strict=True):
        tare_estimate=session.model.predict(expected['upper_input'])
        assert item['forecast_at_high']==pytest.approx(tare_estimate,abs=1e-8)
        assert item['forecast_at_high']-item['forecast_at_low']==item['marginal_difference']
    assert not tare_measurement_uncertainty(session.model,[])


def test_attribution_shares_reconcile(session):
    from tareproof.fraud_forest.service import tare_attribution_breakdown
    row=next(iter(session.live_signals.values()))
    tare_facts=tare_attribution_breakdown(session.model,row)
    tare_magnitudes=[abs(item['difference']) for item in tare_facts]
    assert tare_magnitudes==sorted(tare_magnitudes,reverse=True)
    expected=1 if any(tare_magnitudes) else 0
    assert sum(row['share'] for row in tare_facts)==pytest.approx(expected)
