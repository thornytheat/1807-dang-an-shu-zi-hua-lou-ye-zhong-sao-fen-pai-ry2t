from collections import Counter
from .contracts import rescan_ShiftReport
from .buckets import rescan_column_shift, rescan_fit_breaks, rescan_hist_counts, rescan_psi
from ..page_probes.service import rescan_FEATURE_NAMES, rescan_support_check
from ..profile import rescan_AREA_NAMES


def rescan_watch(reference, present, geometry):
    rescan_known = {row.area for row in reference}
    rescan_outside = Counter(row.area for row in present if not rescan_support_check(row, geometry, rescan_known).accepted)
    rescan_old_areas = Counter(row.area for row in reference)
    rescan_new_areas = Counter(row.area for row in present)
    rescan_buckets = [rescan_column_shift(name, [r.number[i] for r in reference], [r.number[i] for r in present])
               for i, name in enumerate(rescan_FEATURE_NAMES)]
    rescan_risk = sum(rescan_outside.values())
    rescan_areas = tuple({'area': name, 'training': rescan_old_areas[name], 'current': rescan_new_areas[name], 'outside': rescan_outside[name],
                   'share_delta': round(rescan_new_areas[name]/max(1,len(present))-rescan_old_areas[name]/max(1,len(reference)), 5)}
                  for name in rescan_AREA_NAMES)
    rescan_maximum = max(rescan_entry.divergence for rescan_entry in rescan_buckets)
    if not present:
        rescan_level = 'EMPTY'
    elif rescan_risk/len(present) > .25:
        rescan_level = 'HIGH_OOD'
    elif rescan_maximum >= .25:
        rescan_level = 'WATCH_SHIFT'
    else:
        rescan_level = 'STABLE'
    return rescan_ShiftReport(tuple(sorted(rescan_buckets,key=lambda row: (-row.divergence, row.column))), rescan_areas, rescan_level, len(present), rescan_risk)


def rescan_largest_contributors(report, take=3):
    if take < 1:
        raise ValueError('至少保留一列漂移证据')
    return tuple(rescan_feature.public() for rescan_feature in report.features[:take])


def rescan_conditional_population(report, reference, present):
    # A global mix change can hide a stable process in each work area.
    rescan_evidence = []
    for area in rescan_AREA_NAMES:
        rescan_previous = tuple(row for row in reference if row.area==area)
        current = tuple(row for row in present if row.area==area)
        if not rescan_previous or not current:
            rescan_evidence.append({'area':area,'state':'NO_PAIR','source':len(rescan_previous),'present':len(current),'variables':[]})
            continue
        rescan_components = []
        for rescan_column, name in enumerate(rescan_FEATURE_NAMES):
            source = [row.number[rescan_column] for row in rescan_previous]
            rescan_delivered = [row.number[rescan_column] for row in current]
            rescan_candidate = rescan_column_shift(name,source,rescan_delivered)
            rescan_overall = next(rescan_item for rescan_item in report.features if rescan_item.column==rescan_candidate.column)
            rescan_components.append({'feature':name,'conditional_psi':rescan_candidate.divergence,
                               'global_psi':rescan_overall.divergence,'excess':rescan_candidate.divergence-rescan_overall.divergence})
        rescan_evidence.append({'area':area,'state':'LOW_COUNTS' if min(len(rescan_previous),len(current))<8 else 'COMPARABLE',
                         'source':len(rescan_previous),'present':len(current),
                         'variables':sorted(rescan_components,key=lambda rescan_item:(-rescan_item['conditional_psi'],rescan_item['feature']))})
    return rescan_evidence


def rescan_isolate_mix(reference,present):
    rescan_source_areas = Counter(rescan_item.area for rescan_item in reference)
    rescan_current_areas = Counter(rescan_item.area for rescan_item in present)
    if not rescan_source_areas or not rescan_current_areas:
        return {'balance':0.,'focus':None,'rows':[]}
    rescan_n_old,rescan_n_new = sum(rescan_source_areas.values()),sum(rescan_current_areas.values())
    rescan_entries = []
    for area in rescan_AREA_NAMES:
        rescan_previous = rescan_source_areas[area]/rescan_n_old
        current = rescan_current_areas[area]/rescan_n_new
        rescan_entries.append({'area':area,'before':rescan_previous,'now':current,'distance':abs(current-rescan_previous)})
    rescan_dominant = max(rescan_entries,key=lambda rescan_item:(rescan_item['distance'],rescan_item['area']))
    return {'balance':sum(rescan_item['distance'] for rescan_item in rescan_entries)/2,'focus':rescan_dominant['area'],'rows':rescan_entries}


def rescan_window_feedback(area, baseline, current, threshold=.25):
    from math import isfinite
    if threshold<=0 or not isfinite(threshold):
        raise ValueError('漂移报警线须为正有限值')
    baseline = [row for row in baseline if row.area==area]
    current = [row for row in current if row.area==area]
    if not baseline or not current:
        return []
    rescan_identified = []
    for rescan_column, name in enumerate(rescan_FEATURE_NAMES):
        score = rescan_column_shift(name,[row.number[rescan_column] for row in baseline],[row.number[rescan_column] for row in current])
        if score.divergence>=threshold:
            rescan_identified.append(score.public())
    return sorted(rescan_identified,key=lambda rescan_item:(-rescan_item['psi'],rescan_item['feature']))
def rescan_paired_historical_reasons(present,geometry,reference):
    rescan_known = {rescan_record.area for rescan_record in reference}
    rescan_suspect = [rescan_support_check(rescan_record,geometry,rescan_known) for rescan_record in present]
    counts = Counter(code for rescan_finding in rescan_suspect for code in rescan_finding.reasons)
    return {'items':len(rescan_suspect),'review':sum(not rescan_finding.accepted for rescan_finding in rescan_suspect),
            'reasons':dict(counts),'furthest':max((rescan_item.novelty for rescan_item in rescan_suspect),default=0.)}

def rescan_observable_shift_alerts(present, reference, geometry):
    current = tuple(present)
    rescan_training = tuple(reference)
    rescan_changes = rescan_watch(rescan_training,current,geometry)
    return [{'area':area,'alerts':rescan_window_feedback(area,rescan_training,current)} for area in rescan_AREA_NAMES
            if any(rescan_part['area']==area and rescan_part['current']>=3 for rescan_part in rescan_changes.areas)]
