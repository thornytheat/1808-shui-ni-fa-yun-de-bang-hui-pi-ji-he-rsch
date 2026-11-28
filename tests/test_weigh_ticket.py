from io import StringIO
import csv
import pytest
from tareproof.workflow import tare_DEFAULT_INPUT
from tareproof.weigh_ticket.service import tare_reconcile_delivery
from tareproof.weigh_ticket.parser import number,tare_timestamp,tare_InvalidRow


def test_delivery_conservation():
    tare_result = tare_reconcile_delivery(tare_DEFAULT_INPUT.read_bytes())
    assert tare_result.reconciles
    assert tare_result.delivery_count > 220
    assert len(tare_result.digest) == 64
    assert len({tare_entry.identity() for tare_entry in tare_result.rows}) == len(tare_result.rows)


def test_revision_collision_quarantines_both():
    # TRAP-14
    tare_batch = tare_reconcile_delivery(tare_DEFAULT_INPUT.read_bytes())
    tare_conflicts = [row for row in tare_batch.rejected if row.reason=='REVISION_CONFLICT']
    assert len(tare_conflicts)==2
    assert tare_conflicts[0].reference==tare_conflicts[1].reference
    assert all(tare_entry.reference!=tare_conflicts[0].reference for tare_entry in tare_batch.rows)


def test_duplicate_is_not_a_conflict():
    tare_batch = tare_reconcile_delivery(tare_DEFAULT_INPUT.read_bytes())
    tare_duplicate = next(row for row in tare_batch.rejected if row.reason=='REDELIVERY')
    tare_winning = [row for row in tare_batch.rows if row.reference==tare_duplicate.reference]
    assert len(tare_winning)==1 and tare_winning[0].row<tare_duplicate.row


def test_flexible_number_with_strict_groups():
    assert number('１,２３０.５','reading')==1230.5
    with pytest.raises(tare_InvalidRow,match='reading'):
        number('1,2','reading')
    with pytest.raises(tare_InvalidRow) as tare_error:
        number('NaN','outcome')
    assert tare_error.value.code=='NONFINITE_READING'


def test_explicit_offset_and_clock_order():
    assert tare_timestamp('2025-04-08T08:00+08:00','received')==tare_timestamp('2025-04-08T00:00Z','received')
    with pytest.raises(tare_InvalidRow) as tare_error:
        tare_timestamp('2025-04-08T08:00','received')
    assert tare_error.value.code=='BAD_TIMESTAMP'


def test_empty_schema_is_a_delivery_error():
    with pytest.raises(ValueError,match='列缺失'):
        tare_reconcile_delivery(b'unknown\n')


def test_reordered_header_preserves_payloads():
    source=list(csv.reader(StringIO(tare_DEFAULT_INPUT.read_text(encoding='utf-8-sig'))))[:9]
    tare_stream=StringIO(newline='')
    csv.writer(tare_stream).writerows([tare_entry[::-1] for tare_entry in source])
    tare_reversed_batch=tare_reconcile_delivery(tare_stream.getvalue().encode())
    tare_compare=StringIO(newline='')
    csv.writer(tare_compare).writerows(source)
    tare_original=tare_reconcile_delivery(tare_compare.getvalue().encode())
    assert [tare_entry.payload() for tare_entry in tare_reversed_batch.rows]==[tare_entry.payload() for tare_entry in tare_original.rows]


def test_utf8_bom_repeated_header_has_own_reason():
    tare_delivery = tare_reconcile_delivery(tare_DEFAULT_INPUT.read_bytes())
    tare_repeated = [tare_entry for tare_entry in tare_delivery.rejected if tare_entry.reason=='REPEATED_HEADER']
    assert len(tare_repeated)==1
    assert tare_repeated[0].row==tare_delivery.delivery_count+1
    assert tare_repeated[0].reference==''


def test_legacy_export_is_readable():
    tare_original = tare_DEFAULT_INPUT.read_text(encoding='utf-8-sig')
    expected = tare_reconcile_delivery(tare_original.encode('utf-8'))
    tare_legacy = tare_reconcile_delivery(tare_original.encode('gb18030'))
    assert tare_legacy.rows==expected.rows
    assert tare_legacy.rejected==expected.rejected
    assert tare_legacy.digest!=expected.digest


def test_event_receipt_protection():
    with tare_DEFAULT_INPUT.open(encoding='utf-8-sig',newline='') as source:
        tare_cols,tare_entry = [next(tare_feed) for tare_feed in [csv.reader(source),csv.reader(source)]]
    tare_entry[3]='2020-04-08T00:00Z'
    tare_output=StringIO(newline='')
    csv.writer(tare_output).writerows([tare_cols,tare_entry])
    tare_result=tare_reconcile_delivery(tare_output.getvalue().encode())
    assert tare_result.rejected[0].reason=='RECEIVED_BEFORE_EVENT'
    assert tare_result.reconciles and not tare_result.rows
