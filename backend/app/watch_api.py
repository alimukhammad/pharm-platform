from .column_filters import parse_columns, SCENARIOS, TRADE
from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,Query
from pydantic import BaseModel,ConfigDict,Field,StrictBool,StrictInt,field_validator
from .staging_api import principal,require,apply,get_store
from .watch_store import WatchStore
from .watch import decimals
router=APIRouter(prefix='/api/v1/watch',tags=['PharmaWatch reviewed trade and synthetic scenarios'])
Flow=Literal['M','X']
Risk=Literal['low','moderate','high']
def get_watch(store=Depends(get_store)): return WatchStore(store.url,demo=store.demo)
class Scenario(BaseModel):
    model_config=ConfigDict(extra='forbid')
    request_id:UUID
    is_synthetic:StrictBool
    product:Literal['Demo product A','Demo product B','Demo product C']
    region:Literal['Demo region A','Demo region B','Demo region C']
    available_units:StrictInt=Field(ge=0,le=1000000000)
    avg_daily_demand:str=Field(pattern=r'^\d{1,9}(\.\d{1,2})?$',max_length=12)
    lead_time_days:str=Field(pattern=r'^\d{1,4}(\.\d{1,2})?$',max_length=7)
    @field_validator('is_synthetic')
    @classmethod
    def synthetic(cls,v):
        if v is not True: raise ValueError('Synthetic scenario attestation required')
        return v
    @field_validator('avg_daily_demand')
    @classmethod
    def demand(cls,v):
        n=decimals(v)
        if n is None or n<=0: raise ValueError('Positive average daily demand required')
        return format(n,'.2f')
    @field_validator('lead_time_days')
    @classmethod
    def lead(cls,v):
        n=decimals(v)
        if n is None: raise ValueError('Nonnegative lead time required')
        return format(n,'.2f')
@router.get('/trade/dimensions')
def dimensions(role=Depends(principal),store=Depends(get_watch)): return dict(apply(store.trade_dimensions),role=role)
@router.get('/trade/records')
def records(period:int|None=Query(None,ge=2000,le=2099),classification:str|None=Query(None,min_length=1,max_length=32),flow:Flow|None=None,scope:Literal['world','non_world','all']='world',partner_code:int|None=Query(None,ge=0),limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),columns:str|None=Query(None,max_length=3000),role=Depends(principal),store=Depends(get_watch)):
    return apply(store.trade_list,period,classification,flow,scope,partner_code,limit,offset,parse_columns(columns,TRADE))
@router.get('/trade/compare')
def compare(classification:str=Query(...,min_length=1,max_length=32),flow:Flow=Query(...),partner_code:int=Query(...,ge=0),year_from:int=Query(...,ge=2000,le=2099),year_to:int=Query(...,ge=2000,le=2099),role=Depends(principal),store=Depends(get_watch)):
    return apply(store.trade_comparison,classification,flow,partner_code,year_from,year_to)
# Separate persistent routes to avoid ambiguity with the deprecated stateless /scenarios POST.
@router.get('/demo/summary')
def summary(role=Depends(principal),store=Depends(get_watch)): return dict(apply(store.scenario_summary),role=role)
@router.post('/demo/seed')
def seed(role=Depends(principal),store=Depends(get_watch)):
    require(role,('DataAdmin',))
    return apply(store.seed,role)
@router.get('/demo/scenarios')
def scenarios(risk_band:Risk|None=None,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),columns:str|None=Query(None,max_length=3000),role=Depends(principal),store=Depends(get_watch)):
    return apply(store.scenarios,risk_band,limit,offset,parse_columns(columns,SCENARIOS))
@router.post('/demo/scenarios')
def create(body:Scenario,role=Depends(principal),store=Depends(get_watch)):
    require(role,('DataAdmin','Analyst','Demo'))
    return apply(store.create,str(body.request_id),body.model_dump(mode='json',exclude={'request_id'}),role)
@router.get('/demo/scenarios/{oid}')
def detail(oid:str,role=Depends(principal),store=Depends(get_watch)): return apply(store.scenario_detail,oid)
