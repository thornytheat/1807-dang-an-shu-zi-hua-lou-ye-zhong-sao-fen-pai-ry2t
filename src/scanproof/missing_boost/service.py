from hashlib import sha256
from math import isfinite
import numpy as np
from .contracts import rescan_Fitted
from .estimator import train
from ..profile import rescan_ALGORITHM,rescan_CLASSIFICATION
from ..page_probes.service import rescan_as_matrix, rescan_FEATURE_NAMES


def rescan_fit(signals):
    rescan_pool = tuple(signals)
    if len({row.reference for row in rescan_pool})!=len(rescan_pool):
        raise ValueError('训练存在重复单据')
    rescan_matured = [r for r in rescan_pool if r.target is not None and (rescan_ALGORITHM=='survival' or not r.censored)]
    if len(rescan_matured)<12:
        raise ValueError('训练至少需要 12 条已成熟单据')
    x = rescan_as_matrix(rescan_matured)
    y = np.asarray([row.target for row in rescan_matured],dtype=float)
    if not np.isfinite(y).all() or (y<0).any():
        raise ValueError('训练标签非法')
    if rescan_CLASSIFICATION and not set(y).issubset({0.,1.}):
        raise ValueError('分类标签必须为 0 或 1')
    censored = np.asarray([row.censored for row in rescan_matured],dtype=bool)
    if rescan_CLASSIFICATION and len(set(y))==1:
        rescan_rate = float((y.sum()+1)/(len(y)+2))
        rescan_callback = lambda matrix: np.full(len(matrix),rescan_rate)
        rescan_parameters = {'fallback':'SINGLE_CLASS_TRAINING','prior':rescan_rate}
    else:
        rescan_callback,rescan_parameters = train(x,y,censored)
    rescan_signature = sha256(np.asarray(np.column_stack((x,y,censored)),dtype='<f8').tobytes()).hexdigest()
    return rescan_Fitted(rescan_ALGORITHM,rescan_callback,{**rescan_parameters,'fit_sha256':rescan_signature},len(rescan_FEATURE_NAMES),rescan_CLASSIFICATION,len(x))


def rescan_paired(model, records):
    rows = tuple(records)
    if not rows:
        return ()
    rescan_forecasts = model.batch(rescan_as_matrix(rows))
    return tuple((float(rescan_estimate),row) for rescan_estimate,row in zip(rescan_forecasts,rows,strict=True))


def rescan_local_sensitivity(model, row, delta=.04):
    if not isfinite(delta) or delta<=0:
        raise ValueError('扰动尺度必须为正数')
    rescan_origin = row.vector()
    rescan_patterns = np.repeat(rescan_origin[None,:],len(rescan_origin),axis=0)
    rescan_locations = np.arange(len(rescan_origin))
    rescan_patterns[rescan_locations,rescan_locations]+=delta
    prediction = model.predict(rescan_origin)
    rescan_change = model.batch(rescan_patterns)-prediction
    return [{'feature':name,'difference':round(float(rescan_effect),8),'change':delta}
            for name,rescan_effect in zip(rescan_FEATURE_NAMES,rescan_change,strict=True)]


def rescan_measurement_uncertainty(model, measurements):
    from .contracts import rescan_Fitted
    rescan_variants = tuple(measurements)
    if not rescan_variants:
        return []
    rescan_alternatives = []
    for rescan_probe in rescan_variants:
        rescan_alternatives += [rescan_probe['lower_input'],rescan_probe['upper_input']]
    forecast = model.batch(rescan_alternatives)
    rescan_summary = []
    for rescan_position,rescan_probe in enumerate(rescan_variants):
        low,high = forecast[2*rescan_position:2*rescan_position+2]
        rescan_center = {key:rescan_probe[key] for key in ('field','label','original','low','high','affected','span_movement')}
        rescan_center.update({'forecast_at_low':float(low),'forecast_at_high':float(high),
                       'marginal_difference':float(high-low),'monotonic_here':bool(high>=low)})
        rescan_summary.append(rescan_center)
    return rescan_summary


def rescan_grouped_fit_effects(model, samples):
    from collections import defaultdict
    rescan_observations = rescan_paired(model,[rescan_item for rescan_item in samples if not rescan_item.censored and rescan_item.target is not None])
    rescan_lanes = defaultdict(list)
    for rescan_projection,rescan_point in rescan_observations:
        rescan_lanes[rescan_point.area].append((rescan_projection,rescan_point.target))
    rescan_evidence = []
    for rescan_district,pairs in sorted(rescan_lanes.items()):
        rescan_predictions, rescan_actual = np.asarray(pairs).T
        rescan_evidence.append({'district':rescan_district,'votes':len(pairs),'residual_mean':float(np.mean(rescan_actual-rescan_predictions)),
                         'prediction_min':float(rescan_predictions.min()),'prediction_max':float(rescan_predictions.max()),
                         'overestimate_count':int(np.count_nonzero(rescan_predictions>rescan_actual)),
                         'underestimate_count':int(np.count_nonzero(rescan_predictions<rescan_actual))})
    return rescan_evidence
def rescan_attribution_breakdown(model,signal):
    rescan_measures = sorted(rescan_local_sensitivity(model,signal),key=lambda rescan_item:(-abs(rescan_item['difference']),rescan_item['feature']))
    rescan_total = sum(abs(rescan_item['difference']) for rescan_item in rescan_measures)
    return [{**score,'share':abs(score['difference'])/rescan_total if rescan_total else 0.} for score in rescan_measures]


def rescan_scored_revisions(model,records):
    rescan_features = tuple(records)
    return [{'reference':row.reference,'area':row.area,'estimate':score,
             'mature':row.target is not None,'censored':row.censored} for score,row in rescan_paired(model,rescan_features)]

def rescan_low_high_accounts(model, data):
    rescan_result = list(rescan_paired(model,data))
    if not rescan_result:
        return {'smallest':None,'largest':None,'n':0}
    rescan_sorted_results = sorted(rescan_result,key=lambda rescan_item:(rescan_item[0],rescan_item[1].reference))
    rescan_edges = rescan_sorted_results[0], rescan_sorted_results[-1]
    return {'smallest':{'forecast':rescan_edges[0][0],'ref':rescan_edges[0][1].reference},
            'largest':{'forecast':rescan_edges[1][0],'ref':rescan_edges[1][1].reference},'n':len(rescan_result)}
