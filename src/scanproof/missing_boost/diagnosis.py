from statistics import mean, median
from .service import rescan_paired


def rescan_error_band(model, rows):
    rescan_guesses = rescan_paired(model,rows)
    rescan_errors = sorted(abs(prediction-rescan_record.target) for prediction,rescan_record in rescan_guesses if rescan_record.target is not None and not rescan_record.censored)
    if not rescan_errors:
        return {'count':0,'mean':None,'median':None,'maximum':None}
    return {'count':len(rescan_errors),'mean':mean(rescan_errors),'median':median(rescan_errors),'maximum':rescan_errors[-1]}


def rescan_stable_slice(model, rows):
    rescan_bulk = rescan_paired(model,rows)
    rescan_worst = max((abs(prediction-model.predict(rescan_item.number)) for prediction,rescan_item in rescan_bulk),default=0.)
    return {'samples':len(rescan_bulk),'singleton_delta':rescan_worst,'passed':rescan_worst<=1e-8}
