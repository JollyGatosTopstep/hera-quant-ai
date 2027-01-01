'use strict';
let cloudState={status:'尚未联网',busy:false,records:{BTC:null,SPX:null},error:null,loaded:false};
let qualityDate='';
function cloudPanel(){
 const cards=['BTC','SPX'].map(m=>{
  const record=cloudState.records[m],r=record?.report,local=state.reports[m],s=r?H.stats(r.modes.Both):null;
  return '<article class="panel strategy-card '+(m==='SPX'?'spx':'')+'">'+head(names[m]+' 云端档案',m==='BTC'?'TRB · USD · 不含成本':'PO3 · 指数点数 · 非 USD')+
   row('云端累计',s?'<span class="'+cls(s.sum)+'">'+signed(s.sum,r.unit)+'</span>':'未保存')+
   row('报告截止日期',esc(r?.asOf||'—'))+row('已平仓样本',s?s.n:'—')+
   row('报告版本',record?'<code>'+esc(record.revision.slice(0,12))+'</code>':'—')+
   row('最近更新',record?esc(new Date(record.updatedAt).toLocaleString()):'—')+
   row('来源',esc(r?.provenance||'—'))+row('状态',esc(r?.status||'—'))+
   '<div class="controls" style="margin-top:16px"><button class="button" data-action="cloudPull" data-value="'+m+'" '+(!record||cloudState.busy?'disabled':'')+'>读取云端</button><button class="button primary" data-action="cloudPush" data-value="'+m+'" '+(!local||state.demo||!cloudState.loaded||cloudState.busy?'disabled':'')+'>保存本地报告</button></div><p class="note" style="margin-top:12px">本地：'+(state.demo?'演示（不可保存）':local?esc((local.asOf||'日期未注明')+' · '+local.provenance):'无报告')+'</p></article>';
 }).join('');
 return '<div class="panel sync-head">'+head('私有云端报告库','不同设备可读取同一份已审计报告；原始行情保留在本地','<button class="button" data-action="cloudRefresh" '+(cloudState.busy?'disabled':'')+'>刷新云端</button>')+
  '<div class="controls"><span class="pill '+(cloudState.loaded&&!cloudState.error?'teal':'neutral')+'">'+esc(cloudState.status)+'</span><span class="note">'+esc(cloudState.error??'保存前检查版本与单位；只存模拟报告，不读取账户或提交订单。')+'</span></div></div><div class="layout grid2" style="margin-top:16px">'+cards+'</div><article class="panel" style="margin-top:16px">'+head('同步边界','不可将连接状态和数据证明混为一谈')+row('Robinhood / DM Orderflow','外部数据或已验证报告导入')+row('冻结策略','不替换原 Pine 或 Python 引擎')+row('日报自动写入','需连接并验证 Hera 专用工具')+row('账户 / 实盘 / API Key','不读取 · 不保存 · 不执行')+'<p class="note">云端记录能够跨设备读取。历史原始行情与浏览器设置不自动同步。覆盖报告需明确操作，版本冲突将拒绝覆盖。</p></article>';
}
async function cloudRequest(path,options={}){
 let r;
 try{r=await fetch(path,{...options,headers:{'Content-Type':'application/json',...(options.headers||{})},cache:'no-store'})}catch{throw Error('云端服务无法访问')}
 let b;try{b=await r.json()}catch{throw Error('当前环境不支持云端 API 或需要重新打开私有站点')}
 if(!r.ok||!b.ok)throw Error(b.error??'云端服务失败');return b
}
function cloudApply(m,record){
 if(!record)return;
 if(state.demo)state=empty();
 state.reports[m]=H.normalizeReport(record.report,m);
 state.symbol=m;mode='Both';day='';playLimit=null;save();
}
async function refreshCloud(hydrate=false){
 if(cloudState.busy)return;
 cloudState.busy=true;cloudState.status='正在读取';cloudState.error=null;
 if(!hydrate||page==='cloud')render();
 try{
  let b=await cloudRequest('/api/reports');
  cloudState.records=b.reports;cloudState.status='已连接';cloudState.loaded=true;
  if(hydrate){
   // First open/empty state can use real archived reports rather than demo; do not overwrite real local work.
   const real=Object.keys(b.reports).filter(m=>b.reports[m]);
   if(real.length&&(state.demo||Object.keys(state.reports).length===0)){for(let m of real)cloudApply(m,b.reports[m]);log('已读取私有云端历史审计档案');save()}
  }
 }catch(e){cloudState.error=e.message;cloudState.status='连接未验证';cloudState.loaded=false}
 finally{cloudState.busy=false;render()}
}
async function cloudPush(m){
 if(cloudState.busy||state.demo||!state.reports[m]||!cloudState.loaded)return;
 if(!confirm('确认将此模块的当前模拟报告保存到你的私有云端档案？不上传原始行情或账户资料。'))return;
 cloudState.busy=true;cloudState.status='保存中';cloudState.error=null;render();
 try{const report=H.normalizeReport(state.reports[m],m);const data=await cloudRequest('/api/reports/'+m,{method:'POST',body:JSON.stringify({expectedRevision:cloudState.records[m]?.revision??null,report,demo:false})});cloudState.records[m]=data.record;cloudState.status='已连接';log('云端保存 '+m+' '+data.record.revision.slice(0,12));save();toast('报告已保存到私有云端')}catch(e){cloudState.error=e.message;cloudState.status='保存失败';cloudState.loaded=false;toast(e.message)}finally{cloudState.busy=false;render()}
}
function cloudPull(m){let r=cloudState.records[m];if(!r||cloudState.busy)return;if(!state.demo&&state.reports[m]&&!confirm('读取云端报告会替换当前浏览器此模块的报告。继续？'))return;cloudApply(m,r);log('同步云端 '+m);save();render();toast('已读取云端报告')}
function qualityPage(){
 const data=state.markets,all=[...new Set(Object.values(data).flatMap(m=>m.bars.map(x=>H.et(x.t).date)))].sort();
 let d=all.includes(qualityDate)?qualityDate:all.at(-1)||'';const eligible=m=>data[m]?.legacyUnverified?[]:data[m]?.bars??[];
 const q= d?H.pairedAudit(eligible('SPX'),eligible('NDX'),d):null;
 let b=d?eligible('BTC'):[],ny=d?H.quality(b,d,492,552):null,ld=d?H.quality(b,d,72,132):null;
 let select=all.length?'<select id="qualityDate" aria-label="审计日期">'+all.map(x=>'<option '+(x===d?'selected':'')+'>'+esc(x)+'</option>').join('')+'</select>':'';
 let fmtQ=x=>x?'<span class="'+(x.complete?'good':'warn')+'">'+x.actual+' / '+x.expected+'</span>':'—';
 return '<article class="panel">'+head('逐日数据质量','按美东时间统计真实分钟，过滤所有标记插值的记录',select)+(!d?no('尚无行情资料。导入 JSON / CSV 后可检查。'):'<div class="layout grid2"><div>'+row('SPX · 09:30–16:00',fmtQ(q.spx))+row('NDX · 09:30–16:00',fmtQ(q.ndx))+row('同步真实分钟','<span class="'+(q.complete?'good':'warn')+'">'+q.paired+' / 390</span>')+row('标记插值（双指数）',q.spx.interpolated+q.ndx.interpolated)+row('数据质量',q.complete?'<span class="good">390 对完整</span>':'<span class="warn">不完整 / 不纳入完整日</span>')+'</div><div>'+row('BTC London · 01:12–02:12',fmtQ(ld))+row('BTC NY · 08:12–09:12',fmtQ(ny))+row('BTC 标记插值（区间内）',(ld?.interpolated??0)+(ny?.interpolated??0))+row('交易日筛选',q.weekday?'工作日（非交易所日历）':'周末')+'</div></div>')+'<p class="note" style="margin-top:14px">完整性只证明时间与数据覆盖，不证明策略收益。未标记的人工填充数据无法仅凭 OHLC 识别。半日、节假日与缺口不能当作完整 SPX 日；策略资格仍以冻结引擎的原审计为准。</p></article><article class="panel" style="margin-top:16px">'+head('源数据清单','原始市场数据保持本地；严禁将插值计作行情')+Object.keys(names).map(m=>row(names[m],data[m]?esc(data[m].source)+(data[m].legacyUnverified?' · 旧版缓存不计入审计，请重导':'')+' · '+data[m].bars.length+' 根，插值 '+data[m].bars.filter(x=>x.interpolated).length:'未导入')).join('')+'<button class="button primary" data-action="page" data-value="data" style="margin-top:12px">导入行情文件</button></article>';
}
function modeComparison(r){if(!r)return '';let rows=Object.entries(r.modes).map(([k,v])=>{let s=H.stats(v);return '<tr><td>'+esc(k==='Both'?'Both · 独立合并':k==='Reversal'?'REV':k==='Continuation'?'FVG':k)+'</td><td>'+s.n+'</td><td class="'+cls(s.sum)+'">'+signed(s.sum,r.unit)+'</td><td>'+(s.n?fmt(s.rate*100,2)+'%':'—')+'</td><td>'+fmt(s.pf)+'</td><td>'+fmt(s.dd)+'</td></tr>'}).join('');return '<div class="section-title"><strong>独立模式对比</strong></div><article class="panel"><div class="tablewrap"><table><thead><tr><th>模式</th><th>笔数</th><th>累计 · '+esc(r.unit)+'</th><th>胜率</th><th>PF</th><th>闭仓回撤</th></tr></thead><tbody>'+rows+'</tbody></table></div><p class="note">各模式使用独立交易记录。Both 不是把独立模型收益相加。</p></article>'}
document.addEventListener('click',e=>{let b=e.target.closest('button');if(!b)return;switch(b.dataset.action){case 'cloudRefresh':refreshCloud();break;case 'cloudPull':cloudPull(b.dataset.value);break;case 'cloudPush':cloudPush(b.dataset.value);break}});
document.addEventListener('change',e=>{if(e.target.id==='qualityDate'){qualityDate=e.target.value;render()}});
window.addEventListener('DOMContentLoaded',()=>refreshCloud(true));
