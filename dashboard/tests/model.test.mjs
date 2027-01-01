import test from 'node:test';
import assert from 'node:assert/strict';
import {locales} from '../site/locales.mjs';
import {language,milestones,selectMilestones,runState} from '../site/model.mjs';
test('every locale has complete labels and all milestones',()=>{
 for(const l of Object.values(locales)){assert.equal(l.ui.length,21);assert.equal(l.milestones.length,15);assert.ok([...l.ui,...l.milestones].every(x=>typeof x==='string'&&x.trim()))}
});
test('locale fallback and Chinese variants',()=>{assert.equal(language('te-IN'),'te');assert.equal(language('zh-TW'),'zh-Hant');assert.equal(language('zh-CN'),'zh-Hans');assert.equal(language('unknown'),'en')});
test('filter and search',()=>{assert.equal(selectMilestones('en').length,15);assert.equal(selectMilestones('en','partial').length,14);assert.equal(selectMilestones('en','planned').length,1);assert.equal(selectMilestones('en','all','M03')[0].id,'M03');assert.equal(selectMilestones('te','all','ALU').length,1)});
test('workflow state cannot imply signoff',()=>{assert.equal(runState(null),'UNKNOWN');assert.equal(runState({status:'queued'}),'QUEUED');assert.equal(runState({status:'completed',conclusion:'failure'}),'FAILURE');assert.equal(runState({status:'completed'}),'UNKNOWN')});

test('M00 remains planned and only implemented milestones are partial',()=>{assert.deepEqual(milestones.filter(m=>m.status==='partial').map(m=>m.id),['M01','M02','M03','M04','M05','M06','M07','M08','M09','M10','M11','M12','M13','M14']);assert.equal(milestones[0].status,'planned')});

test('all localized milestone filters partition the complete catalogue',()=>{for(const lang of Object.keys(locales)){const all=selectMilestones(lang);const partial=selectMilestones(lang,'partial');const planned=selectMilestones(lang,'planned');assert.equal(new Set(all.map(m=>m.id)).size,15);assert.deepEqual([...partial,...planned].map(m=>m.id).sort(),all.map(m=>m.id).sort());for(const m of all){assert.deepEqual(selectMilestones(lang,'all',m.id).map(x=>x.id),[m.id]);}}});

import {readFileSync} from 'node:fs';
import {reports,physicalLabels,checkedReport} from '../site/evidence.mjs';
const json = path => JSON.parse(readFileSync(new URL(path,import.meta.url),'utf8'));
test('physical report labels cover all locales',()=>{
 assert.deepEqual(Object.keys(physicalLabels).sort(),Object.keys(locales).sort());
 for(const labels of Object.values(physicalLabels))assert.ok(labels.length===6&&labels.every(x=>x.trim()));
});
test('only the pinned rejected observations can be displayed',()=>{
 const records=json('../../environment/physical-53148869869.json');
 for(const item of reports){
  const [design,,digest]=item, data=json('../site/evidence/'+design+'.json');
  assert.equal(records[design].sha256,digest);
  assert.equal(checkedReport(item,data).status,'REJECTED');
  for(const patch of [{status:'PASS'},{source:''},{archive:'0'},{errors:[]},{timing_ns_and_counts:{}}]){
   assert.throws(()=>checkedReport(item,{...data,...patch}));
  }
 }
});
