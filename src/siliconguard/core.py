"""Fail-closed policy and deterministic ranking. No dependency on EDA or AI."""
from dataclasses import dataclass
from math import isfinite
from typing import Mapping

REQUIRED_CHECKS = frozenset({'execution','configuration','equivalence','placement','routing','drc','lvs','pdn','artifacts','reproducibility'})

@dataclass(frozen=True)
class Limits:
    corners: tuple[str, ...]
    scenarios: tuple[str, ...]
    max_drop_mv: float
    max_area_overhead: float = .05
    max_power_overhead: float = .05
    def __post_init__(self):
        if not self.corners or not self.scenarios or len(set(self.corners)) != len(self.corners) or len(set(self.scenarios)) != len(self.scenarios):
            raise ValueError('unique nonempty corner and scenario lists required')
        for x in (self.max_drop_mv,self.max_area_overhead,self.max_power_overhead):
            if not numeric(x) or x < 0: raise ValueError('invalid limits')

@dataclass(frozen=True)
class Evidence:
    candidate_id: str
    config_hash: str
    origin: str
    setup_ns: Mapping[str,float]
    hold_ns: Mapping[str,float]
    ir_mv: Mapping[str,float]
    area_um2: float
    power_mw: float
    checks: Mapping[str,str]

@dataclass(frozen=True)
class Decision:
    status: str
    reasons: tuple[str,...]

def numeric(x):
    return type(x) in (int,float) and isfinite(x)

def evaluate(baseline: Evidence, candidate: Evidence, limits: Limits, *, research_fixture=False) -> Decision:
    reasons = []
    if not baseline.config_hash or not candidate.candidate_id or baseline.config_hash != candidate.config_hash: reasons.append('CONFIG_MISMATCH')
    if baseline.origin != 'measured' or candidate.origin != 'measured':
        if not (research_fixture and baseline.origin == candidate.origin == 'synthetic'): reasons.append('NON_MEASURED_EVIDENCE')
    for name, table, required, lower, upper in (
        ('SETUP',candidate.setup_ns,limits.corners,0,None),('HOLD',candidate.hold_ns,limits.corners,0,None),('IR',candidate.ir_mv,limits.scenarios,0,limits.max_drop_mv)):
        if set(table) != set(required): reasons.append(f'{name}_COVERAGE')
        for key in required:
            val=table.get(key)
            if not numeric(val): reasons.append(f'{name}_INVALID:{key}')
            elif val < lower or (upper is not None and val > upper): reasons.append(f'{name}_LIMIT:{key}')
    for name, b, c, overhead in (('AREA',baseline.area_um2,candidate.area_um2,limits.max_area_overhead),('POWER',baseline.power_mw,candidate.power_mw,limits.max_power_overhead)):
        if not numeric(b) or not numeric(c) or b <= 0 or c <= 0: reasons.append(f'{name}_INVALID')
        elif c > b*(1+overhead)+1e-12: reasons.append(f'{name}_LIMIT')
    for check in sorted(REQUIRED_CHECKS):
        if candidate.checks.get(check) != 'PASS': reasons.append(f'CHECK:{check}')
    return Decision('REJECTED' if reasons else ('FIXTURE_ELIGIBLE' if research_fixture else 'POLICY_ELIGIBLE'),tuple(reasons))

def rank_feasible(baseline, candidates, limits, *, research_fixture=False):
    eligible = [x for x in candidates if evaluate(baseline,x,limits,research_fixture=research_fixture).status in ('POLICY_ELIGIBLE','FIXTURE_ELIGIBLE')]
    return sorted(eligible,key=lambda x:(max(x.ir_mv.values()),-min(x.setup_ns.values()),-min(x.hold_ns.values()),x.area_um2,x.power_mw,x.candidate_id))
