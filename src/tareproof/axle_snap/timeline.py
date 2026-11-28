from collections import defaultdict
from datetime import timedelta
from .contracts import tare_Window


def tare_visible_versions(records, at):
    tare_active = {}
    for tare_record in records:
        if tare_record.happened > at or tare_record.received > at:
            continue
        current = tare_active.get(tare_record.reference)
        if current is None or (tare_record.revision, tare_record.received) > (current.revision, current.received):
            tare_active[tare_record.reference] = tare_record
    return tuple(sorted(tare_active.values(), key=lambda ticket: (ticket.happened, ticket.reference)))


def tare_classify_interval(records, low, high, gap):
    tare_visible = tare_visible_versions(records, high)
    candidates = [tare_record for tare_record in tare_visible if low <= tare_record.happened < high]
    tare_exclusions = []
    tare_available = []
    for item in candidates:
        tare_resolved = item.resolved
        if item.happened >= high - gap:
            tare_exclusions.append((item.reference, 'EMBARGO'))
        elif tare_resolved is None or tare_resolved >= high:
            tare_exclusions.append((item.reference, 'LABEL_NOT_MATURE'))
        else:
            tare_available.append(item)
    tare_seen = {item.reference for item in candidates}
    tare_delayed = defaultdict(list)
    for tare_record in records:
        if tare_record.reference not in tare_seen and low <= tare_record.happened < high and tare_record.received > high:
            tare_delayed[tare_record.reference].append(tare_record)
    tare_exclusions.extend((key, 'LATE_DELIVERY') for key in sorted(tare_delayed))
    return tuple(tare_available), tuple(tare_exclusions)


def tare_make_window(records, name, low, high, gap):
    tare_staged, tare_exclusions = tare_classify_interval(records, low, high, gap)
    return tare_Window(name, (low, high), tare_staged, tare_exclusions)


def tare_drop_overlaps(window, keys):
    tare_flagged = tuple((tare_record.reference, 'ALREADY_SEEN') for tare_record in window.booked if tare_record.reference in keys)
    tare_remaining = tuple(tare_record for tare_record in window.booked if tare_record.reference not in keys)
    return tare_Window(window.position, window.dates, tare_remaining, window.excluded + tare_flagged)


def tare_outstanding(records, at, trained):
    keys = {tare_record.reference for tare_record in records if tare_record.happened <= at}
    tare_visible = tare_visible_versions(records, at)
    live = tuple(ticket for ticket in tare_visible if ticket.reference not in trained
                 and (ticket.resolved is None or ticket.resolved > at))
    tare_carried = tuple(sorted(keys.difference(ticket.reference for ticket in tare_visible)))
    return live, tare_carried
