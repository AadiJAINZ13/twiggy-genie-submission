/* Optional browser speech input. No audio upload to Twiggy and no auto-submit. */
(function(root){
 'use strict';
 function create(host,ui){
  const Recognition=host.SpeechRecognition||host.webkitSpeechRecognition;
  let current=null,timer=null,lastReply='',draft=false;
  function finish(message,abort=true){
   const old=current;current=null;
   if(timer!==null){host.clearTimeout(timer);timer=null}
   if(old&&abort){try{old.abort()}catch(_){}}
   ui.listening(false);
   if(message)ui.status(message);
  }
  function stopOutput(){try{host.speechSynthesis?.cancel()}catch(_){}}
  function reset(){finish('');stopOutput();lastReply='';draft=false;ui.status('');}
  function start(){
   if(current){finish('Recording cancelled.');return}
   if(!Recognition){ui.status('Voice input unavailable in this browser. Type your request.');return}
   if(!ui.canRecord())return;
   if(ui.read().trim()){ui.status('Clear or send your current draft before using the microphone.');return}
   stopOutput();
   let recognizer;
   try{
    recognizer=new Recognition();
    recognizer.lang=ui.language()==='hi-IN'?'hi-IN':'en-IN';
    recognizer.continuous=false;recognizer.interimResults=false;recognizer.maxAlternatives=1;
    current=recognizer;
    recognizer.onresult=event=>{
     if(current!==recognizer)return;
     if(!ui.canRecord()||ui.read().trim()){finish('Recording discarded; existing draft kept.');return}
     const parts=[];
     for(let i=event.resultIndex||0;i<event.results.length;i++){
      const result=event.results[i];
      if(result.isFinal&&typeof result[0]?.transcript==='string')parts.push(result[0].transcript);
     }
     const text=parts.join(' ').trim();
     if(!text)return;
     if(text.length>600){finish('Voice request too long. Try a shorter request.');return}
     draft=true;ui.write(text);
     finish('Review and edit the transcript, then press Send. Confirm orders using the cart button.');
    };
    recognizer.onerror=()=>{if(current===recognizer)finish('Microphone or recognition unavailable. Type your request.');};
    recognizer.onend=()=>{if(current===recognizer)finish('No final transcript. Try again or type.',false);};
    ui.listening(true);ui.status('Listening… click Mic again to cancel.');
    timer=host.setTimeout(()=>{if(current===recognizer)finish('Recording timed out. Try again.');},20000);
    recognizer.start();
   }catch(_){finish('Cannot start microphone. Check permission or type your request.');}
  }
  function beforeSubmit(text){
   if(current){finish('Recording cancelled. Review your message first.');return false}
   if(draft&&/^(confirm|confirm again)$/i.test(text.trim())){
    ui.status('Use the visible cart confirmation button after reviewing the order.');return false;
   }
   draft=false;ui.status('');return true;
  }
  function setReply(text){lastReply=typeof text==='string'?text.slice(0,600):'';}
  function speak(){
   if(!ui.canRecord()||current)return;
   if(!lastReply){ui.status('No reply to read yet.');return}
   try{
    const synth=host.speechSynthesis,U=host.SpeechSynthesisUtterance;
    if(!synth||!U)throw Error();
    // Only on-device voices; avoid sending reply text to a remote synthesis service.
    const voices=synth.getVoices().filter(v=>v.localService===true);
    const voice=voices.find(v=>v.lang===ui.language())||voices.find(v=>v.lang.startsWith('en'))||voices[0];
    if(!voice){ui.status('No local voice available. Read the reply on screen.');return}
    stopOutput();const utterance=new U(lastReply);utterance.voice=voice;utterance.lang=voice.lang;
    utterance.onerror=()=>ui.status('Speech playback unavailable.');
    synth.speak(utterance);
   }catch(_){ui.status('Speech playback unavailable. Read the reply on screen.');}
  }
  return {start,stop:()=>finish('Recording cancelled.'),reset,beforeSubmit,setReply,speak,stopOutput,
          available:!!Recognition,active:()=>current!==null};
 }
 const api={create};
 if(typeof module==='object'&&module.exports)module.exports=api;
 else root.TwiggyVoice=api;
})(typeof globalThis==='object'?globalThis:this);
