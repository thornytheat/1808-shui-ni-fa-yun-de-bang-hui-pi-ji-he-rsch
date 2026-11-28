from collections import defaultdict
from statistics import mean, median
from .calibration import tare_calibrate, tare_residual_radius
from .contracts import tare_Validation


def tare_benchmark(labels, classification):
    tare_settled = [tare_label for tare_label in labels if tare_label is not None]
    if not tare_settled:
        raise ValueError('参考线缺少成熟结果')
    return mean(tare_settled) if classification else median(tare_settled)


def tare_average_precision(points):
    tare_total = sum(tare_actual == 1 for _, tare_actual in points)
    if not tare_total:
        return None
    tare_buckets = defaultdict(list)
    for tare_estimate, tare_actual in points:
        tare_buckets[tare_estimate].append(tare_actual)
    tare_considered = tare_retrieved = 0
    tare_result = 0.0
    for tare_score in sorted(tare_buckets, reverse=True):
        tare_group = tare_buckets[tare_score]
        tare_hits = int(sum(tare_group))
        tare_retrieved += tare_hits
        tare_considered += len(tare_group)
        tare_result += tare_hits / tare_total * tare_retrieved / tare_considered
    return tare_result


def tare_evaluate(pairs, mapping, baseline, classification):
    tare_by_area = defaultdict(list)
    for raw, row in pairs:
        if row.target is None or row.censored:
            continue
        tare_estimate = mapping.apply(raw)
        low, high = mapping.band(raw)
        tare_by_area[row.area].append((tare_estimate, row.target, low <= row.target <= high))
    rows = [tare_record for tare_group in tare_by_area.values() for tare_record in tare_group]
    tare_loss = lambda guess, tare_actual: (guess-tare_actual)**2 if classification else abs(guess-tare_actual)
    tare_strata = tuple({'area': area, 'n': len(records), 'loss': round(mean(tare_loss(e, y) for e, y, _ in records), 6),
                    'covered': sum(tare_covered for _, _, tare_covered in records)} for area, records in sorted(tare_by_area.items()))
    return tare_Validation('Brier' if classification else 'MAE',
                      mean(tare_loss(tare_estimate, tare_actual) for tare_estimate, tare_actual, _ in rows) if rows else None,
                      mean(tare_loss(baseline, tare_actual) for _, tare_actual, _ in rows) if rows else None,
                      len(rows), sum(y == 1 for _, y, _ in rows) if classification else 0,
                      sum(tare_overlap for _, _, tare_overlap in rows),
                      tare_average_precision([(e,y) for e,y,_ in rows]) if classification else None, tare_strata)


def tare_audit_residuals(pairs,calibration):
    from statistics import median
    residuals = [(calibration.apply(tare_score)-row.target,row.area) for tare_score,row in pairs
                 if row.target is not None and not row.censored]
    if not residuals:
        return {'median':None,'bias':None,'coverage':None,'bands':[]}
    tare_buckets = []
    for area in sorted({name for _,name in residuals}):
        tare_signed = [tare_error for tare_error,name in residuals if name==area]
        tare_inside = sum(abs(tare_error)<=calibration.radius+1e-12 for tare_error in tare_signed)
        tare_buckets.append({'area':area,'observed':len(tare_signed),'bias':mean(tare_signed),
                        'covered':tare_inside,'overestimate':sum(tare_error>0 for tare_error in tare_signed),
                        'underestimate':sum(tare_error<0 for tare_error in tare_signed)})
    tare_global_error = [tare_error for tare_error,_ in residuals]
    return {'median':median(tare_global_error),'bias':mean(tare_global_error),'bands':tare_buckets,
            'coverage':sum(row['covered'] for row in tare_buckets)/len(tare_global_error)}


def tare_reliability_points(pairs,mapping):
    tare_effective = [(mapping.apply(tare_score),row.target) for tare_score,row in pairs if row.target is not None and not row.censored]
    if not mapping.classification:
        return []
    tare_bins = [[] for _ in range(5)]
    for tare_projection,tare_actual in tare_effective:
        tare_bins[min(4,int(tare_projection*5))].append((tare_projection,tare_actual))
    tare_reliability = []
    for tare_index,points in enumerate(tare_bins):
        if points:
            tare_avg_pred = mean(prediction for prediction,_ in points)
            tare_rate = mean(tare_actual for _,tare_actual in points)
        else:
            tare_avg_pred = tare_rate = None
        tare_reliability.append({'bin':tare_index,'bounds':[tare_index/5,(tare_index+1)/5],'n':len(points),
                            'predicted':tare_avg_pred,'observed':tare_rate,
                            'gap':abs(tare_avg_pred-tare_rate) if points else None})
    return tare_reliability
def tare_choose_operating_threshold(pairs,mapping,missed_cost=3.,false_cost=1.):
    if min(missed_cost,false_cost)<=0:
        raise ValueError('复核成本须为正')
    if not mapping.classification:
        return None
    labels = [(mapping.apply(tare_score),tare_point.target) for tare_score,tare_point in pairs if not tare_point.censored and tare_point.target is not None]
    if len({tare_label for _,tare_label in labels})<2:
        return None
    tare_cases = []
    for tare_level in (.15,.25,.35,.45,.55,.65,.75,.85):
        tare_missed = sum(tare_score<tare_level and tare_observed==1 for tare_score,tare_observed in labels)
        tare_unnecessary = sum(tare_score>=tare_level and tare_observed==0 for tare_score,tare_observed in labels)
        tare_cases.append({'threshold':tare_level,'missed':tare_missed,'unnecessary':tare_unnecessary,
                      'dispatch_loss':missed_cost*tare_missed+false_cost*tare_unnecessary})
    return {'minimum':min(tare_cases,key=lambda item:(item['dispatch_loss'],item['missed'],item['threshold'])),'grid':tare_cases}
