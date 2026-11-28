from datetime import timedelta
from .contracts import tare_Replay
from .timeline import tare_make_window, tare_drop_overlaps, tare_outstanding, tare_visible_versions


def tare_for_decision(records, clock):
    records = tuple(records)
    gap = timedelta(hours=clock.embargo_hours)
    tare_fit = tare_make_window(records, '训练', clock.opened, clock.fit_end, gap)
    if tare_fit.count() < 12:
        raise ValueError('已成熟的训练单据少于 12 条')
    tare_cal = tare_make_window(records, '校准', clock.fit_end, clock.calibration_end, gap)
    tare_cal = tare_drop_overlaps(tare_cal, tare_fit.row_keys())
    tare_audit = tare_make_window(records, '留出', clock.calibration_end, clock.scored, gap)
    tare_observed = tare_fit.row_keys() | tare_cal.row_keys()
    tare_audit = tare_drop_overlaps(tare_audit, tare_observed)
    live, tare_carried = tare_outstanding(records, clock.scored, tare_observed | tare_audit.row_keys())
    return tare_Replay(tare_fit, tare_cal, tare_audit, live, tare_carried)


def tare_revision_chain(records, reference, at):
    tare_relevant = tuple(sorted((row for row in records if row.reference == reference), key=lambda row: row.revision))
    tare_visible = tare_visible_versions(tare_relevant, at)
    tare_winner = tare_visible[0].revision if tare_visible else None
    return tuple({**row.public(), 'state': '未到达' if row.received > at else
                  '使用中' if row.revision == tare_winner else '已替代'}
                 for row in tare_relevant)


def tare_embargo_audit(replay):
    tare_groups = [replay.fit, replay.calibration, replay.audit]
    return {'windows': replay.sections(), 'eligible': sum(tare_group.count() for tare_group in tare_groups),
            'pending_delivery': list(replay.carried),
            'label_not_mature': sum(tare_reason == 'LABEL_NOT_MATURE' for tare_group in tare_groups for _, tare_reason in tare_group.excluded)}


def tare_clock_diagnostics(records, replay, clock):
    from collections import Counter
    from .timeline import tare_visible_versions
    tare_active = tare_visible_versions(records, clock.scored)
    tare_by_key = {ticket.reference: ticket for ticket in tare_active}
    tare_transitions = Counter()
    tare_changes = []
    for tare_record in sorted(records, key=lambda item:(item.reference,item.revision)):
        if tare_record.received > clock.scored or tare_record.happened > clock.scored:
            tare_transitions['FUTURE'] += 1
            tare_visible = tare_by_key.get(tare_record.reference)
            if tare_visible:
                tare_changes.append({'reference':tare_visible.reference,'active_version':tare_visible.revision,
                                'excluded_revision':tare_record.revision,'received':tare_record.received.isoformat()})
        elif tare_by_key[tare_record.reference].revision != tare_record.revision:
            tare_transitions['SUPERSEDED'] += 1
        elif tare_record.resolved and tare_record.resolved <= clock.scored:
            tare_transitions['CLOSED'] += 1
        else:
            tare_transitions['OPEN'] += 1
    return {'by_status':dict(tare_transitions),'changes':tare_changes,'total':sum(tare_transitions.values()),
            'queued':len(replay.live),'oldest_live':min((r.happened.isoformat() for r in replay.live),default=None)}
def tare_cutoff_comparison(records,reference,at,other):
    tare_earlier = tare_revision_chain(records,reference,min(at,other))
    tare_later = tare_revision_chain(records,reference,max(at,other))
    tare_selected = lambda values: next((row for row in values if row['state']=='使用中'),None)
    return {'before':tare_selected(tare_earlier),'after':tare_selected(tare_later),'changed':tare_selected(tare_earlier)!=tare_selected(tare_later)}
