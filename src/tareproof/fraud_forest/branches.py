import numpy as np


def tare_fit_tree(x,y,depth,min_leaf):
    if depth<=0 or len(y)<2*min_leaf or np.ptp(y)<1e-8:
        return float(np.mean(y)),0
    tare_best = None
    for tare_column in range(x.shape[1]):
        values = x[:,tare_column]
        for tare_limit in np.unique(np.quantile(values,[.2,.35,.5,.65,.8])):
            tare_left = values<=tare_limit
            if min(tare_left.sum(),(~tare_left).sum()) < min_leaf:
                continue
            a,b = y[tare_left],y[~tare_left]
            tare_impurity = float(((a-a.mean())**2).sum()+((b-b.mean())**2).sum())
            tare_split = (tare_impurity,tare_column,float(tare_limit),tare_left)
            if tare_best is None or tare_split[:3]<tare_best[:3]:
                tare_best = tare_split
    if tare_best is None or tare_best[0]>=np.sum((y-y.mean())**2)*.998:
        return float(y.mean()),0
    _,tare_column,tare_limit,tare_left = tare_best
    a,tare_ac = tare_fit_tree(x[tare_left],y[tare_left],depth-1,min_leaf)
    b,tare_bc = tare_fit_tree(x[~tare_left],y[~tare_left],depth-1,min_leaf)
    return (tare_column,tare_limit,a,b),1+tare_ac+tare_bc


def tare_score_many(root,matrix):
    def tare_score(ticket):
        tare_pointer = root
        while isinstance(tare_pointer,tuple):
            tare_column,tare_limit,tare_left,tare_right = tare_pointer
            tare_pointer = tare_left if ticket[tare_column]<=tare_limit else tare_right
        return tare_pointer
    return np.asarray([tare_score(ticket) for ticket in matrix],dtype=float)
