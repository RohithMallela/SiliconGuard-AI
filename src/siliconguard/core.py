"""Fail-closed policy and deterministic ranking. No dependency on EDA or AI."""
from dataclasses import dataclass
from math import isfinite
from decimal import Decimal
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
        for labels in (self.corners, self.scenarios):
            if not isinstance(labels, tuple) or any(not valid_label(x) for x in labels):
                raise ValueError("expected immutable, nonblank labels")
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
    try:
        return type(x) in (int, float) and isfinite(x)
    except OverflowError:
        return False


def valid_label(value):
    return isinstance(value, str) and bool(value) and value.strip() == value


def _baseline_errors(baseline, limits):
    # A real negative baseline slack is useful when studying repair.
    # Absent, malformed or unaudited reference data is never acceptable.
    errors = []
    for label, table, required in (("SETUP", baseline.setup_ns, limits.corners),
                                    ("HOLD", baseline.hold_ns, limits.corners),
                                    ("IR", baseline.ir_mv, limits.scenarios)):
        if not isinstance(table, Mapping) or set(table) != set(required):
            errors.append(f"BASELINE_{label}_COVERAGE")
        elif any(not numeric(v) or (label == "IR" and v < 0) for v in table.values()):
            errors.append(f"BASELINE_{label}_INVALID")
    if not isinstance(baseline.checks, Mapping) or set(baseline.checks) != REQUIRED_CHECKS:
        errors.append("BASELINE_CHECK_COVERAGE")
    elif any(v != "PASS" for v in baseline.checks.values()):
        errors.append("BASELINE_CHECK_FAILED")
    return errors

def evaluate(baseline: Evidence, candidate: Evidence, limits: Limits, *, research_fixture=False) -> Decision:
    reasons = _baseline_errors(baseline, limits)
    if (not all(valid_label(v) for v in (baseline.config_hash, candidate.config_hash,
                                         baseline.candidate_id, candidate.candidate_id))
            or baseline.config_hash != candidate.config_hash
            or candidate.candidate_id == baseline.candidate_id):
        reasons.append("CONFIG_MISMATCH")
    if baseline.origin != 'measured' or candidate.origin != 'measured':
        if not (research_fixture and baseline.origin == candidate.origin == 'synthetic'): reasons.append('NON_MEASURED_EVIDENCE')
    for name, table, required, lower, upper in (
        ('SETUP',candidate.setup_ns,limits.corners,0,None),('HOLD',candidate.hold_ns,limits.corners,0,None),('IR',candidate.ir_mv,limits.scenarios,0,limits.max_drop_mv)):
        if not isinstance(table, Mapping):
            reasons.append(f'{name}_COVERAGE')
            continue
        if set(table) != set(required): reasons.append(f'{name}_COVERAGE')
        for key in required:
            val=table.get(key)
            if not numeric(val): reasons.append(f'{name}_INVALID:{key}')
            elif val < lower or (upper is not None and val > upper): reasons.append(f'{name}_LIMIT:{key}')
    for name, b, c, overhead in (('AREA',baseline.area_um2,candidate.area_um2,limits.max_area_overhead),('POWER',baseline.power_mw,candidate.power_mw,limits.max_power_overhead)):
        if not numeric(b) or not numeric(c) or b <= 0 or c <= 0: reasons.append(f'{name}_INVALID')
        elif Decimal(str(c)) > Decimal(str(b)) * (1 + Decimal(str(overhead))): reasons.append(f'{name}_LIMIT')
    if not isinstance(candidate.checks, Mapping):
        return Decision('REJECTED', tuple(reasons + ['CHECK_COVERAGE']))
    if set(candidate.checks) != REQUIRED_CHECKS:
        reasons.append('CHECK_COVERAGE')
    for check in sorted(REQUIRED_CHECKS):
        if candidate.checks.get(check) != 'PASS': reasons.append(f'CHECK:{check}')
    return Decision('REJECTED' if reasons else ('FIXTURE_ELIGIBLE' if research_fixture else 'POLICY_ELIGIBLE'),tuple(reasons))

def rank_feasible(baseline, candidates, limits, *, research_fixture=False):
    candidates = list(candidates)
    if len({x.candidate_id for x in candidates}) != len(candidates):
        raise ValueError("duplicate candidate identity")
    eligible = [x for x in candidates if evaluate(baseline,x,limits,research_fixture=research_fixture).status in ('POLICY_ELIGIBLE','FIXTURE_ELIGIBLE')]
    return sorted(eligible,key=lambda x:(max(x.ir_mv.values()),-min(x.setup_ns.values()),-min(x.hold_ns.values()),x.area_um2,x.power_mw,x.candidate_id))
