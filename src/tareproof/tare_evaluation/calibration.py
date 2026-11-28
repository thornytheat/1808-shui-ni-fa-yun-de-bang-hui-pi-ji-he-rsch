import math
import numpy as np
from .contracts import tare_Calibration


def tare_stable_probability(logits):
    return np.exp(-np.logaddexp(0.0, -np.asarray(logits, dtype=float)))


def tare_observed_pairs(pairs):
    return [(forecast, row.target) for forecast, row in pairs if row.target is not None and not row.censored]


def tare_residual_radius(residuals):
    residuals = sorted(float(abs(tare_error)) for tare_error in residuals)
    if not residuals:
        return 0.0
    tare_rank = min(len(residuals), math.ceil((len(residuals) + 1) * .80))
    return residuals[tare_rank - 1]


def tare_calibrate(pairs, classification):
    tare_known = tare_observed_pairs(pairs)
    if not tare_known:
        return tare_Calibration(0., 1., 1. if classification else 0., 0, 'NO_LABELS', classification)
    tare_estimated, tare_measured = np.asarray(tare_known, dtype=float).T
    if classification and len(set(tare_measured)) < 2:
        return tare_Calibration(0., 1., tare_residual_radius(tare_estimated-tare_measured), len(tare_known), 'SINGLE_CLASS', classification)
    if len(tare_known) < 8:
        return tare_Calibration(0., 1., tare_residual_radius(tare_estimated-tare_measured), len(tare_known), 'LOW_SUPPORT', classification)
    if classification:
        tare_limited = np.clip(tare_estimated, 1e-6, 1.-1e-6)
        logits = np.log(tare_limited / (1-tare_limited))
        tare_alternatives = []
        for tare_temp in (.70, .85, 1., 1.15, 1.4, 1.8):
            tare_probabilities = tare_stable_probability(logits / tare_temp)
            tare_alternatives.append((float(np.mean((tare_probabilities-tare_measured)**2)), abs(tare_temp-1.), tare_temp))
        tare_temperature = min(tare_alternatives)[2]
        tare_shaped = tare_stable_probability(logits / tare_temperature)
        tare_spread = float(np.var(tare_shaped))
        tare_slope = float(np.clip(np.mean((tare_shaped-tare_shaped.mean()) * (tare_measured-tare_measured.mean())) / (tare_spread+.022), .50, 1.35))
        tare_bias = float((tare_measured.mean() - tare_slope * tare_shaped.mean())*.65)
        # Keep the exported calibrator affine in raw probability and compare on the calibrator window.
        tare_candidate = np.clip(tare_bias+tare_slope*tare_estimated, 0., 1.)
        if np.mean((tare_candidate-tare_measured)**2) >= np.mean((tare_estimated-tare_measured)**2):
            tare_bias, tare_slope, tare_candidate = 0., 1., tare_estimated
        return tare_Calibration(tare_bias, tare_slope, tare_residual_radius(tare_candidate-tare_measured), len(tare_known), 'AFFINE_VALIDATED', True)
    tare_bias = float(np.median(tare_measured-tare_estimated))
    return tare_Calibration(tare_bias, 1., tare_residual_radius(tare_measured-tare_estimated-tare_bias), len(tare_known), 'RESIDUAL_VALIDATED', False)
