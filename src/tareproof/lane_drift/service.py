from collections import Counter
from .contracts import tare_ShiftReport
from .buckets import tare_column_shift, tare_fit_breaks, tare_hist_counts, tare_psi
from ..tare_features.service import tare_FEATURE_NAMES, tare_support_check
from ..profile import tare_AREA_NAMES


def tare_watch(reference, present, geometry):
    tare_known = {row.area for row in reference}
    tare_outside = Counter(row.area for row in present if not tare_support_check(row, geometry, tare_known).accepted)
    tare_old_areas = Counter(row.area for row in reference)
    tare_new_areas = Counter(row.area for row in present)
    tare_buckets = [tare_column_shift(name, [r.number[i] for r in reference], [r.number[i] for r in present])
               for i, name in enumerate(tare_FEATURE_NAMES)]
    tare_risk = sum(tare_outside.values())
    tare_areas = tuple({'area': name, 'training': tare_old_areas[name], 'current': tare_new_areas[name], 'outside': tare_outside[name],
                   'share_delta': round(tare_new_areas[name]/max(1,len(present))-tare_old_areas[name]/max(1,len(reference)), 5)}
                  for name in tare_AREA_NAMES)
    tare_maximum = max(tare_entry.divergence for tare_entry in tare_buckets)
    if not present:
        tare_level = 'EMPTY'
    elif tare_risk/len(present) > .25:
        tare_level = 'HIGH_OOD'
    elif tare_maximum >= .25:
        tare_level = 'WATCH_SHIFT'
    else:
        tare_level = 'STABLE'
    return tare_ShiftReport(tuple(sorted(tare_buckets,key=lambda row: (-row.divergence, row.column))), tare_areas, tare_level, len(present), tare_risk)


def tare_largest_contributors(report, take=3):
    if take < 1:
        raise ValueError('至少保留一列漂移证据')
    return tuple(tare_feature.public() for tare_feature in report.features[:take])


def tare_conditional_population(report, reference, present):
    # A global mix change can hide a stable process in each work area.
    tare_evidence = []
    for area in tare_AREA_NAMES:
        tare_previous = tuple(row for row in reference if row.area==area)
        current = tuple(row for row in present if row.area==area)
        if not tare_previous or not current:
            tare_evidence.append({'area':area,'state':'NO_PAIR','source':len(tare_previous),'present':len(current),'variables':[]})
            continue
        tare_components = []
        for tare_column, name in enumerate(tare_FEATURE_NAMES):
            source = [row.number[tare_column] for row in tare_previous]
            tare_delivered = [row.number[tare_column] for row in current]
            tare_candidate = tare_column_shift(name,source,tare_delivered)
            tare_overall = next(item for item in report.features if item.column==tare_candidate.column)
            tare_components.append({'feature':name,'conditional_psi':tare_candidate.divergence,
                               'global_psi':tare_overall.divergence,'excess':tare_candidate.divergence-tare_overall.divergence})
        tare_evidence.append({'area':area,'state':'LOW_COUNTS' if min(len(tare_previous),len(current))<8 else 'COMPARABLE',
                         'source':len(tare_previous),'present':len(current),
                         'variables':sorted(tare_components,key=lambda item:(-item['conditional_psi'],item['feature']))})
    return tare_evidence


def tare_isolate_mix(reference,present):
    tare_source_areas = Counter(item.area for item in reference)
    tare_current_areas = Counter(item.area for item in present)
    if not tare_source_areas or not tare_current_areas:
        return {'balance':0.,'focus':None,'rows':[]}
    tare_n_old,tare_n_new = sum(tare_source_areas.values()),sum(tare_current_areas.values())
    tare_entries = []
    for area in tare_AREA_NAMES:
        tare_previous = tare_source_areas[area]/tare_n_old
        current = tare_current_areas[area]/tare_n_new
        tare_entries.append({'area':area,'before':tare_previous,'now':current,'distance':abs(current-tare_previous)})
    tare_dominant = max(tare_entries,key=lambda item:(item['distance'],item['area']))
    return {'balance':sum(item['distance'] for item in tare_entries)/2,'focus':tare_dominant['area'],'rows':tare_entries}


def tare_window_feedback(area, baseline, current, threshold=.25):
    from math import isfinite
    if threshold<=0 or not isfinite(threshold):
        raise ValueError('漂移报警线须为正有限值')
    baseline = [row for row in baseline if row.area==area]
    current = [row for row in current if row.area==area]
    if not baseline or not current:
        return []
    tare_identified = []
    for tare_column, name in enumerate(tare_FEATURE_NAMES):
        tare_score = tare_column_shift(name,[row.number[tare_column] for row in baseline],[row.number[tare_column] for row in current])
        if tare_score.divergence>=threshold:
            tare_identified.append(tare_score.public())
    return sorted(tare_identified,key=lambda item:(-item['psi'],item['feature']))
def tare_paired_historical_reasons(present,geometry,reference):
    tare_known = {tare_record.area for tare_record in reference}
    tare_suspect = [tare_support_check(tare_record,geometry,tare_known) for tare_record in present]
    counts = Counter(code for tare_finding in tare_suspect for code in tare_finding.reasons)
    return {'items':len(tare_suspect),'review':sum(not tare_finding.accepted for tare_finding in tare_suspect),
            'reasons':dict(counts),'furthest':max((item.novelty for item in tare_suspect),default=0.)}

def tare_observable_shift_alerts(present, reference, geometry):
    current = tuple(present)
    tare_training = tuple(reference)
    tare_changes = tare_watch(tare_training,current,geometry)
    return [{'area':area,'alerts':tare_window_feedback(area,tare_training,current)} for area in tare_AREA_NAMES
            if any(tare_part['area']==area and tare_part['current']>=3 for tare_part in tare_changes.areas)]
