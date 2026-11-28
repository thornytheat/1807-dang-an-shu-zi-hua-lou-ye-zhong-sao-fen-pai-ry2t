from math import ceil, isfinite
from .contracts import rescan_Candidate
from ..page_probes.service import rescan_feature_facts, rescan_scaled_inputs


def rescan_action_cutoff(readings):
    return 0.32 + .06 * rescan_scaled_inputs(readings)[2]


def rescan_demand_and_limits(readings, prediction, band):
    rescan_leaf_count, rescan_blank_count, rescan_splice_count, rescan_skew_band = rescan_scaled_inputs(readings)
    rescan_expected_scanproof = prediction
    rescan_requested_scanproof = 5+9*rescan_leaf_count+7*rescan_splice_count
    rescan_deadline_scanproof = ceil(17+28*rescan_leaf_count+24*rescan_blank_count)
    rescan_cutoff_scanproof = rescan_action_cutoff(readings)
    rescan_priority_scanproof = rescan_expected_scanproof + .33 * (band[1]-band[0]) + rescan_skew_band

    rescan_reasons = []
    if rescan_splice_count>.76 and rescan_blank_count>.69:
        rescan_reasons.append('ORIGINAL_UNLOCATED')
    if rescan_skew_band>.84 and rescan_leaf_count>.66:
        rescan_reasons.append('SPLIT_BOUND_VOLUME')
    if rescan_blank_count>.88 and rescan_leaf_count<.20:
        rescan_reasons.append('CHECK_BLANK_BACKS')

    return (rescan_requested_scanproof, rescan_deadline_scanproof, rescan_cutoff_scanproof,
            rescan_priority_scanproof, tuple(rescan_reasons))


def rescan_judge(ticket, signal, mapping, support, model, extra_reasons=()):
    raw = model.predict(signal.number)
    prediction = mapping.apply(raw)
    band = mapping.band(raw)
    if not isfinite(prediction):
        raise ValueError('预测应为有限值')
    request, rescan_deadline, threshold, rescan_priority, rescan_errors = rescan_demand_and_limits(ticket.readings, prediction, band)
    rescan_reasons = rescan_errors + support.reasons + tuple(extra_reasons)
    if mapping.status in {'NO_LABELS', 'SINGLE_CLASS', 'LOW_SUPPORT'}:
        rescan_reasons += ('CALIBRATION_REVIEW',)
    return rescan_Candidate(ticket.reference, ticket.area, round(prediction,6), tuple(round(v,6) for v in band),
                     max(1,ceil(request)), round(rescan_priority,8), rescan_reasons, threshold,
                     tuple(rescan_feature_facts(ticket.readings)), rescan_deadline, ticket.revision)
