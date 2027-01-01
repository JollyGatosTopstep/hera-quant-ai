import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
const src=await readFile(new URL('../dist/server/index.js',import.meta.url),'utf8');
const worker=(await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'))).default;
class Bucket{
 records=new Map();counter=0;
 async get(k){const v=this.records.get(k);return v?{etag:v.etag,json:async()=>JSON.parse(v.body)}:null}
 async put(k,body,opt){const prior=this.records.get(k),c=opt.onlyIf;if(c.etagMatches&&prior?.etag!==c.etagMatches||c.etagDoesNotMatch==='*'&&prior)return null;const etag=String(++this.counter);this.records.set(k,{body,etag});return {etag}}
}
const env={BUCKET:new Bucket()}, base='https://test.local';
async function call(path,method='GET',payload,extra={}){return worker.fetch(new Request(base+path,{method,headers:{'content-type':'application/json',...extra},...(payload!==undefined?{body:JSON.stringify(payload)}:{})}),env)}
const report={unit:'pts',modes:{Both:[{date:'2026-12-30',pnl:-3,side:'long',model:'REV',entry_min:606}],Reversal:[],Continuation:[]},asOf:'2026-12-30',provenance:'test fixture'};
let n=0;async function test(name,f){await f();n++;console.log('PASS',name)}
await test('empty private archive and static assets',async()=>{let r=await call('/api/reports');assert.equal(r.status,200);assert.deepEqual((await r.json()).reports,{BTC:null,SPX:null});let html=await call('/');assert.match(await html.text(),/v0.2.0/);assert.equal((await call('/cloud.js')).status,200)});
let saved;
await test('save a report and read back revision',async()=>{const w=await call('/api/reports/SPX','POST',{expectedRevision:null,report});assert.equal(w.status,200);saved=(await w.json()).record;assert.equal(saved.report.unit,'pts');assert.equal(saved.revision.length,64);const r=(await(await call('/api/reports')).json()).reports.SPX;assert.equal(r.revision,saved.revision)});
await test('idempotent replay does not overwrite',async()=>{let r=await call('/api/reports/SPX','POST',{expectedRevision:null,report});assert.equal(r.status,200);assert.equal((await r.json()).record.idempotent,true);assert.equal(env.BUCKET.counter,1)});
await test('wrong revision rejected',async()=>assert.equal((await call('/api/reports/SPX','POST',{expectedRevision:null,report:{...report,asOf:'2026-12-31'}})).status,409));
await test('older cumulative snapshot rejected',async()=>assert.equal((await call('/api/reports/SPX','POST',{expectedRevision:saved.revision,report:{...report,asOf:'2026-12-29'}})).status,409));
await test('invalid unit or demo rejected; BTC remains empty',async()=>{assert.equal((await call('/api/reports/BTC','POST',{expectedRevision:null,report})).status,400);assert.equal((await call('/api/reports/SPX','POST',{expectedRevision:saved.revision,report,demo:true})).status,400);assert.equal((await(await call('/api/reports')).json()).reports.BTC,null)});
await test('cross-origin requests denied',async()=>assert.equal((await call('/api/reports/SPX','POST',{expectedRevision:saved.revision,report},{origin:'https://invalid.example'})).status,403));
await test('MCP tools discovery and owner identity required',async()=>{let a=await call('/mcp','POST',{jsonrpc:'2.0',id:1,method:'tools/list'});assert.equal((await a.json()).result.tools.length,2);let r=await call('/mcp','POST',{jsonrpc:'2.0',id:2,method:'tools/call',params:{name:'get_research_status',arguments:{module:'SPX'}}});assert.equal((await r.json()).result.isError,true);let t=await call('/mcp','POST',{jsonrpc:'2.0',id:3,method:'tools/call',params:{name:'get_research_status',arguments:{module:'SPX'}}},{'oai-authenticated-user-id':'fixture-owner'});assert.equal((await t.json()).result.structuredContent.SPX.modes.Both.sum,-3)});
console.log(n+' worker tests passed');
