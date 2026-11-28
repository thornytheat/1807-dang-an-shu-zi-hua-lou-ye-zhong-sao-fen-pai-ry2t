from datetime import timedelta
from .contracts import rescan_Replay
from .timeline import rescan_make_window, rescan_drop_overlaps, rescan_outstanding, rescan_visible_versions


def rescan_for_decision(records, clock):
    records = tuple(records)
    gap = timedelta(hours=clock.embargo_hours)
    rescan_fit = rescan_make_window(records, '训练', clock.opened, clock.fit_end, gap)
    if rescan_fit.count() < 12:
        raise ValueError('已成熟的训练单据少于 12 条')
    rescan_cal = rescan_make_window(records, '校准', clock.fit_end, clock.calibration_end, gap)
    rescan_cal = rescan_drop_overlaps(rescan_cal, rescan_fit.row_keys())
    rescan_audit = rescan_make_window(records, '留出', clock.calibration_end, clock.scored, gap)
    rescan_observed = rescan_fit.row_keys() | rescan_cal.row_keys()
    rescan_audit = rescan_drop_overlaps(rescan_audit, rescan_observed)
    live, rescan_carried = rescan_outstanding(records, clock.scored, rescan_observed | rescan_audit.row_keys())
    return rescan_Replay(rescan_fit, rescan_cal, rescan_audit, live, rescan_carried)


def rescan_revision_chain(records, reference, at):
    rescan_relevant = tuple(sorted((row for row in records if row.reference == reference), key=lambda row: row.revision))
    rescan_visible = rescan_visible_versions(rescan_relevant, at)
    rescan_winner = rescan_visible[0].revision if rescan_visible else None
    return tuple({**row.public(), 'state': '未到达' if row.received > at else
                  '使用中' if row.revision == rescan_winner else '已替代'}
                 for row in rescan_relevant)


def rescan_embargo_audit(replay):
    rescan_groups = [replay.fit, replay.calibration, replay.audit]
    return {'windows': replay.sections(), 'eligible': sum(rescan_group.count() for rescan_group in rescan_groups),
            'pending_delivery': list(replay.carried),
            'label_not_mature': sum(rescan_reason == 'LABEL_NOT_MATURE' for rescan_group in rescan_groups for _, rescan_reason in rescan_group.excluded)}


def rescan_clock_diagnostics(records, replay, clock):
    from collections import Counter
    from .timeline import rescan_visible_versions
    rescan_active = rescan_visible_versions(records, clock.scored)
    rescan_by_key = {ticket.reference: ticket for ticket in rescan_active}
    rescan_transitions = Counter()
    rescan_changes = []
    for rescan_record in sorted(records, key=lambda rescan_item:(rescan_item.reference,rescan_item.revision)):
        if rescan_record.received > clock.scored or rescan_record.happened > clock.scored:
            rescan_transitions['FUTURE'] += 1
            rescan_visible = rescan_by_key.get(rescan_record.reference)
            if rescan_visible:
                rescan_changes.append({'reference':rescan_visible.reference,'active_version':rescan_visible.revision,
                                'excluded_revision':rescan_record.revision,'received':rescan_record.received.isoformat()})
        elif rescan_by_key[rescan_record.reference].revision != rescan_record.revision:
            rescan_transitions['SUPERSEDED'] += 1
        elif rescan_record.resolved and rescan_record.resolved <= clock.scored:
            rescan_transitions['CLOSED'] += 1
        else:
            rescan_transitions['OPEN'] += 1
    return {'by_status':dict(rescan_transitions),'changes':rescan_changes,'total':sum(rescan_transitions.values()),
            'queued':len(replay.live),'oldest_live':min((r.happened.isoformat() for r in replay.live),default=None)}
def rescan_cutoff_comparison(records,reference,at,other):
    rescan_earlier = rescan_revision_chain(records,reference,min(at,other))
    rescan_later = rescan_revision_chain(records,reference,max(at,other))
    rescan_selected = lambda values: next((row for row in values if row['state']=='使用中'),None)
    return {'before':rescan_selected(rescan_earlier),'after':rescan_selected(rescan_later),'changed':rescan_selected(rescan_earlier)!=rescan_selected(rescan_later)}
