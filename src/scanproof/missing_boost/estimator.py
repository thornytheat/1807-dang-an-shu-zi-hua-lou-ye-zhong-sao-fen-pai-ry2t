import numpy as np


def rescan_probability(score):
    return np.exp(-np.logaddexp(0.,-score))


def train(x,y,censored):
    rescan_proportion = (y.sum()+1)/(len(y)+2)
    rescan_origin = float(np.log(rescan_proportion/(1-rescan_proportion)))
    rescan_log_odds = np.full(len(y),rescan_origin)
    rescan_predicates = [(rescan_col,float(rescan_bound),x[:,rescan_col]<=rescan_bound) for rescan_col in range(x.shape[1])
                  for rescan_bound in np.unique(np.quantile(x[:,rescan_col],[.19,.34,.5,.66,.81]))]
    rescan_learners = []
    for _ in range(35):
        rescan_guesses = rescan_probability(rescan_log_odds)
        rescan_residual = y-rescan_guesses
        rescan_curvature = rescan_guesses*(1-rescan_guesses)
        rescan_generation = []
        for rescan_col,rescan_bound,rescan_mask in rescan_predicates:
            if min(rescan_mask.sum(),(~rescan_mask).sum())<7:
                continue
            rescan_left,rescan_right = float(rescan_residual[rescan_mask].sum()),float(rescan_residual[~rescan_mask].sum())
            expected,other = float(rescan_curvature[rescan_mask].sum()+1),float(rescan_curvature[~rescan_mask].sum()+1)
            rescan_gain = rescan_left*rescan_left/expected + rescan_right*rescan_right/other
            rescan_generation.append((rescan_gain,-rescan_col,-rescan_bound,.16*rescan_left/expected,.16*rescan_right/other,rescan_mask))
        if not rescan_generation:
            break
        rescan_gain, rescan_column, rescan_limit, rescan_left, rescan_right, rescan_mask = max(rescan_generation,key=lambda rescan_item:rescan_item[:3])
        if rescan_gain < .025:
            break
        rescan_learners.append((-rescan_column,-rescan_limit,rescan_left,rescan_right))
        rescan_log_odds += np.where(rescan_mask,rescan_left,rescan_right)
    def project(matrix):
        rescan_final = np.full(len(matrix),rescan_origin)
        for rescan_column,rescan_limit,rescan_left,rescan_right in rescan_learners:
            rescan_final += np.where(matrix[:,rescan_column]<=rescan_limit,rescan_left,rescan_right)
        return rescan_probability(rescan_final)
    return project, {'stump_count':len(rescan_learners),'first_splits':[list(rescan_item[:2]) for rescan_item in rescan_learners[:5]]}
