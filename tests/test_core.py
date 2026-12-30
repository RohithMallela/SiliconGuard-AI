from dataclasses import replace
import pytest
from siliconguard.core import Evidence,Limits,REQUIRED_CHECKS,evaluate,rank_feasible
from siliconguard.demo import demonstration

@pytest.fixture
def data():
    e=Evidence('baseline','hash','measured',{'tt':.01,'ss':.02},{'tt':.03,'ss':.04},{'nominal':20,'stress':50},100,10,{x:'PASS' for x in REQUIRED_CHECKS})
    return e,replace(e,candidate_id='candidate'),Limits(('tt','ss'),('nominal','stress'),60)

def test_success(data):
    b,c,l=data;assert evaluate(b,c,l).status=='POLICY_ELIGIBLE'

@pytest.mark.parametrize('change,reason',[
    ({'config_hash':'changed'},'CONFIG_MISMATCH'),({'origin':'synthetic'},'NON_MEASURED_EVIDENCE'),
    ({'setup_ns':{'tt':.1,'ss':-.001}},'SETUP_LIMIT:ss'),({'hold_ns':{'tt':.1,'ss':-.001}},'HOLD_LIMIT:ss'),
    ({'ir_mv':{'nominal':20,'stress':61}},'IR_LIMIT:stress'),({'ir_mv':{'nominal':20}},'IR_COVERAGE'),
    ({'area_um2':106},'AREA_LIMIT'),({'power_mw':10.6},'POWER_LIMIT'),({'power_mw':True},'POWER_INVALID'),
    ({'setup_ns':{'tt':float('nan'),'ss':.1}},'SETUP_INVALID:tt'),({'ir_mv':{'nominal':20,'stress':float('inf')}},'IR_INVALID:stress'),
    ({'checks':{}},'CHECK:equivalence'),({'candidate_id':''},'CONFIG_MISMATCH')])
def test_reject(data,change,reason):
    b,c,l=data;d=evaluate(b,replace(c,**change),l);assert d.status=='REJECTED';assert reason in d.reasons

@pytest.mark.parametrize('check',sorted(REQUIRED_CHECKS))
def test_all_mandatory_checks(data,check):
    b,c,l=data;assert evaluate(b,replace(c,checks={**c.checks,check:'FAIL'}),l).status=='REJECTED'

def test_rank(data):
    b,c,l=data;bad=replace(c,candidate_id='bad',area_um2=200);best=replace(c,candidate_id='best',ir_mv={'nominal':10,'stress':40});assert [x.candidate_id for x in rank_feasible(b,[bad,c,best],l)]==['best','candidate']

def test_fixture_label():
    d=demonstration();assert d['ranking']==['eco-b'];assert d['decisions']['eco-b']['status']=='FIXTURE_ELIGIBLE'

@pytest.mark.parametrize('args',[((),('a',),2),(('a','a'),('b',),2),(('a',),('b',),float('nan'))])
def test_limits(args):
    with pytest.raises(ValueError):Limits(*args)
