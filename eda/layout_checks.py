# SPDX-License-Identifier: MIT
"""Run fixed DRC and extraction/LVS steps directly on the archived layout."""

import json
import os
from pathlib import Path

from openlane.common import Path as ToolPath
from openlane.common import Toolbox
from openlane.flows import Flow
from openlane.state import DesignFormat, State
from openlane.steps import KLayout, Magic, Netgen


def main():
    config = Flow.factory.get("Classic")(
        "config.json", pdk_root=os.environ["PDK_ROOT"], pdk="sky130A",
    ).config
    design = config["DESIGN_NAME"]
    if design != "sg_alu32":
        raise ValueError("unexpected design in ALU verifier")
    state = State({
        DesignFormat.GDS: ToolPath(f"/work/final/gds/{design}.gds"),
        DesignFormat.DEF: ToolPath(f"/work/final/def/{design}.def"),
        DesignFormat.POWERED_NETLIST: ToolPath(f"/work/final/pnl/{design}.pnl.v"),
    })
    report = Path("physical-checks")
    report.mkdir(exist_ok=False)
    toolbox = Toolbox(str(report / "toolbox"))
    metrics = {}
    issues = []

    def check(kind, state_in, metric, **settings):
        try:
            job = kind(config, state_in, **settings)
            result = job.start(toolbox=toolbox, step_dir=str(report / kind.id))
            value = result.metrics.get(metric)
            if type(value) is not int or value < 0:
                raise ValueError(f"invalid metric {metric}: {value!r}")
            metrics[metric] = value
            if value:
                issues.append(f"{metric}={value}")
            return result
        except Exception as error:
            issues.append(f"{kind.id}: {type(error).__name__}: {error}")
            print(issues[-1], flush=True)
            return None

    check(Magic.DRC, state, "magic__drc_error__count", MAGIC_DRC_USE_GDS=True)
    check(KLayout.DRC, state, "klayout__drc_error__count", KLAYOUT_DRC_THREADS=2)
    extraction = check(Magic.SpiceExtraction, state,
                       "magic__illegal_overlap__count", MAGIC_EXT_USE_GDS=True,
                       MAGIC_EXT_ABSTRACT=False)
    if extraction is None:
        issues.append("Netgen LVS input unavailable")
    else:
        check(Netgen.LVS, extraction, "design__lvs_error__count")
    data = dict(status="BLOCKED" if issues else "PHYSICAL_DECK_CHECKS_ONLY",
                issues=issues, metrics=metrics, extraction_view="GDSII",
                decks={"klayout": str(config["KLAYOUT_DRC_RUNSET"]),
                       "magic": str(config["MAGICRC"])})
    raw = json.dumps(data, indent=2, allow_nan=False)
    (report / "result.json").write_text(raw + "\n")
    print(raw, flush=True)
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
