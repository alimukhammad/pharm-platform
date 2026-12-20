"""Short-lived, single-worker demo databases. No connection to the private store."""
import asyncio
import secrets
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from .demo_data import template, trade_example
from .staging_api import get_store

router = APIRouter(prefix='/api/v1/demo', tags=['Temporary demo'])
LIFETIME = 30 * 60
MAX_SESSIONS = 24


@dataclass
class Session:
    folder: TemporaryDirectory
    started: float
    active: int = 0
    closed: bool = False
    timer: asyncio.TimerHandle | None = None

    @property
    def path(self):
        return Path(self.folder.name) / 'workspace.db'

    @property
    def url(self):
        return 'sqlite:///' + str(self.path)

    def release(self):
        self.active -= 1
        if self.closed and not self.active:
            self.folder.cleanup()


# Only the ASGI event loop mutates these. DB work runs in FastAPI's thread pool.
sessions: dict[str, Session] = {}


def close(key):
    demo = sessions.pop(key, None)
    if demo:
        demo.closed = True
        if demo.timer:
            demo.timer.cancel()
        if not demo.active:
            demo.folder.cleanup()


def acquire(key):
    demo = sessions.get(key)
    if demo and monotonic() - demo.started >= LIFETIME:
        close(key)
        return None
    if demo:
        demo.active += 1
    return demo


@router.post('/sessions')
async def start(request: Request):
    if request.headers.get('content-type','').split(';')[0].strip().lower() != 'application/json':
        raise HTTPException(415, 'Expected JSON')
    if len(sessions) >= MAX_SESSIONS:
        raise HTTPException(429, 'All demo workspaces are in use. Try again later.')
    seed = await run_in_threadpool(template)
    if len(sessions) >= MAX_SESSIONS:
        raise HTTPException(429, 'All demo workspaces are in use. Try again later.')
    key = 'demo.' + secrets.token_urlsafe(32)
    demo = Session(TemporaryDirectory(prefix='pharma-demo-'), monotonic())
    demo.path.write_bytes(seed)
    sessions[key] = demo
    demo.timer = asyncio.get_running_loop().call_later(LIFETIME, close, key)
    return {'session': key, 'expires_in': LIFETIME}


@router.post('/end')
async def end(request: Request):
    if not hasattr(request.state, 'demo'):
        raise HTTPException(403, 'Demo session required')
    close(request.headers['authorization'][7:])
    return {'ended': True}


@router.post('/sample')
def sample(request: Request, store=Depends(get_store)):
    if not hasattr(request.state, 'demo'):
        raise HTTPException(403, 'Demo session required')
    return store.upload('un-comtrade', 'SYNTHETIC-practice-2020.json', trade_example([2020]), 'Demo')
