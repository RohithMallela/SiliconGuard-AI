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
                       "-e", "SG_PVT=tt_025C_1v80"]
    failed = []
    try:
        for source in ("FULL", "BUMPS", "STRAPS"):
            log = work / f"export-{source}.log"
            try:
                run(cmd + ["-e", f"SG_EXPORT_SOURCE={source}", base[-1],
                           "openroad", "-no_init", "-exit", "grid_export.tcl"], log, timeout=180)
                for net in ("VPWR", "VGND"):
                    circuit = work / f"{net}.{source}.sp"
                    if f"SG_PDN_EXPORTED {net}" not in log.read_text().splitlines():
                        raise ValueError(f"missing export marker for {net}")
                    lines = circuit.read_text().splitlines()
                    print(net, source, "line count", len(lines), "head", lines[:8], "tail", lines[-10:])
            except (OSError, RuntimeError, ValueError) as error:
                failed.append(source)
                print(source, error)
            print(log.read_text(errors="replace")[-1200:])
        if any(sha(work / name) != digest for name, digest in initial.items()):
            raise ValueError("archived inputs changed")
    finally:
        (work / "record.json").write_text(json.dumps({
            "inputs": initial, "lock": lock, "failed": failed,
            "output": {p.name: sha(p) for p in work.iterdir() if p.is_file() and p.name not in initial},
        }, indent=2) + "\n")


    return int(set(failed) == {"FULL", "BUMPS", "STRAPS"})


if __name__ == "__main__":
    raise SystemExit(main())
