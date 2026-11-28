from contextlib import closing
from datetime import timedelta
import pytest
from tareproof.label_review.contracts import tare_LabelCorrection
from tareproof.label_review.service import tare_admit_corrections


def _correction(session, reference, target, *, received=None):
    received = received or session.clock.scored - timedelta(hours=1)
    return tare_LabelCorrection(reference, float(target), received)


def _flip_pair(session):
    """一正一负两笔错标，单独重训与合并重训的影响并不相同。"""
    positive = next(row for row in session.replay.fit.booked if row.outcome == 1.0)
    negative = next(row for row in session.replay.fit.booked if row.outcome == 0.0)
    return (_correction(session, positive.reference, 0.0),
            _correction(session, negative.reference, 1.0))


def _call(session, corrections, budget=12, signed_queue=None, capacity=None):
    from tareproof.profile import tare_BASE_CAPACITY
    return session.review_mislabels(corrections, retrain_budget=budget,
                                    capacity=tare_BASE_CAPACITY if capacity is None else capacity,
                                    signed_queue=signed_queue)


def test_baseline_reproduces_and_singleton_flip_moves_vehicles(session):
    correction = _flip_pair(session)[0]
    report = _call(session, [correction], budget=4)
    assert report.reproducible and report.blocked_reason is None
    assert report.baseline_verified
    assert report.retrains_used == 1  # 原名单复现是前置核验，只计一笔错标回放重训
    study = report.studies[0]
    assert study.corrections == (correction.reference,)
    assert study.moves  # 确实有车换位
    # 车本身没改过标签：被挤出、补进或仅在名单内调位都算受影响
    effects = {move.reference: move for move in study.moves}
    assert any(move.displaced for move in study.moves) or any(move.from_position != move.to_position for move in study.moves)
    assert set(report.confirmed) == set(effects)
    assert len(report.pending) == 0 and len(report.unstudied_singletons) == 0
    assert all(v.attributed == (correction.reference,) for v in report.verdicts)


def test_batch_retrain_can_cancel_singleton_effects(session):
    first, second = _flip_pair(session)
    report = _call(session, [first, second], budget=8)
    singleton = {correction.reference: study for study in report.studies
                 for correction in [next(c for c in report.admitted if c.reference in study.corrections)]
                 if len(study.corrections) == 1}
    alone = {move.reference for study in singleton.values() for move in study.moves}
    batch = next(study for study in report.studies if len(study.corrections) == 2)
    together = {move.reference for move in batch.moves}
    # 同批重训的净影响集合与逐笔重训不同（抵消/叠加都可能发生）
    assert alone != together
    # 逐笔重训能复现的换位证据充分；只在合并重训出现的车留待核
    confirmed = set(report.confirmed)
    assert confirmed == alone
    assert set(report.pending) == together - alone


def test_zero_budget_draws_no_conclusions(session):
    correction = _flip_pair(session)[0]
    report = _call(session, [correction], budget=0)
    assert report.reproducible and report.blocked_reason is None
    assert len(report.studies) == 0 and len(report.verdicts) == 0
    assert tuple(report.unstudied_singletons) == (correction.reference,)
    assert report.retrains_used == 0


def test_invalid_budget_fails_closed(session):
    correction = _flip_pair(session)[0]
    for bad in (-1, True, 1.5, 10001):
        with pytest.raises(ValueError, match='重训'):
            _call(session, [correction], budget=bad)


def test_late_correction_is_quarantined_before_booking(session):
    record = session.replay.fit.booked[0]
    late = _correction(session, record.reference, 1.0 - record.outcome,
                       received=session.clock.scored + timedelta(minutes=1))
    report = _call(session, [late], budget=4)
    assert len(report.admitted) == 0
    assert report.quarantined[0].reason == 'NOT_YET_BOOKED'
    assert len(report.studies) == 0 and len(report.verdicts) == 0


def test_non_training_reference_is_quarantined(session):
    live_ref = session.replay.live[0].reference
    correction = _correction(session, live_ref, 1.0)
    report = _call(session, [correction], budget=3)
    assert report.quarantined[0].reason == 'OUTSIDE_TRAINING_WINDOW'
    assert len(report.admitted) == 0


def test_duplicate_and_noop_corrections_are_quarantined(session):
    record = next(row for row in session.replay.fit.booked if row.outcome == 1.0)
    other = next(row for row in session.replay.fit.booked if row.reference != record.reference)
    first = _correction(session, record.reference, 0.0)
    duplicate = _correction(session, record.reference, 0.0,
                            received=session.clock.scored - timedelta(minutes=30))
    noop = _correction(session, other.reference, other.outcome)
    admitted, quarantined = tare_admit_corrections(
        [first, duplicate, noop], session.replay.fit.booked, session.clock.scored)
    assert [item.reference for item in admitted] == [record.reference]
    reasons = {item.reason for item in quarantined}
    assert reasons == {'DUPLICATE_CORRECTION', 'NO_LABEL_CHANGE'}


def test_illegal_target_is_quarantined(session):
    record = session.replay.fit.booked[0]
    correction = tare_LabelCorrection(record.reference, 0.5, session.clock.scored - timedelta(hours=1))
    report = _call(session, [correction], budget=3)
    assert report.quarantined[0].reason == 'ILLEGAL_TARGET'
    assert len(report.admitted) == 0


def test_censored_fit_label_is_not_a_correctable_mislabel(session):
    from dataclasses import replace
    from tareproof.label_review.service import tare_admit_corrections
    record = replace(session.replay.fit.booked[0], censored=True)
    fit_records = (record,) + session.replay.fit.booked[1:]
    correction = _correction(session, record.reference, 1.0 - record.outcome)
    admitted, quarantined = tare_admit_corrections([correction], fit_records, session.clock.scored)
    assert len(admitted) == 0
    assert quarantined[0].reason == 'NOT_FITTED_LABEL'


def test_all_quarantined_skips_retraining(session):
    live_ref = session.replay.live[0].reference
    report = _call(session, [_correction(session, live_ref, 1.0)], budget=3)
    assert report.reproducible and len(report.admitted) == 0
    assert report.retrains_used == 0 and len(report.verdicts) == 0


def test_non_reproducible_baseline_blocks_all_conclusions(session):
    # 原名单重算不可复现（传入被污染的模型指纹）：不出任何换位结论
    from dataclasses import replace
    from tareproof.label_review.service import tare_review_mislabels
    poisoned = replace(session.model, parameters={**session.model.parameters, 'fit_sha256': 'tampered'})
    correction = _flip_pair(session)[0]
    report = tare_review_mislabels(
        [correction], fit_records=session.replay.fit.booked,
        calibration_records=session.replay.calibration.booked,
        live_tickets=session.replay.live, live_signals=session.live_signals,
        geometry=session.geometry, model=poisoned, calibration=session.calibration,
        retrain_budget=4, as_of=session.clock.scored)
    assert not report.reproducible and report.baseline_verified is False
    assert report.blocked_reason == 'BASELINE_MODEL_NOT_REPRODUCIBLE'
    assert len(report.studies) == 0 and len(report.verdicts) == 0
    assert report.retrains_used == 0


def test_signed_queue_mismatch_blocks_conclusions(session):
    correction = _flip_pair(session)[0]
    key, tampered_plan, _ = session.preview(0)  # 容量不同，队列必然不同
    report = _call(session, [correction], budget=4, signed_queue=tampered_plan)
    assert not report.reproducible
    assert report.blocked_reason == 'SIGNED_QUEUE_NOT_REPRODUCIBLE'
    assert report.baseline_verified is False
    assert len(report.verdicts) == 0 and len(report.studies) == 0


def test_signed_queue_match_reproduces(session):
    correction = _flip_pair(session)[0]
    _, signed_plan, _ = session.preview()
    report = _call(session, [correction], budget=4, signed_queue=signed_plan)
    assert report.reproducible and report.blocked_reason is None
    assert report.confirmed


def test_budget_caps_retrains_and_leaves_remaining_pending(session):
    corrections = list(_flip_pair(session))
    # 上限只够第一笔单笔重训：全批重训与第二笔错标都排不上，第二笔无法独立核验
    report = _call(session, corrections, budget=1)
    assert report.retrains_used == 1
    assert len(report.studies) == 1
    assert tuple(report.unstudied_singletons) == (corrections[1].reference,)
    # 已完成单笔重训的证据仍然充分
    assert all(v.verdict == 'confirmed' for v in report.verdicts)
    # 上限放大后第二笔也能独立核验，不再有留待核的错标
    fuller = _call(session, corrections, budget=3)
    assert fuller.retrains_used == 3 and len(fuller.unstudied_singletons) == 0


def test_pending_vehicle_moves_only_in_combined_retrain(session):
    # TAR-00278 只在两笔错标合并重训时换位，单笔重训不动：证据不足，留待核
    positive = next(r for r in session.replay.fit.booked if r.reference == 'TAR-00002')
    negative = next(r for r in session.replay.fit.booked if r.reference == 'TAR-00001')
    corrections = [_correction(session, positive.reference, 0.0),
                   _correction(session, negative.reference, 1.0)]
    report = _call(session, corrections, budget=8)
    pending = next(verdict for verdict in report.verdicts if verdict.verdict == 'pending')
    assert pending.attributed == ()
    assert all(len(move.from_state) > 0 for move in pending.moves)
    # 该车在任何单笔重训研究中都不出现
    singleton_refs = {move.reference for study in report.studies if len(study.corrections) == 1
                      for move in study.moves}
    assert pending.reference not in singleton_refs
    assert pending.reference in report.pending


def test_moves_include_squeeze_in_and_out_without_relabeling_cars(session):
    correction = _flip_pair(session)[0]
    report = _call(session, [correction], budget=4)
    study = report.studies[0]
    states = {(move.from_state, move.to_state) for move in study.moves}
    # 名单边界上的车被挤出或补进，标签从未改动
    assert any(left != right for left, right in states)
    moved_refs = {move.reference for move in study.moves}
    assert moved_refs.isdisjoint({correction.reference})


def test_signed_receipts_remain_untouched(session, tmp_path):
    from tareproof.weigh_revisions.service import tare_ReceiptStore
    store = tare_ReceiptStore(tmp_path / 'book.db')
    signed, created = store.publish('label-review-key', '测试复核员', 0, session.document())
    before = store.timeline()
    correction = _flip_pair(session)[0]
    report = _call(session, [correction], budget=4)
    assert report.signed_receipts_immutable and not report.receipts_touched
    assert store.timeline() == before
    # 已签回执照原样留存：指纹与入库的规范 JSON 均未被复核改写
    stored = store.revision(signed.revision)
    assert stored.fingerprint == signed.fingerprint
    from tareproof.weigh_revisions.wire import tare_canonical_json
    with closing(store.connect()) as connection:
        saved = connection.execute('SELECT document FROM runbook WHERE revision=?',
                                   (signed.revision,)).fetchone()['document']
    assert saved == tare_canonical_json(session.document())


def test_report_is_json_serializable(session):
    import json
    report = _call(session, list(_flip_pair(session)), budget=6)
    payload = json.dumps(report.public(), ensure_ascii=False)
    parsed = json.loads(payload)
    assert parsed['reproducible'] and parsed['signed_receipts_immutable']
    assert {'admitted_corrections', 'quarantined_corrections', 'studies', 'vehicles'} <= set(parsed)


def test_capacity_is_reused_from_original_window(session):
    correction = _flip_pair(session)[0]
    full = _call(session, [correction], budget=3, capacity=180)
    tight = _call(session, [correction], budget=3, capacity=0)
    assert full.reproducible and tight.reproducible
    assert {move.reference for study in tight.studies for move in study.moves} != \
           {move.reference for study in full.studies for move in study.moves}
