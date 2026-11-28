import math
import numpy as np
from .contracts import rescan_Calibration


def rescan_stable_probability(logits):
    return np.exp(-np.logaddexp(0.0, -np.asarray(logits, dtype=float)))


def rescan_observed_pairs(pairs):
    return [(forecast, row.target) for forecast, row in pairs if row.target is not None and not row.censored]


def rescan_residual_radius(residuals):
    residuals = sorted(float(abs(rescan_error)) for rescan_error in residuals)
    if not residuals:
        return 0.0
    rescan_rank = min(len(residuals), math.ceil((len(residuals) + 1) * .80))
    return residuals[rescan_rank - 1]


def rescan_calibrate(pairs, classification):
    rescan_known = rescan_observed_pairs(pairs)
    if not rescan_known:
        return rescan_Calibration(0., 1., 1. if classification else 0., 0, 'NO_LABELS', classification)
    rescan_estimated, rescan_measured = np.asarray(rescan_known, dtype=float).T
    if classification and len(set(rescan_measured)) < 2:
        return rescan_Calibration(0., 1., rescan_residual_radius(rescan_estimated-rescan_measured), len(rescan_known), 'SINGLE_CLASS', classification)
    if len(rescan_known) < 8:
        return rescan_Calibration(0., 1., rescan_residual_radius(rescan_estimated-rescan_measured), len(rescan_known), 'LOW_SUPPORT', classification)
    if classification:
        rescan_limited = np.clip(rescan_estimated, 1e-6, 1.-1e-6)
        logits = np.log(rescan_limited / (1-rescan_limited))
        rescan_alternatives = []
        for rescan_temp in (.70, .85, 1., 1.15, 1.4, 1.8):
            rescan_probabilities = rescan_stable_probability(logits / rescan_temp)
            rescan_alternatives.append((float(np.mean((rescan_probabilities-rescan_measured)**2)), abs(rescan_temp-1.), rescan_temp))
        rescan_temperature = min(rescan_alternatives)[2]
        rescan_shaped = rescan_stable_probability(logits / rescan_temperature)
        rescan_spread = float(np.var(rescan_shaped))
        rescan_slope = float(np.clip(np.mean((rescan_shaped-rescan_shaped.mean()) * (rescan_measured-rescan_measured.mean())) / (rescan_spread+.022), .50, 1.35))
        rescan_bias = float((rescan_measured.mean() - rescan_slope * rescan_shaped.mean())*.65)
        # Keep the exported calibrator affine in raw probability and compare on the calibrator window.
        rescan_candidate = np.clip(rescan_bias+rescan_slope*rescan_estimated, 0., 1.)
        if np.mean((rescan_candidate-rescan_measured)**2) >= np.mean((rescan_estimated-rescan_measured)**2):
            rescan_bias, rescan_slope, rescan_candidate = 0., 1., rescan_estimated
        return rescan_Calibration(rescan_bias, rescan_slope, rescan_residual_radius(rescan_candidate-rescan_measured), len(rescan_known), 'AFFINE_VALIDATED', True)
    rescan_bias = float(np.median(rescan_measured-rescan_estimated))
    return rescan_Calibration(rescan_bias, 1., rescan_residual_radius(rescan_measured-rescan_estimated-rescan_bias), len(rescan_known), 'RESIDUAL_VALIDATED', False)
