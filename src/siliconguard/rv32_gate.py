"""Exercise the frozen RV32I routed netlist against externally observable RTL behavior."""
import json
from pathlib import Path
import re
import shutil

from .artifacts import inventory, sha
from .measurements import read_bundle
from .physical import ROOT, PDK, checked_lock, container
from .runner import run
from .strict import read_json

DESIGN = "sg_rv32"


def main():
    lock = checked_lock()
    pin = read_json((ROOT / "environment/physical-53149463718.json").read_bytes())[DESIGN]
    rtl = ROOT / f"rtl/{DESIGN}/{DESIGN}.v"
    if sha(rtl) != pin["input_hashes"][f"{DESIGN}.v"]:
        raise ValueError("reference RTL differs from routed input")
    work = ROOT / "evidence/rv32-gates"
    final = work / "final"
    read_bundle(ROOT / "design.zip", DESIGN, pin, final=final)
    original = inventory(final)
    for src, dst in (
        (ROOT / "eda/rv32_sim_models.ys", "models.ys"),
        (ROOT / "eda/physical_only.v", "physical_only.v"),
        (PDK / "sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib", "cells.lib"),
        (ROOT / "testbenches/sg_rv32_gate_tb.v", "testbench.v"),
    ):
        shutil.copyfile(src, work / dst)
    source, definitions = re.subn(r"\bmodule\s+sg_rv32\b", "module sg_rv32_ref", rtl.read_text())
    if definitions != 1:
        raise ValueError("unexpected RV32I reference top")
    (work / "reference.v").write_text(source)
    try:
        run(container(work, lock) + ["yosys", "-s", "models.ys"], work / "models.log", timeout=90)
        run(["iverilog", "-s", "tb", "-g2012", "-o", "dut.vvp", "cells.v", "reference.v",
             f"final/nl/{DESIGN}.nl.v", "testbench.v"], work / "compile.log", cwd=work, timeout=120)
        run(["vvp", "dut.vvp"], work / "simulation.log", cwd=work, timeout=240)
        if "PASS" not in (work / "simulation.log").read_text().splitlines():
            raise ValueError("simulation pass marker missing")
        if inventory(final) != original:
            raise ValueError("routed artifact modified")
    finally:
        for name in ("models.log", "compile.log", "simulation.log"):
            logfile = work / name
            if logfile.exists():
                print(name, logfile.read_text(errors="replace")[-4200:])
        (work / "inputs.json").write_text(json.dumps({"archive": pin, "frozen_final": original,
                 "liberty": sha(work / "cells.lib"), "testbench": sha(work / "testbench.v"),
                 "model_script": sha(work / "models.ys")}, indent=2) + "\n")


if __name__ == "__main__":
    main()
