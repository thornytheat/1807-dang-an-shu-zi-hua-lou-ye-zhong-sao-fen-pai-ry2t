from collections import Counter
from .contracts import rescan_Placement
from .rules import rescan_judge, rescan_demand_and_limits
from .solver import rescan_ranking, rescan_reconcile
from ..profile import rescan_AREA_NAMES


def rescan_build_plan(candidates, budget, excluded=()):
    if not isinstance(budget, int) or isinstance(budget,bool) or not 0 <= budget <= 5000:
        raise ValueError('可用容量须为 0 至 5000 的整数')
    scope = set(excluded)
    if scope.difference(rescan_AREA_NAMES):
        raise ValueError('不可用分区不存在')
    rescan_remaining = budget
    quantities = Counter()
    placements = []
    rescan_sequence = 0
    for rescan_item in rescan_ranking(candidates):
        if rescan_item.reasons:
            rescan_placement = rescan_Placement(rescan_item,'manual',0,None,rescan_item.reasons)
        elif rescan_item.area in scope:
            rescan_placement = rescan_Placement(rescan_item,'held',0,None,('AREA_UNAVAILABLE',))
        elif rescan_item.prediction < rescan_item.cutoff:
            rescan_placement = rescan_Placement(rescan_item,'monitor',0,None,('BELOW_ACTION_THRESHOLD',))
        elif rescan_item.request > rescan_remaining:
            rescan_placement = rescan_Placement(rescan_item,'waiting',0,None,('CAPACITY_SHORTFALL',))
        else:
            rescan_sequence += 1
            rescan_remaining -= rescan_item.request
            quantities[rescan_item.area] += rescan_item.request
            rescan_placement = rescan_Placement(rescan_item,'scheduled',rescan_item.request,rescan_sequence,('CAPACITY_RESERVED',))
        placements.append(rescan_placement)
    return rescan_reconcile(placements,budget,quantities)


def rescan_affected(before, after):
    rescan_previous = {rescan_item.candidate.reference: rescan_item for rescan_item in before.queue}
    if set(rescan_previous) != {rescan_item.candidate.reference for rescan_item in after.queue}:
        raise ValueError('待比较方案不属于同一批单据')
    return [{'reference': rescan_item.candidate.reference,'from': rescan_previous[rescan_item.candidate.reference].state,
             'to': rescan_item.state, 'units_delta': rescan_item.units-rescan_previous[rescan_item.candidate.reference].units}
            for rescan_item in after.queue if rescan_item.state != rescan_previous[rescan_item.candidate.reference].state or rescan_item.units != rescan_previous[rescan_item.candidate.reference].units]


def rescan_reserve_sensitivity(candidates, budget, scope):
    rescan_pool = tuple(candidates)
    rescan_scenarios = sorted({0, max(0,budget//2), budget, min(5000,budget+max(1,budget//4))})
    rescan_previous = None
    rescan_output = []
    for rescan_tests in rescan_scenarios:
        rescan_projected = rescan_build_plan(rescan_pool,rescan_tests,scope)
        rescan_totals = rescan_projected.summary()
        rescan_winner = {rescan_job.candidate.reference for rescan_job in rescan_projected.queue if rescan_job.state=='scheduled'}
        rescan_output.append({'capacity':rescan_tests,'used':rescan_totals['used'],'remaining':rescan_totals['remaining'],
                       'routed':sorted(rescan_winner),'gained':sorted(rescan_winner-rescan_previous) if rescan_previous is not None else [],
                       'lost':sorted(rescan_previous-rescan_winner) if rescan_previous is not None else []})
        rescan_previous = rescan_winner
    return rescan_output


def rescan_availability_impact(candidates, budget):
    rescan_frozen = tuple(candidates)
    rescan_actual = rescan_build_plan(rescan_frozen,budget)
    rescan_studies = []
    for area in rescan_AREA_NAMES:
        rescan_withheld = rescan_build_plan(rescan_frozen,budget,[area])
        rescan_changes = rescan_affected(rescan_actual,rescan_withheld)
        rescan_studies.append({'area':area,'released':rescan_actual.remaining-rescan_withheld.remaining,
                        'affected':len(rescan_changes),'released_from_area':dict(rescan_actual.area_usage)[area],
                        'newly_scheduled':sum(row['to']=='scheduled' and row['from']!='scheduled' for row in rescan_changes)})
    return rescan_studies
