from statistics import mean, median
from .service import tare_paired


def tare_error_band(model, rows):
    tare_guesses = tare_paired(model,rows)
    tare_errors = sorted(abs(prediction-tare_record.target) for prediction,tare_record in tare_guesses if tare_record.target is not None and not tare_record.censored)
    if not tare_errors:
        return {'count':0,'mean':None,'median':None,'maximum':None}
    return {'count':len(tare_errors),'mean':mean(tare_errors),'median':median(tare_errors),'maximum':tare_errors[-1]}


def tare_stable_slice(model, rows):
    tare_bulk = tare_paired(model,rows)
    tare_worst = max((abs(prediction-model.predict(item.number)) for prediction,item in tare_bulk),default=0.)
    return {'samples':len(tare_bulk),'singleton_delta':tare_worst,'passed':tare_worst<=1e-8}
