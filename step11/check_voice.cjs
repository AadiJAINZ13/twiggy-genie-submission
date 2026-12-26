const assert=require('node:assert/strict');
const {create}=require('./voice.js');
let instance,transcript='',status='',listening=false,canRecord=true,lang='hi-IN',timer,utterance,spoken=0;
class Recognition{
 constructor(){instance=this;}
 start(){this.started=true;}
 abort(){this.aborted=true;}
}
class Utterance{constructor(text){this.text=text;}}
const host={SpeechRecognition:Recognition,SpeechSynthesisUtterance:Utterance,
 setTimeout(fn){timer=fn;return 1},clearTimeout(){timer=null},
 speechSynthesis:{getVoices:()=>[{lang:'hi-IN',localService:false},{lang:'en-IN',localService:true}],cancel(){},speak(u){utterance=u;spoken++}}};
const ui={canRecord:()=>canRecord,read:()=>transcript,write:t=>{transcript=t},language:()=>lang,
 status:t=>{status=t},listening:x=>{listening=x}};
const v=create(host,ui);
function result(rec,text,final=true){rec.onresult({resultIndex:0,results:[Object.assign([{transcript:text}],{isFinal:final})]})}
assert.equal(v.available,true);
v.start();assert.equal(instance.lang,'hi-IN');assert.equal(listening,true);
result(instance,'spicy veg under 300',false);assert.equal(transcript,'');
result(instance,'spicy veg under 300');assert.equal(transcript,'spicy veg under 300');
assert.equal(listening,false);assert.equal(instance.aborted,true);assert.match(status,/Review/);
assert.equal(v.beforeSubmit(transcript),true);
transcript='';v.start();result(instance,'confirm again');assert.equal(v.beforeSubmit(transcript),false);
assert.match(status,/cart confirmation/);
v.reset();transcript='';v.start();const late=instance;v.stop();result(late,'confirm');assert.equal(transcript,'');
v.start();transcript='typed message';result(instance,'replace');assert.equal(transcript,'typed message');
v.start();assert.match(status,/Clear or send/);
transcript='';v.start();timer();assert.match(status,/timed out/);
v.start();instance.onerror();assert.match(status,/unavailable/);
v.start();result(instance,'x'.repeat(601));assert.equal(transcript,'');assert.match(status,/too long/);
v.start();assert.equal(v.beforeSubmit('test'),false);assert.equal(v.active(),false);
v.start();canRecord=false;result(instance,'late after logout');assert.equal(transcript,'');canRecord=true;
v.setReply('Hello');v.speak();assert.equal(spoken,1);assert.equal(utterance.voice.localService,true);assert.equal(utterance.text,'Hello');
v.reset();v.speak();assert.equal(spoken,1);
const unsupported=create({...host,SpeechRecognition:undefined},ui);assert.equal(unsupported.available,false);
unsupported.start();assert.match(status,/unavailable/);
console.log('VOICE_CHECK_OK: final transcript only; manual submit; cart confirmation; cancel/timeout/stale callbacks; local-only playback; unsupported browser');
