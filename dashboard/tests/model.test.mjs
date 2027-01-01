import test from 'node:test';
import assert from 'node:assert/strict';
import {locales} from '../site/locales.mjs';
import {language,milestones,selectMilestones,runState} from '../site/model.mjs';
test('every locale has complete labels and all milestones',()=>{
 for(const l of Object.values(locales)){assert.equal(l.ui.length,21);assert.equal(l.milestones.length,15);assert.ok([...l.ui,...l.milestones].every(x=>typeof x==='string'&&x.trim()))}
});
test('locale fallback and Chinese variants',()=>{assert.equal(language('te-IN'),'te');assert.equal(language('zh-TW'),'zh-Hant');assert.equal(language('zh-CN'),'zh-Hans');assert.equal(language('unknown'),'en')});
test('filter and search',()=>{assert.equal(selectMilestones('en').length,15);assert.equal(selectMilestones('en','partial').length,9);assert.equal(selectMilestones('en','planned').length,6);assert.equal(selectMilestones('en','all','M03')[0].id,'M03');assert.equal(selectMilestones('te','all','ALU').length,1)});
test('workflow state cannot imply signoff',()=>{assert.equal(runState(null),'UNKNOWN');assert.equal(runState({status:'queued'}),'QUEUED');assert.equal(runState({status:'completed',conclusion:'failure'}),'FAILURE');assert.equal(runState({status:'completed'}),'UNKNOWN')});

test('M00 remains planned and only implemented milestones are partial',()=>{assert.deepEqual(milestones.filter(m=>m.status==='partial').map(m=>m.id),['M01','M02','M03','M04','M05','M06','M07','M08','M13']);assert.equal(milestones[0].status,'planned')});

test('all localized milestone filters partition the complete catalogue',()=>{for(const lang of Object.keys(locales)){const all=selectMilestones(lang);const partial=selectMilestones(lang,'partial');const planned=selectMilestones(lang,'planned');assert.equal(new Set(all.map(m=>m.id)).size,15);assert.deepEqual([...partial,...planned].map(m=>m.id).sort(),all.map(m=>m.id).sort());for(const m of all){assert.deepEqual(selectMilestones(lang,'all',m.id).map(x=>x.id),[m.id]);}}});
