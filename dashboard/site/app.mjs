import {locales} from './locales.mjs';
import {language,milestones,workflows,selectMilestones,runState} from './model.mjs';
const $=id=>document.getElementById(id);
const read=key=>{try{return localStorage.getItem(key)}catch{return null}};
const save=(key,v)=>{try{localStorage.setItem(key,v)}catch{}};
let lang=language(read('sg-language')||navigator.language),runs=null,loading=false;
for(const [key,l] of Object.entries(locales)){const o=document.createElement('option');o.value=key;o.textContent=l.name;$('language').append(o)}
function node(tag,text,cls){const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;return e}
function render(){
 const l=locales[lang];document.documentElement.lang=lang;document.documentElement.dir=lang==='ar'?'rtl':'ltr';
 $('language').value=lang;
 document.querySelectorAll('[data-i]').forEach(e=>{e.textContent=l.ui[Number(e.dataset.i)]});
 $('search').placeholder=l.ui[4];$('filter').setAttribute('aria-label',l.ui[4]);
 $('partialCount').textContent=milestones.filter(m=>m.status==='partial').length;
 $('plannedCount').textContent=milestones.filter(m=>m.status==='planned').length;
 const result=selectMilestones(lang,$('filter').value,$('search').value);
 $('milestones').replaceChildren();
 for(const m of result){const el=node('article','','milestone');el.append(node('small',m.id),node('strong',m.label),node('span',l.ui[m.status==='partial'?6:7],'status '+m.status));$('milestones').append(el)}
 if(!result.length)$('milestones').append(node('p',l.ui[16],'muted'));
 renderRuns();
}
function renderRuns(){
 const l=locales[lang];$('runs').replaceChildren();
 if(loading){$('runs').append(node('p',l.ui[15],'muted'));return}
 if(!runs){$('runs').append(node('p',l.ui[11],'muted'));return}
 for(const [name,file] of workflows){
  const run=runs[file],row=node('div','','run'),a=node('a',name);
  a.href=Number.isSafeInteger(run?.id)&&run.id>0?'https://github.com/RohithMallela/SiliconGuard-AI/actions/runs/'+run.id:'https://github.com/RohithMallela/SiliconGuard-AI/actions/workflows/'+file;
  const state=node('span',runState(run),'status');row.append(a,state);$('runs').append(row)
 }
}
async function refresh(){
 if(loading)return;loading=true;$('refresh').disabled=true;renderRuns();
 try{
  const r=await fetch('https://api.github.com/repos/RohithMallela/SiliconGuard-AI/actions/runs?branch=main&per_page=50',{headers:{Accept:'application/vnd.github+json'},signal:AbortSignal.timeout(10000)});
  if(!r.ok)throw Error('GitHub unavailable');
  const data=await r.json();if(!Array.isArray(data.workflow_runs))throw Error('Invalid response');
  runs={};
  for(const run of data.workflow_runs){const file=typeof run.path==='string'?run.path.split('/').pop():'';if(workflows.some(w=>w[1]===file)&&!runs[file])runs[file]=run}
 }catch{runs=null}finally{loading=false;$('refresh').disabled=false;renderRuns()}
}
$('language').addEventListener('change',e=>{lang=language(e.target.value);save('sg-language',lang);render()});
$('search').addEventListener('input',render);$('filter').addEventListener('change',render);
$('refresh').addEventListener('click',refresh);
document.documentElement.dataset.theme=read('sg-theme')==='light'?'light':'dark';
$('theme').addEventListener('click',()=>{const t=document.documentElement.dataset.theme==='light'?'dark':'light';document.documentElement.dataset.theme=t;save('sg-theme',t)});
render();refresh();
