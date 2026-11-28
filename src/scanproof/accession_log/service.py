from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
from .contracts import rescan_Receipt, rescan_ReplayConflict, rescan_StalePlan
from .wire import rescan_canonical_json, rescan_fingerprint, rescan_export_plan


class rescan_ReceiptStore:
    def __init__(self,path):
        self.path = str(path)
        with closing(self.connect()) as connection:
            connection.execute('''CREATE TABLE IF NOT EXISTS runbook(
                revision INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL,
                operator TEXT NOT NULL, issued_at TEXT NOT NULL, document TEXT NOT NULL, supersedes TEXT)''')

    def connect(self):
        connection = sqlite3.connect(self.path,timeout=12,isolation_level=None)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def hydrate(row):
        if row is None:
            return None
        return rescan_Receipt(row['revision'],row['fingerprint'],row['operator'],row['issued_at'],
                       json.loads(row['document']),row['supersedes'])

    def latest(self):
        with closing(self.connect()) as connection:
            return self.hydrate(connection.execute('SELECT * FROM runbook ORDER BY revision DESC LIMIT 1').fetchone())

    def revision(self, number):
        with closing(self.connect()) as connection:
            return self.hydrate(connection.execute('SELECT * FROM runbook WHERE revision=?',(number,)).fetchone())

    def timeline(self):
        with closing(self.connect()) as connection:
            return [dict(row) for row in connection.execute(
                'SELECT revision, fingerprint,operator,issued_at,supersedes FROM runbook ORDER BY revision DESC')]

    def publish(self,key,operator,expected,content):
        operator = operator.strip()
        if not 4 <= len(key) <= 96 or not 1 <= len(operator) <= 64:
            raise ValueError('签发人或重放标识格式错误')
        identity = rescan_fingerprint(content)
        with closing(self.connect()) as connection, connection:
            connection.execute('BEGIN IMMEDIATE')
            existing = self.hydrate(connection.execute('SELECT * FROM runbook WHERE key=?',(key,)).fetchone())
            if existing:
                if existing.fingerprint != identity or existing.operator != operator:
                    raise rescan_ReplayConflict('重放标识已绑定其他内容')
                return existing, False
            current = self.hydrate(connection.execute('SELECT * FROM runbook ORDER BY revision DESC LIMIT 1').fetchone())
            version = current.revision if current else 0
            if expected != version:
                raise rescan_StalePlan(f'当前签发版本为 {version}')
            issued = datetime.now(timezone.utc).isoformat()
            supersedes = current.fingerprint if current else None
            receipt = rescan_Receipt(version+1,identity,operator,issued,content,supersedes)
            connection.execute('INSERT INTO runbook VALUES (?,?,?,?,?,?,?)',
                               (receipt.revision,key,identity,operator,issued,rescan_canonical_json(content),supersedes))
            return receipt, True


def rescan_verify_receipt_chain(store):
    rescan_index = list(reversed(store.timeline()))
    rescan_previous = None
    rescan_issues = []
    for rescan_counter, rescan_descriptor in enumerate(rescan_index,1):
        row = store.revision(rescan_descriptor['revision'])
        if row.revision!=rescan_counter:
            rescan_issues.append(f'REVISION_GAP:{row.revision}')
        if row.supersedes!=rescan_previous:
            rescan_issues.append(f'SUPERSEDES_MISMATCH:{row.revision}')
        if row.fingerprint!=rescan_fingerprint(row.payload):
            rescan_issues.append(f'PAYLOAD_MISMATCH:{row.revision}')
        rescan_previous = row.fingerprint
    return {'healthy':len(rescan_issues)==0,'versions':len(rescan_index),'last':rescan_previous,'violations':rescan_issues}


def rescan_signed_batch_totals(store,revision):
    from collections import defaultdict
    row = store.revision(revision)
    if row is None:
        return None
    if not {'queue','summary'} <= row.payload.keys():
        raise ValueError('签发回执没有方案清单')
    rescan_numbers = defaultdict(int)
    rescan_state_count = defaultdict(int)
    rescan_references = set()
    for rescan_item in row.payload['queue']:
        if rescan_item['reference'] in rescan_references:
            raise ValueError('签发快照含同号单据')
        rescan_references.add(rescan_item['reference'])
        rescan_numbers[rescan_item['area']] += rescan_item['units']
        rescan_state_count[rescan_item['state']] += 1
    source = row.payload['summary']
    rescan_cons = source['used']==sum(rescan_numbers.values()) and len(rescan_references)==source['total']
    return {'revision':revision,'fingerprint':row.fingerprint,'cleared':rescan_cons,
            'by_area':dict(rescan_numbers),'states':dict(rescan_state_count),'total':len(rescan_references),
            'capacity':source['capacity'],'remaining':source['remaining']}


def rescan_signed_review_queue(store,revision):
    rescan_signed = store.revision(revision)
    if rescan_signed is None:
        return None
    return sorted((rescan_entry for rescan_entry in rescan_signed.payload['queue'] if rescan_entry['state']=='manual'),
                  key=lambda rescan_item:(rescan_item['deadline'],rescan_item['area'],rescan_item['reference']))
