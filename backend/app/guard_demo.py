"""Pure synthetic price comparison. No government-record lookup, regulatory or enforcement claims."""
import hashlib
import json
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

RULE='guard-synthetic-v2'
FIXTURE_VERSION='guard-reference-fixture-2026-v1'
NOTICE='Synthetic demonstration only. No real pharmacy observation, verified reference price, regulatory violation, enforcement or legal finding.'
FORMULA='(observed_price - reference_price) / reference_price × 100'
DEMO_REGIONS=('Demo region A','Demo region B','Demo region C')

def reference(id,pack,pharm,name,quantity,price,valid_from='2026-01-01',valid_to='2026-12-31'):
    return dict(reference_id=id,package_id=pack,pharm_id=pharm,medicine=name,pack_quantity=quantity,
                currency='UZS',price_basis='retail_per_pack',vat_included=True,reference_price=price,
                valid_from=valid_from,valid_to=valid_to,data_class='synthetic',source=FIXTURE_VERSION)

REFERENCES=(
    reference('DEMO-REF-A','DEMO-PACK-A','DEMO-PHARM-A','Demo medicine A · 10 tablets',10,'12000.00'),
    reference('DEMO-REF-B','DEMO-PACK-B','DEMO-PHARM-B','Demo medicine B · 16 capsules',16,'19000.00'),
    # Intentional overlap: fail closed even if one candidate looks more favorable.
    reference('DEMO-REF-C1','DEMO-PACK-C','DEMO-PHARM-C','Demo medicine C · 20 tablets',20,'20000.00'),
    reference('DEMO-REF-C2','DEMO-PACK-C','DEMO-PHARM-C','Demo medicine C · 20 tablets',20,'22000.00'),
)
def canonical_json(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)

def digest(x):
    return hashlib.sha256(canonical_json(x).encode('utf-8')).hexdigest()

def positive(v):
    try:
        n=Decimal(str(v))
        return n if n.is_finite() and n>0 else None
    except (ValueError, TypeError, InvalidOperation):
        return None

def evaluate(obs,references=REFERENCES):
    """Evaluate exact synthetic package and pharm IDs and all price dimensions.
    Check results are explicit; no variance is computed until all gates pass.
    The snapshot is saved with the observation, so later fixture edits do not rewrite evidence.
    """
    checks=[]
    def check(name,passed,reason):
        checks.append(dict(check=name,passed=bool(passed),reason=reason))
    check('synthetic_input',obs.get('is_synthetic') is True,'Only explicitly synthetic observations are accepted')
    package=obs.get('package_id');pharm=obs.get('pharm_id')
    by_package=[r for r in references if package and r.get('package_id')==package]
    by_pharm=[r for r in references if pharm and r.get('pharm_id')==pharm]
    match_status='unmatched'
    ref=None
    if not package or not pharm:
        match_status='incomplete_identity'
    elif not by_package or not by_pharm:
        match_status='unmatched'
    elif len(by_package)>1 or len(by_pharm)>1:
        match_status='ambiguous'
    elif by_package[0]['reference_id']!=by_pharm[0]['reference_id']:
        match_status='conflicting_identifiers'
    else:
        match_status='exact_synthetic'
        ref=by_package[0]
    check('exact_identity',ref is not None,'Both package and Pharm IDs must independently resolve to the same unique synthetic reference')
    check('synthetic_reference',bool(ref and ref.get('data_class')=='synthetic'),'Only versioned synthetic reference fixtures can be compared')
    check('pack_quantity',bool(ref and type(obs.get('pack_quantity')) is int and obs['pack_quantity']>0 and obs['pack_quantity']==ref.get('pack_quantity')),'Observation quantity per pack must equal the reference quantity')
    check('currency',bool(ref and obs.get('currency')==ref.get('currency')=='UZS'),'Only matching UZS retail values, no FX inference')
    check('price_basis',bool(ref and obs.get('price_basis')==ref.get('price_basis')=='retail_per_pack'),'Both values must be retail per complete pack')
    check('vat',bool(ref and obs.get('vat_included') is True and ref.get('vat_included') is True),'Both values must explicitly include VAT')
    try:
        day=date.fromisoformat(obs.get('observed_on',''))
        start=date.fromisoformat(ref['valid_from']) if ref else None
        end=date.fromisoformat(ref['valid_to']) if ref else None
        valid=bool(start and end and start<=day<=end)
    except (ValueError,TypeError,KeyError): valid=False
    check('effective_date',valid,'Synthetic reference validity interval must include the observation date')
    observed=positive(obs.get('observed_price'))
    limit=positive(ref.get('reference_price')) if ref else None
    check('positive_observed_price',observed is not None,'Observed price must be finite and positive')
    check('positive_reference_price',limit is not None,'Reference price must be finite and positive')
    out=dict(rule_version=RULE,fixture_version=FIXTURE_VERSION,fixture_sha256=digest(references),
             data_class='synthetic',match_status=match_status,package_candidate_count=len(by_package),
             pharm_candidate_count=len(by_pharm),reference_snapshot=dict(ref) if ref else None,
             checks=checks,formula=FORMULA,price_comparison_performed=False,
             outcome='blocked',variance_amount=None,variance_pct=None,severity=None,notice=NOTICE)
    if not all(c['passed'] for c in checks): return out
    delta=observed-limit
    pct=delta/limit*100
    # Alert eligibility tests unrounded delta, not a displayed rounded percentage.
    out.update(price_comparison_performed=True,
               variance_amount=str(delta.quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)),
               variance_pct=str(pct.quantize(Decimal('0.0001'),rounding=ROUND_HALF_UP)),
               outcome='review_candidate' if delta>0 else 'no_exceedance',
               severity=('high' if pct>=15 else 'review') if delta>0 else None)
    return out

def seed_observations():
    base=dict(package_id='DEMO-PACK-A',pharm_id='DEMO-PHARM-A',pack_quantity=10,observed_price='14500.00',
              currency='UZS',price_basis='retail_per_pack',vat_included=True,observed_on='2026-12-15',
              region='Demo region A',is_synthetic=True)
    return [
        ('above',base),
        ('below',dict(base,package_id='DEMO-PACK-B',pharm_id='DEMO-PHARM-B',pack_quantity=16,observed_price='18500.00')),
        ('equal',dict(base,observed_price='12000.00')),
        ('unmatched',dict(base,package_id='DEMO-PACK-UNKNOWN',pharm_id='DEMO-PHARM-UNKNOWN')),
        ('ambiguous',dict(base,package_id='DEMO-PACK-C',pharm_id='DEMO-PHARM-C',pack_quantity=20)),
        ('conflict',dict(base,pharm_id='DEMO-PHARM-B')),
        ('expired',dict(base,observed_on='2027-01-01')),
        ('currency',dict(base,currency='USD')),
        ('quantity',dict(base,pack_quantity=20)),
        ('vat',dict(base,vat_included=False)),
        ('basis',dict(base,price_basis='retail_per_unit')),
    ]
