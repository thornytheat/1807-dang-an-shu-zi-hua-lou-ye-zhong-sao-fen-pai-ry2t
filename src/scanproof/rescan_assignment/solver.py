from collections import Counter, defaultdict, deque
from .contracts import rescan_Placement, rescan_Plan
from ..profile import rescan_AREA_NAMES

def rescan_ranking(items):
    items = tuple(items)
    """Within each area schedule largest repeatability problems first, then merge bands."""
    rescan_groups = defaultdict(list)
    for rescan_item in items:
        rescan_groups[rescan_item.area].append(rescan_item)
    for rescan_group in rescan_groups.values():
        rescan_group.sort(key=lambda rescan_item: (bool(rescan_item.reasons),-rescan_item.priority,rescan_item.reference))
    rescan_rank = {rescan_item.reference: rescan_position for rescan_group in rescan_groups.values() for rescan_position,rescan_item in enumerate(rescan_group)}
    return sorted(items,key=lambda rescan_item:(bool(rescan_item.reasons),rescan_rank[rescan_item.reference],-rescan_item.priority,rescan_item.reference))


def rescan_reconcile(placements, budget, quantities):
    rescan_booked = sum(rescan_item.units for rescan_item in placements)
    rescan_identifiers = {rescan_item.candidate.reference for rescan_item in placements}
    if len(rescan_identifiers) != len(placements):
        raise ValueError('方案中存在重复单号')
    if rescan_booked != sum(quantities.values()) or not 0 <= rescan_booked <= budget:
        raise ValueError('方案容量不守恒')
    for rescan_item in placements:
        if (rescan_item.state == 'scheduled') != (rescan_item.units > 0):
            raise ValueError('单据状态与预留量冲突')
        if rescan_item.units and rescan_item.units != rescan_item.candidate.request:
            raise ValueError('存在被拆分的业务单据')
    return rescan_Plan(budget, budget-rescan_booked, tuple(placements), tuple((area, quantities[area]) for area in rescan_AREA_NAMES))
