"""Persistent isolated synthetic price demo. Government and canonical tables never read or written here."""
import json
from .column_filters import filtered_page,guard_cells
from .staging_store import Store,Conflict,Missing,now,uid
from .guard_demo import RULE,NOTICE,REFERENCES,FIXTURE_VERSION,digest,canonical_json,evaluate,seed_observations

REVIEW_TRANSITIONS={
    'needs_verification':{'assigned','dismissed'},
    'assigned':{'needs_verification','resolved','dismissed'},
    'dismissed':{'needs_verification'},
    'resolved':{'needs_verification'},
}
class GuardStore(Store):
    def _serialize(self,r):
        d=dict(r)
        d['observation']=json.loads(d.pop('input_json'))
        d['evaluation']=json.loads(d.pop('evaluation_json'))
        d['notice']=NOTICE
        return d
    def _row(self,c,oid,lock=False):
        r=self.query(c,'SELECT * FROM sprint07_guard_observations WHERE id=?'+(' FOR UPDATE' if lock and not self.sqlite else ''),(oid,)).fetchone()
        if r is None: raise Missing('Synthetic observation not found')
        return self._serialize(r)
    def _insert(self,c,request_key,obs,actor):
        sha=digest(obs);existing=self.query(c,'SELECT * FROM sprint07_guard_observations WHERE request_key=?',(request_key,)).fetchone()
        if existing:
            if existing['payload_sha256']!=sha: raise Conflict('Idempotency key was used for different observation input')
            return dict(self._serialize(existing),duplicate=True)
        ev=evaluate(obs);oid=uid();stamp=now()
        status='needs_verification' if ev['outcome']=='review_candidate' else 'not_applicable'
        # ON CONFLICT closes the concurrent idempotency race without rolling back a losing write.
        inserted=self.query(c,'INSERT INTO sprint07_guard_observations VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(request_key) DO NOTHING',
          (oid,request_key,sha,canonical_json(obs),canonical_json(ev),ev['outcome'],status,actor,stamp,'synthetic'))
        if inserted.rowcount!=1:
            existing=self.query(c,'SELECT * FROM sprint07_guard_observations WHERE request_key=?',(request_key,)).fetchone()
            if existing is None or existing['payload_sha256']!=sha: raise Conflict('Idempotency key was used for different observation input')
            return dict(self._serialize(existing),duplicate=True)
        self.query(c,'INSERT INTO sprint07_guard_events VALUES(?,?,?,?,?,?,?)',(uid(),oid,'created',status,actor,'Synthetic observation evaluated using '+RULE,stamp))
        return dict(self._row(c,oid),duplicate=False)
    def create(self,request_key,obs,actor):
        with self.transaction(write=True) as c: return self._insert(c,'manual:'+request_key,obs,actor)
    def seed(self,actor):
        with self.transaction(write=True) as c:
            rows=[self._insert(c,'seed:'+FIXTURE_VERSION+':'+RULE+':'+k,o,actor) for k,o in seed_observations()]
            return dict(created=sum(not r['duplicate'] for r in rows),existing=sum(r['duplicate'] for r in rows),notice=NOTICE)
    def list(self,outcome,review,limit,offset,columns=None):
        with self.transaction() as c:
            wh=[];args=[]
            if outcome: wh.append('outcome=?');args.append(outcome)
            if review: wh.append('review_status=?');args.append(review)
            where=' WHERE '+' AND '.join(wh) if wh else ''
            if columns:
                sql='SELECT * FROM sprint07_guard_observations'+where+' ORDER BY created_at DESC,id'
                return filtered_page(c,self.sqlite,sql,args,self._serialize,guard_cells,columns,limit,offset,NOTICE)
            n=self.query(c,'SELECT COUNT(*) AS n FROM sprint07_guard_observations'+where,args).fetchone()['n']
            rows=self.query(c,'SELECT * FROM sprint07_guard_observations'+where+' ORDER BY created_at DESC,id LIMIT ? OFFSET ?',args+[limit,offset]).fetchall()
            return dict(count=n,items=[self._serialize(r) for r in rows],notice=NOTICE)
    def summary(self):
        with self.transaction() as c:
            groups={}
            for f in ('outcome','review_status'):
                groups[f]={r['label']:r['n'] for r in self.query(c,f'SELECT {f} AS label,COUNT(*) AS n FROM sprint07_guard_observations GROUP BY {f}').fetchall()}
            return dict(count=sum(groups['outcome'].values()),groups=groups,data_class='synthetic',notice=NOTICE)
    def detail(self,oid):
        with self.transaction() as c:
            d=self._row(c,oid)
            d['events']=[dict(r) for r in self.query(c,'SELECT previous_status,new_status,actor,note,occurred_at FROM sprint07_guard_events WHERE observation_id=? ORDER BY occurred_at,id',(oid,)).fetchall()]
            d['allowed_transitions']=sorted(REVIEW_TRANSITIONS.get(d['review_status'],set()))
            return d
    def review(self,oid,actor,status,expected,note,ack):
        with self.transaction(write=True) as c:
            d=self._row(c,oid,lock=True)
            if d['outcome']!='review_candidate': raise Conflict('Only synthetic exceedance candidates can enter review')
            if d['review_status']!=expected: raise Conflict('Review status changed; reload the observation')
            if not ack or len(note.strip())<10: raise Conflict('Acknowledge synthetic-only use and provide a meaningful note')
            if status not in REVIEW_TRANSITIONS.get(expected,set()): raise Conflict('Invalid review transition')
            self.query(c,'UPDATE sprint07_guard_observations SET review_status=? WHERE id=?',(status,oid))
            self.query(c,'INSERT INTO sprint07_guard_events VALUES(?,?,?,?,?,?,?)',(uid(),oid,expected,status,actor,note.strip(),now()))
            return self._row(c,oid)
