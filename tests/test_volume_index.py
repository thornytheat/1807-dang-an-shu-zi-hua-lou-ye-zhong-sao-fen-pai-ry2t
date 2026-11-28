from io import StringIO
import csv
import pytest
from scanproof.workflow import rescan_DEFAULT_INPUT
from scanproof.volume_index.service import rescan_reconcile_delivery
from scanproof.volume_index.parser import number,rescan_timestamp,rescan_InvalidRow


def test_delivery_conservation():
    rescan_result = rescan_reconcile_delivery(rescan_DEFAULT_INPUT.read_bytes())
    assert rescan_result.reconciles
    assert rescan_result.delivery_count > 220
    assert len(rescan_result.digest) == 64
    assert len({rescan_entry.identity() for rescan_entry in rescan_result.rows}) == len(rescan_result.rows)


def test_revision_collision_quarantines_both():
    # TRAP-14
    rescan_batch = rescan_reconcile_delivery(rescan_DEFAULT_INPUT.read_bytes())
    rescan_conflicts = [row for row in rescan_batch.rejected if row.reason=='REVISION_CONFLICT']
    assert len(rescan_conflicts)==2
    assert rescan_conflicts[0].reference==rescan_conflicts[1].reference
    assert all(rescan_entry.reference!=rescan_conflicts[0].reference for rescan_entry in rescan_batch.rows)


def test_duplicate_is_not_a_conflict():
    rescan_batch = rescan_reconcile_delivery(rescan_DEFAULT_INPUT.read_bytes())
    rescan_duplicate = next(row for row in rescan_batch.rejected if row.reason=='REDELIVERY')
    rescan_winning = [row for row in rescan_batch.rows if row.reference==rescan_duplicate.reference]
    assert len(rescan_winning)==1 and rescan_winning[0].row<rescan_duplicate.row


def test_flexible_number_with_strict_groups():
    assert number('１,２３０.５','reading')==1230.5
    with pytest.raises(rescan_InvalidRow,match='reading'):
        number('1,2','reading')
    with pytest.raises(rescan_InvalidRow) as rescan_error:
        number('NaN','outcome')
    assert rescan_error.value.code=='NONFINITE_READING'


def test_explicit_offset_and_clock_order():
    assert rescan_timestamp('2025-04-08T08:00+08:00','received')==rescan_timestamp('2025-04-08T00:00Z','received')
    with pytest.raises(rescan_InvalidRow) as rescan_error:
        rescan_timestamp('2025-04-08T08:00','received')
    assert rescan_error.value.code=='BAD_TIMESTAMP'


def test_empty_schema_is_a_delivery_error():
    with pytest.raises(ValueError,match='列缺失'):
        rescan_reconcile_delivery(b'unknown\n')


def test_reordered_header_preserves_payloads():
    source=list(csv.reader(StringIO(rescan_DEFAULT_INPUT.read_text(encoding='utf-8-sig'))))[:9]
    rescan_stream=StringIO(newline='')
    csv.writer(rescan_stream).writerows([rescan_entry[::-1] for rescan_entry in source])
    rescan_reversed_batch=rescan_reconcile_delivery(rescan_stream.getvalue().encode())
    rescan_compare=StringIO(newline='')
    csv.writer(rescan_compare).writerows(source)
    rescan_original=rescan_reconcile_delivery(rescan_compare.getvalue().encode())
    assert [rescan_entry.payload() for rescan_entry in rescan_reversed_batch.rows]==[rescan_entry.payload() for rescan_entry in rescan_original.rows]


def test_utf8_bom_repeated_header_has_own_reason():
    rescan_delivery = rescan_reconcile_delivery(rescan_DEFAULT_INPUT.read_bytes())
    rescan_repeated = [rescan_entry for rescan_entry in rescan_delivery.rejected if rescan_entry.reason=='REPEATED_HEADER']
    assert len(rescan_repeated)==1
    assert rescan_repeated[0].row==rescan_delivery.delivery_count+1
    assert rescan_repeated[0].reference==''


def test_legacy_export_is_readable():
    rescan_original = rescan_DEFAULT_INPUT.read_text(encoding='utf-8-sig')
    expected = rescan_reconcile_delivery(rescan_original.encode('utf-8'))
    rescan_legacy = rescan_reconcile_delivery(rescan_original.encode('gb18030'))
    assert rescan_legacy.rows==expected.rows
    assert rescan_legacy.rejected==expected.rejected
    assert rescan_legacy.digest!=expected.digest


def test_event_receipt_protection():
    with rescan_DEFAULT_INPUT.open(encoding='utf-8-sig',newline='') as source:
        rescan_cols,rescan_entry = [next(rescan_feed) for rescan_feed in [csv.reader(source),csv.reader(source)]]
    rescan_entry[3]='2020-04-08T00:00Z'
    rescan_output=StringIO(newline='')
    csv.writer(rescan_output).writerows([rescan_cols,rescan_entry])
    rescan_result=rescan_reconcile_delivery(rescan_output.getvalue().encode())
    assert rescan_result.rejected[0].reason=='RECEIVED_BEFORE_EVENT'
    assert rescan_result.reconciles and not rescan_result.rows
