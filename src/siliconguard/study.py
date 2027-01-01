"""Paired comparisons and an offline, design-disjoint k-nearest-neighbor advisor.

A screen is a training label for report quality only. No code in this module
has a runner, accepts commands, changes policies or issues verification status.
"""
from dataclasses import asdict, dataclass
import json
from math import dist, log, isfinite
from statistics import fmean

from .core import numeric
from .measurements import CORNERS
from .recipes import MENU, proposal

ARMS = tuple(r.name for r in MENU)
CANDIDATES = ARMS[1:]


@dataclass(frozen=True)
class Case:
    fixture: bool
    design: str
    revision: str
    run: str
    source: str
    features: tuple
    losses: tuple
    rejected: tuple
    missing: tuple
    seconds: float


def _values(row):
    rails = row["nominal_drop_v"]
    corners = row["timing_ns_and_counts"]
    if set(rails) != {"VPWR", "VGND"} or set(corners) != set(CORNERS):
        raise ValueError("incomplete coverage")
    area, power = row["area_um2"], row["power_w"]
    if any(not numeric(x) or x <= 0 for x in (area, power)):
        raise ValueError("invalid reference scale")
    if any(not numeric(x) or x < 0 for x in rails.values()):
        raise ValueError("invalid rail drop")
    slack = []
    for key in ("setup__ws", "hold__ws"):
        values = [corner[key] for corner in corners.values()]
        if not all(map(numeric, values)):
            raise ValueError("invalid timing")
        slack.append(min(values))
    return area, power, max(rails.values()), *slack


def compare(design, reports, *, fixture=False):
    if not reports.keys() <= set(ARMS) or "control" not in reports:
        raise ValueError("unexpected arm or missing control")
    control = reports["control"]
    rtl_path = f"rtl/{design}/{design}.v"
    source = control["frozen"][rtl_path]
    seconds = 0.0
    rejected = []
    missing = []
    losses = []
    for arm in ARMS:
        if arm not in reports:
            missing.append(arm)
            if arm != "control":
                losses.append(None)
            continue
        row = reports[arm]
        if (row["action"] != arm or any(row[k] != control[k] for k in ("run", "revision", "frozen"))
                or not all((row["run"], row["revision"], source))):
            raise ValueError("unpaired experiment")
        if row.get("fixture", False) is not fixture:
            raise ValueError("fixture boundary")
        if not numeric(row["elapsed_s"]) or row["elapsed_s"] <= 0:
            raise ValueError("invalid runtime")
        seconds += row["elapsed_s"]
        if row["status"] == "REJECTED" and row["errors"]:
            rejected.append(arm)
        elif row["status"] != "REPORT_SCREEN_ONLY" or row["errors"] != []:
            raise ValueError("ambiguous status")
        if arm != "control":
            if rejected and ("control" in rejected or arm in rejected):
                losses.append(None)
            else:
                a, p, drop, setup, hold = _values(row)
                a0, p0, ref, _, _ = _values(control)
                if setup < 0 or hold < 0 or a > 1.05*a0 or p > 1.05*p0 or ref <= 0:
                    rejected.append(arm)
                    losses.append(None)
                else:
                    losses.append(drop / ref)
    features = ()
    if "control" not in rejected:
        a, p, drop, setup, hold = _values(control)
        if min(setup, hold) < 0 or drop <= 0:
            raise ValueError("inconsistent control")
        features = (log(a), log(p), log(drop), setup, hold)
    return Case(fixture, design, control["revision"], control["run"], source, features,
                tuple(losses), tuple(rejected), tuple(missing), seconds)


def recommend(training, target, *, k=3):
    """Fit standardization on training designs alone, never use target outcomes."""
    if type(k) is not int or k < 1:
        raise ValueError("invalid neighborhood")
    seen = set()
    sources = set()
    for case in training:
        if case.fixture != target.fixture:
            raise ValueError('fixture boundary')
        if (case.design == target.design or case.source == target.source
                or case.design in seen or case.source in sources or case.run == target.run):
            raise ValueError("design, run or RTL leakage")
        seen.add(case.design)
        sources.add(case.source)
    eligible = [c for c in training if c.features and not c.missing]
    if not target.features or len(eligible) < k:
        return {"status": "ABSTAIN", "reason": "insufficient disjoint reference data"}
    columns = list(zip(*(c.features for c in eligible), strict=True))
    scales = [max(col) - min(col) or 1 for col in columns]

    def scaled(c):
        return tuple(v / scale for v, scale in zip(c.features, scales, strict=True))

    near = sorted(eligible, key=lambda c: (dist(scaled(c), scaled(target)), c.design))[:k]
    ranks = []
    for idx, name in enumerate(CANDIDATES):
        values = [case.losses[idx] for case in near]
        # A failure is retained and vetoes this action in the neighborhood.
        if all(v is not None and isfinite(v) and v >= 0 for v in values):
            ranks.append((fmean(values), name))
    if not ranks or min(ranks)[0] >= 1:
        return {"status": "ABSTAIN", "reason": "no consistent safe screen improvement"}
    ratio, name = min(ranks)
    selected = proposal(json.dumps({"action": name}))
    return {"status": "FIXTURE_ONLY" if target.fixture else "PROPOSAL_ONLY", "proposal": {"action": selected.name},
            "neighbors": [c.design for c in near], "predicted_ratio": ratio}


def cross_validate(cases, *, k=3):
    """Equal one-attempt budget for each arm selector on unseen designs."""
    result = []
    for i, target in enumerate(cases):
        answer = recommend(cases[:i] + cases[i+1:], target, k=k)
        action = answer.get("proposal", {}).get("action")
        row = {"design": target.design, "status": answer["status"], "proposed": action,
               "missing": list(target.missing), "rejected": list(target.rejected)}
        for label, choice in (("fixed", CANDIDATES[0]), ("knn", action)):
            row[label] = None if not choice else target.losses[CANDIDATES.index(choice)]
        result.append(row)
    return result


def summary(case):
    return {"scope": "FIXTURE_ONLY" if case.fixture else "PILOT_REPORT_SCREEN_ONLY", "case": asdict(case),
            "attempts": len(ARMS) - len(case.missing), "planned": len(ARMS),
            "comparable": sum(v is not None for v in case.losses)}
