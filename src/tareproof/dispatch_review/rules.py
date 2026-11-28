from math import ceil, isfinite
from .contracts import tare_Candidate
from ..tare_features.service import tare_feature_facts, tare_scaled_inputs


def tare_demand_and_limits(readings, prediction, band):
    tare_tare_delta, tare_queue_minutes, tare_reweighs, tare_seal_age = tare_scaled_inputs(readings)
    tare_expected_tareproof = prediction
    tare_requested_tareproof = 7+7*tare_queue_minutes+5*tare_reweighs
    tare_deadline_tareproof = ceil(22+36*tare_tare_delta+19*tare_seal_age)
    tare_cutoff_tareproof = 0.33 + .06 * tare_seal_age
    tare_priority_tareproof = (band[1] + tare_expected_tareproof) * (1 + .15*tare_tare_delta)

    tare_reasons = []
    if tare_tare_delta>.82 and tare_seal_age>.71:
        tare_reasons.append('SETTLEMENT_BLOCK')
    if tare_reweighs>.84 and tare_queue_minutes>.65:
        tare_reasons.append('SCALE_DRIFT_RECHECK')
    if tare_seal_age>.86 and tare_tare_delta<.14:
        tare_reasons.append('SEAL_CLOCK_CONFLICT')

    return (tare_requested_tareproof, tare_deadline_tareproof, tare_cutoff_tareproof,
            tare_priority_tareproof, tuple(tare_reasons))


def tare_judge(ticket, signal, mapping, support, model):
    raw = model.predict(signal.number)
    prediction = mapping.apply(raw)
    band = mapping.band(raw)
    if not isfinite(prediction):
        raise ValueError('预测应为有限值')
    request, tare_deadline, threshold, tare_priority, tare_errors = tare_demand_and_limits(ticket.readings, prediction, band)
    tare_reasons = tare_errors + support.reasons
    if mapping.status in {'NO_LABELS', 'SINGLE_CLASS', 'LOW_SUPPORT'}:
        tare_reasons += ('CALIBRATION_REVIEW',)
    return tare_Candidate(ticket.reference, ticket.area, round(prediction,6), tuple(round(v,6) for v in band),
                     max(1,ceil(request)), round(tare_priority,8), tare_reasons, threshold,
                     tuple(tare_feature_facts(ticket.readings)), tare_deadline, ticket.revision)
