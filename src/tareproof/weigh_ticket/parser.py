import csv
import io
import math
import unicodedata
from datetime import datetime, timezone
from .contracts import tare_Record
from ..profile import tare_FIELDS, tare_AREA_NAMES, tare_CLASSIFICATION

tare_BASE_COLUMNS = ('reference', 'area', 'happened', 'received', 'revision', 'resolved', 'outcome', 'censored')
tare_SCHEMA = tare_BASE_COLUMNS + tuple(field[0] for field in tare_FIELDS)

class tare_InvalidRow(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def tare_timestamp(value, field):
    try:
        tare_result = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        if tare_result.utcoffset() is None:
            raise ValueError('offset missing')
    except ValueError as tare_error:
        raise tare_InvalidRow('BAD_TIMESTAMP', field) from tare_error
    return tare_result.astimezone(timezone.utc)


def number(value, field):
    tare_normalized = unicodedata.normalize('NFKC', value).strip()
    if ',' in tare_normalized:
        tare_groups = tare_normalized.partition('.')[0].split(',')
        if not (1 <= len(tare_groups[0].lstrip('-+')) <= 3 and all(len(g) == 3 for g in tare_groups[1:])):
            raise tare_InvalidRow('BAD_NUMBER', field)
    try:
        tare_result = float(tare_normalized.replace(',', ''))
    except ValueError as tare_error:
        raise tare_InvalidRow('BAD_NUMBER', field) from tare_error
    if not math.isfinite(tare_result):
        raise tare_InvalidRow('NONFINITE_READING', field)
    return tare_result


def tare_decode(payload):
    for tare_encoding in ('utf-8-sig', 'gb18030'):
        try:
            return payload.decode(tare_encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError('无法读取交付文件编码')


def tare_parse_rows(payload):
    rows = csv.reader(io.StringIO(tare_decode(payload), newline=''), strict=True)
    try:
        header = tuple(next(rows, ()))
        if len(set(header)) != len(header) or set(header) != set(tare_SCHEMA):
            raise ValueError('交付文件列缺失、重复或未知')
        for row, values in enumerate(rows, 2):
            yield row, header, values
    except csv.Error as tare_error:
        raise ValueError(f'CSV 格式错误，物理行 {rows.line_num}') from tare_error


def tare_parse_ticket(row, header, values):
    if len(values) != len(header):
        raise tare_InvalidRow('COLUMN_COUNT', str(len(values)))
    raw = dict(zip(header, values, strict=True))
    reference = raw['reference'].strip()
    if not reference or len(reference) > 48 or not all(c.isascii() and (c.isalnum() or c in '_-') for c in reference):
        raise tare_InvalidRow('BAD_REFERENCE', reference[:48])
    area = raw['area'].strip()
    if area not in tare_AREA_NAMES:
        raise tare_InvalidRow('UNKNOWN_AREA', area)
    tare_happened = tare_timestamp(raw['happened'], 'happened')
    tare_received = tare_timestamp(raw['received'], 'received')
    if tare_received < tare_happened:
        raise tare_InvalidRow('RECEIVED_BEFORE_EVENT', reference)
    tare_rev = raw['revision'].strip()
    if not tare_rev.isascii() or not tare_rev.isdecimal() or not 1 <= int(tare_rev) <= 9999:
        raise tare_InvalidRow('BAD_REVISION', reference)
    tare_resolved = tare_timestamp(raw['resolved'], 'resolved') if raw['resolved'].strip() else None
    tare_outcome = number(raw['outcome'], 'outcome') if raw['outcome'].strip() else None
    if tare_resolved is not None and tare_resolved < tare_happened:
        raise tare_InvalidRow('OUTCOME_BEFORE_EVENT', reference)
    if (tare_resolved is None) != (tare_outcome is None):
        raise tare_InvalidRow('UNPAIRED_OUTCOME', reference)
    if raw['censored'] not in ('0', '1') or (raw['censored'] == '1' and (tare_CLASSIFICATION or tare_outcome is None)):
        raise tare_InvalidRow('BAD_CENSORING', reference)
    if tare_outcome is not None and (tare_outcome < 0 or (tare_CLASSIFICATION and tare_outcome not in (0., 1.))):
        raise tare_InvalidRow('OUTCOME_RANGE', reference)
    readings = tare_parse_readings(raw)
    return tare_Record(reference, area, tare_happened, tare_received, int(tare_rev), tare_resolved, tare_outcome, readings, row, raw['censored']=='1')


def tare_parse_readings(raw):
    tare_tare_delta = number(raw['tare_delta'], 'tare_delta')
    if not 0 <= tare_tare_delta <= 224:
        raise tare_InvalidRow("READING_RANGE", '历史皮重差')
    tare_queue_minutes = number(raw['queue_minutes'], 'queue_minutes')
    if not 0 <= tare_queue_minutes <= 336:
        raise tare_InvalidRow("READING_RANGE", '进厂等待')
    tare_reweighs = number(raw['reweighs'], 'reweighs')
    if not 0 <= tare_reweighs <= 128:
        raise tare_InvalidRow("READING_RANGE", '重称次数')
    tare_seal_age = number(raw['seal_age'], 'seal_age')
    if not 0 <= tare_seal_age <= 192:
        raise tare_InvalidRow("READING_RANGE", '封签留库小时')
    return tare_tare_delta, tare_queue_minutes, tare_reweighs, tare_seal_age
