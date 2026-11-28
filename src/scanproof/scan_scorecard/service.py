from collections import defaultdict
from statistics import mean, median
from .calibration import rescan_calibrate, rescan_residual_radius
from .contracts import rescan_Validation


def rescan_benchmark(labels, classification):
    rescan_settled = [rescan_label for rescan_label in labels if rescan_label is not None]
    if not rescan_settled:
        raise ValueError('参考线缺少成熟结果')
    return mean(rescan_settled) if classification else median(rescan_settled)


def rescan_average_precision(points):
    rescan_total = sum(rescan_actual == 1 for _, rescan_actual in points)
    if not rescan_total:
        return None
    rescan_buckets = defaultdict(list)
    for rescan_estimate, rescan_actual in points:
        rescan_buckets[rescan_estimate].append(rescan_actual)
    rescan_considered = rescan_retrieved = 0
    rescan_result = 0.0
    for score in sorted(rescan_buckets, reverse=True):
        rescan_group = rescan_buckets[score]
        rescan_hits = int(sum(rescan_group))
        rescan_retrieved += rescan_hits
        rescan_considered += len(rescan_group)
        rescan_result += rescan_hits / rescan_total * rescan_retrieved / rescan_considered
    return rescan_result


def rescan_evaluate(pairs, mapping, baseline, classification):
    rescan_by_area = defaultdict(list)
    for raw, row in pairs:
        if row.target is None or row.censored:
            continue
        rescan_estimate = mapping.apply(raw)
        low, high = mapping.band(raw)
        rescan_by_area[row.area].append((rescan_estimate, row.target, low <= row.target <= high))
    rows = [rescan_record for rescan_group in rescan_by_area.values() for rescan_record in rescan_group]
    rescan_loss = lambda guess, rescan_actual: (guess-rescan_actual)**2 if classification else abs(guess-rescan_actual)
    rescan_strata = tuple({'area': area, 'n': len(records), 'loss': round(mean(rescan_loss(e, y) for e, y, _ in records), 6),
                    'covered': sum(rescan_covered for _, _, rescan_covered in records)} for area, records in sorted(rescan_by_area.items()))
    return rescan_Validation('Brier' if classification else 'MAE',
                      mean(rescan_loss(rescan_estimate, rescan_actual) for rescan_estimate, rescan_actual, _ in rows) if rows else None,
                      mean(rescan_loss(baseline, rescan_actual) for _, rescan_actual, _ in rows) if rows else None,
                      len(rows), sum(y == 1 for _, y, _ in rows) if classification else 0,
                      sum(rescan_overlap for _, _, rescan_overlap in rows),
                      rescan_average_precision([(e,y) for e,y,_ in rows]) if classification else None, rescan_strata)


def rescan_audit_residuals(pairs,calibration):
    from statistics import median
    residuals = [(calibration.apply(score)-row.target,row.area) for score,row in pairs
                 if row.target is not None and not row.censored]
    if not residuals:
        return {'median':None,'bias':None,'coverage':None,'bands':[]}
    rescan_buckets = []
    for area in sorted({name for _,name in residuals}):
        rescan_signed = [rescan_error for rescan_error,name in residuals if name==area]
        rescan_inside = sum(abs(rescan_error)<=calibration.radius+1e-12 for rescan_error in rescan_signed)
        rescan_buckets.append({'area':area,'observed':len(rescan_signed),'bias':mean(rescan_signed),
                        'covered':rescan_inside,'overestimate':sum(rescan_error>0 for rescan_error in rescan_signed),
                        'underestimate':sum(rescan_error<0 for rescan_error in rescan_signed)})
    rescan_global_error = [rescan_error for rescan_error,_ in residuals]
    return {'median':median(rescan_global_error),'bias':mean(rescan_global_error),'bands':rescan_buckets,
            'coverage':sum(row['covered'] for row in rescan_buckets)/len(rescan_global_error)}


def rescan_reliability_points(pairs,mapping):
    rescan_effective = [(mapping.apply(score),row.target) for score,row in pairs if row.target is not None and not row.censored]
    if not mapping.classification:
        return []
    rescan_bins = [[] for _ in range(5)]
    for rescan_projection,rescan_actual in rescan_effective:
        rescan_bins[min(4,int(rescan_projection*5))].append((rescan_projection,rescan_actual))
    rescan_reliability = []
    for rescan_index,points in enumerate(rescan_bins):
        if points:
            rescan_avg_pred = mean(prediction for prediction,_ in points)
            rescan_rate = mean(rescan_actual for _,rescan_actual in points)
        else:
            rescan_avg_pred = rescan_rate = None
        rescan_reliability.append({'bin':rescan_index,'bounds':[rescan_index/5,(rescan_index+1)/5],'n':len(points),
                            'predicted':rescan_avg_pred,'observed':rescan_rate,
                            'gap':abs(rescan_avg_pred-rescan_rate) if points else None})
    return rescan_reliability
def rescan_choose_operating_threshold(pairs,mapping,missed_cost=3.,false_cost=1.):
    if min(missed_cost,false_cost)<=0:
        raise ValueError('复核成本须为正')
    if not mapping.classification:
        return None
    labels = [(mapping.apply(score),rescan_point.target) for score,rescan_point in pairs if not rescan_point.censored and rescan_point.target is not None]
    if len({rescan_label for _,rescan_label in labels})<2:
        return None
    rescan_cases = []
    for rescan_level in (.15,.25,.35,.45,.55,.65,.75,.85):
        rescan_missed = sum(score<rescan_level and rescan_observed==1 for score,rescan_observed in labels)
        rescan_unnecessary = sum(score>=rescan_level and rescan_observed==0 for score,rescan_observed in labels)
        rescan_cases.append({'threshold':rescan_level,'missed':rescan_missed,'unnecessary':rescan_unnecessary,
                      'dispatch_loss':missed_cost*rescan_missed+false_cost*rescan_unnecessary})
    return {'minimum':min(rescan_cases,key=lambda rescan_item:(rescan_item['dispatch_loss'],rescan_item['missed'],rescan_item['threshold'])),'grid':rescan_cases}
