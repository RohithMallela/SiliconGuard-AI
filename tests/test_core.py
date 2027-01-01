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

@pytest.mark.parametrize("bad", [
    {"setup_ns": {}}, {"hold_ns": None}, {"ir_mv": {"nominal": -1, "stress": 2}},
    {"checks": {}}, {"candidate_id": " "}, {"area_um2": 10**400},
    {"power_mw": False}, {"ir_mv": {"nominal": float("nan"), "stress": 1}},
])
def test_reference_is_checked(data, bad):
    baseline, candidate, limits = data
    assert evaluate(replace(baseline, **bad), candidate, limits).status == "REJECTED"


@pytest.mark.parametrize("name", sorted(REQUIRED_CHECKS))
def test_failed_reference_check(data, name):
    b, c, limits = data
    invalid = replace(b, checks={**b.checks, name: "FAIL"})
    assert "BASELINE_CHECK_FAILED" in evaluate(invalid, c, limits).reasons


def test_small_values_do_not_get_absolute_overhead_waiver(data):
    b, c, limits = data
    b = replace(b, power_mw=1e-16)
    assert "POWER_LIMIT" in evaluate(b, replace(c, power_mw=2e-16), limits).reasons
    assert evaluate(b, replace(c, power_mw=1.05e-16), limits).status == "POLICY_ELIGIBLE"


def test_ambiguous_identities(data):
    b, c, limits = data
    with pytest.raises(ValueError, match="duplicate"):
        rank_feasible(b, [c, c], limits)
    assert evaluate(b, b, limits).status == "REJECTED"
    assert evaluate(b, replace(c, checks=None), limits).status == "REJECTED"
    assert evaluate(b, replace(c, setup_ns=None), limits).status == "REJECTED"
    with pytest.raises(ValueError):
        Limits((" ",), ("a",), 2)
