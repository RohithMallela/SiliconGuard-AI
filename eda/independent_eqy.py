# SPDX-License-Identifier: MIT
"""Use the pinned OpenLane EQY strategy with original RTL and netlist bytes."""
import json
import os
from pathlib import Path

from openlane.common import Path as ToolPath
from openlane.common import Toolbox
from openlane.flows import Flow
from openlane.state import DesignFormat, State
from openlane.steps import Yosys


def main():
    config = Flow.factory.get("Classic")(
        "config.json", pdk="sky130A", pdk_root=os.environ["PDK_ROOT"],
    ).config
    design = config["DESIGN_NAME"]
    if design not in ("sg_mac", "sg_rv32"):
        raise ValueError("unexpected proof target")
    models = config["CELL_VERILOG_MODELS"]
    if not models or any(not Path(model).is_file() for model in models):
        raise ValueError("pinned functional models unavailable")
    state = State({DesignFormat.NETLIST: ToolPath(f"/work/final/nl/{design}.nl.v")})
    step = Yosys.EQY(config, state)
    step.start(toolbox=Toolbox("/work/proof/toolbox"), step_dir="/work/proof")
    log = Path("proof/scratch/logfile.txt").read_text()
    if "DONE (PASS, rc=0)" not in log:
        raise ValueError("EQY did not report a completed proof")
    Path("proof/verdict.json").write_text(json.dumps({
        "design": design, "status": "PARTITIONED_EQUIVALENCE_PROVEN",
        "models": [str(model) for model in models],
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
