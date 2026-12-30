"""Synthetic policy example; never verified release evidence."""
from dataclasses import replace,asdict
from .core import Evidence,Limits,REQUIRED_CHECKS,evaluate,rank_feasible

def demonstration():
    limits=Limits(('tt',),('nominal','stress'),80)
    b=Evidence('baseline','fixture-config','synthetic',{'tt':-.2},{'tt':.04},{'nominal':50,'stress':80},10000,1,{x:'PASS' for x in REQUIRED_CHECKS})
    a=replace(b,candidate_id='eco-a',setup_ns={'tt':.03},hold_ns={'tt':-.02},ir_mv={'nominal':60,'stress':92})
    c=replace(b,candidate_id='eco-b',setup_ns={'tt':.06},hold_ns={'tt':.02},ir_mv={'nominal':45,'stress':68},area_um2=10400,power_mw=1.03)
    return {'origin':'SYNTHETIC_TEST_FIXTURE_NOT_EDA_RESULTS','decisions':{x.candidate_id:asdict(evaluate(b,x,limits,research_fixture=True)) for x in (a,c)},'ranking':[x.candidate_id for x in rank_feasible(b,[a,c],limits,research_fixture=True)]}
