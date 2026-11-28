from dataclasses import replace
import numpy as np
import pytest
from tareproof.tare_evaluation.service import tare_calibrate,tare_evaluate,tare_average_precision,tare_benchmark,tare_residual_radius
from tareproof.tare_evaluation.calibration import tare_stable_probability


def test_empty_calibration_signals_manual_review(session):
    tare_rule=tare_calibrate([],session.model.classification)
    assert tare_rule.status=='NO_LABELS' and tare_rule.count==0
    tare_result=tare_evaluate([],tare_rule,0.,session.model.classification)
    assert tare_result.model is None and tare_result.baseline is None and tare_result.count==0


def test_class_prior_never_explodes():
    # TRAP-43
    assert tare_average_precision([(.9,0),(.2,0)]) is None
    assert tare_average_precision([(.9,1),(.2,0)])==1.
    assert tare_average_precision([(.9,1),(.9,0)])==.5


def test_probability_extremes_against_reference():
    values=tare_stable_probability([-500.,0.,500.])
    assert np.isfinite(values).all()
    assert values[0]==pytest.approx(7.124576406741286e-218,rel=1e-12,abs=0.)
    assert values[1:].tolist()==[.5,1.]


def test_quantile_rank_preserves_ties():
    assert tare_residual_radius([3,1,7,2,2])==7.
    assert tare_residual_radius([.5])==.5
    assert tare_residual_radius([])==0.


def test_benchmark_uses_median_or_probability():
    assert tare_benchmark([1,1,100],False)==1
    assert tare_benchmark([0,1,1],True)==pytest.approx(2/3)
    with pytest.raises(ValueError,match='成熟'):
        tare_benchmark([],False)


def test_audit_compares_same_eligible_people(session):
    row=session.validation.public()
    assert row['count']>25
    assert row['model']>=0 and row['baseline']>0
    assert sum(tare_group['n'] for tare_group in row['strata'])==row['count']
    assert sum(tare_group['covered'] for tare_group in row['strata'])==row['covered']


def test_censoring_excludes_truth_from_audit(session):
    tare_anchor=next(iter(session.live_signals.values()))
    tare_pair=[(.9,replace(tare_anchor,target=1.,censored=True))]
    assert tare_evaluate(tare_pair,session.calibration,.5,session.model.classification).count==0


def test_residual_bias_respects_cutoff_and_censor(session):
    from tareproof.tare_evaluation.service import tare_audit_residuals
    tare_anchor=next(iter(session.live_signals.values()))
    tare_known=replace(tare_anchor,target=.8,censored=False)
    pairs=[(.5,tare_known),(.9,replace(tare_known,censored=True))]
    report=tare_audit_residuals(pairs,session.calibration)
    assert report['bias']==session.calibration.apply(.5)-.8
    assert report['bands'][0]['observed']==1
    assert report['coverage'] in (0.,1.)


def test_reliability_bins_preserve_octet_counts(session):
    from tareproof.tare_evaluation.service import tare_reliability_points
    tare_anchor=next(iter(session.live_signals.values()))
    tare_given=[(p,replace(tare_anchor,target=float(i%2))) for i,p in enumerate([0.,.08,.19,.2,.5,.73,.95,1.])]
    tare_output=tare_reliability_points(tare_given,session.calibration)
    if session.model.classification:
        assert sum(x['n'] for x in tare_output)==len(tare_given)
        assert tare_output[-1]['bounds']==[.8,1.]
        assert all(item['predicted'] is None for item in tare_output if item['n']==0)
    else:
        assert tare_output==[]


def test_threshold_grid_scores_instead_of_guessing(session):
    from tareproof.tare_evaluation.service import tare_choose_operating_threshold
    tare_anchor=next(iter(session.live_signals.values()))
    tare_measured=[(.1,replace(tare_anchor,target=0.)),(.7,replace(tare_anchor,target=1.))]
    with pytest.raises(ValueError,match='正'):
        tare_choose_operating_threshold(tare_measured,session.calibration,missed_cost=0)
    tare_result=tare_choose_operating_threshold(tare_measured,session.calibration)
    if session.model.classification:
        tare_best=tare_result['minimum']
        assert tare_best['dispatch_loss']==min(item['dispatch_loss'] for item in tare_result['grid'])
    else:
        assert tare_result is None
