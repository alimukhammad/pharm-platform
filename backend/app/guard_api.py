from .column_filters import parse_columns, GUARD
from datetime import date
from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,Query
from pydantic import BaseModel,ConfigDict,Field,StrictBool,StrictInt,field_validator
from .staging_api import principal,require,apply,get_store
from .guard_store import GuardStore
from .security import without_notes
from .guard_demo import REFERENCES,FIXTURE_VERSION,RULE,NOTICE,digest,positive

router=APIRouter(prefix='/api/v1/guard/demo',tags=['PharmaGuard synthetic workflow'])
Outcome=Literal['review_candidate','no_exceedance','blocked']
Status=Literal['not_applicable','needs_verification','assigned','dismissed','resolved']
ReviewStatus=Literal['needs_verification','assigned','dismissed','resolved']

def get_guard(store=Depends(get_store)): return GuardStore(store.url,demo=store.demo)

class Observation(BaseModel):
    model_config=ConfigDict(extra='forbid')
    request_id:UUID
    is_synthetic:StrictBool
    package_id:str=Field(pattern=r'^DEMO-PACK-[A-Z0-9-]+$',max_length=60)
    pharm_id:str=Field(pattern=r'^DEMO-PHARM-[A-Z0-9-]+$',max_length=60)
    pack_quantity:StrictInt=Field(ge=1,le=10000)
    observed_price:str=Field(pattern=r'^\d{1,12}(\.\d{1,2})?$',max_length=15)
    currency:Literal['UZS','USD','EUR','RUB']
    price_basis:Literal['retail_per_pack','retail_per_unit','wholesale_per_pack']
    vat_included:StrictBool
    observed_on:date
    region:Literal['Demo region A','Demo region B','Demo region C']
    @field_validator('is_synthetic')
    @classmethod
    def synthetic_only(cls,v):
        if v is not True: raise ValueError('Synthetic-only workflow')
        return v
    @field_validator('observed_price')
    @classmethod
    def price(cls,v):
        n=positive(v)
        if n is None: raise ValueError('Positive finite synthetic price required')
        return format(n,'.2f')

class Review(BaseModel):
    model_config=ConfigDict(extra='forbid')
    status:ReviewStatus
    expected_status:ReviewStatus
    note:str=Field(min_length=10,max_length=1000)
    acknowledge:StrictBool

@router.get('/references')
def references(role=Depends(principal)):
    return dict(items=REFERENCES,fixture_version=FIXTURE_VERSION,fixture_sha256=digest(REFERENCES),rule_version=RULE,role=role,notice=NOTICE)
@router.get('/summary')
def summary(role=Depends(principal),store=Depends(get_guard)): return dict(apply(store.summary),role=role)
@router.post('/seed')
def seed(role=Depends(principal),store=Depends(get_guard)):
    require(role,('DataAdmin',))
    return apply(store.seed,role)
@router.post('/observations')
def create(body:Observation,role=Depends(principal),store=Depends(get_guard)):
    require(role,('DataAdmin','Analyst','Demo'))
    obs=body.model_dump(mode='json',exclude={'request_id'})
    return apply(store.create,str(body.request_id),obs,role)
@router.get('/observations')
def observations(outcome:Outcome|None=None,review_status:Status|None=None,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),columns:str|None=Query(None,max_length=3000),role=Depends(principal),store=Depends(get_guard)):
    return apply(store.list,outcome,review_status,limit,offset,parse_columns(columns,GUARD))
@router.get('/observations/{oid}')
def detail(oid:str,role=Depends(principal),store=Depends(get_guard)):
    data=apply(store.detail,oid)
    return without_notes(data,'events') if role in ('ExecutiveViewer','Analyst') else data
@router.post('/observations/{oid}/review')
def review(oid:str,body:Review,role=Depends(principal),store=Depends(get_guard)):
    require(role,('Reviewer','Demo'))
    return apply(store.review,oid,role,body.status,body.expected_status,body.note,body.acknowledge)
