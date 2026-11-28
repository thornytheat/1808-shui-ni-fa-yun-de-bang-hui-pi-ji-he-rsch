from collections import Counter, defaultdict, deque
from .contracts import tare_Placement, tare_Plan
from ..profile import tare_AREA_NAMES

def tare_ranking(items):
    """Reserve scarce equipment by expected benefit per unit, then earliest deadline."""
    def sort_key(item):
        return bool(item.reasons), -item.priority / item.request, item.deadline, item.reference
    return sorted(items, key=sort_key)


def tare_reconcile(placements, budget, quantities):
    tare_booked = sum(item.units for item in placements)
    tare_identifiers = {item.candidate.reference for item in placements}
    if len(tare_identifiers) != len(placements):
        raise ValueError('方案中存在重复单号')
    if tare_booked != sum(quantities.values()) or not 0 <= tare_booked <= budget:
        raise ValueError('方案容量不守恒')
    for item in placements:
        if (item.state == 'scheduled') != (item.units > 0):
            raise ValueError('单据状态与预留量冲突')
        if item.units and item.units != item.candidate.request:
            raise ValueError('存在被拆分的业务单据')
    return tare_Plan(budget, budget-tare_booked, tuple(placements), tuple((area, quantities[area]) for area in tare_AREA_NAMES))
