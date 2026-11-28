from collections import defaultdict
from statistics import mean

from ..profile import rescan_AREA_NAMES
from ..rescan_assignment.rules import rescan_action_cutoff
from .calibration import rescan_calibrate
from .contracts import rescan_Release, rescan_ReleasePlan

rescan_VALIDATED_FITS = ('AFFINE_VALIDATED', 'RESIDUAL_VALIDATED')


def rescan_mature_pairs(pairs):
    return [(raw, row) for raw, row in pairs if row.target is not None and not row.censored]


def rescan_confirmed_positives(pairs, classification):
    return [(raw, row) for raw, row in pairs
            if (row.target == 1 if classification else row.target > 0)]


def rescan_missed_count(pairs, mapping):
    # A confirmed missing-page volume is missed when the released probability
    # falls below the same action cutoff the dispatch rule would apply.
    return sum(1 for raw, row in pairs
               if round(mapping.apply(raw), 6) < rescan_action_cutoff(row.source_values))


def rescan_library_error(pairs, mapping_for, classification):
    rows = rescan_mature_pairs(pairs)
    if not rows:
        return None
    if classification:
        return mean((mapping_for(row.area).apply(raw) - row.target) ** 2 for raw, row in rows)
    return mean(abs(mapping_for(row.area).apply(raw) - row.target) for raw, row in rows)


def rescan_release_plan(calibration_pairs, audit_pairs, global_mapping, classification, areas=rescan_AREA_NAMES):
    """Release per-area calibrations only where the held-out batch clears them.

    Per-area calibrations are fitted on the calibration window exclusively;
    the held-out batch only judges, never fits. An area switches to its own
    calibration only when that does not increase missed confirmed positives on
    the shared held-out batch, no matter how much the library-wide error would
    shrink. Areas without confirmed positives in the held-out batch route to
    manual review and reserve no scanner minutes.
    """
    fit_groups = defaultdict(list)
    for raw, row in calibration_pairs:
        fit_groups[row.area].append((raw, row))
    audit_groups = defaultdict(list)
    for raw, row in rescan_mature_pairs(audit_pairs):
        audit_groups[row.area].append((raw, row))

    releases = []
    for area in areas:
        observed = audit_groups.get(area, [])
        confirmed = rescan_confirmed_positives(observed, classification)
        local = rescan_calibrate(fit_groups.get(area, ()), classification)
        if not confirmed:
            releases.append(rescan_Release(area, 'AREA_MANUAL_REVIEW', global_mapping, len(observed), 0,
                                           None, None, local.status, '留出批次无确认漏页，分区转人工复核'))
            continue
        global_misses = rescan_missed_count(confirmed, global_mapping)
        if local.status not in rescan_VALIDATED_FITS:
            releases.append(rescan_Release(area, 'GLOBAL_KEPT', global_mapping, len(observed), len(confirmed),
                                           global_misses, None, local.status, '分区校准未通过拟合校验，沿用全馆校准'))
            continue
        area_misses = rescan_missed_count(confirmed, local)
        if area_misses > global_misses:
            releases.append(rescan_Release(area, 'GLOBAL_KEPT', global_mapping, len(observed), len(confirmed),
                                           global_misses, area_misses, local.status, '同批留出卷漏判变多，沿用全馆校准'))
        else:
            releases.append(rescan_Release(area, 'AREA_RELEASED', local, len(observed), len(confirmed),
                                           global_misses, area_misses, local.status, '留出评测放行分区校准'))
    released_maps = {release.area: release.mapping for release in releases}
    return rescan_ReleasePlan(tuple(releases),
                              rescan_library_error(audit_pairs, lambda area: global_mapping, classification),
                              rescan_library_error(audit_pairs, released_maps.__getitem__, classification))
