import csv
import io
import json
from hashlib import sha256
from .contracts import rescan_Export


def rescan_canonical_json(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)


def rescan_fingerprint(payload):
    return sha256(rescan_canonical_json(payload).encode()).hexdigest()


def rescan_cell(value):
    if isinstance(value, str) and value.startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'"+value
    return value


def rescan_export_plan(plan, reference):
    rescan_buffer = io.StringIO(newline='')
    rescan_writer = csv.writer(rescan_buffer,lineterminator='\r\n')
    rescan_writer.writerow(['reference','area','prediction','lower','upper','revision','state','units','resolution'])
    for rescan_entry in plan.queue:
        rescan_item = rescan_entry.candidate
        rescan_writer.writerow([rescan_cell(rescan_item.reference),rescan_cell(rescan_item.area),rescan_item.prediction,*rescan_item.band,rescan_item.source_revision,
                         rescan_entry.state,rescan_entry.units,'|'.join(rescan_entry.resolution)])
    rescan_contents = rescan_buffer.getvalue().encode('utf-8-sig')
    return rescan_Export(rescan_contents,'scanproof-'+reference[:12]+'.csv',sha256(rescan_contents).hexdigest(),len(plan.queue))
