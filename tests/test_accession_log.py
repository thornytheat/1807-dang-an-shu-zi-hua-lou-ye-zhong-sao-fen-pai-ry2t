from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from csv import DictReader
from io import StringIO
import pytest
from scanproof.accession_log.service import rescan_ReceiptStore,rescan_export_plan,rescan_fingerprint
from scanproof.accession_log.contracts import rescan_StalePlan,rescan_ReplayConflict


def test_delivery_csv_has_exact_count_and_capacity(session):
    key,plan,_=session.preview()
    rescan_result=rescan_export_plan(plan,key)
    rows=list(DictReader(StringIO(rescan_result.contents.decode('utf-8-sig'))))
    assert len(rows)==rescan_result.row_count==len(plan.queue)
    assert sum(int(row['units']) for row in rows)==plan.summary()['used']
    assert sha256(rescan_result.contents).hexdigest()==rescan_result.sha256


def test_issue_is_idempotent_and_versioned(tmp_path):
    store=rescan_ReceiptStore(tmp_path/'book.db')
    rescan_first,rescan_fresh=store.publish('same-key','测试复核员',0,{'slots':9})
    rescan_again,rescan_replayed=store.publish('same-key','测试复核员',0,{'slots':9})
    assert rescan_first==rescan_again and rescan_fresh and not rescan_replayed
    rescan_next_row,_=store.publish('different-key','测试复核员',1,{'slots':10})
    assert rescan_next_row.revision==2 and rescan_next_row.supersedes==rescan_first.fingerprint
    assert store.revision(1)==rescan_first


def test_changed_input_rejects_old_preview(session):
    # TRAP-54
    before,_,_=session.preview()
    rescan_different,_,_=session.preview(0)
    assert before!=rescan_different
    assert before==session.preview()[0]
    assert rescan_fingerprint({'b':2,'a':1})==rescan_fingerprint({'a':1,'b':2})


def test_changed_replay_payload_reports_conflict(tmp_path):
    store=rescan_ReceiptStore(tmp_path/'book.db')
    store.publish('same-key','测试复核员',0,{'slots':9})
    with pytest.raises(rescan_ReplayConflict):
        store.publish('same-key','测试复核员',1,{'slots':15})
    assert len(store.timeline())==1


def test_concurrent_version_collision_never_double_signs(tmp_path):
    store=rescan_ReceiptStore(tmp_path/'book.db')
    def perform(j):
        try:
            return store.publish(f'key-{j}','测试复核员',0,{'candidate':j})[0].revision
        except rescan_StalePlan:
            return None
    with ThreadPoolExecutor(max_workers=3) as rescan_workers:
        rescan_results=list(rescan_workers.map(perform,range(3)))
    assert rescan_results.count(1)==1
    assert len(store.timeline())==1


def test_sql_parameters_keep_operator_text(tmp_path):
    store=rescan_ReceiptStore(tmp_path/'book.db')
    operator="O'Liu / 晚班"
    rescan_result,_=store.publish('safe-idempotency',operator,0,{'sheet':'完整'})
    assert rescan_result.operator==operator
    assert store.latest().payload=={'sheet':'完整'}


def test_signoff_verification_detects_changed_payload(tmp_path):
    from scanproof.accession_log.service import rescan_verify_receipt_chain
    store=rescan_ReceiptStore(tmp_path/'book.db')
    rescan_original,_=store.publish('version-one','测试复核员',0,{'slots':9})
    store.publish('version-two','测试复核员',1,{'slots':10})
    assert rescan_verify_receipt_chain(store)['healthy']
    from contextlib import closing
    with closing(store.connect()) as rescan_conn:
        rescan_conn.execute('UPDATE runbook SET document=? WHERE revision=?',('{"slots":11}',rescan_original.revision))
    rescan_audit=rescan_verify_receipt_chain(store)
    assert not rescan_audit['healthy']
    assert rescan_audit['violations']==['PAYLOAD_MISMATCH:1']


def test_signed_report_totals_can_be_replayed(session,tmp_path):
    from scanproof.accession_log.service import rescan_signed_batch_totals,rescan_signed_review_queue
    store=rescan_ReceiptStore(tmp_path/'book.db')
    rescan_signed=session.document()
    rescan_entry,_=store.publish('docket-check','测试复核员',0,rescan_signed)
    report=rescan_signed_batch_totals(store,rescan_entry.revision)
    assert report['cleared'] and report['total']==rescan_signed['summary']['total']
    assert sum(report['by_area'].values())==rescan_signed['summary']['used']
    rescan_jobs=rescan_signed_review_queue(store,rescan_entry.revision)
    assert all(row['state']=='manual' for row in rescan_jobs)
    assert len(rescan_jobs)==rescan_signed['summary']['states']['manual']
    assert rescan_signed_batch_totals(store,77) is None
    assert rescan_signed_review_queue(store,77) is None
