import test from 'node:test';
import assert from 'node:assert/strict';
import {locales} from '../site/locales.mjs';
import {language,milestones,selectMilestones,runState} from '../site/model.mjs';
test('every locale has complete labels and all milestones',()=>{
 for(const l of Object.values(locales)){assert.equal(l.ui.length,21);assert.equal(l.milestones.length,15);assert.ok([...l.ui,...l.milestones].every(x=>typeof x==='string'&&x.trim()))}
});
test('locale fallback and Chinese variants',()=>{assert.equal(language('te-IN'),'te');assert.equal(language('zh-TW'),'zh-Hant');assert.equal(language('zh-CN'),'zh-Hans');assert.equal(language('unknown'),'en')});
test('filter and search',()=>{assert.equal(selectMilestones('en').length,15);assert.equal(selectMilestones('en','partial').length,10);assert.equal(selectMilestones('en','planned').length,5);assert.equal(selectMilestones('en','all','M03')[0].id,'M03');assert.equal(selectMilestones('te','all','ALU').length,1)});
test('workflow state cannot imply signoff',()=>{assert.equal(runState(null),'UNKNOWN');assert.equal(runState({status:'queued'}),'QUEUED');assert.equal(runState({status:'completed',conclusion:'failure'}),'FAILURE');assert.equal(runState({status:'completed'}),'UNKNOWN')});
