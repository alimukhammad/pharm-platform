"""Read-only reviewed-trade layer, isolated persistent synthetic scenario layer."""
import json
from .column_filters import filtered_page,matches,scenario_cells,trade_cells
from .staging_store import Store,Conflict,Missing,now,uid
from .guard_demo import canonical_json,digest
from .watch import DEMO_TRADE_NOTICE,TRADE_NOTICE,SCENARIO_NOTICE,TRADE_RULE,SCENARIO_RULE,SCENARIO_FIXTURE,scope_ok,compare_trade,scenario_result,seed_scenarios

class WatchStore(Store):
    @property
    def trade_notice(self):
        return DEMO_TRADE_NOTICE if self.demo else TRADE_NOTICE

    def _trade_rows(self,c):
        # Scope is intentionally bounded in the prototype; fail rather than silently truncate facts.
        rows=self.query(c,"""SELECT t.normalized_json,t.batch_id,t.ordinal,b.source_date,b.uploaded_at,b.sha256,b.source_url,
            b.filename,r.locator,r.raw_json FROM sprint04_trade t JOIN sprint04_batches b ON b.id=t.batch_id
            JOIN sprint04_records r ON r.batch_id=t.batch_id AND r.ordinal=t.ordinal
            WHERE b.status='promoted' AND b.source_id='un-comtrade' AND r.kind='aggregate_trade_observation'
            ORDER BY t.natural_key LIMIT 50001""").fetchall()
        if len(rows)>50000: raise Conflict('Reviewed aggregate analysis exceeds prototype limit of 50,000 rows; use a bounded warehouse query in a future release')
        result=[]
        for r in rows:
            n=json.loads(r['normalized_json'])
            if not scope_ok(n,demo=self.demo): raise Conflict('A promoted record has incompatible aggregate dimensions; review ingestion')
            raw=json.loads(r['raw_json'])
            d=dict(n,batch_id=r['batch_id'],ordinal=r['ordinal'],source_date=r['source_date'],uploaded_at=r['uploaded_at'],sha256=r['sha256'],
                   source_url=r['source_url'],filename=r['filename'],locator=r['locator'],partner_desc=raw.get('partnerDesc'),reporter_desc=raw.get('reporterDesc'),
                   cmd_desc=raw.get('cmdDesc'),review_status='reviewed_for_aggregate_analysis',
                   scope='world' if n['partnerCode']==0 else 'non_world')
            result.append(d)
        return sorted(result,key=lambda x:(x['period'],x['classificationCode'],x['flowCode'],x['partnerCode'],x['batch_id'],x['ordinal']),reverse=True)
    def trade_dimensions(self):
        with self.transaction() as c:
            rows=self._trade_rows(c)
            return dict(count=len(rows),world_count=sum(r['partnerCode']==0 for r in rows),non_world_count=sum(r['partnerCode']!=0 for r in rows),
            periods=sorted({r['period'] for r in rows},reverse=True),classifications=sorted({r['classificationCode'] for r in rows}),
            partner_codes=sorted({r['partnerCode'] for r in rows}),flows=sorted({r['flowCode'] for r in rows}),notice=self.trade_notice)
    def trade_list(self,period,classification,flow,scope,partner_code,limit,offset,columns=None):
        with self.transaction() as c:
            rows=self._trade_rows(c)
            filtered=[r for r in rows if (period is None or r['period']==str(period)) and (classification is None or r['classificationCode']==classification)
                and (flow is None or r['flowCode']==flow) and (scope=='all' or r['scope']==scope) and (partner_code is None or r['partnerCode']==partner_code)]
            if columns:
                filtered=[r for r in filtered if matches(columns,trade_cells(r))]
            return dict(count=len(filtered),items=filtered[offset:offset+limit],notice=self.trade_notice,aggregation='none')
    def trade_comparison(self,classification,flow,partner_code,year_from,year_to):
        with self.transaction() as c:
            return compare_trade(self._trade_rows(c),classification,flow,partner_code,year_from,year_to,demo=self.demo)
    def _serialize(self,r):
        d=dict(r);d['input']=json.loads(d.pop('input_json'));d['result']=json.loads(d.pop('result_json'));d['notice']=SCENARIO_NOTICE
        return d
    def _row(self,c,oid):
        r=self.query(c,'SELECT * FROM sprint08_watch_scenarios WHERE id=?',(oid,)).fetchone()
        if r is None: raise Missing('Synthetic scenario not found')
        return self._serialize(r)
    def _insert(self,c,request_key,obs,actor):
        sha=digest(obs)
        old=self.query(c,'SELECT * FROM sprint08_watch_scenarios WHERE request_key=?',(request_key,)).fetchone()
        if old:
            if old['payload_sha256']!=sha: raise Conflict('Idempotency key was used for different scenario input')
            return dict(self._serialize(old),duplicate=True)
        try: result=scenario_result(obs)
        except ValueError as exc: raise Conflict(str(exc))
        oid=uid()
        inserted=self.query(c,'INSERT INTO sprint08_watch_scenarios VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(request_key) DO NOTHING',
           (oid,request_key,sha,canonical_json(obs),canonical_json(result),result['risk_band'],now(),actor,'synthetic'))
        if inserted.rowcount!=1:
            old=self.query(c,'SELECT * FROM sprint08_watch_scenarios WHERE request_key=?',(request_key,)).fetchone()
            if old is None or old['payload_sha256']!=sha: raise Conflict('Idempotency key was used for different scenario input')
            return dict(self._serialize(old),duplicate=True)
        return dict(self._row(c,oid),duplicate=False)
    def create(self,request_id,obs,actor):
        with self.transaction(write=True) as c: return self._insert(c,'manual:'+request_id,obs,actor)
    def seed(self,actor):
        with self.transaction(write=True) as c:
            rows=[self._insert(c,'seed:'+SCENARIO_FIXTURE+':'+SCENARIO_RULE+':'+key,obs,actor) for key,obs in seed_scenarios()]
            return dict(created=sum(not r['duplicate'] for r in rows),existing=sum(r['duplicate'] for r in rows),notice=SCENARIO_NOTICE)
    def scenarios(self,risk,limit,offset,columns=None):
        with self.transaction() as c:
            where=' WHERE risk_band=?' if risk else '';args=[risk] if risk else []
            if columns:
                sql='SELECT * FROM sprint08_watch_scenarios'+where+' ORDER BY created_at DESC,id'
                return filtered_page(c,self.sqlite,sql,args,self._serialize,scenario_cells,columns,limit,offset,SCENARIO_NOTICE)
            count=self.query(c,'SELECT COUNT(*) AS n FROM sprint08_watch_scenarios'+where,args).fetchone()['n']
            rows=self.query(c,'SELECT * FROM sprint08_watch_scenarios'+where+' ORDER BY created_at DESC,id LIMIT ? OFFSET ?',args+[limit,offset]).fetchall()
            return dict(count=count,items=[self._serialize(r) for r in rows],notice=SCENARIO_NOTICE)
    def scenario_summary(self):
        with self.transaction() as c:
            bands={r['label']:r['n'] for r in self.query(c,'SELECT risk_band AS label,COUNT(*) AS n FROM sprint08_watch_scenarios GROUP BY risk_band').fetchall()}
            region = "json_extract(input_json,'$.region')" if self.sqlite else "input_json::jsonb->>'region'"
            high_by_region={r['region']:r['n'] for r in self.query(c,
                f"""SELECT {region} AS region, COUNT(*) AS n FROM sprint08_watch_scenarios
                    WHERE risk_band='high' GROUP BY 1 ORDER BY 1""").fetchall()}
            return dict(count=sum(bands.values()),bands=bands,high_by_region=high_by_region,data_class='synthetic',notice=SCENARIO_NOTICE)
    def scenario_detail(self,oid):
        with self.transaction() as c: return self._row(c,oid)
