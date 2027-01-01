/* Hera Research Terminal's owner-private report archive.
   Platform dispatch authenticates the owner or consumes supported service access.
   Do not broaden the Site audience without revisiting the shared archive policy. */
const H=globalThis.Hera;
const MAX=2_000_000;
const headers={"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"same-origin"};
const json=(value,status=200)=>new Response(JSON.stringify(value),{status,headers:{...headers,"Content-Type":"application/json; charset=utf-8"}});
const key=m=>'hera-report-v2/'+m+'.json';
const isModule=m=>m==='BTC'||m==='SPX';
const fail=(message,status=400)=>Object.assign(new Error(message),{status});
async function body(req){
 if(!req.headers.get('content-type')?.toLowerCase().startsWith('application/json'))throw fail('需要 JSON 请求',415);
 if(Number(req.headers.get('content-length')??0)>MAX)throw fail('报告过大',413);
 // Bound even when Content-Length is omitted.
 let rd=req.body?.getReader(),length=0,parts=[];if(!rd)throw fail('请求体缺失');
 while(true){let {done,value}=await rd.read();if(done)break;length+=value.byteLength;if(length>MAX){await rd.cancel();throw fail('报告过大',413)}parts.push(value)}
 let bytes=new Uint8Array(length),off=0;for(let p of parts){bytes.set(p,off);off+=p.byteLength}
 try{return JSON.parse(new TextDecoder().decode(bytes))}catch{throw fail('无效 JSON')}
}
async function digest(value){let bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(value)));return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('')}
async function getOne(env,module){
 if(!env.BUCKET)throw fail('云端存储尚未绑定',503);
 let object=await env.BUCKET.get(key(module));if(!object)return {record:null,etag:null};
 let record=await object.json();return {record,etag:object.etag}
}
async function current(env){const [a,b]=await Promise.all([getOne(env,'BTC'),getOne(env,'SPX')]);return {BTC:a.record,SPX:b.record}}
async function write(env,module,data){
 if(!isModule(module))throw fail('未知模块');
 if(!data||data.demo===true||!Object.hasOwn(data,'expectedRevision')||!(data.expectedRevision===null||typeof data.expectedRevision==='string'))throw fail('需提供版本，禁止演示报告同步');
 let report;try{report=H.normalizeReport(data.report,module)}catch(e){throw fail(e.message)}
 const revision=await digest(report);
 const {record,etag}=await getOne(env,module);
 if(record?.revision===revision)return {...record,idempotent:true};
 if((record?.revision??null)!==data.expectedRevision)throw fail('云端版本已变更，请先读取最新报告',409);
 // Reject older cumulative snapshots rather than silently replacing them.
 if(record?.report?.asOf&&report.asOf&&report.asOf<record.report.asOf)throw fail('禁止以旧审计覆盖新审计',409);
 const value={module,revision,updatedAt:new Date().toISOString(),report};
 const serialized=JSON.stringify(value);
 if(new TextEncoder().encode(serialized).length>MAX)throw fail('规范化报告过大',413);
 // R2 conditions prevent two clients with the same expected revision overwriting each other.
 const onlyIf=etag?{etagMatches:etag}:{etagDoesNotMatch:'*'};
 const result=await env.BUCKET.put(key(module),serialized,{httpMetadata:{contentType:'application/json'},onlyIf});
 if(!result)throw fail('并发版本冲突，请重新读取',409);
 return value;
}
const tools=[
 {name:'get_research_status',description:'Read independent BTC TRB/USD and SPX PO3/pts archived reports, provenance, revision and recomputed closed trade statistics. Not live market data.',inputSchema:{type:'object',properties:{module:{type:'string',enum:['BTC','SPX','Both']}},required:[],additionalProperties:false}},
 {name:'sync_audit_report',description:'Save an already verified cumulative simulation audit into the owner-private dashboard. Never use demo, invented trades or actual broker account data; read the current revision first. This does not execute orders.',inputSchema:{type:'object',properties:{module:{type:'string',enum:['BTC','SPX']},expected_revision:{anyOf:[{type:'string'},{type:'null'}]},report:{type:'object',description:'Canonical report: unit USD (BTC) or pts (SPX); modes.Both closed trades, optional independent named modes; provenance, asOf, engine, status and optional audit coverage.'}},required:['module','expected_revision','report'],additionalProperties:false}}
];
function summarize(r){if(!r)return null;return {revision:r.revision,updatedAt:r.updatedAt,unit:r.report.unit,asOf:r.report.asOf,provenance:r.report.provenance,status:r.report.status,modes:Object.fromEntries(Object.entries(r.report.modes).map(([name,rows])=>{const s=H.stats(rows);return [name,{n:s.n,sum:s.sum,rate:s.rate,pf:s.pf,dd:s.dd}]})),completeDays:[...new Set(r.report.audit.filter(a=>a.complete).map(a=>a.date))].length}}
async function mcp(req,env){
 let input;try{input=await body(req)}catch(e){return json({jsonrpc:'2.0',id:null,error:{code:-32700,message:e.message}},e.status??400)}
 if(input?.jsonrpc!=='2.0')return json({jsonrpc:'2.0',id:input?.id??null,error:{code:-32600,message:'Invalid Request'}},400);
 let id=input.id??null;const reply=result=>json({jsonrpc:'2.0',id,result});const error=(code,message)=>json({jsonrpc:'2.0',id,error:{code,message}});
 if(input.method==='server/discover')return reply({supportedVersions:['2026-07-28'],capabilities:{tools:{}}});
 if(input.method==='initialize')return reply({protocolVersion:'2026-07-28',capabilities:{tools:{}},serverInfo:{name:'hera-quant-research',version:'0.2.0'}});
 if(input.method==='notifications/initialized')return new Response(null,{status:202});
 if(input.method==='tools/list')return reply({tools});
 if(input.method!=='tools/call')return error(-32601,'Method not found');
 const p=input.params??{},a=p.arguments??{};
 if(!req.headers.get('oai-authenticated-user-id'))return reply({isError:true,content:[{type:'text',text:'需要已通过 Site 验证的用户身份'}]});
 try{
  if(p.name==='get_research_status'){let reports=await current(env),m=a.module??'Both';if(!['Both','BTC','SPX'].includes(m))throw fail('未知模块');let result=m==='Both'?{BTC:summarize(reports.BTC),SPX:summarize(reports.SPX)}:{[m]:summarize(reports[m])};return reply({content:[{type:'text',text:JSON.stringify(result)}],structuredContent:result})}
  if(p.name==='sync_audit_report'){let result=await write(env,a.module,{expectedRevision:a.expected_revision,report:a.report});let out=summarize(result);return reply({content:[{type:'text',text:JSON.stringify(out)}],structuredContent:out})}
  return error(-32601,'Unknown tool');
 }catch(e){return reply({isError:true,content:[{type:'text',text:e.status?e.message:'云端工具操作失败'}]})}
}
export default {async fetch(req,env){
 const url=new URL(req.url),path=url.pathname;
 try{
  if(req.method==='POST'&&path==='/mcp')return mcp(req,env);
  if(path.startsWith('/api/')){
   // Restrict browser requests to same-origin; the owner-private dispatch also supports
   // non-browser service requests. No arbitrary data source URLs or account actions.
   const origin=req.headers.get('origin');if(origin&&origin!==url.origin)return json({error:'禁止跨站访问'},403);
   if(path==='/api/reports'&&req.method==='GET')return json({ok:true,reports:await current(env)});
   let m=/^\/api\/reports\/(BTC|SPX)$/.exec(path);
   if(m&&req.method==='POST'){let result=await write(env,m[1],await body(req));return json({ok:true,record:result})}
   return json({error:'未找到接口'},404);
  }
  if(req.method!=='GET'&&req.method!=='HEAD')return new Response('Method not allowed',{status:405});
  let asset=ASSETS[path==='/'?'/index.html':path];if(!asset)return new Response('Not found',{status:404});
  return new Response(req.method==='HEAD'?null:asset.body,{headers:{...headers,"Content-Type":asset.type}});
 }catch(e){return json({ok:false,error:e.status?e.message:'云端报告服务暂时不可用'},e.status??500)}
}};
