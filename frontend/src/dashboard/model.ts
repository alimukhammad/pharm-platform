export type Groups = Record<string,number>;
export type TradePoint = {period:string;value_usd:string;weight_kg:string;isReported:boolean;batch_id?:string;sha256?:string};
export type Series = {classification:string;flow:string;points:TradePoint[]};
export type Overview = {
 generated_at:string;role?:string;notice:string;operational_price_comparison_enabled:boolean;
 ingestion:{batches:number;statuses:Groups;by_source_status:{source_id:string;status:string;batches:number;row_count:number}[]};
 catalogue:{active_snapshots:number;rows_across_snapshots:number;latest:null|{counts:Groups;reference_currencies:Groups;review_status:Groups}};
 reconciliation:{active_runs:number;latest:null|{groups:{match_status:Groups;review_status:Groups}}};
 trade:{count:number;world_count:number;non_world_count:number;latest_world:TradePoint[];annual_world_series?:Series[];series_truncated?:boolean};
 guard:{count:number;groups:{outcome:Groups;review_status:Groups}};
 scenarios:{count:number;bands:Groups};
};
/** Visually rich, deliberately fictional, client-only presentation dataset.
 * Never passed to the API, stored, exported or represented as downloaded source data. */
export const DEMO:Overview={
 generated_at:'illustrative-demo',notice:'Invented presentation data only.',operational_price_comparison_enabled:false,
 ingestion:{batches:26,statuses:{validated:10,approved:8,staged:5,failed:3},by_source_status:[
  {source_id:'mpa-reference-prices',status:'validated',batches:8,row_count:8400},
  {source_id:'mpa-reference-prices',status:'approved',batches:4,row_count:3100},
  {source_id:'state-register',status:'staged',batches:5,row_count:2800},
  {source_id:'state-register',status:'approved',batches:2,row_count:1350},
  {source_id:'un-comtrade',status:'validated',batches:2,row_count:5},
  {source_id:'un-comtrade',status:'approved',batches:2,row_count:5},
  {source_id:'un-comtrade',status:'failed',batches:3,row_count:0}]},
 catalogue:{active_snapshots:4,rows_across_snapshots:11500,latest:{counts:{rows:8400,missing_pharm_id:230,missing_package_id:54,missing_effective_date:1260,identifier_conflicts:94,error_rows:52},reference_currencies:{UZS:5400,USD:2300,EUR:700},review_status:{research_reviewed:4800,pending:3100,follow_up:500}}},
 reconciliation:{active_runs:2,latest:{groups:{match_status:{exact_research_candidate:5400,ambiguous:1200,unmatched:1800},review_status:{pending:3500,research_link_confirmed:4500,follow_up:400}}}},
 trade:{count:5,world_count:5,non_world_count:0,latest_world:[],annual_world_series:[{classification:'HS sample',flow:'M',points:[
  {period:'2021',value_usd:'820000000',weight_kg:'25000000',isReported:false},
  {period:'2022',value_usd:'950000000',weight_kg:'27000000',isReported:false},
  {period:'2023',value_usd:'890000000',weight_kg:'28000000',isReported:false},
  {period:'2024',value_usd:'1160000000',weight_kg:'31000000',isReported:false},
  {period:'2025',value_usd:'1380000000',weight_kg:'34000000',isReported:false}]}]},
 guard:{count:42,groups:{outcome:{review_candidate:14,no_exceedance:19,blocked:9},review_status:{needs_verification:14,assigned:6,dismissed:3,resolved:10,not_applicable:9}}},
 scenarios:{count:24,bands:{low:12,moderate:8,high:4}}
};
export const colors=['#8358dc','#6075c7','#af7ccf','#bd9be5','#8892be','#8ba2b2','#4c3b77'];
export const groupColors:Record<string,string>={validated:'#108e86',approved:'#8358dc',promoted:'#216c65',staged:'#e4a13b',failed:'#e36c78',rejected:'#8b91aa',low:'#108e86',moderate:'#e4a13b',high:'#e36c78',review_candidate:'#e4a13b',no_exceedance:'#108e86',blocked:'#8d91ae',exact_research_candidate:'#108e86',ambiguous:'#e4a13b',unmatched:'#8b91aa'};
export const displayLabel=(s:string)=>s.replace(/_/g,' ').replace(/^./,c=>c.toUpperCase());
export const number=(n:number)=>Number.isFinite(n)?n:0;
export const groupEntries=(g:Groups)=>Object.entries(g).map(([key,value],i)=>({key,name:displayLabel(key),value:number(value),color:groupColors[key]||colors[i%colors.length]}));
export const money=(n:number)=>new Intl.NumberFormat('en',{notation:'compact',style:'currency',currency:'USD',maximumFractionDigits:2}).format(n);
export const integer=(n:number)=>new Intl.NumberFormat('en',{maximumFractionDigits:0}).format(n);
