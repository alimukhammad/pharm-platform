"""Persist a versioned research view of source rows without asserting medicine identity.

Each record identity is batch_id + ordinal. Source identifiers are search keys, not
canonical product IDs. Missing / duplicate source identifiers are retained and flagged.
"""
import json
import unicodedata
from collections import Counter
from decimal import Decimal, InvalidOperation
from .staging_store import Store, Missing, Conflict, now, uid
from .staging_adapters import dump, issue

NOTICE='User-supplied source snapshot. Not independently verified, not an authoritative medicine catalogue or price applicable to an observation.'
COLUMNS=('batch_id','ordinal','package_id','package_key','pharm_id','pharm_key','registration_number','trade_name','inn','manufacturer','pack_description','reference_currency','reference_value','retail_currency','retail_value','wholesale_value','wholesale_currency','effective_from','effective_to','search_text','identifier_signature','has_error','missing_effective','identifier_conflict','issues_json','review_status')
VISIBLE=('batch_id','ordinal','package_id','pharm_id','registration_number','trade_name','inn','manufacturer','pack_description','reference_currency','reference_value','retail_currency','retail_value','wholesale_value','wholesale_currency','effective_from','effective_to','has_error','missing_effective','identifier_conflict','issues_json','review_status')

def text(v): return str(v).strip() if v is not None else ''
def key(v): return unicodedata.normalize('NFKC',text(v)).casefold()
def escape_like(v): return key(v).replace('!','!!').replace('%','!%').replace('_','!_')
def decimal_string(v):
    try:
        x=Decimal(text(v))
        return text(v) if x.is_finite() and x>0 else ''
    except (InvalidOperation, ValueError): return ''

def projection(batch_id, rows):
    mapped=[]
    for r in rows:
        n=json.loads(r['normalized_json'])
        issues=json.loads(r['issues_json'])
        d={f:text(n.get(f)) for f in ('package_id','pharm_id','registration_number','trade_name','inn','manufacturer','pack_description','reference_currency','retail_currency','wholesale_currency')}
        d['pack_description']=d['pack_description'] or text(n.get('pack_size')) or text(n.get('packaging'))
        d.update(package_key=key(d['package_id']),pharm_key=key(d['pharm_id']),
          reference_value=decimal_string(n.get('reference_limit')),
          retail_value=decimal_string(n.get('retail_uzs_vat') or n.get('max_retail_price')),
          wholesale_value=decimal_string(n.get('wholesale_vat')),
          effective_from=text(n.get('valid_from')) if not any(i['code']=='invalid_date' for i in issues) else '',
          effective_to=text(n.get('valid_to')) if not any(i['code']=='invalid_date' for i in issues) else '')
        d['identifier_signature']=dump([key(d[f]) for f in ('pharm_id','registration_number','trade_name','inn','manufacturer','pack_description')])
        d['search_text']=' '.join(key(d[f]) for f in ('package_id','pharm_id','registration_number','trade_name','inn','manufacturer','pack_description'))
        d.update(batch_id=batch_id,ordinal=r['ordinal'],has_error=int(any(i['severity']=='error' for i in issues)),missing_effective=int(not d['effective_from']),identifier_conflict=0,review_status='pending')
        mapped.append((d,issues))
    packages=Counter(d['package_key'] for d,_ in mapped if d['package_key'])
    pharms=Counter(d['pharm_key'] for d,_ in mapped if d['pharm_key'])
    for d,issues in mapped:
        for idtype,counts,label in [('package_key',packages,'package_id'),('pharm_key',pharms,'pharm_id')]:
            if d[idtype] and counts[d[idtype]]>1:
                d['identifier_conflict']=1
                issues.append(issue('duplicate_'+label,label,'Identifier occurs on multiple rows in this snapshot; manual reconciliation required','warning'))
        d['issues_json']=dump(issues)
    return [d for d,_ in mapped]

class CatalogueStore(Store):
    def _visible(self,c,bid,lock=False):
        b=self.batch(c,bid,lock=lock)
        if b['source_id']!='mpa-reference-prices' or b['status'] not in ('validated','approved'):
            raise Conflict('Only validated or research-approved MPA snapshots can be browsed. Rejected or other-source batches are excluded.')
        return b
    def snapshots(self,limit,offset):
        with self.transaction() as c:
            rows=self.query(c,"""SELECT b.id,b.filename,b.sha256,b.source_date,b.uploaded_at,b.status,b.total,b.errors,b.warnings,s.indexed_at,s.row_count
              FROM sprint04_batches b LEFT JOIN sprint05_snapshots s ON b.id=s.batch_id
              WHERE b.source_id='mpa-reference-prices' AND b.status IN ('validated','approved')
              ORDER BY b.uploaded_at DESC,b.id LIMIT ? OFFSET ?""",(limit,offset)).fetchall()
            return [dict(r,indexed=r['indexed_at'] is not None) for r in rows]
    def index(self,bid,actor):
        with self.transaction(write=True) as c:
            b=self._visible(c,bid,lock=True)
            found=self.query(c,'SELECT * FROM sprint05_snapshots WHERE batch_id=?',(bid,)).fetchone()
            if found: return dict(found,duplicate=True,notice=NOTICE)
            rows=self.query(c,"SELECT ordinal,normalized_json,issues_json FROM sprint04_records WHERE batch_id=? AND kind='reference_price_candidate' ORDER BY ordinal",(bid,)).fetchall()
            if not rows or len(rows)!=b['total']: raise Conflict('Batch contains no complete MPA source records to index')
            data=projection(bid,rows)
            stamp=now()
            self.query(c,'INSERT INTO sprint05_snapshots VALUES(?,?,?,?)',(bid,stamp,actor,len(data)))
            sql='INSERT INTO sprint05_packages ('+','.join(COLUMNS)+') VALUES ('+','.join('?' for _ in COLUMNS)+')'
            args=[tuple(d[f] for f in COLUMNS) for d in data]
            if self.sqlite: c.executemany(sql,args)
            else:
                with c.cursor() as cur: cur.executemany(sql.replace('?','%s'),args)
            self.audit(c,bid,actor,'catalogue_indexed',f'Research-only index of {len(data)} source rows; operational promotion remains blocked.')
            return dict(batch_id=bid,indexed_at=stamp,indexed_by=actor,row_count=len(data),duplicate=False,notice=NOTICE)
    def _indexed(self,c,bid,lock=False):
        b=self._visible(c,bid,lock=lock)
        if not self.query(c,'SELECT batch_id FROM sprint05_snapshots WHERE batch_id=?',(bid,)).fetchone():
            raise Conflict('Build the research snapshot index first')
        return b
    def _row(self,c,bid,ordinal):
        r=self.query(c,'SELECT '+','.join(VISIBLE)+' FROM sprint05_packages WHERE batch_id=? AND ordinal=?',(bid,ordinal)).fetchone()
        if not r: raise Missing('Catalogue source row not found')
        return self._serialize(r)
    def _serialize(self,r):
        d=dict(r)
        d['issues']=json.loads(d.pop('issues_json'))
        d.update(data_class='user_supplied_public_source_unverified',operational_price_eligible=False)
        return d
    def search(self,bid,q,package_id,pharm_id,currency,quality,review,limit,offset):
        with self.transaction() as c:
            self._indexed(c,bid,lock=True)
            cond=['batch_id=?']; args=[bid]
            if q.strip(): cond.append("search_text LIKE ? ESCAPE '!'");args.append('%'+escape_like(q)+'%')
            if package_id.strip(): cond.append('package_key=?');args.append(key(package_id))
            if pharm_id.strip(): cond.append('pharm_key=?');args.append(key(pharm_id))
            if currency: cond.append('reference_currency=?');args.append(currency)
            conditions={'missing_pharm_id':"pharm_key=''","missing_package_id":"package_key=''","identifier_conflict":"identifier_conflict=1","missing_effective_date":"missing_effective=1","errors":"has_error=1"}
            if quality in conditions: cond.append(conditions[quality])
            if review: cond.append('review_status=?');args.append(review)
            where=' AND '.join(cond)
            count=self.query(c,'SELECT COUNT(*) AS n FROM sprint05_packages WHERE '+where,args).fetchone()['n']
            items=self.query(c,'SELECT '+','.join(VISIBLE)+' FROM sprint05_packages WHERE '+where+' ORDER BY ordinal LIMIT ? OFFSET ?',args+[limit,offset]).fetchall()
            return {'count':count,'items':[self._serialize(r) for r in items],'notice':NOTICE}
    def summary(self,bid):
        with self.transaction() as c:
            b=self._indexed(c,bid,lock=True)
            r=self.query(c,"""SELECT COUNT(*) AS rows,COUNT(DISTINCT NULLIF(package_key,'')) AS distinct_package_ids,
              COUNT(DISTINCT NULLIF(pharm_key,'')) AS distinct_pharm_ids,
              SUM(CASE WHEN pharm_key='' THEN 1 ELSE 0 END) AS missing_pharm_id,
              SUM(CASE WHEN package_key='' THEN 1 ELSE 0 END) AS missing_package_id,
              SUM(identifier_conflict) AS conflicts,SUM(missing_effective) AS missing_effective,
              SUM(has_error) AS errors,
              SUM(CASE WHEN review_status='pending' THEN 1 ELSE 0 END) AS pending_review
              FROM sprint05_packages WHERE batch_id=?""",(bid,)).fetchone()
            groups={}
            for f in ('reference_currency','manufacturer','inn'):
                groups[f]=[dict(x) for x in self.query(c,f"SELECT {f} AS label,COUNT(*) AS count FROM sprint05_packages WHERE batch_id=? GROUP BY {f} ORDER BY count DESC,{f} LIMIT ?",(bid,10 if f!='reference_currency' else 100)).fetchall()]
            return {'batch':b,'counts':dict(r),'groups':groups,'notice':NOTICE,
                    'grouping_note':'Counts of source rows by exact source labels, not unique verified manufacturers or medicines.'}
    def detail_row(self,bid,ordinal):
        with self.transaction() as c:
            b=self._indexed(c,bid,lock=True)
            d=self._row(c,bid,ordinal)
            raw=self.query(c,'SELECT locator,raw_json,normalized_json FROM sprint04_records WHERE batch_id=? AND ordinal=?',(bid,ordinal)).fetchone()
            review=[dict(r) for r in self.query(c,'SELECT actor,decision,note,occurred_at FROM sprint05_reviews WHERE batch_id=? AND ordinal=? ORDER BY occurred_at,id',(bid,ordinal)).fetchall()]
            return {**d,'source':{'batch_id':bid,'filename':b['filename'],'sha256':b['sha256'],'source_url':b['source_url'],'source_date':b['source_date'],'uploaded_at':b['uploaded_at'],'locator':raw['locator']},'original':json.loads(raw['raw_json']),'normalized':json.loads(raw['normalized_json']),'reviews':review,'notice':NOTICE}
    def history(self,bid,ordinal,limit,offset):
        with self.transaction() as c:
            self._indexed(c,bid,lock=True)
            r=self.query(c,'SELECT package_key,identifier_signature,identifier_conflict,has_error,pharm_id FROM sprint05_packages WHERE batch_id=? AND ordinal=?',(bid,ordinal)).fetchone()
            if not r: raise Missing('Catalogue source row not found')
            if not r['package_key']: return {'count':0,'items':[],'notice':'No package ID supplied; no history match attempted.'}
            cond="p.package_key=? AND b.status IN ('validated','approved') AND b.source_id='mpa-reference-prices'"
            count=self.query(c,'SELECT COUNT(*) AS n FROM sprint05_packages p JOIN sprint04_batches b ON b.id=p.batch_id WHERE '+cond,(r['package_key'],)).fetchone()['n']
            rows=self.query(c,"""SELECT p.batch_id,p.ordinal,p.package_id,p.pharm_id,p.trade_name,p.retail_currency,p.retail_value,p.reference_currency,p.reference_value,
                p.effective_from,p.effective_to,p.identifier_signature,p.identifier_conflict,p.has_error,b.source_date,b.uploaded_at,b.filename,b.sha256
                FROM sprint05_packages p JOIN sprint04_batches b ON b.id=p.batch_id WHERE """+cond+' ORDER BY b.uploaded_at DESC,b.id,p.ordinal LIMIT ? OFFSET ?',(r['package_key'],limit,offset)).fetchall()
            items=[]
            for row in rows:
                d=dict(row);same=d.pop('identifier_signature')==r['identifier_signature']
                d['identity_status']='same_source_fields_unverified' if same and not r['identifier_conflict'] and not r['has_error'] and r['pharm_id'] and not d['identifier_conflict'] and not d['has_error'] and d.get('pharm_id') else 'manual_reconciliation_required'
                items.append(d)
            return {'count':count,'items':items,'notice':'Exact normalized source package-ID links only. No verified identity match or applicable price chronology; upload and source dates are not effective dates.'}
    def review(self,bid,ordinal,actor,decision,note,ack):
        with self.transaction(write=True) as c:
            self._indexed(c,bid,lock=True)
            d=self._row(c,bid,ordinal)
            if len(note.strip())<10: raise Conflict('A meaningful review note is required')
            if decision=='research_reviewed' and (not ack or d['has_error']): raise Conflict('Research review requires acknowledgment and no structural errors; choose follow-up for error rows')
            self.query(c,'UPDATE sprint05_packages SET review_status=? WHERE batch_id=? AND ordinal=?',(decision,bid,ordinal))
            self.query(c,'INSERT INTO sprint05_reviews VALUES (?,?,?,?,?,?,?)',(uid(),bid,ordinal,actor,decision,note.strip(),now()))
            self.audit(c,bid,actor,'catalogue_row_'+decision,f'Source row {ordinal}: {note.strip()}')
            return self._row(c,bid,ordinal)
