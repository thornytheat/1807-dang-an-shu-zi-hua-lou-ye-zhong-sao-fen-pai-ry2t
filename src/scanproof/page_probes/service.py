import numpy as np
from .contracts import rescan_Scaling, rescan_Support
from .derivations import rescan_FEATURE_NAMES, rescan_feature_facts, rescan_signal_row, rescan_scaled_inputs
from ..profile import rescan_AREA_NAMES


def rescan_as_matrix(rows):
    matrix = np.asarray([row.number for row in rows], dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[1] != len(rescan_FEATURE_NAMES):
        raise ValueError('需要非空且列宽一致的特征矩阵')
    if not np.isfinite(matrix).all():
        raise ValueError('报告含非有限特征')
    return matrix


def rescan_learn_geometry(rows):
    matrix = rescan_as_matrix(rows)
    rescan_center = np.median(matrix, axis=0)
    rescan_quantiles = np.quantile(matrix, [.15, .85], axis=0)
    rescan_width = rescan_quantiles[1] - rescan_quantiles[0]
    rescan_degenerate = rescan_width <= 1e-9
    return rescan_Scaling(tuple(rescan_center), tuple(np.where(rescan_degenerate, 1., rescan_width)),
                   tuple(name for name, rescan_closed in zip(rescan_FEATURE_NAMES, rescan_degenerate, strict=True) if rescan_closed), len(matrix))


def rescan_to_standard(matrix, geometry):
    return (np.asarray(matrix, dtype=np.float64) - geometry.centers) / geometry.scales


def rescan_support_check(row, geometry, seen_areas):
    rescan_standard = rescan_to_standard(row.number, geometry)
    rescan_raw_positions = rescan_scaled_inputs(row.source_values)
    rescan_reasons = []
    rescan_novel = [rescan_FEATURE_NAMES[i] for i, rescan_position in enumerate(rescan_raw_positions) if not -.18 <= rescan_position <= 1.18]
    if rescan_novel:
        rescan_reasons.append('OUTSIDE_READING_ENVELOPE')
    if row.area not in seen_areas:
        rescan_reasons.append('AREA_WITHOUT_HISTORY')
    rescan_columns = tuple(rescan_FEATURE_NAMES[i] for i in np.argsort(-np.abs(rescan_standard), kind='stable')[:3])
    rescan_distance = float(np.max(np.abs(rescan_standard)))
    if rescan_distance > 4.2:
        rescan_reasons.append('OUTSIDE_TRAINING_SUPPORT')
    return rescan_Support(rescan_distance, tuple(rescan_reasons), tuple(rescan_novel) or rescan_columns)


def rescan_per_area(rows):
    rows = tuple(rows)
    return {name: sum(row.area == name for row in rows) for name in rescan_AREA_NAMES}


def rescan_perturbation_paths(ticket, geometry):
    from dataclasses import replace
    from ..profile import rescan_FIELDS
    rescan_origin = rescan_signal_row(ticket)
    raw = rescan_origin.source_values
    rescan_positive = []
    rescan_negative = []
    for rescan_position, (field,rescan_label,rescan_lower,rescan_upper) in enumerate(rescan_FIELDS):
        rescan_span = float(rescan_upper)-float(rescan_lower)
        rescan_step = max(.01, rescan_span*.04)
        rescan_measure = raw[rescan_position]
        rescan_upper_perturbation = list(raw)
        rescan_lower_perturbation = list(raw)
        rescan_upper_perturbation[rescan_position] = rescan_measure + rescan_step
        rescan_lower_perturbation[rescan_position] = max(0.,rescan_measure-rescan_step)
        rescan_up = rescan_signal_row(replace(ticket,readings=tuple(rescan_upper_perturbation)))
        rescan_down = rescan_signal_row(replace(ticket,readings=tuple(rescan_lower_perturbation)))
        rescan_positive.append((field,rescan_label,rescan_measure,rescan_upper_perturbation[rescan_position],rescan_up))
        rescan_negative.append((field,rescan_label,rescan_measure,rescan_lower_perturbation[rescan_position],rescan_down))
    rescan_findings = []
    baseline = rescan_to_standard(rescan_origin.number,geometry)
    for rescan_up,rescan_down in zip(rescan_positive,rescan_negative,strict=True):
        rescan_high_delta = rescan_to_standard(rescan_up[-1].number,geometry)-baseline
        rescan_low_delta = rescan_to_standard(rescan_down[-1].number,geometry)-baseline
        rescan_fields = tuple(rescan_FEATURE_NAMES[rescan_slot] for rescan_slot,value in enumerate(rescan_high_delta) if abs(value)>1e-8)
        rescan_findings.append({'field':rescan_up[0],'label':rescan_up[1],'original':rescan_up[2],'low':rescan_down[3],'high':rescan_up[3],
                         'lower_input':rescan_down[-1].number,'upper_input':rescan_up[-1].number,'affected':rescan_fields,
                         'span_movement':float(np.linalg.norm(rescan_high_delta-rescan_low_delta))})
    return rescan_findings


def rescan_feature_quality(rows,geometry):
    samples = tuple(rows)
    matrix = rescan_to_standard(rescan_as_matrix(samples),geometry)
    rescan_violations = []
    for rescan_slot, name in enumerate(rescan_FEATURE_NAMES):
        rescan_column = matrix[:,rescan_slot]
        rescan_center = float(np.median(rescan_column))
        rescan_deviations = np.abs(rescan_column-rescan_center)
        rescan_violations.append({'feature':name,'max_robust_distance':float(np.max(rescan_deviations)),
                           'beyond_training_width':int(np.count_nonzero(rescan_deviations>1.)),
                           'same_center':int(np.count_nonzero(rescan_deviations<1e-6))})
    return rescan_violations
def rescan_summarize_feature_flags(rows, geometry, observed_areas):
    items = [rescan_support_check(row,geometry,observed_areas) for row in rows]
    rescan_counters = {}
    for rescan_item in items:
        for rescan_column in rescan_item.contributing:
            if rescan_item.reasons:
                rescan_counters[rescan_column] = rescan_counters.get(rescan_column,0) + 1
    return {'review_columns':rescan_counters,'observed':len(items),'accepted':sum(rescan_item.accepted for rescan_item in items),
            'out_of_support':sum(not rescan_item.accepted for rescan_item in items)}
