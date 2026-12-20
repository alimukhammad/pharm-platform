from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,Query,Response
from pydantic import BaseModel,ConfigDict,Field,model_validator
from .staging_api import principal,apply,get_store
from .executive_store import ExecutiveStore
from .executive import export_csv
from .guard_demo import canonical_json
router=APIRouter(prefix='/api/v1/executive',tags=['Executive dashboard and reports'])
Kind=Literal['overview','catalogue','reconciliation','guard','trade','scenario']
def get_executive(store=Depends(get_store)):return ExecutiveStore(store.url,demo=store.demo)
class ReportRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    request_id:UUID
    kind:Kind
    batch_id:str|None=Field(default=None,min_length=1,max_length=100)
    run_id:str|None=Field(default=None,min_length=1,max_length=100)
    period:int|None=Field(default=None,ge=2000,le=2099)
    classification:str|None=Field(default=None,min_length=1,max_length=32)
    flow:Literal['M','X']|None=None
    scope:Literal['world','non_world']|None=None
    partner_code:int|None=Field(default=None,ge=0)
    outcome:Literal['review_candidate','no_exceedance','blocked']|None=None
    risk_band:Literal['low','moderate','high']|None=None
    @model_validator(mode='after')
    def scope_check(self):
        fields=set(self.model_dump(exclude={'request_id','kind'},exclude_none=True))
        allowed={'overview':set(),'catalogue':{'batch_id'},'reconciliation':{'run_id'},'trade':{'period','classification','flow','scope','partner_code'},'guard':{'outcome'},'scenario':{'risk_band'}}[self.kind]
        required={'catalogue':{'batch_id'},'reconciliation':{'run_id'},'trade':{'period','classification','flow','scope'}}.get(self.kind,set())
        if not required<=fields or not fields<=allowed:raise ValueError('Invalid or missing report scope fields')
        if self.kind=='trade' and self.partner_code is not None and ((self.scope=='world' and self.partner_code!=0) or (self.scope=='non_world' and self.partner_code==0)):raise ValueError('Partner code conflicts with exact scope')
        return self
@router.get('/overview')
def overview(role=Depends(principal),store=Depends(get_executive)):return dict(apply(store.overview),role=role)
@router.get('/report-options')
def options(role=Depends(principal),store=Depends(get_executive)):return apply(store.options)
@router.post('/reports')
def create(body:ReportRequest,role=Depends(principal),store=Depends(get_executive)):
    scope=body.model_dump(mode='json',exclude={'request_id','kind'},exclude_none=True)
    return apply(store.create_report,str(body.request_id),body.kind,scope,role)
@router.get('/reports')
def reports(limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),role=Depends(principal),store=Depends(get_executive)):
    return apply(store.reports,limit,offset)
@router.get('/reports/{rid}')
def report(rid:str,role=Depends(principal),store=Depends(get_executive)):return apply(store.report,rid)
@router.get('/reports/{rid}/download')
def download(rid:str,format:Literal['json','csv']='json',role=Depends(principal),store=Depends(get_executive)):
    report=apply(store.report,rid)
    content=canonical_json(report) if format=='json' else '\ufeff'+export_csv(report)
    media='application/json' if format=='json' else 'text/csv; charset=utf-8'
    return Response(content,media_type=media,headers={'Content-Disposition':f'attachment; filename="pharma-{report["kind"]}-{report["id"]}.{format}"','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
