"use strict";
const $ = id => document.getElementById(id);
const canvas = $("scene"), gl = canvas.getContext("webgl", {antialias:true});
let spec, run, index = 0, playing = false, playTime = 0, lastFrame = 0;
let selected = "", meshes = {}, program, locations, target = [0,0,2], distance = 12;
let azimuth = -1.05, elevation = 0.48;
let guided = true, guidedPose = null;
let showPath = true;
const add = (a,b) => a.map((v,i)=>v+b[i]);
const sub = (a,b) => a.map((v,i)=>v-b[i]);
const mul = (a,k) => a.map(v=>v*k);
const dot = (a,b) => a.reduce((s,v,i)=>s+v*b[i],0);
const cross = (a,b) => [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const norm = a => mul(a,1/(Math.hypot(...a)||1));
const clone = a => JSON.parse(JSON.stringify(a));
function syncThemeButton() {
  const dark=document.documentElement.dataset.theme==="dark";
  $("theme").innerHTML=dark?"☾ <span>Dark</span>":"◐ <span>Light</span>";
  $("theme").setAttribute("aria-label",dark?"Switch to light mode":"Switch to dark mode");
}
$("theme").onclick=()=>{
  const theme=document.documentElement.dataset.theme==="dark"?"light":"dark";
  document.documentElement.dataset.theme=theme;
  try {localStorage.setItem("simbridge-theme",theme);} catch {}
  syncThemeButton();
  if(run) updateUI();
};
syncThemeButton();
function status(message, error=false) {
  $("status").textContent = message;
  $("status").classList.toggle("error",error);
}
function shader(type, source) {
  const s=gl.createShader(type); gl.shaderSource(s,source); gl.compileShader(s);
  if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
  return s;
}
function initGL() {
  if(!gl) throw Error("WebGL is required for the 3D viewer.");
  const vs = shader(gl.VERTEX_SHADER,`
    attribute vec3 aPos; attribute vec3 aNormal;
    uniform vec4 uQuat; uniform vec3 uPos, uEye, uRight, uUp, uForward;
    uniform float uAspect, uLit;
    varying float light;
    vec3 rotate(vec3 v) {
      vec3 q=uQuat.yzw;
      return v+2.0*cross(q,cross(q,v)+uQuat.x*v);
    }
    void main() {
      vec3 p=rotate(aPos)+uPos-uEye;
      float z=dot(p,uForward);
      float f=1.65;
      gl_Position=vec4(dot(p,uRight)*f/uAspect,dot(p,uUp)*f,
                       1.0001*z-0.02,z);
      vec3 normal=normalize(rotate(aNormal));
      vec3 lamp=normalize(vec3(0.4,-0.5,1.0));
      vec3 view=normalize(uEye-(rotate(aPos)+uPos));
      float d=max(dot(normal,lamp),0.0);
      float shine=pow(max(dot(normal,normalize(lamp+view)),0.0),32.0);
      light=mix(1.0,0.35+0.60*d+0.5*shine,uLit);
    }`);
  const fs=shader(gl.FRAGMENT_SHADER,`precision mediump float;
    uniform vec3 uColor; varying float light;
    void main(){gl_FragColor=vec4(uColor*light,1.0);}`);
  program=gl.createProgram(); gl.attachShader(program,vs); gl.attachShader(program,fs);
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program); locations={};
  for(const name of ["uQuat","uPos","uEye","uRight","uUp","uForward","uAspect","uLit","uColor"])
    locations[name]=gl.getUniformLocation(program,name);
  for(const name of ["aPos","aNormal"]) locations[name]=gl.getAttribLocation(program,name);
  gl.enable(gl.DEPTH_TEST);
}
function mesh(vertices, mode) {
  const buffer=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
  gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.STATIC_DRAW);
  return {buffer,count:vertices.length/6,mode,vertices};
}
function vertex(out,p,n){out.push(...p,...n);}
function sphereMesh() {
  const out=[];
  function point(i,j) {
    const a=Math.PI*i/20,b=2*Math.PI*j/32;
    return [Math.sin(a)*Math.cos(b),Math.sin(a)*Math.sin(b),Math.cos(a)];
  }
  for(let i=0;i<20;i++)for(let j=0;j<32;j++)
    for(const [a,b] of [[i,j],[i+1,j],[i+1,j+1],[i,j],[i+1,j+1],[i,j+1]]) {
      const p=point(a,b); vertex(out,p,p);
    }
  return mesh(out,gl.TRIANGLES);
}
function boxMesh() {
  const out=[];
  for(let axis=0;axis<3;axis++) for(const sign of [-1,1]) {
    const n=[0,0,0]; n[axis]=sign;
    const corners=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([a,b])=>{
      const p=[0,0,0]; p[axis]=sign; p[(axis+1)%3]=a; p[(axis+2)%3]=b; return p;
    });
    for(const i of [0,1,2,0,2,3]) vertex(out,corners[i],n);
  }
  return mesh(out,gl.TRIANGLES);
}
function planeMesh() {
  const out=[];
  for(const p of [[-1,-1,0],[1,-1,0],[1,1,0],[-1,-1,0],[1,1,0],[-1,1,0]])
    vertex(out,p,[0,0,1]);
  return mesh(out,gl.TRIANGLES);
}
function gridMesh() {
  const out=[],n=[0,0,1];
  for(let i=-20;i<=20;i++) {
    for(const p of [[i,-20,0],[i,20,0],[-20,i,0],[20,i,0]]) vertex(out,p,n);
  }
  return mesh(out,gl.LINES);
}
function draw(m,pos,quat,color,lit) {
  gl.bindBuffer(gl.ARRAY_BUFFER,m.buffer);
  gl.enableVertexAttribArray(locations.aPos); gl.enableVertexAttribArray(locations.aNormal);
  gl.vertexAttribPointer(locations.aPos,3,gl.FLOAT,false,24,0);
  gl.vertexAttribPointer(locations.aNormal,3,gl.FLOAT,false,24,12);
  gl.uniform3fv(locations.uPos,pos); gl.uniform4fv(locations.uQuat,quat);
  gl.uniform3fv(locations.uColor,color); gl.uniform1f(locations.uLit,lit);
  gl.drawArrays(m.mode,0,m.count);
}
// Scale meshes in local space, before the quaternion rotation.
function scaledMesh(base,scale) {
  gl.bindBuffer(gl.ARRAY_BUFFER,base.buffer);
  const data=new Float32Array(base.count*6);
  // Geometry is cached as CPU vertices when scaled meshes are created.
  if(!base.vertices) {
    // WebGL 1 has no buffer readback. Geometry is generated at unit size below.
    throw Error("Missing mesh vertices");
  }
  data.set(base.vertices);
  for(let i=0;i<data.length;i+=6)for(let j=0;j<3;j++) data[i+j]*=scale[j];
  return mesh(data,base.mode);
}
function fitCamera() {
  const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];
  for(const sample of run.samples) for(const obj of spec.scene.objects) {
    if(obj.shape.type==="plane") continue;
    const p=sample.bodies[obj.name].position;
    for(let i=0;i<3;i++){lo[i]=Math.min(lo[i],p[i]);hi[i]=Math.max(hi[i],p[i]);}
  }
  if(!Number.isFinite(lo[0])) {target=[0,0,0];distance=12;return;}
  target=mul(add(lo,hi),0.5);
  distance=Math.max(4,Math.hypot(...sub(hi,lo))*1.15+1.5);
}
function drawScene() {
  if(!run || !gl || !program) return;
  const dpr=Math.min(devicePixelRatio||1,2);
  const w=Math.max(1,Math.round(canvas.clientWidth*dpr)), h=Math.max(1,Math.round(canvas.clientHeight*dpr));
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
  gl.viewport(0,0,w,h); gl.clearColor(0,0,0,0);
  gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  const dir=[Math.cos(elevation)*Math.cos(azimuth),Math.cos(elevation)*Math.sin(azimuth),Math.sin(elevation)];
  const sample=run.samples[index];
  const lightTheme=document.documentElement.dataset.theme==="light";
  guidedPose=guided?cameraAt(run.camera_plan,{...sample,time:playing?playTime:sample.time}):null;
  const look=guidedPose?guidedPose.target:target;
  const eye=guidedPose?guidedPose.eye:add(target,mul(dir,distance)),forward=norm(sub(look,eye));
  const right=norm(cross(forward,Math.abs(forward[2])>0.999?[0,1,0]:[0,0,1]));
  const up=norm(cross(right,forward));
  gl.uniform3fv(locations.uEye,eye);gl.uniform3fv(locations.uRight,right);
  gl.uniform3fv(locations.uUp,up);gl.uniform3fv(locations.uForward,forward);
  gl.uniform1f(locations.uAspect,w/h);
  for(const obj of spec.scene.objects) {
    const body=sample.bodies[obj.name]; if(!body)continue;
    const selectedBody=obj.name===selected;
    const color=selectedBody?(lightTheme?[0.34,0.66,0.25]:[0.73,0.97,0.48]):[0.67,0.60,0.98];
    if(obj.shape.type==="plane") {
      // Grid lies in the plane's local XY coordinates.
      draw(meshes.plane,body.position,body.orientation,
        lightTheme?[0.77,0.81,0.90]:[0.13,0.13,0.21],1);
      const pos=add(body.position,rotate([0,0,0.005],body.orientation));
      draw(meshes.grid,pos,body.orientation,
        lightTheme?[0.61,0.66,0.78]:[0.24,0.25,0.37],0);
    } else {
      const m=meshes.objects[obj.name];
      if(m) draw(m,body.position,body.orientation,color,1);
    }
  }
  const anchor={spring:"anchor",pendulum:"pivot",circular_motion:"center"}[spec.mechanics?.kind];
  if(anchor && sample.bodies[anchor] && sample.bodies.body && meshes.link) {
    const points=[sample.bodies[anchor].position,sample.bodies.body.position];
    const vertices=new Float32Array(points.flatMap(p=>[...p,0,0,1]));
    gl.bindBuffer(gl.ARRAY_BUFFER,meshes.link.buffer);
    gl.bufferData(gl.ARRAY_BUFFER,vertices,gl.DYNAMIC_DRAW);
    draw(meshes.link,[0,0,0],[1,0,0,0],lightTheme?[0.28,0.34,0.49]:[0.72,0.72,0.92],0);
  }
  if(showPath && meshes.path) {
    draw(meshes.path,[0,0,0],[1,0,0,0],
      lightTheme?[0.24,0.50,0.16]:[0.73,0.97,0.48],0);
  }
}
function buildPath() {
  if(meshes.path) {gl.deleteBuffer(meshes.path.buffer);meshes.path=null;}
  if(!run || !selected)return;
  const vertices=[];
  for(const sample of run.samples) {
    const body=sample.bodies[selected];
    if(body) vertex(vertices,body.position,[0,0,1]);
  }
  if(vertices.length) meshes.path=mesh(vertices,gl.LINE_STRIP);
}
function cameraAt(plan,sample) {
  const frames=plan.keyframes, time=sample.time;
  let a=frames[0],b=a;
  for(const frame of frames) {
    if(frame.time<=time){a=b=frame;} else {b=frame;break;}
  }
  let t=b.time===a.time?0:Math.max(0,Math.min(1,(time-a.time)/(b.time-a.time)));
  t=t*t*(3-2*t);
  const resolve=(frame,field)=>add(frame[field],frame.focus?sample.bodies[frame.focus].position:[0,0,0]);
  const mix=field=>{const x=resolve(a,field),y=resolve(b,field);return add(x,mul(sub(y,x),t));};
  return {eye:mix("eye"),target:mix("target"),
    caption:plan.captions.find(c=>time>=c.start&&time<c.end)?.text||""};
}
function setGuided(value) {
  if(!value&&guided&&guidedPose) {
    target=guidedPose.target.slice();
    const d=sub(guidedPose.eye,target);
    distance=Math.max(0.5,Math.hypot(...d));
    azimuth=Math.atan2(d[1],d[0]);
    elevation=Math.asin(Math.max(-1,Math.min(1,d[2]/distance)));
  }
  guided=value;
  $("guided").setAttribute("aria-pressed",String(value));
  $("guided").innerHTML='<svg><use href="#camera"/></svg>'+(value?"Guided camera":"Free camera");
  updateGuide();
}
function updateGuide() {
  if(!run)return;
  const pose=cameraAt(run.camera_plan,run.samples[index]);
  $("caption").textContent=guided?(pose.caption||"Explore the simulation from the guided camera."):"Free camera · Drag to orbit and scroll to zoom.";
  $("caption").parentElement.classList.toggle("free",!guided);
}
function jumpShot(direction) {
  if(!run)return;
  stop();clearVoice();setGuided(true);
  const frames=run.camera_plan.keyframes, now=run.samples[index].time;
  const time=direction>0?(frames.find(f=>f.time>now+1e-8)||frames.at(-1)).time:
    ([...frames].reverse().find(f=>f.time<now-1e-8)||frames[0]).time;
  index=run.samples.findIndex(s=>s.time>=time);
  if(index<0)index=run.samples.length-1;
  playTime=run.samples[index].time;updateUI();
}
function rotate(v,q) {
  const u=q.slice(1), c=cross(u,v);
  return add(v,mul(cross(u,add(c,mul(v,q[0]))),2));
}
function buildMeshes() {
  if(meshes.objects) for(const m of Object.values(meshes.objects)) gl.deleteBuffer(m.buffer);
  meshes.objects={};
  for(const obj of spec.scene.objects) {
    if(obj.shape.type==="sphere") {
      const r=obj.shape.radius;
      meshes.objects[obj.name]=scaledMesh(meshes.sphere,[r,r,r]);
    } else if(obj.shape.type==="box") {
      meshes.objects[obj.name]=scaledMesh(meshes.box,mul(obj.shape.size,0.5));
    }
  }
}
function vectorText(v){return v.map(n=>Number(n.toPrecision(7))).join(", ");}
function parseVector(text) {
  const v=text.split(",").map(s=>s.trim()).map(s=>s===""?NaN:Number(s));
  if(v.length!==3||!v.every(Number.isFinite)) throw Error("Enter three numbers separated by commas.");
  return v;
}
function selectedObject(){return spec.scene.objects.find(o=>o.name===selected);}
const PARAM_UNITS={angle:"rad",friction:"",mass:"kg",mass1:"kg",mass2:"kg",stiffness:"N/m",
  displacement:"m",initial_velocity:"m/s",length:"m",radius:"m",speed:"m/s",gap:"m",
  velocity1:"m/s",velocity2:"m/s",restitution:"",angular_velocity:"rad/s",
  angular_acceleration:"rad/s²",inertia:"kg·m²"};
function fillInputs() {
  const obj=selectedObject(), dynamic=obj && obj.mass>0;
  const model=spec.mechanics;
  document.querySelectorAll(".rigid-field").forEach(label=>{
    label.hidden=!!model;
    label.querySelectorAll("input,select").forEach(input=>{input.disabled=!!model;});
  });
  const container=$("mechanicsInputs");
  container.hidden=!model;container.replaceChildren();
  if(model) for(const [key,value] of Object.entries(model.parameters)) {
    const label=document.createElement("label"), input=document.createElement("input");
    label.textContent=key.replaceAll("_"," ")+" · "+(PARAM_UNITS[key]||"SI");
    input.type="number";input.step="any";input.required=true;input.value=value;input.dataset.parameter=key;
    label.append(input);container.append(label);
  }
  $("gravity").value=spec.scene.world.gravity[2];
  $("duration").value=Number((spec.steps*spec.scene.world.timestep).toPrecision(8));
  for(const id of ["mass","shape","dimensions","position","rotation","initialVelocity","friction"]) $(id).disabled=!!model || !dynamic;
  $("mass").value=dynamic?obj.mass:1;
  $("shape").value=obj?.shape.type==="box"?"box":"sphere";
  $("dimensions").value=obj?.shape.type==="box"?vectorText(obj.shape.size):String(obj?.shape.radius||0.25);
  $("position").value=obj?vectorText(obj.position):"0, 0, 0";
  $("rotation").value=obj?vectorText(obj.rotation):"0, 0, 0";
  $("initialVelocity").value=vectorText(spec.velocities?.[selected]?.[0]||[0,0,0]);
  $("friction").value=obj?obj.friction:0.5;
}
function install(nextSpec,nextRun) {
  clearVoice();
  playing=false; $("play").textContent="▶ Play";
  spec=nextSpec;run=nextRun;spec.camera_plan=run.camera_plan;spec.narration=run.narration;index=0;playTime=run.samples[0].time;
  const old=selected;
  $("body").replaceChildren();
  for(const obj of spec.scene.objects) {
    const opt=document.createElement("option");opt.value=obj.name;opt.textContent=obj.name;
    $("body").append(opt);
  }
  selected=spec.scene.objects.some(o=>o.name===old)?old:
    (spec.scene.objects.find(o=>o.mass>0)||spec.scene.objects[0]).name;
  $("body").value=selected;
  $("scrub").max=run.samples.length-1;
  $("cameraPlan").value=JSON.stringify(run.camera_plan,null,2);
  guided=true;guidedPose=null;
  $("guided").setAttribute("aria-pressed","true");
  $("guided").innerHTML='<svg><use href="#camera"/></svg>Guided camera';
  renderLessonSteps();
  fillInputs();buildMeshes();buildPath();fitCamera();loadNarration();updateUI();
  status("Ready · "+run.metadata.engine+" "+run.metadata.engine_version);
}
async function requestRun(nextSpec) {
  clearVoice();
  playing=false;$("play").textContent="▶ Play";status("Simulating…");$("run").disabled=true;
  try {
    const response=await fetch("/run",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify(nextSpec)});
    const data=await response.json();
    if(!response.ok) throw Error(data.error||"Simulation failed");
    install(nextSpec,data);
  } catch(error) {status("Run failed · "+error.message,true);throw error;}
  finally {$("run").disabled=false;}
}
function renderLessonSteps() {
  const steps=spec.lesson_steps||[], container=$("lessonSteps");
  $("lessonPanel").hidden=!steps.length;container.replaceChildren();
  steps.forEach((step,i)=>{
    const button=document.createElement("button");button.className="quiet lesson-step";
    const title=document.createElement("strong"), detail=document.createElement("span");
    title.textContent=(i+1)+". "+step.title;detail.textContent=step.text;
    button.append(title,detail);
    button.onclick=()=>{
      stop();clearVoice();
      index=run.samples.findIndex(s=>s.time>=step.start);
      if(index<0) index=run.samples.length-1;
      playTime=run.samples[index].time;updateUI();
    };
    container.append(button);
  });
}
function updateUI() {
  if(!run)return;
  const s=run.samples[index], b=s.bodies[selected];
  if(spec.lesson_steps) [...$("lessonSteps").children].forEach((button,i)=>{
    const step=spec.lesson_steps[i];
    button.setAttribute("aria-current",String(s.time>=step.start && (s.time<step.end || i===spec.lesson_steps.length-1)));
  });
  $("clock").textContent=s.time.toFixed(3)+" s";
  $("scrub").value=index;
  updateGuide();
  updateVoiceText();
  $("inspect").textContent=b?
    "Position (m)\n"+vectorText(b.position)+"\n\nVelocity (m/s)\n"+vectorText(b.linear_velocity)+
    "\n\nOrientation (w, x, y, z)\n"+vectorText(b.orientation)+
    "\n\nAngular velocity (rad/s)\n"+vectorText(b.angular_velocity):"No state";
  chart("height",s=>s.position[2],"m");
  chart("velocity",s=>Math.hypot(...s.linear_velocity),"m/s");
}
function chart(id,metric,unit) {
  const c=$(id),ctx=c.getContext("2d"),dpr=Math.min(devicePixelRatio||1,2);
  const w=Math.max(1,Math.round(c.clientWidth*dpr)),h=Math.max(1,Math.round(c.clientHeight*dpr));
  if(c.width!==w||c.height!==h){c.width=w;c.height=h;}
  ctx.setTransform(dpr,0,0,dpr,0,0);
  const W=w/dpr,H=h/dpr,L=43,R=10,T=12,B=24;
  ctx.clearRect(0,0,W,H);
  const vals=run.samples.map(s=>metric(s.bodies[selected]));
  let low=Infinity,high=-Infinity;
  for(const v of vals){low=Math.min(low,v);high=Math.max(high,v);}
  if(high-low<1e-9){low-=0.5;high+=0.5;}
  const t0=run.samples[0].time,t1=run.samples.at(-1).time;
  const x=t=>L+(t-t0)/(t1-t0||1)*(W-L-R);
  const y=v=>T+(high-v)/(high-low)*(H-T-B);
  const lightTheme=document.documentElement.dataset.theme==="light";
  ctx.font="11px system-ui";ctx.fillStyle=lightTheme?"#526078":"#9eb1c9";
  ctx.strokeStyle=lightTheme?"#d4dae6":"#314157";ctx.lineWidth=1;
  for(let i=0;i<=2;i++){
    const v=low+(high-low)*i/2, yy=y(v);
    ctx.beginPath();ctx.moveTo(L,yy);ctx.lineTo(W-R,yy);ctx.stroke();
    ctx.textAlign="right";ctx.fillText(v.toFixed(1),L-5,yy+4);
  }
  ctx.textAlign="left";ctx.fillText(t0.toFixed(1)+" s",L,H-5);
  ctx.textAlign="right";ctx.fillText(t1.toFixed(1)+" s",W-R,H-5);
  ctx.strokeStyle=lightTheme?"#51832c":"#bbf77b";ctx.lineWidth=2;ctx.beginPath();
  vals.forEach((v,i)=>{const xx=x(run.samples[i].time),yy=y(v);i?ctx.lineTo(xx,yy):ctx.moveTo(xx,yy);});
  ctx.stroke();
  ctx.fillStyle="#f7c76e";ctx.beginPath();ctx.arc(x(run.samples[index].time),y(vals[index]),3.5,0,Math.PI*2);ctx.fill();
}
function stop() {playing=false;pauseVoice();$("play").textContent="▶ Play";}
$("play").onclick=()=>{
  if(!run)return;
  if(playing){stop();return;}
  if(index===run.samples.length-1){clearVoice();index=0;playTime=run.samples[0].time;updateUI();}
  playing=true;lastFrame=0;$("play").textContent="Ⅱ Pause";
  if(voiceEnabled) {
    if(voiceSession) resumeVoice();
    else {const cue=cueAt(playTime);if(cue)beginVoice(cue,Number($("speed").value));}
  }
};
$("guided").onclick=()=>setGuided(!guided);
$("path").onclick=()=>{
  showPath=!showPath;$("path").setAttribute("aria-pressed",String(showPath));
};
$("prevShot").onclick=()=>jumpShot(-1);
$("nextShot").onclick=()=>jumpShot(1);
$("applyCamera").onclick=async()=>{
  if(!spec)return;
  try {
    const next=clone(spec);
    next.camera_plan=JSON.parse($("cameraPlan").value);
    await requestRun(next);
  } catch(error) {status("Camera plan · "+error.message,true);}
};
$("step").onclick=()=>{
  if(!run)return;stop();clearVoice();index=Math.min(index+1,run.samples.length-1);
  playTime=run.samples[index].time;updateUI();
};
$("reset").onclick=()=>{
  if(!run)return;stop();clearVoice();index=0;playTime=run.samples[0].time;updateUI();
};
$("scrub").oninput=()=>{
  if(!run)return;stop();clearVoice();index=Number($("scrub").value);playTime=run.samples[index].time;updateUI();
};
$("body").onchange=()=>{selected=$("body").value;fillInputs();buildPath();updateUI();};
$("shape").onchange=()=>{$("dimensions").value=$("shape").value==="box"?"1, 1, 1":"0.25";};
$("inputs").oninput=()=>{if(run){stop();status("Inputs changed · run to update",true);}};
$("inputs").onsubmit=async event=>{
  event.preventDefault();if(!spec)return;
  try {
    if(spec.mechanics) {
      const parameters={};
      $("mechanicsInputs").querySelectorAll("input").forEach(input=>{parameters[input.dataset.parameter]=Number(input.value);});
      parameters.gravity=[0,0,Number($("gravity").value)];
      parameters.duration=Number($("duration").value);parameters.timestep=spec.scene.world.timestep;
      const response=await fetch("/prepare",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({kind:spec.mechanics.kind,parameters})});
      const next=await response.json();
      if(!response.ok) throw Error(next.error||"Could not prepare model");
      await requestRun(next);return;
    }
    const next=clone(spec),obj=next.scene.objects.find(o=>o.name===selected);
    next.scene.world.gravity[2]=Number($("gravity").value);
    if(obj.mass>0) {
      obj.mass=Number($("mass").value);obj.position=parseVector($("position").value);
      obj.rotation=parseVector($("rotation").value);
      if($("shape").value==="box") obj.shape={type:"box",size:parseVector($("dimensions").value)};
      else {
        const radius=Number($("dimensions").value);
        if(!Number.isFinite(radius)||radius<=0) throw Error("Radius must be positive.");
        obj.shape={type:"sphere",radius};
      }
      obj.friction=Number($("friction").value);
      next.velocities[selected]=[parseVector($("initialVelocity").value),
        next.velocities[selected]?.[1]||[0,0,0]];
    }
    next.scene.revision++;
    delete next.camera_plan;
    delete next.narration;
    delete next.lesson_steps;
    next.steps=Math.max(1,Math.round(Number($("duration").value)/next.scene.world.timestep));
    next.sample_every=Math.max(1,Math.ceil(next.steps/400));
    await requestRun(next);
  } catch(error) {status(error.message,true);}
};
$("save").onclick=()=>{
  if(!spec)return;
  const url=URL.createObjectURL(new Blob([JSON.stringify(spec,null,2)],{type:"application/json"}));
  const a=document.createElement("a");a.href=url;a.download="simbridge-experiment.json";a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
};
$("load").onchange=async event=>{
  const file=event.target.files[0];if(!file)return;
  try {const next=JSON.parse(await file.text());next.velocities ||= {};await requestRun(next);}
  catch(error){status(error.message,true);}
  event.target.value="";
};
let drag=null;
canvas.oncontextmenu=e=>e.preventDefault();
canvas.onpointerdown=e=>{
  setGuided(false);drag=[e.clientX,e.clientY,e.shiftKey||e.button===2];
  canvas.setPointerCapture(e.pointerId);
};
canvas.onpointermove=e=>{
  if(!drag)return;
  const dx=e.clientX-drag[0],dy=e.clientY-drag[1];
  if(drag[2]) {
    const dir=[Math.cos(elevation)*Math.cos(azimuth),Math.cos(elevation)*Math.sin(azimuth),Math.sin(elevation)];
    const right=norm(cross([0,0,1],dir)),up=norm(cross(dir,right));
    target=add(target,add(mul(right,-dx*distance*0.0015),mul(up,dy*distance*0.0015)));
  } else {
    azimuth-=dx*0.008;
    elevation=Math.max(-1.35,Math.min(1.35,elevation+dy*0.008));
  }
  drag=[e.clientX,e.clientY,drag[2]];
};
canvas.onpointerup=canvas.onpointercancel=()=>{drag=null;};
canvas.addEventListener("wheel",e=>{
  e.preventDefault();setGuided(false);distance=Math.max(0.5,Math.min(10000,distance*Math.exp(e.deltaY*0.001)));
},{passive:false});
function frame(now) {
  if(playing&&run) {
    if(lastFrame) {
      const dt=Math.min(0.1,(now-lastFrame)/1000),speed=Number($("speed").value);
      if(voiceEnabled) advanceNarrated(dt,speed);
      else playTime+=dt*speed;
    }
    lastFrame=now;
    const samples=run.samples;
    const previous=index;
    while(index+1<samples.length&&samples[index+1].time<=playTime) index++;
    if(index!==previous) updateUI();
    updateVoiceText();
    if(playTime>=samples.at(-1).time && !voiceSession)stop();
  }
  drawScene();requestAnimationFrame(frame);
}
window.addEventListener("resize",()=>{if(run)updateUI();});
async function main() {
  try {
    initGL();
    meshes.sphere=sphereMesh();meshes.box=boxMesh();
    const plane=planeMesh();meshes.plane=scaledMesh(plane,[20,20,1]);gl.deleteBuffer(plane.buffer);
    meshes.grid=gridMesh();meshes.link=mesh([0,0,0,0,0,1,0,0,0,0,0,1],gl.LINES);
    const response=await fetch("/default");
    await requestRun(await response.json());
    requestAnimationFrame(frame);
  } catch(error){status(error.message,true);}
}
initVoice();
main();

$("questionForm").onsubmit=async event=>{
  event.preventDefault();
  const question=$("question").value, answers={};
  $("clarifications").querySelectorAll("input").forEach(input=>{answers[input.dataset.key]=Number(input.value);});
  const output=$("lessonResult");output.textContent="Preparing lesson…";
  try {
    const response=await fetch("/lesson",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({question,answers})});
    const result=await response.json();
    if(!response.ok || !result.ok) throw Error(result.error?.message||result.error||"Lesson failed");
    $("clarifications").replaceChildren();
    if(result.status==="needs_clarification") {
      output.textContent="Please supply the missing values, then create the lesson again.";
      for(const key of result.missing) {
        const label=document.createElement("label"), input=document.createElement("input");
        label.textContent=key.replaceAll("_"," ")+" (SI units)";
        input.type="number";input.step="any";input.required=true;input.dataset.key=key;label.append(input);
        $("clarifications").append(label);
      }
      return;
    }
    if(result.status!=="solved") {output.textContent=result.message||"This lesson could not be verified.";return;}
    const a=result.answer;
    output.replaceChildren();
    const title=document.createElement("strong");title.textContent=a.quantity.replaceAll("_"," ")+": "+Number(a.value.toPrecision(6))+" "+a.unit;
    const detail=document.createElement("p");detail.textContent=a.equation+" · "+a.assumptions.join(" ");
    output.append(title,detail);
    await requestRun(result.viewer);
  } catch(error) {output.textContent=error.message;}
};
$("question").addEventListener("input",()=>{$("clarifications").replaceChildren();$("lessonResult").replaceChildren();});
