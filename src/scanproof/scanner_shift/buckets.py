import numpy as np
from .contracts import rescan_FeatureShift


def rescan_hist_counts(values, cuts):
    rescan_assignments = np.searchsorted(cuts, values, side='right')
    return np.bincount(rescan_assignments, minlength=len(cuts)+1)


def rescan_fit_breaks(values):
    if not len(values):
        raise ValueError('漂移参考窗为空')
    source = np.asarray(values, dtype=float)
    raw = np.quantile(source, [.10,.25,.5,.75,.90])
    if np.ptp(source)<1e-9:
        rescan_center = float(source[0])
        return (rescan_center-max(1e-8, abs(rescan_center)*1e-7), rescan_center+max(1e-8, abs(rescan_center)*1e-7))
    return tuple(float(rescan_bound) for rescan_bound in np.unique(raw) if source.min() < rescan_bound < source.max())


def rescan_stabilized_distribution(counts):
    rescan_padded = np.asarray(counts, dtype=float) + .5
    return rescan_padded / rescan_padded.sum()


def rescan_psi(reference_counts, live_counts):
    if not sum(live_counts):
        return 0.0
    rescan_ref = rescan_stabilized_distribution(reference_counts)
    rescan_new = rescan_stabilized_distribution(live_counts)
    return float(np.sum((rescan_new-rescan_ref)*np.log(rescan_new/rescan_ref)))


def rescan_column_shift(name, train, live):
    cuts = rescan_fit_breaks(train)
    rescan_old = rescan_hist_counts(train, cuts)
    rescan_new = rescan_hist_counts(live, cuts)
    return rescan_FeatureShift(name, rescan_psi(rescan_old,rescan_new), len(train), len(live),
                        tuple(int(v) for v in rescan_old), tuple(int(v) for v in rescan_new), cuts)
