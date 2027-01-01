"""Independent diagnostic replay. A successful run cannot certify the layout."""
import itertools
import json
import os
import shutil
from pathlib import Path
from zipfile import ZipFile

from .artifacts import Store, inventory, sha
from .physical import ROOT, PDK, checked_lock, container
from .runner import run
from .strict import read_json

RC = ("nom", "min", "max")
PVT = ("tt_025C_1v80", "ss_100C_1v60", "ff_n40C_1v95")


def original(archive, final):
    # This path uses raw, pinned database bytes independently of metrics.json.
    pin = read_json((ROOT / "environment/alu-52853860316.json").read_bytes())
    if sha(archive) != pin["sha256"]:
        raise ValueError("wrong archive")
    if sha(ROOT / "rtl/sg_alu32/sg_alu32.v") != pin["input_hashes"]["sg_alu32.v"]:
        raise ValueError("RTL drift")
    if sha(ROOT / "configs/designs/sg_alu32.json") != pin["input_hashes"]["config.json"]:
        raise ValueError("configuration drift")
    final.mkdir(parents=True, exist_ok=False)
    with ZipFile(archive) as z:
        for path in pin["final_hashes"]:
            target = final / path
            if not target.resolve().is_relative_to(final.resolve()):
                raise ValueError("external path")
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open("runs/baseline/final/" + path) as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    if inventory(final) != pin["final_hashes"]:
        raise ValueError("archived output mismatch")


def measure(final, design, out):
    lock = checked_lock()
    out.mkdir(parents=True, exist_ok=False)
    work = out.parent / "sandbox"
    store = Store(out.parent / "checkpoints")
    key = store.capture(final)
    store.restore(key, work / "final")
    shutil.copyfile(ROOT / "eda/tcl/replay.tcl", work / "replay.tcl")
    prefix = container(work, lock)
    failed = []
    for rc, pvt in itertools.product(RC, PVT):
        name = f"{rc}_{pvt}"
        log = out / f"{name}.log"
        cmd = prefix[:-1] + ["-e", f"SG_RC={rc}", "-e", f"SG_PVT={pvt}",
                             "-e", f"SG_DESIGN={design}", prefix[-1],
                             "openroad", "-no_init", "-exit", "replay.tcl"]
        try:
            run(cmd, log, timeout=150)
            if "SG_END" not in log.read_text().splitlines():
                raise RuntimeError("missing completion marker")
        except RuntimeError:
            failed.append(name)
        print(name, log.read_text(errors="replace")[-(11000 if name.startswith("nom_tt") else 520):])
    if design == "sg_alu32":
        shutil.copyfile(ROOT / "rtl/sg_alu32/sg_alu32.v", work / "golden.v")
        shutil.copyfile(ROOT / "eda/physical_only.v", work / "physical_only.v")
        shutil.copyfile(ROOT / "eda/equivalence.ys", work / "equivalence.ys")
        shutil.copyfile(PDK / "sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib",
                        work / "cells.lib")
        log = out / "equivalence.log"
        try:
            run(prefix + ["yosys", "-s", "equivalence.ys"], log, timeout=360)
            if "Equivalence successfully proven!" not in log.read_text():
                raise RuntimeError("proof marker missing")
        except RuntimeError:
            failed.append("equivalence")
        print(log.read_text(errors="replace")[-1800:])
    if inventory(work / "final") != store.verify(key) or inventory(final) != store.verify(key):
        raise ValueError("snapshot drift")
    manifest = dict(design=design, revision=os.environ["GITHUB_SHA"], checkpoint=key,
                    inputs=store.verify(key), reports=inventory(out), failures=failed,
                    status="FAILED" if failed else "REPLAY_EXECUTED_NOT_VERIFIED")
    (out / "replay.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if failed:
        raise RuntimeError(f"replay failed {failed}")


if __name__ == "__main__":
    final = ROOT / "evidence/original"
    original(ROOT / "alu-baseline-evidence.zip", final)
    measure(final, "sg_alu32", ROOT / "evidence/reports")
