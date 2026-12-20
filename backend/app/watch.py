"""Reviewed aggregate trade comparisons and strictly separate synthetic inventory arithmetic."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from .guard_demo import digest

TRADE_NOTICE='User-supplied UN Comtrade response, reviewed for aggregate analysis only. Source is not independently verified. HS 3004 trade is not medicine-level inventory, demand or a shortage finding. World and non-World rows are never summed.'
DEMO_TRADE_NOTICE='Invented annual trade values for practice. These figures do not represent actual imports or medicine availability.'
SCENARIO_NOTICE='Synthetic constant-demand scenario only. Not a stock observation, medicine-level inventory feed, real shortage prediction or procurement recommendation.'
TRADE_RULE='trade-annual-exact-dimensions-v1'
SCENARIO_RULE='watch-synthetic-cover-v2'
SCENARIO_FIXTURE='watch-synthetic-fixtures-v1'
SCOPE={'typeCode':'C','freqCode':'A','reporterCode':860,'reporterISO':'UZB','partner2Code':0,'cmdCode':'3004','customsCode':'C00','motCode':'0','mosCode':'0','isAggregate':True,'currency':'USD','weight_unit':'kg','level':'aggregate_trade','data_class':'user_supplied_public_source_unverified'}
def scope_ok(r, *, demo=False):
    expected=dict(SCOPE,data_class="synthetic") if demo else SCOPE
    return all(type(r.get(k)) is type(v) and r.get(k)==v for k,v in expected.items()) and r.get('flowCode') in ('M','X') and isinstance(r.get('classificationCode'),str) and bool(r['classificationCode'].strip()) and type(r.get('partnerCode')) is int and r['partnerCode']>=0 and isinstance(r.get('period'),str) and len(r['period'])==4 and r['period'].isascii() and r['period'].isdigit()
def decimals(v):
    try:
        n=Decimal(str(v))
        if not n.is_finite() or n<0 or len(n.as_tuple().digits)>24 or n.adjusted()>18 or n.as_tuple().exponent < -12: return None
        return n
    except (TypeError,ValueError,InvalidOperation): return None
def show(n,places='0.01'):
    with localcontext() as c:
        c.prec=48
        return str(n.quantize(Decimal(places),rounding=ROUND_HALF_UP))
def compare_trade(rows,classification,flow,partner,year_from,year_to,*,demo=False):
    """Never add World and non-World records or combine revisions/classifications."""
    result=dict(data_class='synthetic' if demo else SCOPE['data_class'],rule_version=TRADE_RULE,
        classification_code=classification,flow=flow,partner_code=partner,year_from=year_from,year_to=year_to,
        status='blocked',reason='',from_record=None,to_record=None,metrics={},notice=DEMO_TRADE_NOTICE if demo else TRADE_NOTICE,
        limitations=['No totals or partner shares derived from potentially overlapping partner groups.','Period change is not annualized; reporting and estimate flags remain source metadata.'])
    if year_from>=year_to:
        result['reason']='Year from must precede year to';return result
    eligible=[r for r in rows if scope_ok(r,demo=demo) and r['classificationCode']==classification and r['flowCode']==flow and r['partnerCode']==partner]
    a=[r for r in eligible if r['period']==str(year_from)]
    b=[r for r in eligible if r['period']==str(year_to)]
    result['candidate_counts']={'from':len(a),'to':len(b)}
    if len(a)==1: result['from_record']=a[0]
    if len(b)==1: result['to_record']=b[0]
    if len(a)!=1 or len(b)!=1:
        result['reason']='Exactly one compatible reviewed record is required for each year; missing or duplicate records are never substituted.';return result
    a,b=a[0],b[0]
    # Codes are source dimensions; inconsistent partner labels/ISO or unit flags are blocked.
    if a.get('partnerISO')!=b.get('partnerISO') or not a.get('partnerISO'):
        result['reason']='Partner ISO is missing or inconsistent';return result
    for metric,unit in [('value_usd','USD'),('weight_kg','kg')]:
        x,y=decimals(a.get(metric)),decimals(b.get(metric))
        if x is None or y is None:
            result['metrics']={};result['reason']='A required trade metric is invalid or outside supported numeric range';return result
        with localcontext() as c:
            c.prec=48
            result['metrics'][metric]={'unit':unit,'delta':show(y-x,'0.001' if unit=='kg' else '0.01'),
               'change_pct':None if x==0 else show((y-x)/x*100,'0.0001'),
               'percent_note':'Zero baseline; percentage undefined' if x==0 else 'Period change, not annualized'}
    result['status']='compared';result['reason']='Exact compatible annual dimensions; arithmetic only'
    result['source_flags']={k:{'from':a.get(k),'to':b.get(k)} for k in ('isReported','isNetWgtEstimated','isQtyEstimated','isAggregate')}
    return result

def scenario_result(obs):
    # API validates bounded values, and this pure function independently refuses bad inputs.
    if obs.get('is_synthetic') is not True or obs.get('product') not in ('Demo product A','Demo product B','Demo product C') or obs.get('region') not in ('Demo region A','Demo region B','Demo region C'):
        raise ValueError('Synthetic scenario only')
    units=decimals(obs.get('available_units'));demand=decimals(obs.get('avg_daily_demand'));lead=decimals(obs.get('lead_time_days'))
    if units is None or demand is None or demand<=0 or lead is None: raise ValueError('Finite nonnegative units and lead time, positive demand required')
    with localcontext() as c:
        c.prec=48
        cover=units/demand
        unmet=max(Decimal(0),lead*demand-units)
        gap=unmet/demand
        # Classify without rounding or division close to a threshold.
        band='high' if unmet>=Decimal(7)*demand else 'moderate' if unmet>0 else 'low'
        return dict(data_class='synthetic',rule_version=SCENARIO_RULE,risk_band=band,days_cover=show(cover,'0.0001'),
                    projected_gap_days=show(gap,'0.0001'),projected_unmet_units=show(unmet,'0.0001'),
                    demand_during_lead_units=show(lead*demand,'0.0001'),notice=SCENARIO_NOTICE,
                    methodology={'cover':'available_units / avg_daily_demand','gap':'max(0, lead_time_days - cover)','unmet':'max(0, lead_time_days × avg_daily_demand - available_units)','risk_band':'high if gap >= 7 days, moderate if gap > 0, low otherwise; illustrative heuristic'},
                    assumptions=['Constant positive daily demand','No incoming supply before lead time','No safety stock, backorders, substitution, expiry or uncertainty modeled'])

def seed_scenarios():
    base=dict(is_synthetic=True,product='Demo product A',region='Demo region A',available_units=120,avg_daily_demand='20.00',lead_time_days='10.00')
    return [('moderate',base),('low',dict(base,available_units=240,product='Demo product B')),('high',dict(base,available_units=40,product='Demo product C'))]
