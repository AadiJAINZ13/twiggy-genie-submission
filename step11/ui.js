const $=id=>document.getElementById(id);
const historyBox=$('history'), cart=$('cart'), tools=$('tools');
let session='', running=false, lastTool, toolCount=0, small=()=>innerWidth<=850;
const tabs=['Cart','Activity','Analytics','Decision'];
let activePanel='Cart', theme='light', recoveredCart=false;
function selectPanel(name,focus=false){
 if(!tabs.includes(name))return;
 activePanel=name;
 for(const tab of tabs){
  const selected=tab===name,button=$('tab'+tab);
  button.setAttribute('aria-selected',String(selected));button.tabIndex=selected?0:-1;
  $('panel'+tab).hidden=!selected;
 }
 if(focus)$('tab'+name).focus();
}
for(const tab of tabs){
 const b=$('tab'+tab);b.onclick=()=>selectPanel(tab);
 b.addEventListener('keydown',e=>{
  const i=tabs.indexOf(tab);
  const next=e.key==='ArrowRight'?tabs[(i+1)%tabs.length]:e.key==='ArrowLeft'?tabs[(i+tabs.length-1)%tabs.length]:e.key==='Home'?tabs[0]:e.key==='End'?tabs[tabs.length-1]:null;
  if(next){e.preventDefault();selectPanel(next,true)}
 });
}
function setTheme(value){
 theme=value==='dark'?'dark':'light';
 document.documentElement?.setAttribute('data-theme',theme);
 $('themeToggle').textContent=theme==='dark'?'Light mode':'Dark mode';
 $('themeToggle').setAttribute('aria-pressed',String(theme==='dark'));
 try{localStorage.setItem('twiggy-theme',theme)}catch{}
}
let initialTheme='light';
try{initialTheme=localStorage.getItem('twiggy-theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')}catch{}
setTheme(initialTheme);
$('themeToggle').onclick=()=>setTheme(theme==='dark'?'light':'dark');
selectPanel('Cart');
const voice=typeof TwiggyVoice!=='undefined'?TwiggyVoice.create(globalThis,{
 canRecord:()=>!!session&&!running&&!$('chatMain').hidden,
 read:()=>$('text').value,write:value=>{$('text').value=value; $('text').focus()},
 language:()=>$('voiceLang').value,
 status:value=>{$('voice-status').textContent=value},
 listening:active=>{$('mic').textContent=active?'Cancel mic':'Mic';$('mic').setAttribute('aria-pressed',String(active))}
}):null;
if(voice){
 $('mic').onclick=()=>voice.start();
 $('readReply').onclick=()=>voice.speak();
 $('stopVoice').onclick=()=>{if(voice.active())voice.stop();voice.stopOutput()};
 if(!voice.available)$('mic').title='Speech recognition unavailable in this browser';
 document.addEventListener('visibilitychange',()=>{if(document.hidden){voice.stop();voice.stopOutput()}});
}

let ocrAvailable=false, ocrBusy=false, ocrEpoch=0;
function clearOCR(){
 ocrEpoch++;$('ocrFile').value='';$('ocrText').value='';$('ocrStatus').textContent='';
}
function syncOCR(){
 $('ocrFile').disabled=!ocrAvailable||ocrBusy;
 $('ocrRead').disabled=!ocrAvailable||ocrBusy;
}
$('ocrClear').onclick=clearOCR;
$('ocrFile').onchange=()=>{$('ocrText').value='';$('ocrStatus').textContent=''};
fetch('/account/ocr-mode').then(r=>r.ok?r.json():{}).then(m=>{
 ocrAvailable=m.available===true;
 $('ocrAvailability').textContent=ocrAvailable?'Local English OCR ready.':'Optional OCR unavailable. You can still type your dish name.';
 syncOCR();
}).catch(()=>{$('ocrAvailability').textContent='OCR unavailable. Type your dish name.'});
$('ocrRead').onclick=async()=>{
 if(!ocrAvailable||ocrBusy||running||accountBusy||!session||$('chatMain').hidden)return;
 const file=$('ocrFile').files?.[0];
 if(!file||file.type!=='image/png'||file.size>65536){$('ocrStatus').textContent='Choose a cropped PNG up to 64 KiB.';return}
 const epoch=++ocrEpoch, sid=session;
 ocrBusy=true;syncOCR();$('ocrText').value='';$('ocrStatus').textContent='Reading locally…';
 try{
  const r=await fetch('/account/menu-ocr',{method:'POST',headers:{'Content-Type':'image/png','X-Genie':'1','X-Session':sid},body:file});
  if(r.status===401&&sid===session){returnToLogin('Your session ended. Sign in again.');return;}
  const result=await r.json();
  if(epoch!==ocrEpoch||sid!==session||$('chatMain').hidden)return;
  if(!r.ok)throw Error(typeof result.detail==='string'?result.detail:'OCR failed.');
  if(typeof result.text!=='string')throw Error('Invalid OCR response.');
  $('ocrText').value=result.text;
  $('ocrStatus').textContent=result.text?(result.truncated?'Text truncated. Review manually.':'Review recognized text. Type a dish name yourself.'):'No readable text detected. Try a clearer crop.';
 }catch(err){if(epoch===ocrEpoch&&sid===session)$('ocrStatus').textContent=String(err.message)}
 finally{ocrBusy=false;syncOCR()}
};
function node(parent,tag,text='',cls=''){
 const el=document.createElement(tag);el.className=cls;el.textContent=text;parent.append(el);return el;
}
function action(parent,title,cmd,cls=''){
 const b=node(parent,'button',title,cls);b.type='button';b.dataset.send=cmd;b.disabled=running;return b;
}
function showCart(event){
 cart.replaceChildren();
 const c=event.cart, q=event.quote, item=c.items?.[0];
 if(!c.blocked&&!c.items?.length)recoveredCart=false;
 if(event.recovery_pending){node(cart,'p','Checkout outcome uncertain. Resolve the earlier quote first.','warn');action(cart,'Recover checkout','recover checkout','go');return}
 const count=c.items?.reduce((total,line)=>total+line.quantity,0)||0;
 $('cartCount').textContent=String(count);
 $('basket').textContent='Cart '+count+' ↓';
 if(c.blocked){node(cart,'p',c.blocked,'warn');action(cart,'Clear','clear');return}
 if(recoveredCart&&item){
  for(const line of c.items){node(cart,'p',line.name,'cart-name');node(cart,'small',line.quantity+' × ₹'+line.unit_inr+' = ₹'+line.line_inr);}
  node(cart,'b','Saved cart · ₹'+c.total_inr);node(cart,'p','Previous search constraints are not restored. To preserve them safely, clear and select again using the same requirements.','warn');action(cart,'Clear saved cart','clear');return;
 }
 if(item){
  for(const lineItem of c.items){
   node(cart,'p',lineItem.name,'cart-name');
   node(cart,'small',lineItem.quantity+' × ₹'+lineItem.unit_inr+' = ₹'+lineItem.line_inr);
  }
  if(c.items.length===1&&!event.group){const line=node(cart,'div','','row');action(line,'−',item.quantity>1?'quantity '+(item.quantity-1):'clear');node(line,'b',String(item.quantity));action(line,'+','quantity '+(item.quantity+1));}
  if(c.items.length===1&&!event.group)action(cart,'Compare cheaper / faster','optimize cart');
  action(cart,'Clear cart','clear');
  const total=node(cart,'div','','row cart-total');node(total,'span','Total');node(total,'b','₹'+c.total_inr);
  if(q){
   const box=node(cart,'div','','review');
   node(box,'b','Review · '+q.eta_minutes+' min');node(box,'small','Restaurant '+q.restaurant_id);node(box,'p','Total ₹'+q.total_inr);
   node(box,'small','City center · '+q.delivery.lat+', '+q.delivery.lng);
   node(box,'p',event.second?'Above ₹2,000. Confirm once more.':'Review this simulated order.');
   action(box,event.second?'Confirm again':'Confirm ₹'+q.total_inr,event.second?'confirm again':'confirm','go');
   action(box,'Cancel','cancel');
  }else action(cart,'Review order','preview','go');
 }else {const empty=node(cart,'div','','empty-cart');node(empty,'b','Your cart is empty');node(empty,'small','Choose a meal to start an order.')}
 if(event.order){const receipt=node(cart,'div','','receipt');node(receipt,'b','Latest simulated order');node(receipt,'small',event.order);action(receipt,'Track order','status');}
}
function showAnalytics(a){
 const target=$('analytics');target.replaceChildren();
 if(!a||!a.turns){node(target,'small','No completed turns yet.');return}
 const grid=node(target,'div','','analytics-grid');
 const ms=v=>v==null?'—':v.toFixed(1)+' ms';
 for(const [label,value] of [['Chat turns',a.turns],['Observed simulated orders',a.simulated_orders_observed],['Median turn',ms(a.median_ms)],['P95 turn',ms(a.p95_ms)],['MCP calls',a.tool_calls],['Tool failures',a.tool_failures]]){
  const tile=node(grid,'div','','analytics-stat');node(tile,'small',label);node(tile,'b',String(value));
 }
 const details=node(target,'details','','analytics-detail');node(details,'summary','Model and tool breakdown');
 for(const [label,value] of [['Provider errors',a.provider_errors],['Backup model turns',a.backup_turns],['Local retry turns',a.local_retry_turns],['No-match searches',a.no_matches],['Interrupted turns',a.interrupted_turns],['Read retries',a.read_retries??0],['Recovery pending turns',a.recovery_pending_turns??0],['Dropped attempts',a.dropped_tool_attempts??0],['Model requests started',a.model_requests_started??0],['Reported tokens',a.reported_total_tokens??'Not reported'],['Token coverage',a.token_usage_complete?'Complete for observed requests':'Incomplete or no requests']])node(details,'small',label+': '+value);
 for(const [label,value] of Object.entries(a.planner_modes))node(details,'small',label.replaceAll('_',' ')+': '+value);
 for(const [label,value] of Object.entries(a.model_candidate_outcomes))node(details,'small','Model candidate '+label.replaceAll('_',' ')+': '+value);
 for(const v of a.agents){
  const row=node(details,'div','','analytics-agent');node(row,'b',v.agent);node(row,'small',v.calls+' calls · '+v.failed+' failed · '+ms(v.mean_ms)+' mean');
  const meter=node(row,'meter');meter.min=0;meter.max=Math.max(1,a.tool_calls);meter.value=v.calls;meter.setAttribute('aria-label',v.agent+' share of tool calls');
 }
 node(details,'small','Latency is server-side. These are runtime observations, not an accuracy score or billing report.');
}
function clearTrace(){
 $('traceOutput').value='';$('traceOutput').hidden=true;
}
$('traceExport').onclick=()=>accountCall(async()=>{
 if(!session)return;
 clearTrace();
 const sid=session;
 const data=await (await post('/account/trace',{})).json();
 if(session!==sid)return;
 $('traceOutput').value=JSON.stringify(data,null,2);$('traceOutput').hidden=false;
});
function resetDecision(message='Run a search to inspect its evidence.'){
 const target=$('decision');target.replaceChildren();node(target,'small',message);
}
function inspectDecision(e){
 const target=$('decision');target.replaceChildren();
 const report=e.decision;
 if(!report){node(target,'small','No search evidence for this turn.');return}
 const titles={literal:'Catalogue search',semantic:'Semantic discovery',graph:'Knowledge graph',recommendation:'Recommendations',pareto:'Pareto frontier',alternative:'Constrained alternatives',what_if:'What-if comparison',negotiation:'Preference negotiation'};
 const names={max_total:'Budget (₹)',max_eta:'ETA (min)',quantity:'Quantity'};
 const n=v=>v==null?'—':String(v);
 node(target,'b',titles[report.kind]||'Search evidence','decision-title');
 node(target,'small','Latest turn · catalogue evidence, not model reasoning');
 const grid=node(target,'div','','analytics-grid');
 function tile(label,value){const t=node(grid,'div','','analytics-stat');node(t,'small',label);node(t,'b',n(value));}
 function metricCard(parent,label,m,max){
  const box=node(parent,'div','','decision-result');
  node(box,'b',label);
  node(box,'small',n(m.count)+' matches · lowest ₹'+n(m.min_subtotal_inr)+' · fastest '+n(m.min_eta_minutes)+' min · highest rating '+n(m.max_rating));
  const meter=node(box,'meter');meter.min=0;meter.max=Math.max(1,max);meter.value=m.count||0;meter.setAttribute('aria-label',label+' eligible matches');
 }
 if(report.kind==='what_if'){
  const max=Math.max(1,report.baseline.count||0,...report.comparisons.map(x=>x.metrics.count||0));
  metricCard(target,'Current search',report.baseline,max);
  for(const c of report.comparisons){
   metricCard(target,names[c.field]+' '+n(c.requested)+' (effective '+n(c.effective)+')',c.metrics,max);
   node(target,'small','Match count change: '+(c.count_delta>0?'+':'')+n(c.count_delta));
  }
  node(target,'small','Independent scenarios; extrema may refer to different dishes. No changes applied.');return;
 }
 if(report.kind==='negotiation'){
  tile('Current matches',report.baseline_count);
  for(const p of report.proposals){
   const box=node(target,'div','','decision-result');node(box,'b',names[p.field]+': '+n(p.current)+' → '+n(p.proposed));
   node(box,'small',n(p.matches_at_minimum)+' matches at proposed limit · approval required');
   if((p.field==='max_total'||p.field==='max_eta')&&Number.isSafeInteger(p.proposed))action(box,'Accept '+(p.field==='max_total'?'budget ₹':'ETA ')+p.proposed+(p.field==='max_eta'?' min':''),'accept '+(p.field==='max_total'?'budget ':'eta ')+p.proposed);
  }
  for(const p of report.joint||[]){
   if(!Number.isSafeInteger(p.max_total)||!Number.isSafeInteger(p.max_eta))continue;
   const box=node(target,'div','','decision-result');
   node(box,'b','Add ₹'+p.extra_inr+' and '+p.extra_minutes+' min');
   node(box,'small','Both limits must change. Diet, tags and profile limits stay fixed.');
   action(box,'Search up to ₹'+p.max_total+' · '+p.max_eta+' min','accept both '+p.max_total+' '+p.max_eta);
  }
  if(!report.proposals.length&&!report.joint?.length)node(target,'small','No feasible single adjustment.');
  node(target,'small','Proposals are not applied automatically.');return;
 }
 tile(report.kind==='pareto'?'Non-dominated total':'Matching dishes',report.total);tile('Shown',e.choices?.length||0);
 if(e.filters&&Object.keys(e.filters).length){
  const f=e.filters, chips=node(target,'div','','chips');node(target,'small','Requested filters; saved preferences also apply.');
  for(const value of [f.q,f.cuisine,f.restaurant_q,f.diet!=='any'&&f.diet,f.quantity!=null?'Qty '+f.quantity:'',f.max_total!=null?'Budget ≤ ₹'+f.max_total:'',f.max_eta!=null?'ETA ≤ '+f.max_eta+' min':'',f.min_spice?'Spice ≥ '+f.min_spice:'',...(f.exclude||[]).map(x=>'Exclude '+x)])if(value)node(chips,'span',value);
 }
 if(report.availability && report.kind==='literal' && report.total===0){
  const labels={city:'Catalogue city',open:'Open restaurants',name_cuisine_restaurant:'Dish / cuisine / restaurant',diet:'Diet preference',allergens:'Catalogue allergen exclusions',spice:'Spice preference',budget:'Total budget',eta:'Delivery ETA'};
  const a=report.availability, box=node(target,'div','','decision-result');
  node(box,'b','Availability inspector');
  node(box,'small','First empty stage: '+(labels[a.first_blocker]||'Unknown'));
  const max=Math.max(1,a.stages.city||0), bars=node(box,'div','','decision-bars');
  for(const [key,label] of Object.entries(labels)){
   const row=node(bars,'div'), count=a.stages[key];
   node(row,'small',label+': '+n(count));
   const meter=node(row,'meter');meter.min=0;meter.max=max;meter.value=count||0;meter.setAttribute('aria-label',label+' cumulative dishes');
  }
  node(box,'small','Counts are cumulative, not independent causes. No constraints changed.');
 }
 if(report.graph){for(const [label,key] of [['Graph nodes','nodes'],['Graph edges','edges'],['Visited','visited'],['Depth cap','max_depth']])tile(label,report.graph[key]);}
 if(report.kind==='pareto'){tile('Eligible before ranking',report.eligible_total);tile('Dominated',report.dominated_total);}
 for(const d of e.choices||[]){
  const box=node(target,'div','','decision-result');
  node(box,'b',d.name);node(box,'small',d.restaurant_name+' · ₹'+n(d.subtotal_inr)+' · '+n(d.eta_minutes)+' min · ★ '+n(d.rating));
  if(d.pareto_labels?.length)node(box,'small',d.pareto_labels.join(' · '));
  if(d.pareto_evidence?.normalized_regret){
   const bars=node(box,'div','','decision-bars');
   for(const [key,value] of Object.entries(d.pareto_evidence.normalized_regret)){
    const row=node(bars,'div');node(row,'small',key+' regret '+Math.round(value*100)+'%');
    const meter=node(row,'meter');meter.min=0;meter.max=1;meter.value=value;meter.setAttribute('aria-label',key+' normalized regret');
   }
   node(box,'small','Lower regret is better; not confidence.');
  }
  for(const p of d.graph_paths||[]){
   const rel=node(box,'details','','explanation');node(rel,'summary','Path: '+p.term);
   for(const edge of p.edges||[]){
    node(rel,'div',edge.source.label+' → '+edge.target.label,'decision-edge');
    node(rel,'small',edge.relation+' · '+edge.provenance);
   }
  }
  if(d.explanation?.checks?.length){
   const checks=node(box,'details','','explanation');node(checks,'summary','Effective constraints');
   for(const c of d.explanation.checks)node(checks,'small',c.label+': '+c.actual+' · '+c.required);
  }
 }
 node(target,'small','Catalogue tags are not an allergy guarantee; ETA is simulated.');
}
function receive(e){
 if(e.analytics){clearTrace();showAnalytics(e.analytics);}
 if(e.tool){
  if(e.state==='running'){
   if(!lastTool)tools.replaceChildren();
   const row=node(tools,'div');node(row,'span',e.agent?e.agent+' · '+e.tool:e.tool);lastTool=node(row,'span','Running','tool-state');$('toolCount').textContent=String(++toolCount);
   if(tools.children.length>7)tools.firstChild.remove();
   $('busy').textContent='Calling '+e.tool+'…';
  }else if(lastTool){lastTool.textContent=e.state==='done'?'Done ✓':'Failed';lastTool.className='tool-state '+(e.state==='done'?'done':'failed');}
 }
 if(e.problem){node(historyBox,'div',e.problem,'bot warn');resetDecision('Turn interrupted; no current evidence.');cart.replaceChildren();action(cart,'Check cart','cart');if(e.recovery_pending)action(cart,'Recover checkout','recover checkout','go');}
 if(e.answer){
  inspectDecision(e);
  node(historyBox,'div',e.answer,'bot');
  voice?.setReply(e.answer);
  if(e.read_retries)node(historyBox,'small','Read-only tool retries: '+e.read_retries+'. No write replay.');
  if(e.recovery_pending)action(historyBox,'Recover checkout','recover checkout','go');
  if(e.model_route?.attempts?.length){
   const route=node(historyBox,'details','','explanation');
   node(route,'summary',e.model_route.recovered?'Backup model used':'AI model routing');
   for(const a of e.model_route.attempts)node(route,'small',a.model+' · '+a.outcome.replaceAll('_',' ')+(a.status?' · HTTP '+a.status:''));
  }
  if(e.offer_alternatives)action(historyBox,'Find alternatives','alternatives');
  if(e.offer_other_cuisines)action(historyBox,'Explore other cuisines','other cuisines');
  if(e.answer.startsWith('No matching dish')&&e.decision?.kind==='literal')action(historyBox,'Review possible changes','negotiate');
  if(e.cart_options?.length)e.cart_options.forEach((option,i)=>action(historyBox,'Switch to '+option.restaurant_name+' · ₹'+option.total_inr,'switch '+(i+1)));
  if(e.meals?.length){
   const results=node(historyBox,'div','','results');
   e.meals.forEach((m,i)=>{
    const row=node(results,'div','','dish'),col=node(row,'div');
    node(col,'b',m.restaurant_name+' · '+m.people+' servings');
    for(const d of m.items){node(col,'small',d.quantity+' × '+d.name+' · tags: '+(d.allergens.join(', ')||'none listed'));}
    node(col,'small',m.eta_minutes+' min · ₹'+m.total_inr);
    action(row,'Add meal','add meal '+(i+1));
   });
  }
  if(e.choices?.length){
   const f=e.filters, tags=node(historyBox,'div','','chips');
   const labels=[!e.alternative_mode&&f.q,!(e.alternative_mode&&!f.q)&&f.cuisine,f.restaurant_q, f.quantity>1&&('Qty '+f.quantity),f.diet!=='any'&&f.diet,f.max_total!=null&&'≤ ₹'+f.max_total,f.max_eta&&'≤ '+f.max_eta+' min',f.min_spice&&'Spice ≥ '+f.min_spice,...f.exclude.map(x=>'No '+x)];
   labels.filter(Boolean).forEach(s=>node(tags,'span',s));
   node(historyBox,'small',"Refine with ‘sirf dosa dikhao, no dairy’, or ‘under 350’. Use New search to reset.");
   const memory=node(historyBox,'div','','row');if(!e.choices[0].match_kind&&!e.choices[0].pareto_labels&&!e.choices[0].recommendation_reasons&&!e.alternative_mode)action(memory,'Save this search','save search');action(memory,'Forget saved search','forget search');action(memory,'Forget feedback','forget feedback');
   const results=node(historyBox,'div','','results');
   e.choices.forEach((d,i)=>{
    const row=node(results,'div','','dish'), col=node(row,'div');
    node(col,'b',d.name);node(col,'small',d.restaurant_name);
    const meta=node(col,'div','','dish-meta');
    if(d.eta_minutes!=null)node(meta,'span',d.eta_minutes+' min');
    if(d.rating!=null)node(meta,'span','★ '+d.rating+'/5');
    if(d.veg_type)node(meta,'span',d.jain_friendly&&d.veg_type==='veg'?'Jain-friendly':d.veg_type);
    if(d.quantity>1)node(meta,'span','Qty '+d.quantity);
    node(col,'small','Allergens: '+(d.allergens.join(', ')||'none listed'));
    if(d.match_kind)node(col,'small','Match: '+d.match_kind+(d.match_terms?.length?' · '+d.match_terms.join(', '):''));
    if(d.pareto_labels?.length)node(col,'small','Trade-off: '+d.pareto_labels.join(' · '));
    if(d.alternative_reasons?.length)node(col,'small','Why: '+d.alternative_reasons.join(' · '));
    if(d.recommendation_reasons?.length)node(col,'small','Why: '+d.recommendation_reasons.join(' · '));
    if(d.explanation){
     const x=d.explanation, panel=node(col,'details','','explanation');
     node(panel,'summary','Why this dish?');
     node(panel,'small','Result #'+x.position+' · '+x.ranking+' · Rating '+x.rating+'/5');
     if(x.score!=null)node(panel,'small','Ranking score: '+x.score.toFixed(6)+' / 1 (not confidence)');
     for(const part of x.components)node(panel,'small',part.label+' · '+Math.round(part.weight*100)+'% weight · +'+part.contribution.toFixed(6));
     for(const c of x.checks)node(panel,'small',c.label+': '+c.actual+' · Filter: '+c.required+(c.headroom?' · '+c.headroom:''));
     node(panel,'small',x.notice);
    }
    const bottom=node(row,'div','','dish-bottom');node(bottom,'span','₹'+d.subtotal_inr,'price');action(bottom,'Add +','add '+(i+1));
    const votes=node(row,'div','','row');action(votes,'Like','like '+(i+1));action(votes,'Dislike','dislike '+(i+1));
   });
  }
 }
 if(e.cart){
  showCart(e);
  if(!e.cart.blocked && !e.cart.items?.length)action(cart,'New search','new search');
 }
 historyBox.scrollTop=historyBox.scrollHeight;
}
async function post(path,body){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Genie':'1','X-Session':session},body:JSON.stringify(body)});
 if(!r.ok){const body=await r.json().catch(()=>({}));if(r.status===401&&session){const message='Your session ended. Sign in again. Review saved cart and recent orders before retrying checkout.';returnToLogin(message);throw Error(message)}throw Error(r.status===401?'Invalid username or password. Create an account if this is a new database.':(typeof body.detail==='string'?body.detail:'Request failed'));}
 return r;
}
async function send(text){
 if(running||accountBusy||ocrBusy||!session||!text.trim())return;
 if(voice?.active())voice.stop();
 voice?.stopOutput();
 running=true;
 resetDecision('Waiting for current turn…');
 voice?.setReply('');
 lastTool=null;toolCount=0;$('toolCount').textContent='0';tools.textContent='Waiting for tool call…';
 document.querySelectorAll('#history [data-send]').forEach(b=>b.remove());
 document.querySelectorAll('[data-send],form button').forEach(b=>b.disabled=true);
 $('intro')?.remove();$('text').value='';$('featureStatus').textContent='';$('busy').textContent='Working…';
 node(historyBox,'div',text,'me');historyBox.scrollTop=historyBox.scrollHeight;
 try{
  const r=await post('/chat',{text}), reader=r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer='';
  while(true){
   const {done,value}=await reader.read();if(done)break;
   buffer+=value;const lines=buffer.split('\n');buffer=lines.pop();
   lines.filter(Boolean).forEach(l=>receive(JSON.parse(l)));
  }
  if(/^(add |preview|confirm|quantity |checkout|switch |optimize cart)/i.test(text)){
   selectPanel('Cart');
   if(small())$('panelCart').scrollIntoView({behavior:'smooth',block:'start'});
  }
 }catch(err){if(session){resetDecision('Turn interrupted; no current evidence.');node(historyBox,'div',String(err.message),'bot warn');cart.replaceChildren();action(cart,'Check cart','cart');action(cart,'Recover checkout','recover checkout');historyBox.scrollTop=historyBox.scrollHeight}}
 finally{
  running=false;$('busy').textContent='';
  document.querySelectorAll('[data-send],form button').forEach(b=>b.disabled=false);
  if(session&&!small())$('text').focus();
 }
}
$('form').onsubmit=e=>{e.preventDefault();const text=$('text').value;if(!voice||voice.beforeSubmit(text))send(text)};
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-send]');if(b&&!b.disabled){voice?.reset();send(b.dataset.send)}});
$('basket').onclick=()=>{selectPanel('Cart');$('panelCart').scrollIntoView({behavior:'smooth',block:'start'})};
fetch('/mode').then(r=>{if(!r.ok)throw Error('Unavailable');return r.json()}).then(m=>{$('mode').textContent=m.llm?'External LLM':'Local rules'}).catch(()=>{$('mode').textContent='Mode unavailable'});

let accountBusy=false, registration=false, savedProfile=null;
// Fixed, read-only draft examples. No send(), fetch(), or cart action here.
const demoDrafts=Object.freeze({
 demoPair:'veg up to 1 within 1 minute no peanut',
 demoReset:'new search',
 demoHinglish:'mujhe ek veg dosa chahiye 300 rupaye tak 30 minute ke andar bina peanut',
 demoRefine:'sirf idli dikhao aur 20 minute mein aur bina dairy',
 demoEmpty:'mujhe dosa 1 rupaye tak',
 demoWhatIf:'what if budget 300 | eta 30'
});
function prepareDemoDraft(id){
 if(!session||running||accountBusy||ocrBusy||$('chatMain').hidden||voice?.active()){
  $('demoStatus').textContent='Finish the current action before preparing a draft.';return;
 }
 if(!Object.prototype.hasOwnProperty.call(demoDrafts,id))return;
 const input=$('text'), draft=demoDrafts[id];
 if(input.value.trim()&&input.value!==draft){
  $('demoStatus').textContent='Finish or clear your current draft first.';input.focus();return;
 }
 voice?.reset();input.value=draft;
 $('demoStatus').textContent='Draft ready. Review it and press Send manually.';
 input.focus();
 if(small())$('form').scrollIntoView({behavior:'auto',block:'nearest'});
}
for(const id of Object.keys(demoDrafts))$(id).onclick=()=>prepareDemoDraft(id);
$('demoDecision').onclick=()=>{
 if(!session||$('chatMain').hidden)return;
 selectPanel('Decision',true);
 if(small())$('panelDecision').scrollIntoView({behavior:'auto',block:'start'});
};

const featureDrafts=Object.freeze({
 search:'spicy veg under 300 within 30 minutes no peanut',
 group:'meal for 4 under 1500 veg no peanut',
 graph:'graph nashta | veg | under 300 | no peanut',
 discover:'discover nashta | veg | under 300 | no peanut',
 pareto:'pareto | veg | under 300 | within 30 minutes',
 rated:'recommend rated | veg | under 300',
 personal:'recommend | veg | under 300',
 feedback:'recommend feedback | veg | under 300',
 recall:'recall search', whatif:'what if budget 300 | eta 30'
});
$('prepareFeature').onclick=()=>{
 const target=$('featureStatus'),text=featureDrafts[$('featureSelect').value];
 if(!session||running||accountBusy||ocrBusy||voice?.active()||!text){target.textContent='Finish your current action first.';return;}
 if($('text').value.trim()&&$('text').value!==text){target.textContent='Finish or clear the current draft first.';$('text').focus();return;}
 voice?.reset();$('text').value=text;$('text').focus();
 target.textContent=$('featureSelect').value==='group'?'Review your draft. Saved total budget still applies to the whole group.':'Review and press Send. Use New search first for a different search mode.';
 if(small())$('form').scrollIntoView({behavior:'auto',block:'nearest'});
};
function clearOrderHistory(){
 $('orderHistoryList').replaceChildren();
 node($('orderHistoryList'),'small','View orders from this account, including previous sessions.');
}
$('orderHistory').onclick=()=>accountCall(async()=>{
 if(!session)return;
 const sid=session, target=$('orderHistoryList');
 target.replaceChildren();node(target,'small','Loading recent orders…');
 try{
  const data=await (await post('/account/orders',{})).json();
  if(session!==sid)return;
  target.replaceChildren();
  if(!data.orders.length)node(target,'small','No simulated orders yet.');
  for(const item of data.orders){
   const card=node(target,'div','','receipt');
   node(card,'b',item.status.replaceAll('_',' ')+' · ₹'+item.total_inr);
   node(card,'small',item.order_id);
   node(card,'small',new Date(item.created_at_unix*1000).toLocaleString());
  }
 }catch(err){if(session===sid){target.replaceChildren();node(target,'p',err.message,'warn');}throw err;}
});
function returnToLogin(message){
 session='';savedProfile=null;registration=false;recoveredCart=false;
 voice?.reset();clearOCR();clearTrace();clearOrderHistory();resetDecision();showAnalytics(null);
 historyBox.replaceChildren();cart.replaceChildren();tools.replaceChildren();
 $('text').value='';$('password').value='';setPasswordVisible(false);
 $('profileLabel').textContent='Sign in';$('profileSummary').replaceChildren();
 $('chatMain').hidden=true;$('accountPanel').hidden=false;
 $('accountTitle').textContent='Sign in to Genie';$('register').textContent='Create account';
 for(const id of ['credentials','signIn','register'])$(id).hidden=false;
 for(const id of ['profileFields','saveProfile','closeProfile','cancelRegister','profileToggle','logout','basket'])$(id).hidden=true;
 $('accountError').textContent=message;$('username').focus();
}
const initialIntro=historyBox.innerHTML;
function setPasswordVisible(visible){
 $('password').type=visible?'text':'password';
 $('showPassword').textContent=visible?'Hide password':'Show password';
 $('showPassword').setAttribute('aria-pressed',String(visible));
}
$('showPassword').onclick=()=>setPasswordVisible($('password').type==='password');
function validateCredentials(){
 const username=$('username').value.trim(),password=$('password').value;
 if(!/^[a-zA-Z0-9_]{3,32}$/.test(username)){
  $('username').focus();throw Error('Use 3–32 letters, numbers or underscores for username; do not use an email.');
 }
 if(password.length<12||password.length>128){
  $('password').focus();throw Error('Password must contain 12–128 characters.');
 }
 return {username,password};
}
function profileData(){
 const budget=$('budget').value;
 return {city:$('city').value,diet:$('diet').value,budget:budget===''?null:Number(budget),
 allergens:Array.from(document.querySelectorAll('input[name=allergen]:checked'),el=>el.value)};
}
function fillProfile(p){
 savedProfile=p;
 $('city').value=p.city;$('diet').value=p.diet;$('budget').value=p.budget??'';
 document.querySelectorAll('input[name=allergen]').forEach(el=>el.checked=p.allergens.includes(el.value));
 $('profileLabel').textContent=p.city+' · '+p.diet;
 const summary=$('profileSummary');summary.replaceChildren();
 [p.city,p.diet,p.budget!=null?'Budget ≤ ₹'+p.budget:'No saved budget',...p.allergens.map(a=>'Exclude '+a.replace('_',' '))].forEach(x=>node(summary,'span',x));
}
async function accountCall(fn){
 if(accountBusy||running||ocrBusy)return;
 voice?.reset();
 accountBusy=true;
 $('accountError').textContent='';
 $('accountProgress').textContent='Working…';
 const buttons=Array.from(document.querySelectorAll('#accountPanel button,#logout,#profileToggle'));
 buttons.forEach(b=>b.disabled=true);
 try{await fn()}catch(err){$('accountError').textContent=String(err.message);if($('accountPanel').hidden)node(historyBox,'div',String(err.message),'bot warn')}
 finally{accountBusy=false;$('accountProgress').textContent='';buttons.forEach(b=>b.disabled=false)}
}
$('register').onclick=()=>accountCall(async()=>{
 if(!registration){
  registration=true;$('profileFields').hidden=false;$('signIn').hidden=true;$('cancelRegister').hidden=false;$('accountTitle').textContent='Create your account';
  $('register').textContent='Save new account';$('password').autocomplete='new-password';return;
 }
 const credentials=validateCredentials();setPasswordVisible(false);
 await post('/account/register',{...credentials,profile:profileData()});
 $('password').value='';registration=false;$('profileFields').hidden=true;$('signIn').hidden=false;$('cancelRegister').hidden=true;
 $('accountTitle').textContent='Account created. Sign in';$('register').textContent='Create account';
 $('password').autocomplete='current-password';
});
$('cancelRegister').onclick=()=>{
 if(accountBusy)return;
 registration=false;$('profileFields').hidden=true;$('signIn').hidden=false;$('cancelRegister').hidden=true;
 $('register').textContent='Create account';$('accountTitle').textContent='Sign in to Genie';
 $('password').value='';setPasswordVisible(false);$('password').autocomplete='current-password';$('accountError').textContent='';
};
$('signIn').onclick=()=>accountCall(async()=>{
 const credentials=validateCredentials();setPasswordVisible(false);$('password').value='';
 const data=await (await post('/account/login',credentials)).json();
 session=data.session;recoveredCart=!!(data.cart.blocked||data.cart.items?.length);clearOrderHistory();clearTrace();resetDecision();selectPanel('Cart');showAnalytics(data.analytics);fillProfile(data.user.profile);$('accountPanel').hidden=true;$('chatMain').hidden=false;
 $('profileToggle').hidden=false;$('logout').hidden=false;$('basket').hidden=false;
 historyBox.innerHTML=initialIntro;
 if(recoveredCart)node(historyBox,'div','Saved cart recovered. Review its contents in Cart. To keep previous search constraints safe, clear and select again.','bot');
 showCart({cart:data.cart});
 
});
$('profileToggle').onclick=()=>{
 if(accountBusy||running||ocrBusy)return;
 voice?.reset();clearOCR();$('text').value='';
 if(savedProfile)fillProfile(savedProfile);
 $('accountPanel').hidden=false;$('chatMain').hidden=true;$('accountTitle').textContent='Saved preferences';
 for(const id of ['credentials','signIn','register','cancelRegister'])$(id).hidden=true;
 for(const id of ['profileFields','saveProfile','closeProfile'])$(id).hidden=false;
};
$('closeProfile').onclick=()=>{$('accountPanel').hidden=true;$('chatMain').hidden=false};
$('saveProfile').onclick=()=>accountCall(async()=>{
 const p=await (await post('/account/profile',profileData())).json();fillProfile(p);
 resetDecision();historyBox.innerHTML=initialIntro;tools.textContent='Tool calls will appear here.';lastTool=null;toolCount=0;$('toolCount').textContent='0';showCart({cart:{items:[],total_inr:0}});
 $('accountPanel').hidden=true;$('chatMain').hidden=false;
});
$('logout').onclick=()=>accountCall(async()=>{await post('/account/logout',{});clearTrace();clearOCR();location.reload()});

for(const id of ['username','password'])$(id).addEventListener('keydown',event=>{
 if(event.key==='Enter'&&!$('credentials').hidden){event.preventDefault();$(registration?'register':'signIn').click()}
});
