// Minimal DOM harness: checks bindings and rendering logic without a browser.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'index.html'),'utf8');
class Element {
 constructor(){this.listeners={};this.children=[];this.dataset={};this.hidden=false;this.value='';this.disabled=false;this._text='';}
 append(e){this.children.push(e)}
 replaceChildren(){this.children=[];this._text=''}
 set textContent(v){this._text=String(v);this.children=[]}
 get firstChild(){return this.children[0]}
 get textContent(){return this._text+this.children.map(c=>c.textContent).join(' ')}
 remove(){if(this.parent)this.parent.children=this.parent.children.filter(x=>x!==this)}
 focus(){this.focused=true} scrollIntoView(){this.scrolled=true} addEventListener(name,fn){this.listeners[name]=fn} setAttribute(name,value){this[name]=value}
}
const elements=Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],new Element()]));
elements.history.innerHTML='initial static intro';
const allergens=['egg','peanut','dairy','gluten','soy','tree_nut','shellfish'].map(value=>Object.assign(new Element(),{value,checked:false}));
const listeners={}, storage={};
const document={documentElement:new Element(),getElementById:id=>elements[id],createElement:()=>new Element(),addEventListener(name,fn){listeners[name]=fn},
 querySelectorAll:q=>q.includes('name=allergen')?allergens.filter(e=>!q.includes(':checked')||e.checked):[]};
const profile={city:'Pune',diet:'veg',budget:299,allergens:['peanut']};
const calls=[];let expireChat=false;
const fetch=async (url,opts={})=>{
 calls.push({url,opts});
 if(url==='/account/ocr-mode')return new Response(JSON.stringify({available:true}));
 if(url==='/account/menu-ocr')return new Response(JSON.stringify({text:'confirm\nMasala Dosa',engine:'tesseract',truncated:false}));
 if(url==='/mode')return new Response(JSON.stringify({llm:true}));
 if(url==='/account/register')return new Response(JSON.stringify({id:'test-user',username:'demo_user'}),{status:201});
 if(url==='/account/login')return new Response(JSON.stringify({session:'session-test',user:{profile},cart:{items:[],total_inr:0}}));
 if(url==='/account/orders')return new Response(JSON.stringify({orders:[{order_id:'receipt-fixture',status:'placed',created_at_unix:1700000000,total_inr:272}]}));
 if(url==='/account/trace')return new Response(JSON.stringify({schema_version:1,turns:[{turn:1}]}));
 if(url==='/chat'&&expireChat)return new Response(JSON.stringify({detail:'Expired'}),{status:401});
 if(url==='/chat')return new Response([
 {tool:'search_dishes',state:'running'},{tool:'search_dishes',state:'done'},
 {answer:'Found 1',choices:[{name:'<script>Dish</script>',restaurant_name:'Test restaurant',eta_minutes:20,allergens:[],subtotal_inr:272}],filters:{diet:'veg',quantity:1,max_total:299,max_eta:30,min_spice:4,exclude:['peanut']}},
 {cart:{items:[],total_inr:0},analytics:{turns:1,simulated_orders_observed:0,median_ms:320.5,p95_ms:320.5,tool_calls:1,tool_failures:0,provider_errors:0,backup_turns:0,local_retry_turns:0,no_matches:0,interrupted_turns:0,planner_modes:{local_rules:1},model_candidate_outcomes:{},agents:[{agent:'Search',calls:1,failed:0,mean_ms:10}]}}].map(x=>JSON.stringify(x)).join('\n')+'\n');
 throw Error('Unexpected '+url);
};
let speech;
class Recognition {constructor(){speech=this;}start(){}abort(){}}
const context=vm.createContext({document,fetch,innerWidth:1200,TextDecoderStream,console,assert,calls,profile,
 SpeechRecognition:Recognition,setTimeout,clearTimeout,getSpeech:()=>speech,expireSession:()=>{expireChat=true},listeners,storage,localStorage:{getItem:k=>storage[k]??null,setItem:(k,v)=>storage[k]=v},matchMedia:()=>({matches:false})});
vm.runInContext(fs.readFileSync(path.join(__dirname,'../step11/voice.js'),'utf8'),context);
const source=fs.readFileSync(path.join(__dirname,'ui.js'),'utf8');
(async()=>{
 await vm.runInContext(source+`
(async()=>{
 await $('register').onclick();
 assert.equal($('signIn').hidden,true);
 assert.equal($('cancelRegister').hidden,false);
 $('cancelRegister').onclick();
 assert.equal($('signIn').hidden,false);
 const beforeAuth=calls.filter(x=>x.url.startsWith('/account/login')||x.url.startsWith('/account/register')).length;
 $('username').value='demo@example.com';$('password').value='example-test-only';
 await $('signIn').onclick();
 assert.match($('accountError').textContent,/do not use an email/);
 assert.equal(calls.filter(x=>x.url.startsWith('/account/login')||x.url.startsWith('/account/register')).length,beforeAuth);
 $('username').value='demo_user';$('password').value='short';
 await $('signIn').onclick();assert.match($('accountError').textContent,/12–128/);
 $('password').value='example-test-only';$('password').type='password';
 $('showPassword').onclick();assert.equal($('password').type,'text');
 $('showPassword').onclick();assert.equal($('password').type,'password');
 await $('register').onclick();
 await $('register').onclick();
 assert.equal($('accountTitle').textContent,'Account created. Sign in');
 assert.equal($('password').value,'');
 assert.equal($('accountProgress').textContent,'');
 assert.equal(JSON.parse(calls.find(x=>x.url==='/account/register').opts.body).username,'demo_user');
 $('username').value='test';$('password').value='example-test-only';
 await $('signIn').onclick();
 assert.equal(session,'session-test');
 assert.equal($('password').value,'');
 for(let i=0;i<20&&!ocrAvailable;i++)await new Promise(r=>setTimeout(r,2));
 assert.equal(ocrAvailable,true);
 $('ocrFile').files=[{type:'image/png',size:100}];
 const beforeOCR=calls.filter(x=>x.url==='/chat').length;
 const draft=$('text').value;
 await $('ocrRead').onclick();
 assert.ok($('ocrText').value.includes('confirm'));
 assert.equal($('text').value,draft);
 assert.equal(calls.filter(x=>x.url==='/chat').length,beforeOCR);
 $('ocrClear').onclick();assert.equal($('ocrText').value,'');

 assert.equal($('chatMain').hidden,false);
 // Guided demo is persistent, draft-only and cannot overwrite unsent text.
 const demoCalls=calls.filter(x=>x.url==='/chat').length;
 $('text').value='my unsent text';$('demoHinglish').onclick();
 assert.equal($('text').value,'my unsent text');
 assert.match($('demoStatus').textContent,/clear your current draft/);
 $('text').value='';$('demoHinglish').onclick();
 assert.match($('text').value,/mujhe ek veg dosa.*bina peanut/);
 assert.match($('demoStatus').textContent,/press Send manually/);
 assert.equal(calls.filter(x=>x.url==='/chat').length,demoCalls);
 $('text').value='';$('demoEmpty').onclick();assert.equal($('text').value,'mujhe dosa 1 rupaye tak');
 $('text').value='';$('demoWhatIf').onclick();assert.equal($('text').value,'what if budget 300 | eta 30');
 $('text').value='';$('demoReset').onclick();assert.equal($('text').value,'new search');
 $('text').value='';$('demoRefine').onclick();assert.match($('text').value,/sirf idli/);
 $('text').value='';$('demoDecision').onclick();assert.equal($('panelDecision').hidden,false);
 assert.equal(calls.filter(x=>x.url==='/chat').length,demoCalls);
 selectPanel('Cart');
 assert.equal($('panelCart').hidden,false);
 $('featureSelect').value='graph';$('text').value='unsubmitted';$('prepareFeature').onclick();
 assert.equal($('text').value,'unsubmitted');$('text').value='';$('prepareFeature').onclick();
 assert.match($('text').value,/graph nashta/);$('text').value='';
 await $('orderHistory').onclick();assert.match($('orderHistoryList').textContent,/receipt-fixture/);
 recoveredCart=true;showCart({cart:{items:[{name:'Recovered dish',quantity:1,unit_inr:272,line_inr:272}],total_inr:272}});
 assert.match(cart.textContent,/Recovered dish.*Previous search constraints.*Clear saved cart/);
 assert.ok(!cart.textContent.includes('Review order'));
 showCart({cart:{items:[],total_inr:0}});assert.equal(recoveredCart,false);
 $('tabActivity').onclick();
 $('tabActivity').listeners.keydown({key:'ArrowRight',preventDefault(){}});
 assert.equal($('tabAnalytics').focused,true);
 assert.equal($('tabAnalytics')['aria-selected'],'true');
 $('tabAnalytics').onclick();
 assert.equal($('panelAnalytics').hidden,false);
 await $('traceExport').onclick();
 assert.equal($('traceOutput').hidden,false);
 assert.equal(JSON.parse($('traceOutput').value).schema_version,1);
 assert.equal(calls.filter(x=>x.url==='/account/trace').at(-1).opts.headers['X-Session'],'session-test');
 assert.equal($('panelCart').hidden,true);
 $('basket').onclick();
 assert.equal($('panelCart').hidden,false);
 $('themeToggle').onclick();assert.equal(theme,'dark');assert.equal(document.documentElement['data-theme'],'dark');assert.equal(storage['twiggy-theme'],'dark');
 $('themeToggle').onclick();assert.equal(theme,'light');
 assert.match($('profileSummary').textContent,/Pune.*299.*peanut/);
 const before=calls.filter(x=>x.url==='/chat').length;
 $('mic').onclick();
 getSpeech().onresult({resultIndex:0,results:[Object.assign([{transcript:'confirm'}],{isFinal:true})]});
 assert.equal($('text').value,'confirm');
 $('form').onsubmit({preventDefault(){}});
 assert.equal(calls.filter(x=>x.url==='/chat').length,before);
 $('text').value='spicy veg under 300';
 const nested={closest:()=>({dataset:{send:'spicy veg under 300'},disabled:false})};
 listeners.click({target:nested});
 // Delegated handler initiates the real send; await the mocked stream completion.
 for(let i=0;i<100&&running;i++)await new Promise(r=>setTimeout(r,2));
 assert.equal(running,false);
 assert.equal($('toolCount').textContent,'1');
 assert.match(tools.textContent,/search_dishes.*Done/);
 assert.match($('analytics').textContent,/Chat turns.*Median turn.*320.5 ms.*MCP calls.*Search.*1 calls/);
 assert.match(historyBox.textContent,/<script>Dish<\\/script>/);
 assert.match(historyBox.textContent,/Save this search.*Forget saved search/);
 receive({answer:'Discovery',choices:[{name:'Upma',restaurant_name:'Test restaurant',eta_minutes:20,allergens:[],subtotal_inr:272,match_kind:'related concept',match_terms:['breakfast']}],filters:{diet:'veg',quantity:1,exclude:[]}});
 assert.match(historyBox.textContent,/Upma.*related concept.*breakfast/);
 receive({answer:'Recommended',choices:[{name:'Paneer',restaurant_name:'Test restaurant',eta_minutes:20,allergens:['dairy'],subtotal_inr:272,recommendation_reasons:['Previously ordered dish type'],explanation:{position:1,ranking:'Personalized weighted score',rating:4.5,score:0.95,components:[{label:'Catalogue rating',weight:0.5,contribution:0.45}],checks:[{label:'Budget',actual:'₹272',required:'≤ ₹275',headroom:'₹3 remaining'}],notice:'Catalogue tags are not an allergy guarantee.'}}],filters:{diet:'veg',quantity:1,exclude:[]}});
 assert.match(historyBox.textContent,/Paneer.*Why: Previously ordered dish type/);
 assert.match(historyBox.textContent,/Why this dish\?.*Ranking score: 0.950000.*₹3 remaining/);
 receive({answer:'Graph',decision:{kind:'graph',total:1,graph:{nodes:12,edges:20,visited:9,max_depth:3}},choices:[{name:'Dosa',restaurant_name:'Test restaurant',eta_minutes:20,allergens:[],subtotal_inr:120,rating:4.7,match_kind:'graph relation path',graph_paths:[{term:'breakfast',edges:[{source:{label:'breakfast'},target:{label:'<script>Dosa</script>'},relation:'related_name',provenance:'curated:food concept'}]}]}],filters:{diet:'veg',quantity:1,exclude:[]}});
 $('tabDecision').onclick();
 assert.equal($('panelDecision').hidden,false);
 assert.match($('decision').textContent,/Knowledge graph.*Graph nodes.*12.*Path: breakfast.*curated:food concept/);
 assert.ok($('decision').textContent.includes("<script>Dosa</script>"));
 receive({answer:'Trade-offs',decision:{kind:'pareto',total:2,eligible_total:4,dominated_total:2},choices:[{name:'Dosa',restaurant_name:'Test restaurant',eta_minutes:20,allergens:[],subtotal_inr:120,rating:4.7,pareto_labels:['balanced'],pareto_evidence:{normalized_regret:{price:0.25,eta:0.5,rating:0}}}],filters:{diet:'veg',quantity:1,exclude:[]}});
 assert.match($('decision').textContent,/Pareto frontier.*Non-dominated total.*2.*Dominated.*2.*price regret 25%/);
 receive({answer:'Hypothetical',decision:{kind:'what_if',baseline:{count:3,min_subtotal_inr:90,min_eta_minutes:20,max_rating:4.5},comparisons:[{field:'max_total',requested:500,effective:275,count_delta:9,metrics:{count:12,min_subtotal_inr:90,min_eta_minutes:18,max_rating:4.8}}]},choices:[]});
 assert.match($('decision').textContent,/What-if comparison.*3 matches.*500.*effective 275.*12 matches.*No changes applied/);
 assert.ok($('decision').textContent.includes("count change: +9"));
 receive({answer:'Proposals',decision:{kind:'negotiation',baseline_count:0,proposals:[{field:'max_total',current:100,proposed:120,matches_at_minimum:2}]}});
 assert.match($('decision').textContent,/Preference negotiation.*100 → 120.*approval required/);
 receive({answer:'No matching dish',decision:{kind:'literal',total:0,availability:{first_blocker:'budget',stages:{city:500,open:475,name_cuisine_restaurant:20,diet:12,allergens:9,spice:9,budget:0,eta:0}}},choices:[]});
 assert.match($('decision').textContent,/Availability inspector.*First empty stage: Total budget.*Catalogue city: 500.*Total budget: 0.*No constraints changed/);
 receive({problem:'Interrupted'});assert.match($('decision').textContent,/no current evidence/);
 receive({answer:'Checkout outcome uncertain',choices:[],recovery_pending:true});
 assert.ok(historyBox.textContent.includes('Recover checkout'));
 receive({cart:{items:[{name:'Dosa',quantity:1,unit_inr:100,line_inr:100}],total_inr:100},quote:{total_inr:100},recovery_pending:true});
 assert.ok(cart.textContent.includes('Recover checkout'));
 assert.ok(!cart.textContent.includes('Confirm'));

 receive({answer:'Recovered search',choices:[],model_route:{recovered:true,attempts:[{model:'primary',outcome:'provider_server',status:503},{model:'backup',outcome:'schema_valid',status:null}]}});
 assert.match(historyBox.textContent,/Backup model used.*primary.*HTTP 503.*backup.*schema valid/);
 receive({answer:'No matches',choices:[],offer_alternatives:true});
 assert.match(historyBox.textContent,/Find alternatives/);
 receive({answer:'No matching cuisine',choices:[],offer_other_cuisines:true});
 assert.match(historyBox.textContent,/Explore other cuisines/);
 receive({answer:'Other cuisine',choices:[{name:'Dosa',restaurant_name:'Test restaurant',eta_minutes:20,allergens:[],subtotal_inr:149,alternative_reasons:['Other cuisine; not equivalent']}],filters:{q:'',cuisine:'Desserts',diet:'veg',quantity:1,exclude:['tree_nut']},alternative_mode:true});
 assert.match(historyBox.textContent,/No tree_nut/);
 assert.ok(!historyBox.textContent.includes('Desserts'));

 receive({answer:'Alternatives',choices:[{name:'Dosa',restaurant_name:'Test restaurant',eta_minutes:20,allergens:[],subtotal_inr:272,alternative_reasons:['Different dish; no verified similarity']}],filters:{q:'pizza',diet:'veg',quantity:1,exclude:[]},alternative_mode:true});
 assert.match(historyBox.textContent,/Dosa.*Different dish; no verified similarity/);
 assert.equal(calls.find(x=>x.url==='/chat').opts.headers['X-Session'],'session-test');
 showCart({cart:{items:[{name:'Dosa',quantity:1}],total_inr:272},quote:{total_inr:272,eta_minutes:20,restaurant_id:'R001',delivery:{lat:18.52,lng:73.85}}});
 assert.match(cart.textContent,/Confirm ₹272/);
 assert.ok(cart.textContent.includes("Compare cheaper / faster"));
 receive({answer:'Cart alternatives',choices:[],cart_options:[{restaurant_name:'Royal Co',total_inr:200}]});
 assert.match(historyBox.textContent,/Switch to Royal Co.*200/);
 assert.equal($('cartCount').textContent,'1');
 showCart({cart:{items:[{name:'Dal',quantity:2,unit_inr:50,line_inr:100},{name:'Rice',quantity:2,unit_inr:60,line_inr:120}],total_inr:220},group:true});
 assert.match(cart.textContent,/Dal.*Rice.*220/);
 assert.equal($('cartCount').textContent,'4');
 receive({answer:'Choose group meal',choices:[],meals:[{restaurant_name:'Group test',people:2,items:[{name:'Dal',quantity:2,allergens:[]}],total_inr:100,eta_minutes:20}]});
 assert.match(historyBox.textContent,/Group test.*Add meal/);
 showCart({cart:{items:[],total_inr:0},order:'test-receipt'});
 assert.match(cart.textContent,/test-receipt.*Track order/);
 $('profileToggle').onclick();$('city').value='Delhi';$('closeProfile').onclick();$('profileToggle').onclick();
 assert.equal($('city').value,'Pune');
 const preExpiry=calls.filter(x=>x.url==='/chat').length;expireSession();await send('cart');assert.equal(session,'');assert.equal($('chatMain').hidden,true);assert.match($('accountError').textContent,/session ended/i);assert.ok(!$('orderHistoryList').textContent.includes('receipt-fixture'));assert.equal(calls.filter(x=>x.url==='/chat').length,preExpiry+1);
})()`,context);
 console.log('UI_RENDER_CHECK_OK');
})().catch(e=>{console.error(e);process.exitCode=1});
