"""Run distinct fixed supply locations on independent verified ODB restores."""
import json
import os
import shutil

from .artifacts import Store, inventory, sha
from .physical import ROOT, checked_lock, container
from .replay import original
from .runner import run

# Geometry pilot. These IDs are distinct from the uncalibrated resistance pilot.
CASES = {"G10": "balanced", "G11": "west", "G12": "east", "G17": "middle"}


def main():
    lock = checked_lock()
    home = ROOT / "evidence/explicit-source"
    final = home / "original"
    original(ROOT / "alu-baseline-evidence.zip", final)
    store = Store(home / "checkpoints")
    key = store.capture(final)
    scripts = ["replay.tcl", "explicit_sources.tcl"]
    scenarios = {}
    for case, pattern in CASES.items():
        work = home / case
        store.restore(key, work / "final")
        for script in scripts:
            shutil.copyfile(ROOT / "eda/tcl" / script, work / script)
        prefix = container(work, lock)
        args = prefix[:-1] + ["-e", "SG_DESIGN=sg_alu32", "-e", "SG_RC=nom",
                              "-e", "SG_PVT=tt_025C_1v80", "-e", f"SG_SOURCE_PATTERN={pattern}",
                              prefix[-1], "openroad", "-no_init", "-exit", "explicit_sources.tcl"]
        log = work / "grid.log"
        outcome = {"pattern": pattern, "split": "held_out" if case == "G17" else "optimization"}
        try:
            run(args, log, timeout=180)
            if "SG_EXPLICIT_END" not in log.read_text().splitlines():
                raise ValueError("grid execution did not complete")
            outcome["outputs"] = {}
            for net in ("VPWR", "VGND"):
                for ext in ("csv", "vsrc"):
                    file = work / f"{net}.{ext}"
                    if not file.stat().st_size:
                        raise ValueError(f"empty {file.name}")
                    outcome["outputs"][file.name] = sha(file)
            if inventory(work / "final") != store.verify(key):
                raise ValueError("PDN scenario changed checkpoint files")
            outcome["status"] = "MEASURED_GEOMETRY_ONLY"
        except (OSError, RuntimeError, ValueError) as error:
            outcome.update(status="FAILED", error=str(error))
        outcome["log"] = sha(log)
        print(case, log.read_text(errors="replace")[-4100:])
        scenarios[case] = outcome
    issues = [case for case, data in scenarios.items() if data["status"] == "FAILED"]
    for net in ("VPWR", "VGND"):
        for ext in ("vsrc", "csv"):
            digests = [data["outputs"][f"{net}.{ext}"] for data in scenarios.values()
                       if data["status"] == "MEASURED_GEOMETRY_ONLY"]
            if len(set(digests)) != len(CASES):
                issues.append(f"{net}: incomplete or identical {ext} outputs")
    result = dict(revision=os.environ["GITHUB_SHA"], checkpoint=key, lock=lock,
                  scripts={name: sha(ROOT / "eda/tcl" / name) for name in scripts},
                  scenarios=scenarios, issues=issues)
    (home / "source-scenarios.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
