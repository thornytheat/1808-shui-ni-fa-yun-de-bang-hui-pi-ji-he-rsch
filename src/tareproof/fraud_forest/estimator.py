import numpy as np
from .branches import tare_fit_tree, tare_score_many


def train(x,y,censored):
    # Local generator makes bootstrapping reproducible and never changes caller randomness.
    tare_sampling = np.random.default_rng(8015)
    tare_estimators = []
    for _ in range(15):
        tare_subset = np.sort(tare_sampling.choice(x.shape[1],size=max(2,x.shape[1]-2),replace=False))
        tare_bag = tare_sampling.integers(0,len(y),size=len(y))
        tare_branch, tare_count = tare_fit_tree(x[tare_bag][:,tare_subset], y[tare_bag], depth=4,min_leaf=7)
        tare_estimators.append((tare_subset,tare_branch,tare_count))
    def project(matrix):
        tare_estimates = np.stack([tare_score_many(tare_branch,matrix[:,tare_columns]) for tare_columns,tare_branch,_ in tare_estimators])
        return np.clip(.04+.92*tare_estimates.mean(axis=0),.04,.96)
    return project, {'trees':len(tare_estimators),'branch_counts':[tare_entry[2] for tare_entry in tare_estimators], 'seed':8015}
