"""Column filters for the displayed values of the three paginated workspaces."""
import json
import operator
import re
from contextlib import closing
from decimal import Decimal

from fastapi import HTTPException

GUARD = {
    'observation': 'text', 'observed': 'number', 'reference': 'number', 'variance': 'number',
    'outcome': ('review_candidate', 'no_exceedance', 'blocked'),
    'review': ('not_applicable', 'needs_verification', 'assigned', 'dismissed', 'resolved')
}
SCENARIOS = {
    'scenario': 'text', 'cover': 'number', 'gap': 'number', 'unmet': 'number',
    'band': ('low', 'moderate', 'high')
}
TRADE = {
    'period': 'text', 'partner': 'text', 'classification': 'text',
    'value': 'number', 'weight': 'number', 'reported': ('true', 'false')
}

def guard_cells(row):
    obs, ev = row['observation'], row['evaluation']
    ref = ev['reference_snapshot'] or {}
    return dict(observation=' · '.join((ref.get('medicine') or obs['package_id'], obs['region'], obs['observed_on'])),
                observed=obs['observed_price'], reference=ref.get('reference_price') if ev['price_comparison_performed'] else None,
                variance=ev['variance_pct'], outcome=row['outcome'], review=row['review_status'])

def scenario_cells(row):
    data, result = row['input'], row['result']
    return dict(scenario=data['product']+' · '+data['region'], cover=result['days_cover'],
                gap=result['projected_gap_days'], unmet=result['projected_unmet_units'], band=row['risk_band'])

def trade_cells(row):
    partner = 'World' if row['partnerCode']==0 else row.get('partnerISO') or '—'
    return dict(period=row['period']+' · '+('Imports' if row['flowCode']=='M' else 'Exports'),
                partner=f"{partner} ({row['partnerCode']}) {row.get('partner_desc') or ''}".strip(),
                classification=row['classificationCode'], value=row['value_usd'], weight=row['weight_kg'],
                reported=str(row['isReported']).lower())

NUMERIC = {'eq':operator.eq, 'ne':operator.ne, 'lt':operator.lt, 'lte':operator.le, 'gt':operator.gt, 'gte':operator.ge}
TEXT = {'contains':operator.contains, 'starts':str.startswith, 'ends':str.endswith, 'eq':operator.eq,
        'excludes':lambda value, term: term not in value}

def _condition(kind, args):
    if not isinstance(args,list) or not args or not all(isinstance(v,str) for v in args):
        raise ValueError
    op, *values = args
    if isinstance(kind,tuple):
        if op!='in' or not 1<=len(values)<=len(kind) or not set(values).issubset(kind):
            raise ValueError
        return set(values).__contains__
    if kind=='text':
        if op not in TEXT or len(values)!=1 or not values[0].strip() or len(values[0])>100:
            raise ValueError
        term = values[0].strip().casefold()
        return lambda value: TEXT[op](value.casefold(),term)
    if not values and op in ('blank','filled'):
        return lambda value: (value is None)==(op=='blank')
    if len(values)!=(2 if op=='between' else 1) or not all(re.fullmatch(r'-?[0-9]{1,24}(?:\.[0-9]{1,12})?',v) for v in values):
        raise ValueError
    low = Decimal(values[0])
    if op=='between':
        high = Decimal(values[1])
        if high < low: raise ValueError
        return lambda value: value is not None and low<=Decimal(value)<=high
    if op not in NUMERIC: raise ValueError
    return lambda value: value is not None and NUMERIC[op](Decimal(value),low)

def parse_columns(raw, schema):
    if raw is None: return {}
    try:
        data=json.loads(raw)
        if not isinstance(data,dict): raise ValueError
        return {name:_condition(schema[name],args) for name,args in data.items()}
    except (ValueError, KeyError, RecursionError):
        raise HTTPException(status_code=422,detail='Invalid column filter') from None

def matches(filters,cells):
    return all(test(cells[name]) for name,test in filters.items())

def filtered_page(conn,sqlite,sql,args,serialize,cells,filters,limit,offset,notice):
    """Stream in stable order, counting all matches but retaining just the requested page."""
    items=[]
    count=0
    with closing(conn.cursor() if sqlite else conn.cursor(name='filtered_rows')) as cursor:
        cursor.execute(sql if sqlite else sql.replace('?','%s'),args)
        for raw in cursor:
            row=serialize(raw)
            if not matches(filters,cells(row)): continue
            if offset<=count<offset+limit: items.append(row)
            count+=1
    return dict(count=count,items=items,notice=notice)
