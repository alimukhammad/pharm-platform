from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from .staging_api import principal,require,apply,get_store
from .reconciliation_store import ReconciliationStore
from .security import without_notes
router=APIRouter(prefix='/api/v1/reconciliation',tags=['Research reconciliation'])
Status=Literal['exact_research_candidate','registration_only','ambiguous','conflicting_identifiers','incomplete_identity','invalid_source','unmatched']
Review=Literal['pending','research_link_confirmed','follow_up','rejected_link']
def get_reconciliation(store=Depends(get_store)): return ReconciliationStore(store.url,demo=store.demo)
class CreateRun(BaseModel):
    mpa_batch_id:str=Field(min_length=1,max_length=100)
    state_batch_id:str=Field(min_length=1,max_length=100)
class Decision(BaseModel):
    decision:Literal['research_link_confirmed','follow_up','rejected_link']
    note:str=Field(min_length=10,max_length=1000)
    acknowledge:bool=False
@router.get('/sources')
def sources(limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),role=Depends(principal),store=Depends(get_reconciliation)):
    return dict(apply(store.sources,limit,offset),role=role)
@router.get('/runs')
def runs(limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),role=Depends(principal),store=Depends(get_reconciliation)):
    return apply(store.runs,limit,offset)
@router.post('/runs')
def create(body:CreateRun,role=Depends(principal),store=Depends(get_reconciliation)):
    require(role,('DataAdmin','Demo'))
    return apply(store.create_run,body.mpa_batch_id,body.state_batch_id,role)
@router.get('/runs/{rid}')
def summary(rid:str,role=Depends(principal),store=Depends(get_reconciliation)):
    return apply(store.summary_run,rid)
@router.get('/runs/{rid}/results')
def results(rid:str,status:Status|None=None,review_status:Review|None=None,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),role=Depends(principal),store=Depends(get_reconciliation)):
    return apply(store.results,rid,status,review_status,limit,offset)
@router.get('/runs/{rid}/results/{ordinal}')
def detail(rid:str,ordinal:int,role=Depends(principal),store=Depends(get_reconciliation)):
    data=apply(store.result,rid,ordinal)
    return without_notes(data,'reviews') if role in ('ExecutiveViewer','Analyst') else data
@router.post('/runs/{rid}/results/{ordinal}/review')
def decision(rid:str,ordinal:int,body:Decision,role=Depends(principal),store=Depends(get_reconciliation)):
    require(role,('Reviewer','Demo'))
    return apply(store.decide,rid,ordinal,role,body.decision,body.note,body.acknowledge)
@router.get('/runs/{rid}/results/{ordinal}/price-readiness')
def readiness(rid:str,ordinal:int,observed_on:date,currency:Literal['UZS','USD','EUR','RUB'],package_id:str=Query(...,min_length=1,max_length=100),role=Depends(principal),store=Depends(get_reconciliation)):
    return apply(store.readiness,rid,ordinal,observed_on,currency,package_id)
