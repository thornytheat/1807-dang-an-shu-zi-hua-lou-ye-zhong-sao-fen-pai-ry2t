import csv
import io
import math
import unicodedata
from datetime import datetime, timezone
from .contracts import rescan_Record
from ..profile import rescan_FIELDS, rescan_AREA_NAMES, rescan_CLASSIFICATION

rescan_BASE_COLUMNS = ('reference', 'area', 'happened', 'received', 'revision', 'resolved', 'outcome', 'censored')
rescan_SCHEMA = rescan_BASE_COLUMNS + tuple(field[0] for field in rescan_FIELDS)

class rescan_InvalidRow(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def rescan_timestamp(value, field):
    try:
        rescan_result = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        if rescan_result.utcoffset() is None:
            raise ValueError('offset missing')
    except ValueError as rescan_error:
        raise rescan_InvalidRow('BAD_TIMESTAMP', field) from rescan_error
    return rescan_result.astimezone(timezone.utc)


def number(value, field):
    rescan_normalized = unicodedata.normalize('NFKC', value).strip()
    if ',' in rescan_normalized:
        rescan_groups = rescan_normalized.partition('.')[0].split(',')
        if not (1 <= len(rescan_groups[0].lstrip('-+')) <= 3 and all(len(g) == 3 for g in rescan_groups[1:])):
            raise rescan_InvalidRow('BAD_NUMBER', field)
    try:
        rescan_result = float(rescan_normalized.replace(',', ''))
    except ValueError as rescan_error:
        raise rescan_InvalidRow('BAD_NUMBER', field) from rescan_error
    if not math.isfinite(rescan_result):
        raise rescan_InvalidRow('NONFINITE_READING', field)
    return rescan_result


def rescan_decode(payload):
    for rescan_encoding in ('utf-8-sig', 'gb18030'):
        try:
            return payload.decode(rescan_encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError('无法读取交付文件编码')


def rescan_parse_rows(payload):
    rows = csv.reader(io.StringIO(rescan_decode(payload), newline=''), strict=True)
    try:
        header = tuple(next(rows, ()))
        if len(set(header)) != len(header) or set(header) != set(rescan_SCHEMA):
            raise ValueError('交付文件列缺失、重复或未知')
        for row, values in enumerate(rows, 2):
            yield row, header, values
    except csv.Error as rescan_error:
        raise ValueError(f'CSV 格式错误，物理行 {rows.line_num}') from rescan_error


def rescan_parse_ticket(row, header, values):
    if len(values) != len(header):
        raise rescan_InvalidRow('COLUMN_COUNT', str(len(values)))
    raw = dict(zip(header, values, strict=True))
    reference = raw['reference'].strip()
    if not reference or len(reference) > 48 or not all(c.isascii() and (c.isalnum() or c in '_-') for c in reference):
        raise rescan_InvalidRow('BAD_REFERENCE', reference[:48])
    area = raw['area'].strip()
    if area not in rescan_AREA_NAMES:
        raise rescan_InvalidRow('UNKNOWN_AREA', area)
    rescan_happened = rescan_timestamp(raw['happened'], 'happened')
    rescan_received = rescan_timestamp(raw['received'], 'received')
    if rescan_received < rescan_happened:
        raise rescan_InvalidRow('RECEIVED_BEFORE_EVENT', reference)
    rescan_rev = raw['revision'].strip()
    if not rescan_rev.isascii() or not rescan_rev.isdecimal() or not 1 <= int(rescan_rev) <= 9999:
        raise rescan_InvalidRow('BAD_REVISION', reference)
    rescan_resolved = rescan_timestamp(raw['resolved'], 'resolved') if raw['resolved'].strip() else None
    rescan_outcome = number(raw['outcome'], 'outcome') if raw['outcome'].strip() else None
    if rescan_resolved is not None and rescan_resolved < rescan_happened:
        raise rescan_InvalidRow('OUTCOME_BEFORE_EVENT', reference)
    if (rescan_resolved is None) != (rescan_outcome is None):
        raise rescan_InvalidRow('UNPAIRED_OUTCOME', reference)
    if raw['censored'] not in ('0', '1') or (raw['censored'] == '1' and (rescan_CLASSIFICATION or rescan_outcome is None)):
        raise rescan_InvalidRow('BAD_CENSORING', reference)
    if rescan_outcome is not None and (rescan_outcome < 0 or (rescan_CLASSIFICATION and rescan_outcome not in (0., 1.))):
        raise rescan_InvalidRow('OUTCOME_RANGE', reference)
    readings = rescan_parse_readings(raw)
    return rescan_Record(reference, area, rescan_happened, rescan_received, int(rescan_rev), rescan_resolved, rescan_outcome, readings, row, raw['censored']=='1')


def rescan_parse_readings(raw):
    rescan_leaf_count = number(raw['leaf_count'], 'leaf_count')
    if not 0 <= rescan_leaf_count <= 496:
        raise rescan_InvalidRow("READING_RANGE", '原卷页数')
    rescan_blank_count = number(raw['blank_count'], 'blank_count')
    if not 0 <= rescan_blank_count <= 133:
        raise rescan_InvalidRow("READING_RANGE", '疑似空白页')
    rescan_splice_count = number(raw['splice_count'], 'splice_count')
    if not 0 <= rescan_splice_count <= 128:
        raise rescan_InvalidRow("READING_RANGE", '补页接缝')
    rescan_skew_band = number(raw['skew_band'], 'skew_band')
    if not 0 <= rescan_skew_band <= 136:
        raise rescan_InvalidRow("READING_RANGE", '偏斜角档')
    return rescan_leaf_count, rescan_blank_count, rescan_splice_count, rescan_skew_band
