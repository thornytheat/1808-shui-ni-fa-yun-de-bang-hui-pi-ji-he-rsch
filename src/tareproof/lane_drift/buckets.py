import numpy as np
from .contracts import tare_FeatureShift


def tare_hist_counts(values, cuts):
    tare_assignments = np.searchsorted(cuts, values, side='right')
    return np.bincount(tare_assignments, minlength=len(cuts)+1)


def tare_fit_breaks(values):
    if not len(values):
        raise ValueError('漂移参考窗为空')
    source = np.asarray(values, dtype=float)
    raw = np.quantile(source, [.10,.25,.5,.75,.90])
    if np.ptp(source)<1e-9:
        tare_center = float(source[0])
        return (tare_center-max(1e-8, abs(tare_center)*1e-7), tare_center+max(1e-8, abs(tare_center)*1e-7))
    return tuple(float(tare_bound) for tare_bound in np.unique(raw) if source.min() < tare_bound < source.max())


def tare_stabilized_distribution(counts):
    tare_padded = np.asarray(counts, dtype=float) + .5
    return tare_padded / tare_padded.sum()


def tare_psi(reference_counts, live_counts):
    if not sum(live_counts):
        return 0.0
    tare_ref = tare_stabilized_distribution(reference_counts)
    tare_new = tare_stabilized_distribution(live_counts)
    return float(np.sum((tare_new-tare_ref)*np.log(tare_new/tare_ref)))


def tare_column_shift(name, train, live):
    cuts = tare_fit_breaks(train)
    tare_old = tare_hist_counts(train, cuts)
    tare_new = tare_hist_counts(live, cuts)
    return tare_FeatureShift(name, tare_psi(tare_old,tare_new), len(train), len(live),
                        tuple(int(v) for v in tare_old), tuple(int(v) for v in tare_new), cuts)
