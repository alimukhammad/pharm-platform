"""Role-token protected development ingestion endpoints (not production SSO)."""
import hmac
import os
from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile, Request
from pydantic import BaseModel, Field
from .staging_adapters import SOURCES
from .staging_store import Store, Conflict, Missing
from .security import authenticate, public_demo, safe_filename, without_notes, UPLOAD_LIMIT
from .schema_manager import SchemaError

router=APIRouter(prefix='/api/v1/ingestion',tags=['Persistent ingestion'])

def principal(request: Request, authorization: str=Header(default='')):
    if hasattr(request.state,'demo'): return 'Demo'
    role=authenticate(authorization)
    if not role:raise HTTPException(401,'Configure a unique role token and provide it using Bearer authorization',headers={'WWW-Authenticate':'Bearer'})
    return role

def get_store(request: Request):
    if hasattr(request.state,'demo'):
        return Store(request.state.demo.url,demo=True)
    if public_demo():
        raise HTTPException(401,'Start a demo session')
    url=os.getenv('DATABASE_URL','')
    try: return Store(url)
    except ValueError as e: raise HTTPException(503,str(e))

def require(role,allowed):
    if role not in allowed: raise HTTPException(403,'Role not permitted')

def apply(fn,*args):
    try: return fn(*args)
    except Missing as e: raise HTTPException(404,str(e))
    except Conflict as e: raise HTTPException(409,str(e))
    except SchemaError: raise HTTPException(503,'Database schema is not ready; contact the administrator')

class Decision(BaseModel):
    note: str=Field(default='',max_length=1000)
    acknowledge: bool=False

@router.post('/batches')
def upload(source_id: str=Form(...),file: UploadFile=File(...),source_date: date|None=Form(None),authorized_use: bool=Form(False),role=Depends(principal),store=Depends(get_store)):
    require(role,('DataAdmin',))
    if source_id not in SOURCES: raise HTTPException(400,'Unsupported source')
    if not authorized_use: raise HTTPException(422,'Confirm you are permitted to upload and process this file; no patient data')
    content=file.file.read(UPLOAD_LIMIT+1)
    if len(content)>UPLOAD_LIMIT: raise HTTPException(413,'File exceeds 25 MB')
    if not content: raise HTTPException(422,'Empty upload')
    return apply(store.upload,source_id,safe_filename(file.filename or 'upload'),content,role,source_date.isoformat() if source_date else None)

@router.get('/batches')
def batches(limit: int=Query(50,ge=1,le=200),offset: int=Query(0,ge=0),role=Depends(principal),store=Depends(get_store)):
    return {'items':apply(store.list,limit,offset),'role':role}

@router.get('/batches/{bid}')
def detail(bid: str,role=Depends(principal),store=Depends(get_store)):
    data=apply(store.detail,bid)
    return without_notes(data,'audit') if role in ('ExecutiveViewer','Analyst') else data

@router.get('/batches/{bid}/records')
def records(bid: str,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),issues_only:bool=False,role=Depends(principal),store=Depends(get_store)):
    require(role,('DataAdmin','Reviewer','Demo'))
    return apply(store.records,bid,limit,offset,issues_only)

@router.get('/batches/{bid}/issues')
def issues(bid: str,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),role=Depends(principal),store=Depends(get_store)):
    require(role,('DataAdmin','Reviewer','Demo'))
    return apply(store.records,bid,limit,offset,True)

@router.post('/batches/{bid}/{action}')
def transition(bid: str,action: Literal['validate','approve','reject','promote'],decision: Decision,role=Depends(principal),store=Depends(get_store)):
    require(role,('DataAdmin','Demo') if action=='validate' else ('Reviewer','Demo'))
    if action=='reject' and len(decision.note.strip())<3: raise HTTPException(422,'Rejection reason required')
    return apply(store.transition,bid,action,role,decision.note,decision.acknowledge)

@router.get('/promoted/trade')
def trade(limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),role=Depends(principal),store=Depends(get_store)):
    return {'items':apply(store.trade,limit,offset),'notice':'Reviewed aggregate trade only; not medicine inventory or independently verified feed.'}
