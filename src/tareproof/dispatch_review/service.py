from collections import Counter
from .contracts import tare_Placement
from .rules import tare_judge, tare_demand_and_limits
from .solver import tare_ranking, tare_reconcile
from ..profile import tare_AREA_NAMES


def tare_build_plan(candidates, budget, excluded=()):
    if not isinstance(budget, int) or isinstance(budget,bool) or not 0 <= budget <= 5000:
        raise ValueError('可用容量须为 0 至 5000 的整数')
    scope = set(excluded)
    if scope.difference(tare_AREA_NAMES):
        raise ValueError('不可用分区不存在')
    tare_remaining = budget
    quantities = Counter()
    placements = []
    tare_sequence = 0
    for item in tare_ranking(candidates):
        if item.reasons:
            tare_placement = tare_Placement(item,'manual',0,None,item.reasons)
        elif item.area in scope:
            tare_placement = tare_Placement(item,'held',0,None,('AREA_UNAVAILABLE',))
        elif item.prediction < item.cutoff:
            tare_placement = tare_Placement(item,'monitor',0,None,('BELOW_ACTION_THRESHOLD',))
        elif item.request > tare_remaining:
            tare_placement = tare_Placement(item,'waiting',0,None,('CAPACITY_SHORTFALL',))
        else:
            tare_sequence += 1
            tare_remaining -= item.request
            quantities[item.area] += item.request
            tare_placement = tare_Placement(item,'scheduled',item.request,tare_sequence,('CAPACITY_RESERVED',))
        placements.append(tare_placement)
    return tare_reconcile(placements,budget,quantities)


def tare_affected(before, after):
    tare_previous = {item.candidate.reference: item for item in before.queue}
    if set(tare_previous) != {item.candidate.reference for item in after.queue}:
        raise ValueError('待比较方案不属于同一批单据')
    return [{'reference': item.candidate.reference,'from': tare_previous[item.candidate.reference].state,
             'to': item.state, 'units_delta': item.units-tare_previous[item.candidate.reference].units}
            for item in after.queue if item.state != tare_previous[item.candidate.reference].state or item.units != tare_previous[item.candidate.reference].units]


def tare_reserve_sensitivity(candidates, budget, scope):
    tare_pool = tuple(candidates)
    tare_scenarios = sorted({0, max(0,budget//2), budget, min(5000,budget+max(1,budget//4))})
    tare_previous = None
    tare_output = []
    for tare_tests in tare_scenarios:
        tare_projected = tare_build_plan(tare_pool,tare_tests,scope)
        tare_totals = tare_projected.summary()
        tare_winner = {tare_job.candidate.reference for tare_job in tare_projected.queue if tare_job.state=='scheduled'}
        tare_output.append({'capacity':tare_tests,'used':tare_totals['used'],'remaining':tare_totals['remaining'],
                       'routed':sorted(tare_winner),'gained':sorted(tare_winner-tare_previous) if tare_previous is not None else [],
                       'lost':sorted(tare_previous-tare_winner) if tare_previous is not None else []})
        tare_previous = tare_winner
    return tare_output


def tare_availability_impact(candidates, budget):
    tare_frozen = tuple(candidates)
    tare_actual = tare_build_plan(tare_frozen,budget)
    tare_studies = []
    for area in tare_AREA_NAMES:
        tare_withheld = tare_build_plan(tare_frozen,budget,[area])
        tare_changes = tare_affected(tare_actual,tare_withheld)
        tare_studies.append({'area':area,'released':tare_actual.remaining-tare_withheld.remaining,
                        'affected':len(tare_changes),'released_from_area':dict(tare_actual.area_usage)[area],
                        'newly_scheduled':sum(row['to']=='scheduled' and row['from']!='scheduled' for row in tare_changes)})
    return tare_studies
