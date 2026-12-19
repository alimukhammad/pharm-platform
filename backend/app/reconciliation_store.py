"""Transactional source-to-source runs. No writes to canonical/operational tables."""
import json
from .catalogue_store import CatalogueStore
from .staging_store import Missing,Conflict,now,uid
from .staging_adapters import dump
from .reconciliation import RULE,NOTICE,identity,build_lookup,compare,price_readiness

class ReconciliationStore(CatalogueStore):
    def _state(self,c,bid):
        b=self.batch(c,bid,lock=True)
        if b['source_id']!='state-register' or b['status'] not in ('validated','approved'):
            raise Conflict('A validated or research-approved provisional State Register batch is required')
        return b
    def sources(self,limit,offset):
        with self.transaction() as c:
            # Page each source separately; no rejected data is returned.
            fields='b.id,b.filename,b.sha256,b.source_date,b.uploaded_at,b.total,b.status'
            m=self.query(c,'SELECT '+fields+" FROM sprint04_batches b JOIN sprint05_snapshots s ON s.batch_id=b.id WHERE b.status IN ('validated','approved') AND b.source_id='mpa-reference-prices' ORDER BY b.uploaded_at DESC,b.id LIMIT ? OFFSET ?",(limit,offset)).fetchall()
            s=self.query(c,'SELECT '+fields+" FROM sprint04_batches b WHERE b.status IN ('validated','approved') AND b.source_id='state-register' ORDER BY b.uploaded_at DESC,b.id LIMIT ? OFFSET ?",(limit,offset)).fetchall()
            return {'mpa':[dict(r) for r in m],'state':[dict(r) for r in s],'notice':NOTICE}
    def create_run(self,mpa,state,actor):
        with self.transaction(write=True) as c:
            a=self._indexed(c,mpa,lock=True);b=self._state(c,state)
            existing=self.query(c,'SELECT * FROM sprint06_runs WHERE mpa_batch_id=? AND state_batch_id=? AND rule_version=?',(mpa,state,RULE)).fetchone()
            if existing: return dict(existing,duplicate=True,notice=NOTICE)
            sr=self.query(c,"SELECT ordinal,locator,normalized_json,issues_json FROM sprint04_records WHERE batch_id=? AND kind='registered_product_candidate' ORDER BY ordinal",(state,)).fetchall()
            mr=self.query(c,'''SELECT p.*,r.normalized_json,r.locator FROM sprint05_packages p JOIN sprint04_records r ON r.batch_id=p.batch_id AND r.ordinal=p.ordinal WHERE p.batch_id=? ORDER BY p.ordinal''',(mpa,)).fetchall()
            if len(sr)!=b['total'] or len(mr)!=a['total'] or not sr or not mr: raise Conflict('Incomplete source snapshots')
            lookup=build_lookup([dict(ordinal=r['ordinal'],locator=r['locator'],identity=identity(json.loads(r['normalized_json'])),has_error=any(i['severity']=='error' for i in json.loads(r['issues_json']))) for r in sr])
            run=uid();stamp=now()
            self.query(c,'INSERT INTO sprint06_runs VALUES(?,?,?,?,?,?,?)',(run,mpa,state,RULE,stamp,actor,len(mr)))
            values=[]
            for r in mr:
                # Keep actual indexed pack identity and add optional source attributes.
                n=json.loads(r['normalized_json']);n.update({f:r[f] for f in ('package_id','pharm_id','registration_number','trade_name','inn','manufacturer','pack_description')})
                status,evidence=compare(dict(identity=identity(n),has_error=r['has_error'],identifier_conflict=r['identifier_conflict']),lookup)
                values.append((run,r['ordinal'],status,dump(evidence),'pending'))
            sql='INSERT INTO sprint06_results VALUES(?,?,?,?,?)'
            if self.sqlite: c.executemany(sql,values)
            else:
                with c.cursor() as cur: cur.executemany(sql.replace('?','%s'),values)
            self.audit(c,mpa,actor,'reconciliation_created',f'Run {run} against provisional State Register {state}, {len(mr)} research rows.')
            return dict(id=run,mpa_batch_id=mpa,state_batch_id=state,rule_version=RULE,created_at=stamp,actor=actor,row_count=len(mr),duplicate=False,notice=NOTICE)
    def _run(self,c,rid):
        r=self.query(c,'SELECT * FROM sprint06_runs WHERE id=?',(rid,)).fetchone()
        if not r: raise Missing('Reconciliation run not found')
        d=dict(r);a=self._indexed(c,d['mpa_batch_id'],lock=True);b=self._state(c,d['state_batch_id'])
        return d,a,b
    def runs(self,limit,offset):
        with self.transaction() as c:
            rows=self.query(c,"""SELECT r.*,m.filename AS mpa_filename,s.filename AS state_filename FROM sprint06_runs r
            JOIN sprint04_batches m ON m.id=r.mpa_batch_id JOIN sprint04_batches s ON s.id=r.state_batch_id
            WHERE m.status IN ('validated','approved') AND s.status IN ('validated','approved') ORDER BY r.created_at DESC,r.id LIMIT ? OFFSET ?""",(limit,offset)).fetchall()
            return {'items':[dict(r) for r in rows],'notice':NOTICE}
    def summary_run(self,rid):
        with self.transaction() as c:
            run,a,b=self._run(c,rid)
            groups={}
            for f in ('match_status','review_status'):
                groups[f]={r['label']:r['n'] for r in self.query(c,f'SELECT {f} AS label,COUNT(*) AS n FROM sprint06_results WHERE run_id=? GROUP BY {f}',(rid,)).fetchall()}
            return dict(run=run,mpa=a,state=b,groups=groups,notice=NOTICE,operational_price_eligible=False)
    def results(self,rid,status,review,limit,offset):
        with self.transaction() as c:
            run,_,_=self._run(c,rid)
            terms=['x.run_id=?'];args=[rid]
            if status: terms.append('x.match_status=?');args.append(status)
            if review: terms.append('x.review_status=?');args.append(review)
            cond=' AND '.join(terms)
            count=self.query(c,'SELECT COUNT(*) AS n FROM sprint06_results x WHERE '+cond,args).fetchone()['n']
            rows=self.query(c,'''SELECT x.mpa_ordinal,x.match_status,x.review_status,p.trade_name,p.package_id,p.pharm_id,p.registration_number
            FROM sprint06_results x JOIN sprint05_packages p ON p.batch_id=? AND p.ordinal=x.mpa_ordinal WHERE '''+cond+' ORDER BY x.mpa_ordinal LIMIT ? OFFSET ?',[run['mpa_batch_id']]+args+[limit,offset]).fetchall()
            return dict(count=count,items=[dict(r,operational_price_eligible=False) for r in rows],notice=NOTICE)
    def _result(self,c,rid,ordinal):
        r=self.query(c,'SELECT * FROM sprint06_results WHERE run_id=? AND mpa_ordinal=?',(rid,ordinal)).fetchone()
        if not r: raise Missing('Reconciliation result not found')
        d=dict(r);d['evidence']=json.loads(d.pop('evidence_json'))
        return dict(d,operational_price_eligible=False)
    def result(self,rid,ordinal):
        with self.transaction() as c:
            run,a,b=self._run(c,rid)
            d=self._result(c,rid,ordinal)
            d['sources']={k:{f:x[f] for f in ('id','filename','sha256','source_url','source_date','uploaded_at')} for k,x in [('mpa',a),('state',b)]}
            d['mpa_locator']=self.query(c,'SELECT locator FROM sprint04_records WHERE batch_id=? AND ordinal=?',(run['mpa_batch_id'],ordinal)).fetchone()['locator']
            d['reviews']=[dict(x) for x in self.query(c,'SELECT decision,actor,note,occurred_at FROM sprint06_reviews WHERE run_id=? AND mpa_ordinal=? ORDER BY occurred_at,id',(rid,ordinal)).fetchall()]
            return dict(d,notice=NOTICE)
    def decide(self,rid,ordinal,actor,decision,note,ack):
        with self.transaction(write=True) as c:
            run,_,_=self._run(c,rid)
            d=self._result(c,rid,ordinal)
            if len(note.strip())<10: raise Conflict('Meaningful review note required')
            if decision=='research_link_confirmed' and (not ack or d['match_status']!='exact_research_candidate'):
                raise Conflict('Only an exact research candidate can be confirmed with acknowledgment; no override of ambiguous or incomplete matches')
            self.query(c,'UPDATE sprint06_results SET review_status=? WHERE run_id=? AND mpa_ordinal=?',(decision,rid,ordinal))
            self.query(c,'INSERT INTO sprint06_reviews VALUES(?,?,?,?,?,?,?)',(uid(),rid,ordinal,decision,actor,note.strip(),now()))
            self.audit(c,run['mpa_batch_id'],actor,'reconciliation_'+decision,f'Run {rid}, row {ordinal}: {note.strip()}')
            return self._result(c,rid,ordinal)
    def readiness(self,rid,ordinal,observed_on,currency,package_id):
        with self.transaction() as c:
            run,_,_=self._run(c,rid)
            d=self._result(c,rid,ordinal)
            row=self._row(c,run['mpa_batch_id'],ordinal)
            raw=self.query(c,'SELECT normalized_json FROM sprint04_records WHERE batch_id=? AND ordinal=?',(run['mpa_batch_id'],ordinal)).fetchone()
            return price_readiness(row,json.loads(raw['normalized_json']),d['match_status'],d['review_status'],observed_on,currency,package_id)
