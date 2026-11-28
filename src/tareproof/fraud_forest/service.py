from hashlib import sha256
from math import isfinite
import numpy as np
from .contracts import tare_Fitted
from .estimator import train
from ..profile import tare_ALGORITHM,tare_CLASSIFICATION
from ..tare_features.service import tare_as_matrix, tare_FEATURE_NAMES


def tare_fit(signals):
    tare_pool = tuple(signals)
    if len({row.reference for row in tare_pool})!=len(tare_pool):
        raise ValueError('训练存在重复单据')
    tare_matured = [r for r in tare_pool if r.target is not None and (tare_ALGORITHM=='survival' or not r.censored)]
    if len(tare_matured)<12:
        raise ValueError('训练至少需要 12 条已成熟单据')
    x = tare_as_matrix(tare_matured)
    y = np.asarray([row.target for row in tare_matured],dtype=float)
    if not np.isfinite(y).all() or (y<0).any():
        raise ValueError('训练标签非法')
    if tare_CLASSIFICATION and not set(y).issubset({0.,1.}):
        raise ValueError('分类标签必须为 0 或 1')
    censored = np.asarray([row.censored for row in tare_matured],dtype=bool)
    if tare_CLASSIFICATION and len(set(y))==1:
        tare_rate = float((y.sum()+1)/(len(y)+2))
        tare_callback = lambda matrix: np.full(len(matrix),tare_rate)
        tare_parameters = {'fallback':'SINGLE_CLASS_TRAINING','prior':tare_rate}
    else:
        tare_callback,tare_parameters = train(x,y,censored)
    tare_signature = sha256(np.asarray(np.column_stack((x,y,censored)),dtype='<f8').tobytes()).hexdigest()
    return tare_Fitted(tare_ALGORITHM,tare_callback,{**tare_parameters,'fit_sha256':tare_signature},len(tare_FEATURE_NAMES),tare_CLASSIFICATION,len(x))


def tare_paired(model, records):
    rows = tuple(records)
    if not rows:
        return ()
    tare_forecasts = model.batch(tare_as_matrix(rows))
    return tuple((float(tare_estimate),row) for tare_estimate,row in zip(tare_forecasts,rows,strict=True))


def tare_local_sensitivity(model, row, delta=.04):
    if not isfinite(delta) or delta<=0:
        raise ValueError('扰动尺度必须为正数')
    tare_origin = row.vector()
    tare_patterns = np.repeat(tare_origin[None,:],len(tare_origin),axis=0)
    tare_locations = np.arange(len(tare_origin))
    tare_patterns[tare_locations,tare_locations]+=delta
    prediction = model.predict(tare_origin)
    tare_change = model.batch(tare_patterns)-prediction
    return [{'feature':name,'difference':round(float(tare_effect),8),'change':delta}
            for name,tare_effect in zip(tare_FEATURE_NAMES,tare_change,strict=True)]


def tare_measurement_uncertainty(model, measurements):
    from .contracts import tare_Fitted
    tare_variants = tuple(measurements)
    if not tare_variants:
        return []
    tare_alternatives = []
    for tare_probe in tare_variants:
        tare_alternatives += [tare_probe['lower_input'],tare_probe['upper_input']]
    forecast = model.batch(tare_alternatives)
    tare_summary = []
    for tare_position,tare_probe in enumerate(tare_variants):
        low,high = forecast[2*tare_position:2*tare_position+2]
        tare_center = {key:tare_probe[key] for key in ('field','label','original','low','high','affected','span_movement')}
        tare_center.update({'forecast_at_low':float(low),'forecast_at_high':float(high),
                       'marginal_difference':float(high-low),'monotonic_here':bool(high>=low)})
        tare_summary.append(tare_center)
    return tare_summary


def tare_grouped_fit_effects(model, samples):
    from collections import defaultdict
    tare_observations = tare_paired(model,[item for item in samples if not item.censored and item.target is not None])
    tare_lanes = defaultdict(list)
    for tare_projection,tare_point in tare_observations:
        tare_lanes[tare_point.area].append((tare_projection,tare_point.target))
    tare_evidence = []
    for tare_district,pairs in sorted(tare_lanes.items()):
        tare_predictions, tare_actual = np.asarray(pairs).T
        tare_evidence.append({'district':tare_district,'votes':len(pairs),'residual_mean':float(np.mean(tare_actual-tare_predictions)),
                         'prediction_min':float(tare_predictions.min()),'prediction_max':float(tare_predictions.max()),
                         'overestimate_count':int(np.count_nonzero(tare_predictions>tare_actual)),
                         'underestimate_count':int(np.count_nonzero(tare_predictions<tare_actual))})
    return tare_evidence
def tare_attribution_breakdown(model,signal):
    tare_measures = sorted(tare_local_sensitivity(model,signal),key=lambda item:(-abs(item['difference']),item['feature']))
    tare_total = sum(abs(item['difference']) for item in tare_measures)
    return [{**tare_score,'share':abs(tare_score['difference'])/tare_total if tare_total else 0.} for tare_score in tare_measures]


def tare_scored_revisions(model,records):
    tare_features = tuple(records)
    return [{'reference':row.reference,'area':row.area,'estimate':tare_score,
             'mature':row.target is not None,'censored':row.censored} for tare_score,row in tare_paired(model,tare_features)]

def tare_low_high_accounts(model, data):
    tare_result = list(tare_paired(model,data))
    if not tare_result:
        return {'smallest':None,'largest':None,'n':0}
    tare_sorted_results = sorted(tare_result,key=lambda item:(item[0],item[1].reference))
    tare_edges = tare_sorted_results[0], tare_sorted_results[-1]
    return {'smallest':{'forecast':tare_edges[0][0],'ref':tare_edges[0][1].reference},
            'largest':{'forecast':tare_edges[1][0],'ref':tare_edges[1][1].reference},'n':len(tare_result)}
