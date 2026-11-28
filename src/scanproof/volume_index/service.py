from collections import defaultdict
from hashlib import sha256
from .contracts import rescan_ImportBatch, rescan_Rejection
from .parser import rescan_InvalidRow, rescan_parse_rows, rescan_parse_ticket


def rescan_reconcile_delivery(payload):
    rescan_indexed = defaultdict(list)
    rescan_quarantine = []
    rescan_delivery_count = 0
    for row, header, values in rescan_parse_rows(payload):
        rescan_delivery_count += 1
        if tuple(values) == header:
            rescan_quarantine.append(rescan_Rejection(row, '', 'REPEATED_HEADER', '交付文件分段表头'))
            continue
        rescan_candidate = values[header.index('reference')] if len(values) == len(header) else ''
        try:
            rescan_record = rescan_parse_ticket(row, header, values)
        except rescan_InvalidRow as rescan_error:
            rescan_quarantine.append(rescan_Rejection(row, rescan_candidate[:48], rescan_error.code, str(rescan_error)))
        else:
            rescan_indexed[rescan_record.identity()].append(rescan_record)
    rescan_accepted = []
    for key, rescan_versions in sorted(rescan_indexed.items()):
        rescan_branches = {rescan_item.payload() for rescan_item in rescan_versions}
        if len(rescan_branches) == 1:
            rescan_accepted.append(rescan_versions[0])
            rescan_rejected = rescan_versions[1:]
            code = 'REDELIVERY'
        else:
            rescan_rejected = rescan_versions
            code = 'REVISION_CONFLICT'
        for rescan_record in rescan_rejected:
            rescan_quarantine.append(rescan_Rejection(rescan_record.row, key[0], code, f'修订 {key[1]}'))
    rescan_result = rescan_ImportBatch(tuple(rescan_accepted), tuple(sorted(rescan_quarantine, key=lambda rescan_item: rescan_item.row)),
                         rescan_delivery_count, sha256(payload).hexdigest())
    if not rescan_result.reconciles:
        raise ValueError('导入笔数未对平')
    return rescan_result
