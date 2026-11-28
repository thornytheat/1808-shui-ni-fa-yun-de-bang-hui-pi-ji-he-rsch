from dataclasses import replace
from itertools import combinations
from .contracts import (tare_LabelCorrection, tare_CorrectionQuarantine, tare_PlacementMove,
                        tare_MislabelStudy, tare_MislabelVerdict, tare_LabelReviewReport)
from ..tare_features.service import tare_signal_row, tare_learn_geometry, tare_support_check
from ..fraud_forest.service import tare_fit, tare_paired
from ..tare_evaluation.calibration import tare_calibrate
from ..dispatch_review.rules import tare_judge
from ..dispatch_review.service import tare_build_plan
from ..profile import tare_CLASSIFICATION, tare_BASE_CAPACITY


def tare_admit_corrections(corrections, fit_records, at):
    """按入账时点与训练窗资格筛选纠错记录；不合格的隔离并说明原因，绝不静默丢弃。"""
    fit_index = {record.reference: record for record in fit_records}
    admitted, quarantined = [], []
    seen = set()
    for item in corrections:
        if not isinstance(item, tare_LabelCorrection):
            raise ValueError('纠错记录须为 tare_LabelCorrection')
        if item.received.utcoffset() is None:
            raise ValueError('纠错入账时间须带时区')
        if item.reference in seen:
            quarantined.append(tare_CorrectionQuarantine(item.reference, 'DUPLICATE_CORRECTION', '同一单据存在多笔纠错，无法判定以哪笔为准'))
            continue
        seen.add(item.reference)
        if item.received > at:
            quarantined.append(tare_CorrectionQuarantine(item.reference, 'NOT_YET_BOOKED', '纠错记录晚于复核时点，入账前不参与'))
            continue
        record = fit_index.get(item.reference)
        if record is None:
            quarantined.append(tare_CorrectionQuarantine(item.reference, 'OUTSIDE_TRAINING_WINDOW', '纠错对象不在原训练窗内'))
            continue
        if record.outcome is None or record.censored:
            quarantined.append(tare_CorrectionQuarantine(item.reference, 'NOT_FITTED_LABEL', '该单据标签未成熟或被截尾，原模型并未使用其标签'))
            continue
        target = item.corrected_target
        if tare_CLASSIFICATION and target not in (0.0, 1.0):
            quarantined.append(tare_CorrectionQuarantine(item.reference, 'ILLEGAL_TARGET', '分类纠错标签必须为 0 或 1'))
            continue
        if target == record.outcome:
            quarantined.append(tare_CorrectionQuarantine(item.reference, 'NO_LABEL_CHANGE', '纠错标签与原标签一致，不构成错标'))
            continue
        admitted.append(item)
    return tuple(admitted), tuple(quarantined)


def _retrain_plan(training_signals, flips, calibration_signals, live_tickets, live_signals, budget):
    """只替换训练窗内的错标，照用当时的待复称车辆与双秤复称分钟。"""
    rows = list(training_signals)
    positions = {row.reference: index for index, row in enumerate(rows)}
    for reference, corrected_target in flips:
        index = positions[reference]
        rows[index] = replace(rows[index], target=float(corrected_target))
    rows = tuple(rows)
    model = tare_fit(rows)
    mapping = tare_calibrate(tare_paired(model, calibration_signals), tare_CLASSIFICATION)
    geometry = tare_learn_geometry(rows)
    seen_areas = {row.area for row in rows}
    candidates = tuple(
        tare_judge(ticket, live_signals[ticket.reference], mapping,
                   tare_support_check(live_signals[ticket.reference], geometry, seen_areas), model)
        for ticket in live_tickets)
    return model, mapping, tare_build_plan(candidates, budget)


def _plan_moves(baseline, candidate):
    before = {item.candidate.reference: item for item in baseline.queue}
    after = {item.candidate.reference: item for item in candidate.queue}
    if set(before) != set(after):
        raise ValueError('待复称名单必须与原训练窗回放一致')
    moves = []
    for reference in sorted(before):
        old, new = before[reference], after[reference]
        if old.state != new.state or old.units != new.units or old.position != new.position:
            moves.append(tare_PlacementMove(reference, old.state, new.state, old.position, new.position,
                                            new.units - old.units))
    return tuple(moves)


def _same_placement_plan(left, right):
    if left.budget != right.budget or len(left.queue) != len(right.queue):
        return False
    for left_item, right_item in zip(left.queue, right.queue, strict=True):
        if left_item.candidate.reference != right_item.candidate.reference:
            return False
        if (left_item.state, left_item.units, left_item.position) != (right_item.state, right_item.units, right_item.position):
            return False
    return True


def _subset_order(count):
    """单笔优先，再全批，再按规模从小到大穷举，保证顺序确定且可被预算截断。"""
    yield ()
    for index in range(count):
        yield (index,)
    if count > 1:
        yield tuple(range(count))
    for size in range(2, count):
        yield from combinations(range(count), size)


def tare_review_mislabels(corrections, *, fit_records, calibration_records, live_tickets, live_signals,
                          geometry, model, calibration, capacity=tare_BASE_CAPACITY,
                          retrain_budget=12, as_of=None, signed_queue=None):
    """在重训次数上限内回放错标影响，给出每辆车的换位结论；证据不足者留待核。

    重训只替换原训练窗的错标，待复称车辆与分钟容量照用原名单。已签回执仅用于比对，
    函数不会写入或修改任何回执。
    """
    if not isinstance(retrain_budget, int) or isinstance(retrain_budget, bool) or not 0 <= retrain_budget <= 10000:
        raise ValueError('重训次数上限须为 0 至 10000 的整数')
    if not isinstance(capacity, int) or isinstance(capacity, bool) or not 0 <= capacity <= 5000:
        raise ValueError('双秤复称分钟须为 0 至 5000 的整数')
    if as_of is None or as_of.utcoffset() is None:
        raise ValueError('复核时点须带时区')

    admitted, quarantined = tare_admit_corrections(corrections, fit_records, as_of)

    def blocked(reason):
        return tare_LabelReviewReport(False, reason, retrain_budget, 0, admitted, quarantined,
                                      (), tuple(item.reference for item in admitted), (), False,
                                      baseline_verified=False)

    training_signals = tuple(tare_signal_row(record) for record in fit_records)
    calibration_signals = tuple(tare_signal_row(record) for record in calibration_records)
    baseline_model, baseline_mapping, baseline_plan = _retrain_plan(
        training_signals, (), calibration_signals, live_tickets, live_signals, capacity)

    # 原名单重算不可复现：不出任何换位结论。
    if model.describe() != baseline_model.describe():
        return blocked('BASELINE_MODEL_NOT_REPRODUCIBLE')
    if calibration.public() != baseline_mapping.public():
        return blocked('BASELINE_CALIBRATION_NOT_REPRODUCIBLE')
    if geometry.inspect() != tare_learn_geometry(training_signals).inspect():
        return blocked('BASELINE_GEOMETRY_NOT_REPRODUCIBLE')
    if signed_queue is not None and not _same_placement_plan(signed_queue, baseline_plan):
        return blocked('SIGNED_QUEUE_NOT_REPRODUCIBLE')

    if len(admitted) == 0:
        return tare_LabelReviewReport(True, None, retrain_budget, 0, admitted, quarantined, (), (), (), False)

    if retrain_budget <= 0:
        return tare_LabelReviewReport(True, None, retrain_budget, 0, admitted, quarantined, (),
                                      tuple(item.reference for item in admitted), (), False)

    flips = tuple((item.reference, item.corrected_target) for item in admitted)
    studies = []
    plans = {(): baseline_plan}
    used = 0  # 仅计入错标回放重训；原名单复现是前置核验，不占重训次数上限
    completed_singletons = set()
    for subset in _subset_order(len(admitted)):
        if used >= retrain_budget:
            break
        if subset in plans:
            continue
        _, _, plan = _retrain_plan(training_signals, tuple(flips[i] for i in subset),
                                   calibration_signals, live_tickets, live_signals, capacity)
        plans[subset] = plan
        used += 1
        moves = _plan_moves(baseline_plan, plan)
        studies.append(tare_MislabelStudy(tuple(admitted[i].reference for i in subset), used, moves))
        if len(subset) == 1:
            completed_singletons.add(subset[0])

    unstudied = tuple(admitted[i].reference for i in range(len(admitted)) if i not in completed_singletons)
    observed = {}
    for study in studies:
        for move in study.moves:
            observed.setdefault(move.reference, []).append((study.corrections, move))

    verdicts = []
    for reference in sorted(observed):
        evidences = observed[reference]
        single_sources = tuple(sorted({source[0] for source, _ in evidences if len(source) == 1}))
        if single_sources:
            note = '单笔错标重训即可复现换位'
            verdict = 'confirmed'
            attributed = single_sources
        else:
            # 只在多笔合并重训中出现：可能是相互抵消后的净效应，无法归到具体某一笔。
            note = '仅在多笔合并重训中换位，存在影响相互抵消，证据不足，留待核'
            verdict = 'pending'
            attributed = ()
        verdicts.append(tare_MislabelVerdict(reference, verdict, attributed,
                                             tuple(move for _, move in evidences), note))

    return tare_LabelReviewReport(True, None, retrain_budget, used, admitted, quarantined,
                                  tuple(studies), unstudied, tuple(verdicts), False)
