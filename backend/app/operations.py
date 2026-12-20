"""Bounded process-local counters, no caller data, paths, or credentials."""
from collections import Counter
from threading import Lock
from time import monotonic
from fastapi import APIRouter, Depends, HTTPException, Request
from .staging_api import principal, require, get_store
from .connectors import source_health

started=monotonic()
lock=Lock()
counts=Counter()
latency=Counter()
class OperationalMetrics:
    def __init__(self,app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http': return await self.app(scope,receive,send)
        began=monotonic(); status=500
        async def observe(message):
            nonlocal status
            if message['type']=='http.response.start': status=message['status']
            await send(message)
        try: await self.app(scope,receive,observe)
        finally:
            duration=monotonic()-began
            with lock:
                counts[str(status//100)+'xx']+=1
                latency['under_100ms' if duration<.1 else 'under_1s' if duration<1 else 'at_least_1s']+=1

def process_metrics():
    with lock:
        return {'uptime_seconds':int(monotonic()-started),'http_status_groups':dict(counts),'latency_buckets':dict(latency),
                'scope':'single_process_since_restart'}
router=APIRouter(prefix='/api/v1/operations',tags=['Operations'])
@router.get('/status')
def status(request: Request, role=Depends(principal),store=Depends(get_store)):
    require(role,('DataAdmin','Demo'))
    try:
        schema=store.readiness()
        if not schema['current']: raise ValueError('Pending migration')
        if role=='Demo':
            return {'status':'ready','schema':schema,'connectors':source_health(store),
                    'session_seconds':int(monotonic()-request.state.demo.started)}
        return {'status':'ready','schema':schema,'process':process_metrics(),'connectors':source_health(store),
                'notice':'No source cadence verified; received timestamp is not publication freshness. Metrics reset on restart.'}
    except Exception:
        raise HTTPException(503,'Database or schema not ready')
