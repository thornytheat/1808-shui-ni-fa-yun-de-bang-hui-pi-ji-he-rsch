from .contracts import tare_Signals

tare_FEATURE_NAMES = ('tare_delta', 'queue_minutes', 'reweighs', 'seal_age', 'tare_repeat', 'unstable_lane', 'seal_exposure', 'gross_conflict')


def tare_derive(values):
    tare_tare_delta, tare_queue_minutes, tare_reweighs, tare_seal_age = tare_scaled_inputs(values)
    tare_tare_repeat = tare_tare_delta*tare_reweighs
    tare_unstable_lane = tare_queue_minutes*tare_reweighs
    tare_seal_exposure = tare_seal_age*(tare_tare_delta+tare_queue_minutes)*.5
    tare_gross_conflict = tare_tare_delta*tare_seal_age
    return (tare_tare_delta, tare_queue_minutes, tare_reweighs, tare_seal_age,
            tare_tare_repeat, tare_unstable_lane, tare_seal_exposure, tare_gross_conflict)


def tare_signal_row(ticket):
    tare_derived = tare_derive(ticket.readings)
    return tare_Signals(ticket.reference, ticket.area, tare_derived, ticket.readings, ticket.outcome, ticket.censored)


def tare_scaled_inputs(values):
    tare_tare_delta, tare_queue_minutes, tare_reweighs, tare_seal_age = values
    tare_tare_delta_fraction = (tare_tare_delta - 1.) / (28. - 1.)
    tare_queue_minutes_fraction = (tare_queue_minutes - 1.) / (42. - 1.)
    tare_reweighs_fraction = (tare_reweighs - 0.) / (8. - 0.)
    tare_seal_age_fraction = (tare_seal_age - 1.) / (24. - 1.)
    return tare_tare_delta_fraction, tare_queue_minutes_fraction, tare_reweighs_fraction, tare_seal_age_fraction


def tare_feature_facts(values):
    tare_normalized = tare_scaled_inputs(values)
    tare_calculated = tare_derive(values)
    return [{'field': name, 'raw': raw, 'position': round(tare_pos, 4), 'derived': round(tare_mix, 5)}
            for name, raw, tare_pos, tare_mix in zip(tare_FEATURE_NAMES[:4], values, tare_normalized, tare_calculated[4:], strict=True)]
