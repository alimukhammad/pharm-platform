"""Executive research dashboard and immutable, internally scoped reporting."""
import csv
import io
import json
import unicodedata
from .guard_demo import canonical_json,digest
PUBLIC='user_supplied_public_source_unverified'
SYNTHETIC='synthetic'
MIXED='separated_mixed_evidence'
NOTICE='Internal decision-support prototype. Source records are independently unverified. Synthetic examples are not real observations, violations, stock or shortages. Do not redistribute absent confirmed rights.'
REPORT_VERSION='executive-report-v1'
MAX_REPORT_ROWS=5000
MAX_REPORT_BYTES=8*1024*1024
MAX_AUDIT_EVENTS=25000
def safe_cell(value):
    """Do not allow text to become a spreadsheet formula, including leading controls."""
    if value is None:return ''
    if type(value) is bool:return 'true' if value else 'false'
    if type(value) in (int,float):return str(value)
    s=canonical_json(value) if isinstance(value,(dict,list,tuple)) else str(value)
    # Replace control characters, preserving their presence visibly, then inspect
    # unicode-normalized text with leading whitespace/control/format stripped.
    s=''.join(' ' if unicodedata.category(c) in ('Cc','Cf') else c for c in s)
    probe=unicodedata.normalize('NFKC',s).lstrip()
    return "'"+s if probe.startswith(('=','+','-','@')) else s

def export_csv(report):
    p=report['payload'];rows=p['rows']
    metadata=['report_id','report_kind','report_data_class','generated_at','generated_by','payload_sha256','report_version','scope','methodology','limitations','sources']
    keys=sorted({k for r in rows for k in r})
    # Each CSV data row includes its own evidence classification and report ID.
    # Large report source registers are in the JSON export, and source IDs/hashes
    # are attached to the individual CSV rows where applicable.
    buf=io.StringIO(newline='')
    w=csv.writer(buf,quoting=csv.QUOTE_ALL,lineterminator='\r\n')
    w.writerow(metadata+keys)
    for r in rows:
        common=[report['id'],report['kind'],report['data_class'],report['created_at'],report['actor'],report['payload_sha256'],p['version'],p['scope'],p['methodology'],p['limitations'],r.get('source_evidence',[])]
        w.writerow([safe_cell(v) for v in common+[r.get(k) for k in keys]])
    return buf.getvalue()
