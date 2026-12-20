"""Research catalogue API: no canonical identity or price promotion actions."""
from typing import Literal
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from .staging_api import principal, require, apply, get_store
from .catalogue_store import CatalogueStore
from .security import without_notes

router=APIRouter(prefix='/api/v1/catalogue',tags=['Research catalogue'])

def get_catalogue(store=Depends(get_store)):
    return CatalogueStore(store.url,demo=store.demo)

class RowDecision(BaseModel):
    decision: Literal['follow_up','research_reviewed']
    note: str=Field(min_length=10,max_length=1000)
    acknowledge: bool=False

@router.get('/snapshots')
def snapshots(limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),role=Depends(principal),store=Depends(get_catalogue)):
    return {'items':apply(store.snapshots,limit,offset),'role':role}

@router.post('/snapshots/{bid}/index')
def index(bid:str,role=Depends(principal),store=Depends(get_catalogue)):
    require(role,('DataAdmin','Demo'))
    return apply(store.index,bid,role)

@router.get('/snapshots/{bid}/records')
def records(bid:str,q:str=Query('',max_length=200),package_id:str=Query('',max_length=100),pharm_id:str=Query('',max_length=100),currency:Literal['USD','UZS','EUR','RUB']|None=None,quality:Literal['missing_pharm_id','missing_package_id','identifier_conflict','missing_effective_date','errors']|None=None,review_status:Literal['pending','follow_up','research_reviewed']|None=None,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),role=Depends(principal),store=Depends(get_catalogue)):
    return apply(store.search,bid,q,package_id,pharm_id,currency,quality,review_status,limit,offset)

@router.get('/snapshots/{bid}/summary')
def summary(bid:str,role=Depends(principal),store=Depends(get_catalogue)):
    return apply(store.summary,bid)

@router.get('/snapshots/{bid}/records/{ordinal}')
def detail(bid:str,ordinal:int,role=Depends(principal),store=Depends(get_catalogue)):
    data=apply(store.detail_row,bid,ordinal)
    if role in ('ExecutiveViewer','Analyst'):
        data.pop('original',None)
        data.pop('normalized',None)
        without_notes(data,'reviews')
    return data

@router.get('/snapshots/{bid}/records/{ordinal}/history')
def history(bid:str,ordinal:int,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),role=Depends(principal),store=Depends(get_catalogue)):
    return apply(store.history,bid,ordinal,limit,offset)

@router.post('/snapshots/{bid}/records/{ordinal}/review')
def review(bid:str,ordinal:int,decision:RowDecision,role=Depends(principal),store=Depends(get_catalogue)):
    require(role,('Reviewer','Demo'))
    return apply(store.review,bid,ordinal,role,decision.decision,decision.note,decision.acknowledge)
