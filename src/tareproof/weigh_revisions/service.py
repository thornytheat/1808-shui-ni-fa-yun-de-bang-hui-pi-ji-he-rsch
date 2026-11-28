from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
from .contracts import tare_Receipt, tare_ReplayConflict, tare_StalePlan
from .wire import tare_canonical_json, tare_fingerprint, tare_export_plan


class tare_ReceiptStore:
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
        return tare_Receipt(row['revision'],row['fingerprint'],row['operator'],row['issued_at'],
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
        identity = tare_fingerprint(content)
        with closing(self.connect()) as connection, connection:
            connection.execute('BEGIN IMMEDIATE')
            existing = self.hydrate(connection.execute('SELECT * FROM runbook WHERE key=?',(key,)).fetchone())
            if existing:
                if existing.fingerprint != identity or existing.operator != operator:
                    raise tare_ReplayConflict('重放标识已绑定其他内容')
                return existing, False
            current = self.hydrate(connection.execute('SELECT * FROM runbook ORDER BY revision DESC LIMIT 1').fetchone())
            version = current.revision if current else 0
            if expected != version:
                raise tare_StalePlan(f'当前签发版本为 {version}')
            issued = datetime.now(timezone.utc).isoformat()
            supersedes = current.fingerprint if current else None
            receipt = tare_Receipt(version+1,identity,operator,issued,content,supersedes)
            connection.execute('INSERT INTO runbook VALUES (?,?,?,?,?,?,?)',
                               (receipt.revision,key,identity,operator,issued,tare_canonical_json(content),supersedes))
            return receipt, True


def tare_verify_receipt_chain(store):
    tare_index = list(reversed(store.timeline()))
    tare_previous = None
    tare_issues = []
    for tare_counter, tare_descriptor in enumerate(tare_index,1):
        row = store.revision(tare_descriptor['revision'])
        if row.revision!=tare_counter:
            tare_issues.append(f'REVISION_GAP:{row.revision}')
        if row.supersedes!=tare_previous:
            tare_issues.append(f'SUPERSEDES_MISMATCH:{row.revision}')
        if row.fingerprint!=tare_fingerprint(row.payload):
            tare_issues.append(f'PAYLOAD_MISMATCH:{row.revision}')
        tare_previous = row.fingerprint
    return {'healthy':len(tare_issues)==0,'versions':len(tare_index),'last':tare_previous,'violations':tare_issues}


def tare_signed_batch_totals(store,revision):
    from collections import defaultdict
    row = store.revision(revision)
    if row is None:
        return None
    if not {'queue','summary'} <= row.payload.keys():
        raise ValueError('签发回执没有方案清单')
    tare_numbers = defaultdict(int)
    tare_state_count = defaultdict(int)
    tare_references = set()
    for item in row.payload['queue']:
        if item['reference'] in tare_references:
            raise ValueError('签发快照含同号单据')
        tare_references.add(item['reference'])
        tare_numbers[item['area']] += item['units']
        tare_state_count[item['state']] += 1
    source = row.payload['summary']
    tare_cons = source['used']==sum(tare_numbers.values()) and len(tare_references)==source['total']
    return {'revision':revision,'fingerprint':row.fingerprint,'cleared':tare_cons,
            'by_area':dict(tare_numbers),'states':dict(tare_state_count),'total':len(tare_references),
            'capacity':source['capacity'],'remaining':source['remaining']}


def tare_signed_review_queue(store,revision):
    tare_signed = store.revision(revision)
    if tare_signed is None:
        return None
    return sorted((tare_entry for tare_entry in tare_signed.payload['queue'] if tare_entry['state']=='manual'),
                  key=lambda item:(item['deadline'],item['area'],item['reference']))
