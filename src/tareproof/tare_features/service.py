import numpy as np
from .contracts import tare_Scaling, tare_Support
from .derivations import tare_FEATURE_NAMES, tare_feature_facts, tare_signal_row, tare_scaled_inputs
from ..profile import tare_AREA_NAMES


def tare_as_matrix(rows):
    matrix = np.asarray([row.number for row in rows], dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[1] != len(tare_FEATURE_NAMES):
        raise ValueError('需要非空且列宽一致的特征矩阵')
    if not np.isfinite(matrix).all():
        raise ValueError('报告含非有限特征')
    return matrix


def tare_learn_geometry(rows):
    matrix = tare_as_matrix(rows)
    tare_center = np.median(matrix, axis=0)
    tare_quantiles = np.quantile(matrix, [.15, .85], axis=0)
    tare_width = tare_quantiles[1] - tare_quantiles[0]
    tare_degenerate = tare_width <= 1e-9
    return tare_Scaling(tuple(tare_center), tuple(np.where(tare_degenerate, 1., tare_width)),
                   tuple(name for name, tare_closed in zip(tare_FEATURE_NAMES, tare_degenerate, strict=True) if tare_closed), len(matrix))


def tare_to_standard(matrix, geometry):
    return (np.asarray(matrix, dtype=np.float64) - geometry.centers) / geometry.scales


def tare_support_check(row, geometry, seen_areas):
    tare_standard = tare_to_standard(row.number, geometry)
    tare_raw_positions = tare_scaled_inputs(row.source_values)
    tare_reasons = []
    tare_novel = [tare_FEATURE_NAMES[i] for i, tare_position in enumerate(tare_raw_positions) if not -.18 <= tare_position <= 1.18]
    if tare_novel:
        tare_reasons.append('OUTSIDE_READING_ENVELOPE')
    if row.area not in seen_areas:
        tare_reasons.append('AREA_WITHOUT_HISTORY')
    tare_columns = tuple(tare_FEATURE_NAMES[i] for i in np.argsort(-np.abs(tare_standard), kind='stable')[:3])
    tare_distance = float(np.max(np.abs(tare_standard)))
    if tare_distance > 4.2:
        tare_reasons.append('OUTSIDE_TRAINING_SUPPORT')
    return tare_Support(tare_distance, tuple(tare_reasons), tuple(tare_novel) or tare_columns)


def tare_per_area(rows):
    rows = tuple(rows)
    return {name: sum(row.area == name for row in rows) for name in tare_AREA_NAMES}


def tare_perturbation_paths(ticket, geometry):
    from dataclasses import replace
    from ..profile import tare_FIELDS
    tare_origin = tare_signal_row(ticket)
    raw = tare_origin.source_values
    tare_positive = []
    tare_negative = []
    for tare_position, (field,tare_label,tare_lower,tare_upper) in enumerate(tare_FIELDS):
        tare_span = float(tare_upper)-float(tare_lower)
        tare_step = max(.01, tare_span*.04)
        tare_measure = raw[tare_position]
        tare_upper_perturbation = list(raw)
        tare_lower_perturbation = list(raw)
        tare_upper_perturbation[tare_position] = tare_measure + tare_step
        tare_lower_perturbation[tare_position] = max(0.,tare_measure-tare_step)
        tare_up = tare_signal_row(replace(ticket,readings=tuple(tare_upper_perturbation)))
        tare_down = tare_signal_row(replace(ticket,readings=tuple(tare_lower_perturbation)))
        tare_positive.append((field,tare_label,tare_measure,tare_upper_perturbation[tare_position],tare_up))
        tare_negative.append((field,tare_label,tare_measure,tare_lower_perturbation[tare_position],tare_down))
    tare_findings = []
    baseline = tare_to_standard(tare_origin.number,geometry)
    for tare_up,tare_down in zip(tare_positive,tare_negative,strict=True):
        tare_high_delta = tare_to_standard(tare_up[-1].number,geometry)-baseline
        tare_low_delta = tare_to_standard(tare_down[-1].number,geometry)-baseline
        tare_fields = tuple(tare_FEATURE_NAMES[tare_slot] for tare_slot,value in enumerate(tare_high_delta) if abs(value)>1e-8)
        tare_findings.append({'field':tare_up[0],'label':tare_up[1],'original':tare_up[2],'low':tare_down[3],'high':tare_up[3],
                         'lower_input':tare_down[-1].number,'upper_input':tare_up[-1].number,'affected':tare_fields,
                         'span_movement':float(np.linalg.norm(tare_high_delta-tare_low_delta))})
    return tare_findings


def tare_feature_quality(rows,geometry):
    samples = tuple(rows)
    matrix = tare_to_standard(tare_as_matrix(samples),geometry)
    tare_violations = []
    for tare_slot, name in enumerate(tare_FEATURE_NAMES):
        tare_column = matrix[:,tare_slot]
        tare_center = float(np.median(tare_column))
        tare_deviations = np.abs(tare_column-tare_center)
        tare_violations.append({'feature':name,'max_robust_distance':float(np.max(tare_deviations)),
                           'beyond_training_width':int(np.count_nonzero(tare_deviations>1.)),
                           'same_center':int(np.count_nonzero(tare_deviations<1e-6))})
    return tare_violations
def tare_summarize_feature_flags(rows, geometry, observed_areas):
    items = [tare_support_check(row,geometry,observed_areas) for row in rows]
    tare_counters = {}
    for item in items:
        for tare_column in item.contributing:
            if item.reasons:
                tare_counters[tare_column] = tare_counters.get(tare_column,0) + 1
    return {'review_columns':tare_counters,'observed':len(items),'accepted':sum(item.accepted for item in items),
            'out_of_support':sum(not item.accepted for item in items)}
