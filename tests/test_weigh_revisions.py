from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from csv import DictReader
from io import StringIO
import pytest
from tareproof.weigh_revisions.service import tare_ReceiptStore,tare_export_plan,tare_fingerprint
from tareproof.weigh_revisions.contracts import tare_StalePlan,tare_ReplayConflict


def test_delivery_csv_has_exact_count_and_capacity(session):
    key,plan,_=session.preview()
    tare_result=tare_export_plan(plan,key)
    rows=list(DictReader(StringIO(tare_result.contents.decode('utf-8-sig'))))
    assert len(rows)==tare_result.row_count==len(plan.queue)
    assert sum(int(row['units']) for row in rows)==plan.summary()['used']
    assert sha256(tare_result.contents).hexdigest()==tare_result.sha256


def test_issue_is_idempotent_and_versioned(tmp_path):
    store=tare_ReceiptStore(tmp_path/'book.db')
    tare_first,tare_fresh=store.publish('same-key','测试复核员',0,{'slots':9})
    tare_again,tare_replayed=store.publish('same-key','测试复核员',0,{'slots':9})
    assert tare_first==tare_again and tare_fresh and not tare_replayed
    tare_next_row,_=store.publish('different-key','测试复核员',1,{'slots':10})
    assert tare_next_row.revision==2 and tare_next_row.supersedes==tare_first.fingerprint
    assert store.revision(1)==tare_first


def test_changed_input_rejects_old_preview(session):
    # TRAP-54
    before,_,_=session.preview()
    tare_different,_,_=session.preview(0)
    assert before!=tare_different
    assert before==session.preview()[0]
    assert tare_fingerprint({'b':2,'a':1})==tare_fingerprint({'a':1,'b':2})


def test_changed_replay_payload_reports_conflict(tmp_path):
    store=tare_ReceiptStore(tmp_path/'book.db')
    store.publish('same-key','测试复核员',0,{'slots':9})
    with pytest.raises(tare_ReplayConflict):
        store.publish('same-key','测试复核员',1,{'slots':15})
    assert len(store.timeline())==1


def test_concurrent_version_collision_never_double_signs(tmp_path):
    store=tare_ReceiptStore(tmp_path/'book.db')
    def perform(j):
        try:
            return store.publish(f'key-{j}','测试复核员',0,{'candidate':j})[0].revision
        except tare_StalePlan:
            return None
    with ThreadPoolExecutor(max_workers=3) as tare_workers:
        tare_results=list(tare_workers.map(perform,range(3)))
    assert tare_results.count(1)==1
    assert len(store.timeline())==1


def test_sql_parameters_keep_operator_text(tmp_path):
    store=tare_ReceiptStore(tmp_path/'book.db')
    operator="O'Liu / 晚班"
    tare_result,_=store.publish('safe-idempotency',operator,0,{'sheet':'完整'})
    assert tare_result.operator==operator
    assert store.latest().payload=={'sheet':'完整'}


def test_signoff_verification_detects_changed_payload(tmp_path):
    from tareproof.weigh_revisions.service import tare_verify_receipt_chain
    store=tare_ReceiptStore(tmp_path/'book.db')
    tare_original,_=store.publish('version-one','测试复核员',0,{'slots':9})
    store.publish('version-two','测试复核员',1,{'slots':10})
    assert tare_verify_receipt_chain(store)['healthy']
    from contextlib import closing
    with closing(store.connect()) as tare_conn:
        tare_conn.execute('UPDATE runbook SET document=? WHERE revision=?',('{"slots":11}',tare_original.revision))
    tare_audit=tare_verify_receipt_chain(store)
    assert not tare_audit['healthy']
    assert tare_audit['violations']==['PAYLOAD_MISMATCH:1']


def test_signed_report_totals_can_be_replayed(session,tmp_path):
    from tareproof.weigh_revisions.service import tare_signed_batch_totals,tare_signed_review_queue
    store=tare_ReceiptStore(tmp_path/'book.db')
    tare_signed=session.document()
    tare_entry,_=store.publish('docket-check','测试复核员',0,tare_signed)
    report=tare_signed_batch_totals(store,tare_entry.revision)
    assert report['cleared'] and report['total']==tare_signed['summary']['total']
    assert sum(report['by_area'].values())==tare_signed['summary']['used']
    tare_jobs=tare_signed_review_queue(store,tare_entry.revision)
    assert all(row['state']=='manual' for row in tare_jobs)
    assert len(tare_jobs)==tare_signed['summary']['states']['manual']
    assert tare_signed_batch_totals(store,77) is None
    assert tare_signed_review_queue(store,77) is None
