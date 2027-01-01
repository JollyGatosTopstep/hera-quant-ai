/* Local-only Sites preview with in-memory R2 test double. Never a production service. */
import http from 'node:http';
import {readFile} from 'node:fs/promises';
const src=await readFile(new URL('../dist/server/index.js',import.meta.url),'utf8');
const worker=(await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'))).default;
const store=new Map();let revision=0;
const BUCKET={async get(k){const o=store.get(k);return o?{etag:o.etag,json:async()=>JSON.parse(o.body)}:null},async put(k,body,{onlyIf:c}){const old=store.get(k);if(c.etagMatches&&old?.etag!==c.etagMatches||c.etagDoesNotMatch==='*'&&old)return null;let etag=String(++revision);store.set(k,{etag,body});return {etag}}};
const getArg=(name,fallback)=>{const i=process.argv.indexOf(name);return i>=0?process.argv[i+1]:fallback};
const port=Number(getArg('--port',process.env.PORT??4173)),host=getArg('--host','127.0.0.1');
http.createServer(async(req,res)=>{try{let parts=[],length=0;for await(const p of req){length+=p.length;if(length>2_000_000){res.writeHead(413);res.end('Request too large');return}parts.push(p)}let r=new Request('http://'+req.headers.host+req.url,{method:req.method,headers:req.headers,...(!['GET','HEAD'].includes(req.method)?{body:Buffer.concat(parts)}:{})});let out=await worker.fetch(r,{BUCKET});res.writeHead(out.status,Object.fromEntries(out.headers));res.end(Buffer.from(await out.arrayBuffer()))}catch{res.writeHead(500);res.end('Preview error')}}).listen(port,host,()=>console.log('Local fixture preview listening',port));
