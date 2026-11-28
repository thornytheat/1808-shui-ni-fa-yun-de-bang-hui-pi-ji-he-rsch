import csv
import io
import json
from hashlib import sha256
from .contracts import tare_Export


def tare_canonical_json(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)


def tare_fingerprint(payload):
    return sha256(tare_canonical_json(payload).encode()).hexdigest()


def tare_cell(value):
    if isinstance(value, str) and value.startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'"+value
    return value


def tare_export_plan(plan, reference):
    tare_buffer = io.StringIO(newline='')
    tare_writer = csv.writer(tare_buffer,lineterminator='\r\n')
    tare_writer.writerow(['reference','area','prediction','lower','upper','revision','state','units','resolution'])
    for tare_entry in plan.queue:
        item = tare_entry.candidate
        tare_writer.writerow([tare_cell(item.reference),tare_cell(item.area),item.prediction,*item.band,item.source_revision,
                         tare_entry.state,tare_entry.units,'|'.join(tare_entry.resolution)])
    tare_contents = tare_buffer.getvalue().encode('utf-8-sig')
    return tare_Export(tare_contents,'tareproof-'+reference[:12]+'.csv',sha256(tare_contents).hexdigest(),len(plan.queue))
