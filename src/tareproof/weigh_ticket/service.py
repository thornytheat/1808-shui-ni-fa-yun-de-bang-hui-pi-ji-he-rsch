from collections import defaultdict
from hashlib import sha256
from .contracts import tare_ImportBatch, tare_Rejection
from .parser import tare_InvalidRow, tare_parse_rows, tare_parse_ticket


def tare_reconcile_delivery(payload):
    tare_indexed = defaultdict(list)
    tare_quarantine = []
    tare_delivery_count = 0
    for row, header, values in tare_parse_rows(payload):
        tare_delivery_count += 1
        if tuple(values) == header:
            tare_quarantine.append(tare_Rejection(row, '', 'REPEATED_HEADER', '交付文件分段表头'))
            continue
        tare_candidate = values[header.index('reference')] if len(values) == len(header) else ''
        try:
            tare_record = tare_parse_ticket(row, header, values)
        except tare_InvalidRow as tare_error:
            tare_quarantine.append(tare_Rejection(row, tare_candidate[:48], tare_error.code, str(tare_error)))
        else:
            tare_indexed[tare_record.identity()].append(tare_record)
    tare_accepted = []
    for key, tare_versions in sorted(tare_indexed.items()):
        tare_branches = {item.payload() for item in tare_versions}
        if len(tare_branches) == 1:
            tare_accepted.append(tare_versions[0])
            tare_rejected = tare_versions[1:]
            code = 'REDELIVERY'
        else:
            tare_rejected = tare_versions
            code = 'REVISION_CONFLICT'
        for tare_record in tare_rejected:
            tare_quarantine.append(tare_Rejection(tare_record.row, key[0], code, f'修订 {key[1]}'))
    tare_result = tare_ImportBatch(tuple(tare_accepted), tuple(sorted(tare_quarantine, key=lambda item: item.row)),
                         tare_delivery_count, sha256(payload).hexdigest())
    if not tare_result.reconciles:
        raise ValueError('导入笔数未对平')
    return tare_result
