"use strict";
// Voiceover runs on the simulation clock. Spoken cues can slow playback.
let voiceEnabled=false, voiceSession=null, attachedAudio={};

function clearVoice() {
  const old=voiceSession;
  voiceSession=null;
  if(old?.audio) {old.audio.pause();old.audio.removeAttribute("src");old.audio.load();}
  if(old?.url) URL.revokeObjectURL(old.url);
  if(old?.utterance && "speechSynthesis" in window) window.speechSynthesis.cancel();
}
function pauseVoice() {
  if(!voiceSession)return;
  voiceSession.audio?.pause();
  if(voiceSession.utterance && "speechSynthesis" in window) window.speechSynthesis.pause();
}
function resumeVoice() {
  if(!voiceSession || voiceSession.done)return;
  if(voiceSession.needsSpeech) {voiceSession.needsSpeech=false;speakCue(voiceSession);return;}
  if(voiceSession.audio) playAudio(voiceSession);
  if(voiceSession.utterance && "speechSynthesis" in window) window.speechSynthesis.resume();
}
function playAudio(session) {
  const promise=session.audio.play();
  if(promise) promise.catch(()=>{
    if(voiceSession!==session || !playing)return;
    session.audio.pause();session.audio=null;
    speakCue(session);
  });
}
function speakCue(session) {
  if(!("speechSynthesis" in window) || !("SpeechSynthesisUtterance" in window)) {
    session.done=true;$("voiceHint").textContent="Voice synthesis is unavailable. Attach an audio clip to this cue.";
    return;
  }
  const utterance=new SpeechSynthesisUtterance(session.cue.text);
  utterance.lang=run.narration.language;
  utterance.rate=session.rate;
  const voices=window.speechSynthesis.getVoices();
  if($("voiceChoice").value!=="") utterance.voice=voices[Number($("voiceChoice").value)]||null;
  session.utterance=utterance;
  utterance.onend=()=>{if(voiceSession===session)session.done=true;};
  utterance.onerror=()=>{
    if(voiceSession===session) {
      session.done=true;$("voiceHint").textContent="Voice playback failed. Try another voice or attach audio.";
    }
  };
  window.speechSynthesis.resume();
  window.speechSynthesis.speak(utterance);
}
function beginVoice(cue, speed) {
  clearVoice();
  const rate=Math.max(0.75,Math.min(1.5,speed));
  const span=cue.end-playTime;
  const estimate=0.4+cue.text.trim().split(/\s+/).length*60/150;
  const session={cue,rate,span,done:false,wall:0,
    duration:Math.max(span/speed,estimate/rate)};
  voiceSession=session;
  function attach(source) {
    session.audio=new Audio(source);
    session.audio.playbackRate=rate;
    session.audio.onloadedmetadata=()=>{
      if(voiceSession===session && Number.isFinite(session.audio?.duration)) {
        session.duration=Math.max(span/speed,session.audio.duration/rate);
      }
    };
    session.audio.onended=()=>{if(voiceSession===session)session.done=true;};
    if(playing) playAudio(session);
  }
  if(cue.audio) attach(cue.audio);
  else if(run.local_speech && $("voiceChoice").value==="") {
    session.loading=true;
    fetch("/speech",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({text:cue.text,language:run.narration.language})})
      .then(response=>{if(!response.ok)throw Error("Local voice unavailable");return response.blob();})
      .then(blob=>{
        if(voiceSession!==session)return;
        session.loading=false;session.url=URL.createObjectURL(blob);attach(session.url);
      }).catch(()=>{
        if(voiceSession!==session)return;
        session.loading=false;
        if(playing) speakCue(session); else session.needsSpeech=true;
      });
  } else speakCue(session);
}
function cueAt(time) {
  return run?.narration?.cues.find(c=>time>=c.start && time<c.end);
}
function advanceNarrated(dt, speed) {
  if(voiceSession) {
    const session=voiceSession;
    if(session.loading)return;
    session.wall+=dt;
    playTime=Math.min(session.cue.end,playTime+dt*session.span/session.duration);
    if(session.wall>Math.max(30,session.duration*4+15) && !session.done) {
      pauseVoice();
      if(session.utterance)window.speechSynthesis.cancel();
      session.done=true;$("voiceHint").textContent="Voiceover timed out. Continuing playback.";
    }
    if(playTime>=session.cue.end && session.done) clearVoice();
    return;
  }
  const cue=voiceSession?.cue||cueAt(playTime);
  if(cue) {beginVoice(cue,speed);return;}
  const next=run.narration?.cues.find(c=>c.start>playTime);
  playTime=Math.min(next?next.start:run.samples.at(-1).time,playTime+dt*speed);
}
function updateVoiceText() {
  if(!run)return;
  const cue=cueAt(playTime);
  const text=cue?.text||"No narration at this point in the lesson.";
  if($("voiceText").textContent!==text)$("voiceText").textContent=text;
}
function loadNarration() {
  clearVoice();
  const script=run.narration||{language:"en-US",cues:[]};
  $("voiceChoice").options[0].textContent=run.local_speech?"Local voice":"Browser default";
  attachedAudio={};
  const editable=JSON.parse(JSON.stringify(script));
  editable.cues.forEach((cue,i)=>{if(cue.audio){attachedAudio[i]=cue.audio;delete cue.audio;}});
  $("narrationPlan").value=JSON.stringify(editable,null,2);
  refreshAudioCues();
  updateVoiceText();
}
function refreshAudioCues() {
  const select=$("audioCue"),old=select.value;
  select.replaceChildren();
  let cues;
  try {cues=JSON.parse($("narrationPlan").value).cues;} catch {cues=[];}
  if(!Array.isArray(cues))cues=[];
  cues.forEach((cue,i)=>{
    const opt=document.createElement("option");opt.value=String(i);
    opt.textContent="Cue "+(i+1)+" · "+Number(cue.start).toFixed(2)+" s"+(attachedAudio[i]?" · audio":"");
    select.append(opt);
  });
  if([...select.options].some(o=>o.value===old))select.value=old;
  $("audioInfo").textContent=attachedAudio[select.value]?"Audio attached to selected cue.":"Speech synthesis is used without an audio clip.";
}
function initVoice() {
  $("voiceToggle").onclick=()=>{
    voiceEnabled=!voiceEnabled;
    $("voiceToggle").textContent=voiceEnabled?"Voice on":"Voice off";
    $("voiceToggle").setAttribute("aria-pressed",String(voiceEnabled));
    if(!voiceEnabled) clearVoice();
    else if(playing) {const cue=cueAt(playTime);if(cue)beginVoice(cue,Number($("speed").value));}
    $("voiceHint").textContent=voiceEnabled?"Playback follows the narration pace.":"Enable voiceover to hear the timed explanation.";
  };
  const synth=window.speechSynthesis;
  function voices() {
    if(!synth)return;
    const select=$("voiceChoice"),old=select.value;
    select.replaceChildren(new Option("Default voice",""));
    synth.getVoices().forEach((v,i)=>select.add(new Option(v.name+" · "+v.lang,String(i))));
    if([...select.options].some(o=>o.value===old))select.value=old;
  }
  if(synth) {voices();synth.addEventListener("voiceschanged",voices);}
  else $("voiceChoice").disabled=true;
  $("narrationPlan").oninput=refreshAudioCues;
  $("audioCue").onchange=refreshAudioCues;
  $("audioFile").onchange=event=>{
    const file=event.target.files[0],i=$("audioCue").value;
    if(!file || i==="")return;
    if(file.size>5000000){$("audioInfo").textContent="Choose an audio clip under 5 MB.";return;}
    const types={"audio/x-wav":"audio/wav","audio/wave":"audio/wav"};
    const type=types[file.type]||file.type;
    if(!["audio/mpeg","audio/wav","audio/ogg","audio/mp4","audio/webm"].includes(type)) {
      $("audioInfo").textContent="Unsupported audio format.";return;
    }
    const reader=new FileReader();
    reader.onload=()=>{attachedAudio[i]=String(reader.result).replace(/^data:[^;]+/,"data:"+type);refreshAudioCues();};
    reader.onerror=()=>{$("audioInfo").textContent="Could not read the audio file.";};
    reader.readAsDataURL(file);
    event.target.value="";
  };
  $("applyNarration").onclick=async()=>{
    if(!spec)return;
    try {
      const script=JSON.parse($("narrationPlan").value);
      script.cues.forEach((cue,i)=>{if(attachedAudio[i])cue.audio=attachedAudio[i];});
      const next=clone(spec);next.narration=script;
      await requestRun(next);
    } catch(error){status("Narration · "+error.message,true);}
  };
  document.addEventListener("visibilitychange",()=>{if(document.hidden && playing)stop();});
}
