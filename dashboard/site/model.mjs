import {locales} from './locales.mjs';
export const milestones = Array.from({length:15},(_,i)=>({
 id:'M'+String(i).padStart(2,'0'),
 status:i>=1&&i<=14?'partial':'planned'
}));
export const workflows=[
 ['EDA cloud feasibility','eda-cloud-smoke.yml'],
 ['Software and RTL tests','ci.yml'],
 ['SiliconGuard ALU physical baseline','eda-baseline.yml'],
 ['Pinned physical baselines','physical.yml'],
 ['Independent routed ALU replay','replay.yml'],
 ['Preserved ALU integrity','archive-audit.yml'],
 ['Screen original pinned physical runs','baseline-screen.yml'],
 ['Bounded ALU repair pilot','repair-pilot.yml'],
 ['Verify cross-run ALU reproduction','reproduction.yml'],
 ['Dashboard deployment','pages.yml']
];
export function language(code){
 if(Object.hasOwn(locales,code))return code;
 if(code?.toLowerCase().startsWith('zh'))return /tw|hk|hant/i.test(code)?'zh-Hant':'zh-Hans';
 const short=code?.split('-')[0];return Object.hasOwn(locales,short)?short:'en';
}
export function selectMilestones(lang,filter='all',query=''){
 const q=query.trim().toLocaleLowerCase(lang);
 return milestones.map((m,i)=>({...m,label:locales[lang].milestones[i]}))
   .filter(m=>(filter==='all'||m.status===filter)&&(!q||(m.id+' '+m.label).toLocaleLowerCase(lang).includes(q)));
}
export function runState(run){
 if(!run)return 'UNKNOWN';
 if(run.status==='completed')return typeof run.conclusion==='string'?run.conclusion.toUpperCase():'UNKNOWN';
 return typeof run.status==='string'?run.status.toUpperCase():'UNKNOWN';
}
