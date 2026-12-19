"""Conservative, research-only matching and price readiness gates.
No source attestation or canonical identity is created by this module.
"""
from collections import defaultdict
from datetime import date
from .catalogue_store import key, text, decimal_string

RULE='identity-research-v1'
NOTICE='Provisional source-to-source reconciliation only. No independent source verification, canonical identity, price applicability or regulatory finding.'
REQUIRED=('registration_number','trade_name','inn','manufacturer','pack_description')
OPTIONAL=('strength','dosage_form','dose','concentration','volume','pack_quantity','packaging')
IDS=('package_id','pharm_id','registration_number')

def identity(n):
    d={f:text(n.get(f)) for f in set(IDS+REQUIRED+OPTIONAL)}
    d['pack_description']=d['pack_description'] or text(n.get('pack_size')) or text(n.get('packaging'))
    return d

def build_lookup(rows):
    maps={f:defaultdict(list) for f in IDS}
    for r in rows:
        for f in IDS:
            v=key(r['identity'][f])
            if v: maps[f][v].append(r)
    return maps

def compare(m,lookup):
    # Bounded evidence preview. Counts are per identifier, not a claim of unique medicines.
    ident=m['identity']
    matches={f:lookup[f].get(key(ident[f]),[]) if key(ident[f]) else [] for f in IDS}
    counts={f:len(v) for f,v in matches.items()}
    distinct={}
    for f in IDS:
        for r in matches[f][:20]:
            if len(distinct)<20 or r['ordinal'] in distinct:
                distinct[r['ordinal']]=r
    p,h,g=(matches[f] for f in IDS)
    selected=None
    reasons=[]
    checks=[]
    if m['has_error']:
        status='invalid_source';reasons.append('mpa_structural_errors')
    elif m['identifier_conflict'] or len(p)>1 or len(h)>1:
        status='ambiguous';reasons.append('duplicate_package_or_pharm_identifier')
    elif len(p)==len(h)==1 and p[0]['ordinal']!=h[0]['ordinal']:
        status='conflicting_identifiers';reasons.append('package_and_pharm_resolve_to_different_rows')
    elif len(p)==len(h)==1:
        candidate=p[0]
        for field in REQUIRED+OPTIONAL:
            a,b=key(ident[field]),key(candidate['identity'][field])
            if field in OPTIONAL and not a and not b: continue
            result='missing' if not a or not b else 'equal' if a==b else 'different'
            checks.append({'field':field,'mpa':ident[field],'state':candidate['identity'][field],'result':result})
        if candidate['has_error']:
            status='invalid_source';reasons.append('state_structural_errors')
        elif any(x['result']=='different' for x in checks):
            status='conflicting_identifiers';reasons.append('source_identity_attributes_differ')
        elif any(x['result']=='missing' for x in checks):
            status='incomplete_identity';reasons.append('missing_comparison_attributes')
        else:
            status='exact_research_candidate';selected=candidate['ordinal'];reasons.append('dual_id_and_available_attributes_equal_unverified')
    elif p or h:
        status='incomplete_identity';reasons.append('both_package_and_pharm_ids_must_resolve')
    elif len(g)>1:
        status='ambiguous';reasons.append('registration_matches_multiple_rows')
    elif g:
        status='registration_only';reasons.append('registration_does_not_prove_pack_identity')
    else:
        status='unmatched';reasons.append('no_exact_source_identifier_link')
    return status,dict(rule_version=RULE,mpa=ident,identifier_match_counts=counts,
        candidate_preview=[dict(ordinal=r['ordinal'],locator=r['locator'],identity=r['identity'],has_error=r['has_error']) for r in distinct.values()],
        preview_limit=20,selected_state_ordinal=selected,checks=checks,reasons=reasons)

def price_readiness(row,normalized,match_status,review_status,observed_on,currency,package_id):
    """Always fail closed on research data, even if individual dimensions align."""
    checks=[]
    def add(name,passed,reason):
        checks.append(dict(check=name,passed=bool(passed),reason=reason))
    add('source_verification',False,'Source files and terms are not independently verified')
    add('canonical_identity',False,'Research links are not canonical medicine identity')
    add('research_link',match_status=='exact_research_candidate' and review_status=='research_link_confirmed','Dual identifier research link must be reviewed')
    add('source_quality',not row['has_error'] and not row['identifier_conflict'],'No structural errors or identifier conflicts on MPA source row')
    add('package',bool(key(row['package_id'])) and key(row['package_id'])==key(package_id) and bool(row['pack_description']),'Exact package identifier and explicit pack description required')
    add('retail_value',bool(decimal_string(row['retail_value'])),'Positive source retail value required')
    add('currency',bool(row['retail_currency']) and row['retail_currency']==currency,'Observation and source retail currencies must agree; no FX inference')
    add('retail_price_dimension',bool(normalized.get('retail_uzs_vat') and normalized.get('vat_retail') is True),'Explicit retail incl. VAT field required; applicability still unverified')
    try:
        start=date.fromisoformat(row['effective_from'])
        end=date.fromisoformat(row['effective_to']) if row['effective_to'] else None
        valid=start<=observed_on and (end is None or start<=end and observed_on<=end)
    except (ValueError,TypeError):
        valid=False
    add('effective_date',valid,'Explicit effective date range must contain observation date')
    return dict(rule_version=RULE,operational_price_eligible=False,price_comparison_performed=False,checks=checks,notice=NOTICE)
