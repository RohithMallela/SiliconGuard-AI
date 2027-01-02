"""Export actual PDNSim rail circuits to investigate external source resistance."""
import json
import shutil

from .artifacts import inventory, sha
from .physical import ROOT, checked_lock, container
from .replay import original
from .runner import run


def main():
    lock = checked_lock()
    work = ROOT / "evidence/grid-export"
    final = work / "final"
    original(ROOT / "alu-baseline-evidence.zip", final)
    for name in ("replay.tcl", "grid_export.tcl"):
        shutil.copyfile(ROOT / "eda/tcl" / name, work / name)
    initial = inventory(work)
    base = container(work, lock)
    cmd = base[:-1] + ["-e", "SG_DESIGN=sg_alu32", "-e", "SG_RC=nom",
                       "-e", "SG_PVT=tt_025C_1v80", base[-1],
                       "openroad", "-no_init", "-exit", "grid_export.tcl"]
    log = work / "export.log"
    try:
        run(cmd, log, timeout=180)
        for net in ("VPWR", "VGND"):
            circuit = work / f"{net}.sp"
            if f"SG_PDN_EXPORTED {net}" not in log.read_text().splitlines():
                raise ValueError(f"missing export marker for {net}")
            lines = circuit.read_text().splitlines()
            print(net, "line count", len(lines), "head", lines[:8], "tail", lines[-10:])
        if any(sha(work / name) != digest for name, digest in initial.items()):
            raise ValueError("archived inputs changed")
    finally:
        print(log.read_text(errors="replace")[-6500:])
        (work / "record.json").write_text(json.dumps({
            "inputs": initial, "lock": lock,
            "output": {p.name: sha(p) for p in work.iterdir() if p.is_file() and p.name not in initial},
        }, indent=2) + "\n")


if __name__ == "__main__":
    main()
