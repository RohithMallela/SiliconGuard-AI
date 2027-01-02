"""Read final ALU netlist and timing diagnostics in an isolated tool container."""
import itertools
import json
import os
import shutil

from .artifacts import inventory, sha
from .physical import ROOT, checked_lock, container
from .replay import original, RC, PVT
from .runner import run


def main():
    lock = checked_lock()
    work = ROOT / "evidence/diagnostic"
    final = work / "final"
    original(ROOT / "alu-baseline-evidence.zip", final)
    scripts = ("replay.tcl", "diagnose.tcl")
    for name in scripts:
        shutil.copyfile(ROOT / "eda/tcl" / name, work / name)
    report = ROOT / "evidence/diagnostic-reports"
    report.mkdir()
    expected = inventory(final)
    results = {}
    prefix = container(work, lock)
    try:
        for rc, pvt in itertools.product(RC, PVT):
            name = rc + "_" + pvt
            command = prefix[:-1] + ["-e", f"SG_RC={rc}", "-e", f"SG_PVT={pvt}",
                                      "-e", "SG_DESIGN=sg_alu32", prefix[-1],
                                      "openroad", "-no_init", "-exit", "diagnose.tcl"]
            out = report / (name + ".log")
            try:
                run(command, out, timeout=180)
                raw = out.read_text()
                if "SG_PATH_DIAGNOSTICS_END" not in raw.splitlines() or "[ERROR" in raw:
                    raise RuntimeError("missing diagnostics")
                results[name] = "RECORDED"
            except RuntimeError:
                results[name] = "ERROR"
            print(name, out.read_text(errors="replace").split("SG_ANNOTATION")[-1][-3200:])
        if inventory(final) != expected:
            raise ValueError("verified inputs changed")
    finally:
        (report / "diagnostic.json").write_text(json.dumps({
            "revision": os.environ["GITHUB_SHA"], "lock": lock, "source": expected,
            "scripts": {name: sha(work / name) for name in scripts},
            "results": results,
        }, indent=2) + "\n")
    return int(set(results.values()) != {"RECORDED"})


if __name__ == "__main__":
    raise SystemExit(main())
