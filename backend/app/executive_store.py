"""Persisted summaries and export snapshots. No operational data promotion."""
from contextlib import contextmanager
import json
from .staging_store import Conflict,Missing,now,uid
from .watch_store import WatchStore
from .guard_demo import canonical_json,digest
from .executive import PUBLIC,SYNTHETIC,MIXED,NOTICE,REPORT_VERSION,MAX_REPORT_ROWS,MAX_REPORT_BYTES,MAX_AUDIT_EVENTS
from .watch import SCENARIO_NOTICE
from .guard_demo import NOTICE as GUARD_NOTICE
ACTIVE="('validated','approved')"
SOURCE_FIELDS='b.id,b.source_id,b.filename,b.sha256,b.source_url,b.source_date,b.uploaded_at,b.status,b.total,b.errors,b.warnings'
RUNS=f"""FROM sprint06_runs r JOIN sprint04_batches m ON m.id=r.mpa_batch_id JOIN sprint04_batches s ON s.id=r.state_batch_id
 WHERE m.source_id='mpa-reference-prices' AND s.source_id='state-register' AND m.status IN {ACTIVE} AND s.status IN {ACTIVE}"""
CAT=f"""FROM sprint05_snapshots s JOIN sprint04_batches b ON b.id=s.batch_id WHERE b.source_id='mpa-reference-prices' AND b.status IN {ACTIVE}"""

class ExecutiveStore(WatchStore):
    @property
    def source_class(self):
        return SYNTHETIC if self.demo else PUBLIC

    @contextmanager
    def consistent(self,write=False):
        try:
            with self.transaction(write=write) as c:
                if not self.sqlite:
                    c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ'+('' if write else ' READ ONLY'))
                yield c
        except Exception as exc:
            # PostgreSQL repeatable-read concurrent insert/update may require retry.
            if getattr(exc,'sqlstate',None) in ('40001','40P01'):
                raise Conflict('Concurrent database change; retry the report request') from exc
            raise
    def _one(self,c,sql,args=()):
        return dict(self.query(c,sql,args).fetchone())
    def _all(self,c,sql,args=()):
        return [dict(x) for x in self.query(c,sql,args).fetchall()]
    def _groups(self,c,sql,args=()):
        return {r['label']:r['n'] for r in self._all(c,sql,args)}
    def _source(self,c,bid):
        r=self.query(c,'SELECT '+SOURCE_FIELDS+' FROM sprint04_batches b WHERE b.id=?',(bid,)).fetchone()
        if r is None: raise Missing('Source batch not found')
        return dict(r,data_class=self.source_class)
    def _catalogue(self,c,bid):
        r=self.query(c,'SELECT '+SOURCE_FIELDS+',s.indexed_at,s.indexed_by '+CAT+' AND b.id=?',(bid,)).fetchone()
        if r is None: raise Conflict('Selected source is not an active indexed MPA snapshot')
        stats=self._one(c,"""SELECT COUNT(*) AS rows,COUNT(DISTINCT NULLIF(package_key,'')) AS distinct_package_ids,
            COUNT(DISTINCT NULLIF(pharm_key,'')) AS distinct_pharm_ids,
            COALESCE(SUM(CASE WHEN pharm_key='' THEN 1 ELSE 0 END),0) AS missing_pharm_id,
            COALESCE(SUM(CASE WHEN package_key='' THEN 1 ELSE 0 END),0) AS missing_package_id,
            COALESCE(SUM(identifier_conflict),0) AS identifier_conflicts,COALESCE(SUM(missing_effective),0) AS missing_effective_date,
            COALESCE(SUM(has_error),0) AS error_rows FROM sprint05_packages WHERE batch_id=?""",(bid,))
        reviews=self._groups(c,'SELECT review_status AS label,COUNT(*) AS n FROM sprint05_packages WHERE batch_id=? GROUP BY review_status',(bid,))
        currencies=self._groups(c,'SELECT reference_currency AS label,COUNT(*) AS n FROM sprint05_packages WHERE batch_id=? GROUP BY reference_currency',(bid,))
        events=self._one(c,'SELECT COUNT(*) AS n FROM sprint05_reviews WHERE batch_id=?',(bid,))['n']
        return dict(source=dict(r,data_class=self.source_class),counts=stats,review_status=reviews,reference_currencies=currencies,review_events=events,data_class=self.source_class)
    def _reconcile(self,c,rid):
        run=self.query(c,'SELECT r.* '+RUNS+' AND r.id=?',(rid,)).fetchone()
        if run is None: raise Conflict('Selected reconciliation run is not active')
        run=dict(run)
        groups={k:self._groups(c,f'SELECT {k} AS label,COUNT(*) AS n FROM sprint06_results WHERE run_id=? GROUP BY {k}',(rid,)) for k in ('match_status','review_status')}
        events=self._one(c,'SELECT COUNT(*) AS n FROM sprint06_reviews WHERE run_id=?',(rid,))['n']
        return dict(run=run,sources=[self._source(c,run['mpa_batch_id']),self._source(c,run['state_batch_id'])],groups=groups,review_events=events,data_class=self.source_class)
    def _overview(self,c):
        statuses=self._groups(c,'SELECT status AS label,COUNT(*) AS n FROM sprint04_batches GROUP BY status')
        source_counts=self._all(c,'SELECT source_id,status,COUNT(*) AS batches,COALESCE(SUM(total),0) AS row_count FROM sprint04_batches GROUP BY source_id,status ORDER BY source_id,status')
        snap=self._one(c,'SELECT COUNT(*) AS n,COALESCE(SUM(s.row_count),0) AS rows '+CAT)
        latest=self.query(c,'SELECT b.id '+CAT+' ORDER BY s.indexed_at DESC,b.id LIMIT 1').fetchone()
        rec=self._one(c,'SELECT COUNT(*) AS n '+RUNS)
        recent=self.query(c,'SELECT r.id '+RUNS+' ORDER BY r.created_at DESC,r.id LIMIT 1').fetchone()
        guard={k:self._groups(c,f'SELECT {k} AS label,COUNT(*) AS n FROM sprint07_guard_observations GROUP BY {k}') for k in ('outcome','review_status')}
        bands=self._groups(c,'SELECT risk_band AS label,COUNT(*) AS n FROM sprint08_watch_scenarios GROUP BY risk_band')
        trades=self._trade_rows(c)
        # Only a single most recent World row in each exact flow/classification;
        # do not combine classifications, directions, years, or non-World rows.
        latest_world={}
        for t in trades:
            if t['scope']=='world':
                k=(t['classificationCode'],t['flowCode'])
                if k not in latest_world: latest_world[k]=t
        # Separate exact annual series; bounded to 24 classification/flow pairs
        # and the 12 most recent observed periods. Never aggregate or invent gaps.
        series_groups={}
        for row in trades:
            if row['scope']!='world': continue
            key=(row['classificationCode'],row['flowCode'])
            series_groups.setdefault(key,[]).append(row)
        ordered_keys=sorted(series_groups)
        annual_world_series=[]
        for classification,flow in ordered_keys[:24]:
            rows=series_groups[(classification,flow)][:12]
            annual_world_series.append(dict(classification=classification,flow=flow,points=[
                {k:r[k] for k in ('period','value_usd','weight_kg','isReported','batch_id','sha256','locator')}
                for r in reversed(rows)]))
        world=list(latest_world.values())
        return dict(generated_at=now(),notice=NOTICE,operational_price_comparison_enabled=False,
          ingestion=dict(data_class=self.source_class,batches=sum(statuses.values()),statuses=statuses,by_source_status=source_counts,notice='Batch and source-row counts include historical staged/rejected/failed states; not verified medicine counts.'),
          catalogue=dict(data_class=self.source_class,active_snapshots=snap['n'],rows_across_snapshots=snap['rows'],latest=self._catalogue(c,latest['id']) if latest else None,notice='Source rows across active snapshots can repeat; latest indexed snapshot quality is separately shown.'),
          reconciliation=dict(data_class=self.source_class,active_runs=rec['n'],latest=self._reconcile(c,recent['id']) if recent else None,notice='Exact candidate or research link confirmation is not canonical identity verification.'),
          trade=dict(data_class=self.source_class,count=len(trades),world_count=sum(t['scope']=='world' for t in trades),non_world_count=sum(t['scope']=='non_world' for t in trades),latest_world=world,annual_world_series=annual_world_series,series_truncated=(len(ordered_keys)>24 or any(len(v)>12 for v in series_groups.values())),notice=self.trade_notice),
          guard=dict(data_class=SYNTHETIC,count=sum(guard['outcome'].values()),groups=guard,notice=GUARD_NOTICE),
          scenarios=dict(data_class=SYNTHETIC,count=sum(bands.values()),bands=bands,notice=SCENARIO_NOTICE))
    def overview(self):
        with self.consistent() as c:return self._overview(c)
    def options(self):
        with self.consistent() as c:
            snaps=self._all(c,'SELECT b.id,b.filename,b.sha256,s.indexed_at '+CAT+' ORDER BY s.indexed_at DESC,b.id LIMIT 100')
            runs=self._all(c,'SELECT r.id,r.created_at,m.filename AS mpa_filename,s.filename AS state_filename '+RUNS+' ORDER BY r.created_at DESC,r.id LIMIT 100')
            t=self._trade_rows(c)
            # Exact reviewed row dimensions, not a cartesian product.
            scopes=sorted({(x['period'],x['classificationCode'],x['flowCode'],x['scope']) for x in t},reverse=True)
            return dict(catalogue=snaps,reconciliation=runs,trade=[dict(period=int(y),classification=k,flow=f,scope=s) for y,k,f,s in scopes][:1000],
                notice='Selectors show up to 100 most recent active snapshots/runs and 1,000 reviewed trade combinations. Exact additional IDs/scopes may be submitted via API.')
    def _metric(self,section,metric,value,klass,source_evidence=None,**extra):
        return dict(section=section,metric=metric,value=value,data_class=klass,source_evidence=source_evidence or [],**extra)
    def _overview_rows(self,o):
        rows=[]
        def add(section,metrics,klass,src=None):
            for f,v in metrics.items():rows.append(self._metric(section,f,v,klass,src))
        add('ingestion',{'batches':o['ingestion']['batches'],**o['ingestion']['statuses']},self.source_class)
        for ing in o['ingestion']['by_source_status']:
            rows.append(self._metric('ingestion','source_batch_count',ing['batches'],self.source_class,source_id=ing['source_id'],status=ing['status'],source_row_count=ing['row_count']))
        ca=o['catalogue'];re=o['reconciliation'];tr=o['trade'];g=o['guard'];s=o['scenarios']
        add('catalogue',{'active_snapshots':ca['active_snapshots'],'rows_across_snapshots':ca['rows_across_snapshots']},self.source_class)
        if ca['latest']:add('latest_catalogue',ca['latest']['counts'],self.source_class,[ca['latest']['source']])
        add('reconciliation',{'active_runs':re['active_runs']},self.source_class)
        if re['latest']:
            for k,v in re['latest']['groups'].items():add('latest_reconciliation_'+k,v,self.source_class,re['latest']['sources'])
        add('trade',{'reviewed_rows':tr['count'],'world_rows':tr['world_count'],'non_world_rows':tr['non_world_count']},self.source_class)
        for t in tr['latest_world']:
            for k in ('value_usd','weight_kg'):
                rows.append(self._metric('latest_world_trade',k,t[k],self.source_class,[self._trade_source(t)],period=t['period'],flow=t['flowCode'],classification=t['classificationCode'],partner_code=t['partnerCode'],unit='USD' if k=='value_usd' else 'kg',isReported=t['isReported'],isAggregate=t['isAggregate'],isNetWgtEstimated=t['isNetWgtEstimated']))
        add('synthetic_guard',{'observations':g['count'],**g['groups']['outcome']},SYNTHETIC)
        add('synthetic_guard_review',g['groups']['review_status'],SYNTHETIC)
        add('synthetic_scenarios',{'scenarios':s['count'],**s['bands']},SYNTHETIC)
        return rows
    def _trade_source(self,t):
        return {k:t[k] for k in ('batch_id','ordinal','filename','locator','source_url','source_date','uploaded_at','sha256','review_status','data_class')}
    def _bounded(self,c,sql,args=()):
        rows=self._all(c,sql+' LIMIT '+str(MAX_REPORT_ROWS+1),args)
        if not rows:raise Conflict('No eligible rows for selected report scope')
        if len(rows)>MAX_REPORT_ROWS:raise Conflict('Report exceeds 5,000 rows; narrow report scope')
        return rows
    def _build(self,c,kind,scope):
        sources=[];deps={};rows=[];extra={};klass=self.source_class
        method='Source rows and review statuses; counts are not verified entities.'
        limits=[NOTICE]
        def depend(src):
            deps[src['id']]=src['status']
            if src['id'] not in {x['id'] for x in sources}:sources.append(src)
        if kind=='overview':
            klass=MIXED;o=self._overview(c);rows=self._overview_rows(o);extra={'overview':o}
            method='Separate evidence-layer counts; latest active snapshot/run and latest World record per classification/flow. No combined risk score.'
            if o['catalogue']['latest']:depend(o['catalogue']['latest']['source'])
            if o['reconciliation']['latest']:
                for s in o['reconciliation']['latest']['sources']:depend(s)
            for t in o['trade']['latest_world']:depend(self._source(c,t['batch_id']))
        elif kind=='catalogue':
            d=self._catalogue(c,scope['batch_id']);depend(d['source']);extra={'catalogue':d}
            rows=[self._metric('catalogue',k,v,self.source_class,[d['source']]) for k,v in d['counts'].items()]
            rows += [self._metric('review_status',k,v,self.source_class,[d['source']]) for k,v in d['review_status'].items()]
            rows += [self._metric('reference_currency',k or 'unknown',v,self.source_class,[d['source']]) for k,v in d['reference_currencies'].items()]
            rows.append(self._metric('audit','review_event_count',d['review_events'],self.source_class,[d['source']]))
            method='Single active MPA snapshot quality summary. Currency labels counted, not added. No bulk medicine/price export.'
        elif kind=='reconciliation':
            d=self._reconcile(c,scope['run_id']);extra={'reconciliation':d}
            for s in d['sources']:depend(s)
            for k,group in d['groups'].items():
                rows += [self._metric(k,label,value,self.source_class,d['sources'],rule_version=d['run']['rule_version']) for label,value in group.items()]
            rows.append(self._metric('audit','review_event_count',d['review_events'],self.source_class,d['sources'],rule_version=d['run']['rule_version']))
            method='Single active source comparison run, counts by status and review decisions. No verified identity.'
        elif kind=='trade':
            match=[t for t in self._trade_rows(c) if t['period']==str(scope['period']) and t['classificationCode']==scope['classification'] and t['flowCode']==scope['flow'] and t['scope']==scope['scope'] and ('partner_code' not in scope or t['partnerCode']==scope['partner_code'])]
            if not match:raise Conflict('No reviewed aggregate trade rows for selected exact scope')
            if len(match)>MAX_REPORT_ROWS:raise Conflict('Report exceeds 5,000 rows; narrow by partner code')
            for t in match:
                if t['batch_id'] not in deps:depend(self._source(c,t['batch_id']))
                rows.append(dict(t,source_evidence=[self._trade_source(t)]))
            method='Individual annual HS 3004 reviewed source records in one classification/flow/year/partner scope. No sum, conversion or extrapolation.'
            limits.append(self.trade_notice)
        elif kind=='guard':
            klass=SYNTHETIC;cond=' WHERE outcome=?' if scope.get('outcome') else '';args=[scope['outcome']] if cond else []
            found=self._bounded(c,'SELECT * FROM sprint07_guard_observations'+cond+' ORDER BY created_at,id',args)
            # Only status/actor/timestamp audit metadata, not free-text reviewer notes.
            ids={r['id'] for r in found}
            where=' WHERE o.outcome=?' if cond else ''
            events=self._all(c,'SELECT e.observation_id,e.previous_status,e.new_status,e.actor,e.occurred_at FROM sprint07_guard_events e JOIN sprint07_guard_observations o ON o.id=e.observation_id'+where+' ORDER BY e.occurred_at,e.id LIMIT '+str(MAX_AUDIT_EVENTS+1),args)
            if len(events)>MAX_AUDIT_EVENTS:raise Conflict('Report audit event limit exceeded; narrow outcome scope')
            grouped={}
            for e in events:
                if e['observation_id'] in ids:grouped.setdefault(e['observation_id'],[]).append(e)
            for r in found:
                obs=json.loads(r['input_json']);ev=json.loads(r['evaluation_json'])
                rows.append(dict(id=r['id'],data_class=SYNTHETIC,created_at=r['created_at'],actor=r['actor'],input_sha256=r['payload_sha256'],
                    outcome=r['outcome'],review_status=r['review_status'],input=obs,reference_snapshot=ev['reference_snapshot'],rule_version=ev['rule_version'],
                    fixture_version=ev['fixture_version'],fixture_sha256=ev['fixture_sha256'],match_status=ev['match_status'],checks=ev['checks'],
                    formula=ev['formula'],variance_amount=ev['variance_amount'],variance_pct=ev['variance_pct'],price_comparison_performed=ev['price_comparison_performed'],
                    severity=ev['severity'],audit_events=grouped.get(r['id'],[])))
            method='Stored synthetic guard inputs, eligibility checks, original fixture snapshot and Decimal formula, status history excluding reviewer free text.'
            limits.append(GUARD_NOTICE)
        elif kind=='scenario':
            klass=SYNTHETIC;cond=' WHERE risk_band=?' if scope.get('risk_band') else '';args=[scope['risk_band']] if cond else []
            found=self._bounded(c,'SELECT * FROM sprint08_watch_scenarios'+cond+' ORDER BY created_at,id',args)
            for r in found:rows.append(dict(id=r['id'],data_class=SYNTHETIC,created_at=r['created_at'],actor=r['actor'],input_sha256=r['payload_sha256'],risk_band=r['risk_band'],input=json.loads(r['input_json']),result=json.loads(r['result_json'])))
            method='Stored synthetic constant-demand scenarios, input hashes, formula and assumptions. No trade-derived inventory.'
            limits.append(SCENARIO_NOTICE)
        else:raise Conflict('Unsupported report kind')
        if not rows:raise Conflict('No eligible report data')
        if len(rows)>MAX_REPORT_ROWS:raise Conflict('Report exceeds 5,000 rows')
        payload=dict(version=REPORT_VERSION,kind=kind,data_class=klass,scope=scope,methodology=method,limitations=limits,sources=sources,rows=rows,**extra)
        return payload,deps
    def _eligible(self,c,deps):
        for bid,status in deps.items():
            b=self._source(c,bid)
            allowed=('promoted',) if b['source_id']=='un-comtrade' else ('validated','approved')
            if b['status'] not in allowed:raise Conflict('A report dependency is no longer eligible; prepare a new report from active sources')
    def _meta(self,r):
        return {k:r[k] for k in ('id','kind','data_class','payload_sha256','row_count','actor','created_at')}
    def _report(self,c,rid,with_payload=True):
        r=self.query(c,'SELECT * FROM sprint09_reports WHERE id=?',(rid,)).fetchone()
        if r is None:raise Missing('Report not found')
        self._eligible(c,json.loads(r['dependencies_json']))
        payload=json.loads(r['payload_json'])
        if digest(payload)!=r['payload_sha256']:raise Conflict('Stored report integrity check failed')
        return dict(self._meta(r),payload=payload)
    def create_report(self,request_id,kind,scope,actor):
        sha=digest(dict(kind=kind,scope=scope))
        with self.consistent(write=True) as c:
            old=self.query(c,'SELECT * FROM sprint09_reports WHERE request_key=?',(request_id,)).fetchone()
            if old:
                if sha!=old['request_sha256']:raise Conflict('Report request key used for different scope')
                return dict(self._report(c,old['id']),duplicate=True)
            payload,deps=self._build(c,kind,scope)
            if self.demo:
                payload['limitations'].insert(0,'DEMO ONLY. All records, including trade and registry examples, are invented.')
                payload['data_class']=SYNTHETIC
            encoded=canonical_json(payload)
            if len(encoded.encode('utf-8'))>MAX_REPORT_BYTES:raise Conflict('Report exceeds 8 MiB; narrow scope')
            rid=uid()
            inserted=self.query(c,'INSERT INTO sprint09_reports VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(request_key) DO NOTHING',
                   (rid,request_id,sha,kind,payload['data_class'],encoded,digest(payload),canonical_json(deps),len(payload['rows']),now(),actor))
            if inserted.rowcount!=1:raise Conflict('Concurrent report request; reload history')
            return dict(self._report(c,rid),duplicate=False)
    def reports(self,limit,offset):
        with self.consistent() as c:
            n=self._one(c,'SELECT COUNT(*) AS n FROM sprint09_reports')['n']
            rows=self._all(c,'SELECT id,kind,data_class,payload_sha256,row_count,actor,created_at FROM sprint09_reports ORDER BY created_at DESC,id LIMIT ? OFFSET ?',(limit,offset))
            return dict(count=n,items=rows,notice='Historical report metadata only. Source eligibility and integrity rechecked for detail and download.')
    def report(self,rid):
        with self.consistent() as c:return self._report(c,rid)
