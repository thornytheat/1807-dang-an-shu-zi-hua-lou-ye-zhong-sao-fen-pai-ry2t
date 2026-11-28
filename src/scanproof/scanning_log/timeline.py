from collections import defaultdict
from datetime import timedelta
from .contracts import rescan_Window


def rescan_visible_versions(records, at):
    rescan_active = {}
    for rescan_record in records:
        if rescan_record.happened > at or rescan_record.received > at:
            continue
        current = rescan_active.get(rescan_record.reference)
        if current is None or (rescan_record.revision, rescan_record.received) > (current.revision, current.received):
            rescan_active[rescan_record.reference] = rescan_record
    return tuple(sorted(rescan_active.values(), key=lambda ticket: (ticket.happened, ticket.reference)))


def rescan_classify_interval(records, low, high, gap):
    rescan_visible = rescan_visible_versions(records, high)
    candidates = [rescan_record for rescan_record in rescan_visible if low <= rescan_record.happened < high]
    rescan_exclusions = []
    rescan_available = []
    for rescan_item in candidates:
        rescan_resolved = rescan_item.resolved
        if rescan_item.happened >= high - gap:
            rescan_exclusions.append((rescan_item.reference, 'EMBARGO'))
        elif rescan_resolved is None or rescan_resolved >= high:
            rescan_exclusions.append((rescan_item.reference, 'LABEL_NOT_MATURE'))
        else:
            rescan_available.append(rescan_item)
    rescan_seen = {rescan_item.reference for rescan_item in candidates}
    rescan_delayed = defaultdict(list)
    for rescan_record in records:
        if rescan_record.reference not in rescan_seen and low <= rescan_record.happened < high and rescan_record.received > high:
            rescan_delayed[rescan_record.reference].append(rescan_record)
    rescan_exclusions.extend((key, 'LATE_DELIVERY') for key in sorted(rescan_delayed))
    return tuple(rescan_available), tuple(rescan_exclusions)


def rescan_make_window(records, name, low, high, gap):
    rescan_staged, rescan_exclusions = rescan_classify_interval(records, low, high, gap)
    return rescan_Window(name, (low, high), rescan_staged, rescan_exclusions)


def rescan_drop_overlaps(window, keys):
    rescan_flagged = tuple((rescan_record.reference, 'ALREADY_SEEN') for rescan_record in window.booked if rescan_record.reference in keys)
    rescan_remaining = tuple(rescan_record for rescan_record in window.booked if rescan_record.reference not in keys)
    return rescan_Window(window.position, window.dates, rescan_remaining, window.excluded + rescan_flagged)


def rescan_outstanding(records, at, trained):
    keys = {rescan_record.reference for rescan_record in records if rescan_record.happened <= at}
    rescan_visible = rescan_visible_versions(records, at)
    live = tuple(ticket for ticket in rescan_visible if ticket.reference not in trained
                 and (ticket.resolved is None or ticket.resolved > at))
    rescan_carried = tuple(sorted(keys.difference(ticket.reference for ticket in rescan_visible)))
    return live, rescan_carried
