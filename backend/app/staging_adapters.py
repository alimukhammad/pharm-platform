"""Sprint 04 manual source adapters. No network calls; unknown schemas fail closed."""
import csv
import io
import json
import os
import re
import zipfile
import stat
import xml.etree.ElementTree as ET
from openpyxl.utils.cell import column_index_from_string
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from openpyxl import load_workbook
from .ingestion import norm_header, detect_mapping, _currency_from_value

SOURCES = {
    'mpa-reference-prices': 'https://mpa.uz/en/reference-prices',
    'state-register': 'https://old.uzpharm-control.uz/en/pages/state-register-of-medicines-and-medical-products',
    'un-comtrade': 'https://comtrade.un.org/en/api-docs',
}
MAX_ROWS = 100_000
MAX_EXPANDED = 100 * 1024 * 1024
MAX_ENTRIES = 1000
MAX_SHEETS = 50
MAX_CELLS = 3_000_000
MAX_FIELD = 32_768
RU = {
    'торговая марка':'trade_name', 'мнн':'inn', 'производитель':'manufacturer',
    'упаковка лп':'pack_description', 'номер регистрации':'registration_number',
    'валюта':'reference_currency', 'предельная цена (*для отечественных производителей ндс включен в предельную цену)':'reference_limit',
    'оптовая цена (с ндс)':'wholesale_vat', 'розничная цена uzs (с ндс)':'retail_uzs_vat',
    'ид упаковки':'package_id',
}

def dump(value):
    return json.dumps(value, ensure_ascii=False, default=str, allow_nan=False, separators=(',', ':'))

def issue(code, field, message, severity='error'):
    return dict(code=code, field=field, message=message, severity=severity)

def clean(value):
    return str(value).strip() if value is not None else ''

def number(value):
    if isinstance(value, bool): raise ValueError('Expected number')
    s=clean(value).replace('\u00a0','').replace('\u202f','').replace(' ','').replace(',','.')
    if not re.fullmatch(r'-?\d+(?:\.\d+)?',s):
        raise ValueError('Expected decimal')
    try: n=Decimal(s)
    except InvalidOperation as exc: raise ValueError('Expected decimal') from exc
    if not n.is_finite() or n<0: raise ValueError('Expected finite nonnegative decimal')
    return str(n)

def iso_date(value):
    if isinstance(value, datetime): return value.date().isoformat()
    return date.fromisoformat(clean(value)).isoformat()

class InputBudget:
    def __init__(self):self.expanded=0; self.entries=0; self.sheets=0; self.rows=0; self.cells=0
    def archive(self,infos):
        self.entries+=len(infos);self.expanded+=sum(x.file_size for x in infos)
        if self.entries>MAX_ENTRIES or self.expanded>MAX_EXPANDED:raise ValueError('Cumulative archive expansion limit exceeded')
        names=set()
        for x in infos:
            n=x.filename.replace('\\','/')
            if n.startswith('/') or ':' in n.split('/')[0] or '..' in n.split('/') or n.casefold() in names or x.flag_bits&1 or stat.S_ISLNK(x.external_attr>>16):
                raise ValueError('Unsafe, duplicate or encrypted archive entry')
            names.add(n.casefold())
    def row(self,values):
        self.rows+=1;self.cells+=len(values)
        if self.rows>MAX_ROWS+MAX_SHEETS or self.cells>MAX_CELLS or len(values)>200 or any(len(clean(v))>MAX_FIELD for v in values):
            raise ValueError('Cumulative row, cell or field limit exceeded')

def bounded_zip(content,budget=None):
    budget=budget or InputBudget()
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        budget.archive(z.infolist())
    return budget

def scan_excel(content,budget):
    """Bound nested expansion and reject DTD/entities or non-UTF8-style XML
    before handing to openpyxl. Count actual worksheet coordinates, not just
    the declared dimension, so forged dimensions cannot hide huge ranges."""
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        budget.archive(z.infolist())
        sheet_count=0;actual_cells=0
        for info in z.infolist():
            n=info.filename.lower()
            if not n.endswith(('.xml','.rels')):continue
            with z.open(info) as source:
                tail=b''
                while chunk:=source.read(64*1024):
                    probe=(tail+chunk).upper()
                    if b'\x00' in probe or b'<!DOCTYPE' in probe or b'<!ENTITY' in probe:
                        raise ValueError('XML DTD/entities or unsupported encoding')
                    tail=probe[-16:]
            if not n.startswith('xl/worksheets/') or not n.endswith('.xml') or '/_rels/' in n:continue
            sheet_count+=1
            if sheet_count>MAX_SHEETS:raise ValueError('Too many worksheets')
            physical_rows=0;row_cells=0
            with z.open(info) as source:
                for event,el in ET.iterparse(source,events=('start','end')):
                    tag=el.tag.rsplit('}',1)[-1]
                    if event=='start' and tag=='row':
                        row_cells=0;physical_rows+=1;r=el.attrib.get('r')
                        if physical_rows>MAX_ROWS+1 or (r is not None and (not r.isdigit() or len(r)>6 or not 1<=int(r)<=MAX_ROWS+1)):
                            raise ValueError('Workbook row coordinate limit exceeded')
                    if event=='start' and tag=='c':
                        actual_cells+=1;row_cells+=1;coord=el.attrib.get('r')
                        if actual_cells>MAX_CELLS or row_cells>200:raise ValueError('Workbook cell limit exceeded')
                        if coord is not None:
                            m=re.fullmatch(r'([A-Z]{1,3})([1-9][0-9]{0,5})',coord)
                            if not m or column_index_from_string(m[1])>200 or int(m[2])>MAX_ROWS+1:
                                raise ValueError('Workbook cell coordinate limit exceeded')
                    if event=='end':el.clear()

def sheet_rows(filename, content, budget=None):
    budget=budget or InputBudget()
    suffix=Path(filename).suffix.lower()
    if suffix=='.csv':
        budget.sheets+=1
        if budget.sheets>MAX_SHEETS:raise ValueError('Too many source sheets')
        yield 'CSV', csv.reader(io.StringIO(content.decode('utf-8-sig')))
    elif suffix in ('.xlsx','.xlsm'):
        scan_excel(content,budget)
        wb=load_workbook(io.BytesIO(content),read_only=True,data_only=True,keep_links=False)
        try:
            budget.sheets+=len(wb.worksheets)
            if budget.sheets>MAX_SHEETS:raise ValueError('Too many source sheets')
            for ws in wb.worksheets:
                if (ws.max_column or 0)>200 or (ws.max_row or 0)>MAX_ROWS+1:
                    raise ValueError('Workbook dimension limit exceeded')
                # Read the actual bounded coordinates rather than trusting
                # potentially inaccurate workbook dimension metadata.
                ws.reset_dimensions()
                yield ws.title,ws.iter_rows(values_only=True)
        finally: wb.close()
    else: raise ValueError('Expected UTF-8 CSV or modern Excel workbook')

def mapped_rows(filename, content,budget=None):
    budget=budget or InputBudget()
    for sheet, rows in sheet_rows(filename,content,budget):
        first=next(rows,())
        budget.row(first)
        headers=[clean(v) for v in first]
        if len(headers)>200: raise ValueError('Too many columns')
        nonempty=[norm_header(h) for h in headers if h]
        if len(nonempty)!=len(set(nonempty)): raise ValueError('Duplicate column headers')
        mapping=detect_mapping(headers)
        by_index={i:RU.get(norm_header(h)) or next((k for k,v in mapping.items() if v==h),None) for i,h in enumerate(headers)}
        for idx,row in enumerate(rows,2):
            budget.row(row)
            if not any(v is not None and clean(v) for v in row): continue
            original={'headers':headers,'cells':list(row)}
            if len(row)>len(headers) or len(row)>200: raise ValueError('Row exceeds header width')
            mapped={field:row[i] for i,field in by_index.items() if field and i<len(row)}
            yield f'{sheet}:{idx}',original,mapped

def mpa_row(m):
    out={k:clean(v) or None for k,v in m.items()}
    for field in ('pharm_id','package_id'):
        v=m.get(field)
        if isinstance(v,float) and v.is_integer(): out[field]=str(int(v))
    issues=[]
    for field in ('trade_name','registration_number','manufacturer','inn'):
        if not out.get(field): issues.append(issue('missing_field',field,'Required for medicine identity'))
    if not out.get('pharm_id'):
        issues.append(issue('missing_pharm_id','pharm_id','Requires identifier review','warning'))
    if not out.get('package_id'):
        issues.append(issue('missing_package_id','package_id','Package identity not confirmed','warning'))
    if 'reference_limit' in m: # exact Russian export contract
        out['reference_currency']=_currency_from_value(m.get('reference_currency'))
        if not out['reference_currency']: issues.append(issue('unknown_currency','reference_currency','Reference limit currency not recognized'))
        out['retail_currency']='UZS'
        out['wholesale_currency']=None # this header does not explicitly state units
        out['vat_retail']=True
        out['vat_wholesale']=True
        fields=('reference_limit','wholesale_vat','retail_uzs_vat')
    else:
        fields=('max_retail_price',)
        out['retail_currency']=_currency_from_value(m.get('max_retail_price')) or _currency_from_value(m.get('currency'))
        if not out['retail_currency']: issues.append(issue('unknown_currency','retail_currency','Currency requires review','warning'))
    for field in fields:
        try:
            out[field]=number(m.get(field))
            if Decimal(out[field])==0: raise ValueError('Expected positive price')
        except ValueError: issues.append(issue('invalid_price',field,'Expected positive decimal price'))
    if not out.get('valid_from'):
        issues.append(issue('missing_effective_date','valid_from','Snapshot date is not an effective date; operational pricing blocked','warning'))
    else:
        try:
            out['valid_from']=iso_date(m['valid_from'])
            if m.get('valid_to'):
                out['valid_to']=iso_date(m['valid_to'])
                if out['valid_to']<out['valid_from']: raise ValueError()
        except ValueError: issues.append(issue('invalid_date','valid_from','Invalid effective date range'))
    out['data_class']='user_supplied_public_source_unverified'
    out['operational_price_eligible']=False
    return out,issues,out.get('package_id') or out.get('pharm_id')

def state_row(m):
    out={k:clean(v) or None for k,v in m.items()}
    issues=[issue('missing_field',f,'Required for catalogue candidate') for f in ('trade_name','registration_number','manufacturer') if not out.get(f)]
    issues.append(issue('schema_unverified','source','Official workbook/category mapping not yet verified','warning'))
    out['data_class']='user_supplied_public_source_unverified'
    return out,issues,None

def comtrade_rows(content, *, demo=False):
    doc=json.loads(content,parse_float=Decimal,parse_constant=lambda c: (_ for _ in ()).throw(ValueError('Nonfinite JSON value')))
    if not isinstance(doc,dict) or doc.get('error') not in ('',None) or not isinstance(doc.get('data'),list) or type(doc.get('count')) is not int or doc['count']!=len(doc['data']):
        raise ValueError('Expected successful Comtrade response with matching count')
    if doc.get('demo_only') and not demo: raise ValueError('Demo example is not a source artifact')
    if doc.get('test_only') and os.getenv('APP_MODE')!='test': raise ValueError('Test fixture is not a source artifact')
    if not doc['data']: raise ValueError('Response has no records')
    for i,r in enumerate(doc['data'],1):
        problems=[]
        if not isinstance(r,dict):
            yield f'data[{i-1}]',r,{},[issue('invalid_record','data','Expected object')],None
            continue
        out={k:r.get(k) for k in ('typeCode','freqCode','period','reporterCode','reporterISO','flowCode','partnerCode','partnerISO','partner2Code','classificationCode','cmdCode','customsCode','mosCode','motCode','isReported','isAggregate','isLeaf','isQtyEstimated','isNetWgtEstimated','qtyUnitAbbr')}
        for k,v in {'typeCode':'C','freqCode':'A','reporterCode':860,'reporterISO':'UZB','cmdCode':'3004','partner2Code':0,'customsCode':'C00','motCode':'0','mosCode':'0','isAggregate':True}.items():
            if type(r.get(k))!=type(v) or r.get(k)!=v: problems.append(issue('unsupported_scope',k,f'Expected {v} for annual Uzbekistan HS 3004 aggregates'))
        if out['flowCode'] not in ('M','X'): problems.append(issue('invalid_flow','flowCode','Expected import or export'))
        if not re.fullmatch(r'20\d{2}',clean(out['period'])): problems.append(issue('invalid_period','period','Expected annual year'))
        if type(out['partnerCode']) is not int or out['partnerCode']<0 or not clean(out['classificationCode']): problems.append(issue('missing_dimension','partnerCode','Partner/classification missing'))
        for flag in ('isReported','isLeaf','isQtyEstimated','isNetWgtEstimated'):
            if type(out[flag]) is not bool: problems.append(issue('invalid_flag',flag,'Expected Boolean source flag'))
        for field,canonical in [('primaryValue','value_usd'),('netWgt','weight_kg')]:
            try: out[canonical]=number(r.get(field))
            except ValueError: problems.append(issue('invalid_number',field,'Expected nonnegative decimal'))
        if out['isReported'] is False: problems.append(issue('not_directly_reported','isReported','Source flag is false; retain without interpreting as directly reported','warning'))
        out.update(data_class='user_supplied_public_source_unverified',level='aggregate_trade',currency='USD',weight_unit='kg')
        key=dump([out[k] for k in ('typeCode','freqCode','period','reporterCode','flowCode','partnerCode','partner2Code','classificationCode','cmdCode','customsCode','mosCode','motCode')])
        yield f'data[{i-1}]',r,out,problems,key

def parse(source,filename,content, *, demo=False):
    if source not in SOURCES: raise ValueError('Unsupported source')
    budget=InputBudget()
    if source=='un-comtrade':
        if Path(filename).suffix.lower()!='.json': raise ValueError('Expected Comtrade JSON')
        iterator=comtrade_rows(content, demo=demo)
        kind='aggregate_trade_observation'
    else:
        if source=='state-register' and Path(filename).suffix.lower()=='.zip':
            bounded_zip(content,budget)
            def archive_rows():
                with zipfile.ZipFile(io.BytesIO(content)) as z:
                    for entry in z.infolist():
                        if entry.is_dir(): continue
                        if Path(entry.filename).suffix.lower() not in ('.csv','.xlsx','.xlsm'):
                            raise ValueError('Unsupported entry in State Register archive')
                        for loc,raw,m in mapped_rows(entry.filename,z.read(entry),budget):
                            yield f'{entry.filename}/{loc}',raw,m
            rows=archive_rows()
        else: rows=mapped_rows(filename,content,budget)
        adapter=mpa_row if source=='mpa-reference-prices' else state_row
        iterator=((loc,raw,*adapter(m)) for loc,raw,m in rows)
        kind='reference_price_candidate' if source=='mpa-reference-prices' else 'registered_product_candidate'
    records=[]
    keys={}
    for loc,raw,norm,issues,key in iterator:
        if len(records)>=MAX_ROWS: raise ValueError('Record limit exceeded')
        if demo: norm['data_class']='synthetic'
        record=dict(locator=loc,kind=kind,raw=raw,normalized=norm,issues=issues,natural_key=key)
        if key is not None:
            if key in keys:
                issues.append(issue('duplicate_key','identifier','Duplicate source key in batch'))
                if not any(x['code']=='duplicate_key' for x in keys[key]['issues']):
                    keys[key]['issues'].append(issue('duplicate_key','identifier','Duplicate source key in batch'))
            else: keys[key]=record
        records.append(record)
    if not records: raise ValueError('No data rows found')
    return records
