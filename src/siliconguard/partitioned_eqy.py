"""Run a second independent equivalence strategy on the real final netlist."""
import argparse
import json
import os
import shutil

from .artifacts import inventory, sha
from .measurements import read_bundle
from .physical import ROOT, checked_lock, container
from .replay_bundle import RUNS
from .runner import run
from .strict import read_json


def main():
    p = argparse.ArgumentParser()
    p.add_argument("design", choices=RUNS)
    design = p.parse_args().design
    lock = checked_lock()
    pin = read_json((ROOT / f"environment/physical-{RUNS[design]}.json").read_bytes())[design]
    inputs = {"config.json": ROOT / f"configs/designs/{design}.json",
              f"{design}.v": ROOT / f"rtl/{design}/{design}.v"}
    if any(sha(path) != pin["input_hashes"][name] for name, path in inputs.items()):
        raise ValueError("golden proof input drift")
    work = ROOT / "evidence" / "partitioned"
    final = work / "final"
    read_bundle(ROOT / "design.zip", design, pin, final=final)
    for name, path in inputs.items():
        shutil.copyfile(path, work / name)
    shutil.copyfile(ROOT / "eda/independent_eqy.py", work / "independent_eqy.py")
    log = work / "eqy.log"
    try:
        run(container(work, lock) + ["python3", "independent_eqy.py"], log, timeout=720)
    finally:
        if inventory(final) != pin["final_hashes"]:
            raise ValueError("netlist evidence changed")
        print(log.read_text(errors="replace")[-6500:])
        (work / "proof-inputs.json").write_text(json.dumps(dict(
            revision=os.environ["GITHUB_SHA"], lock=lock, archive=pin,
            proof_script=sha(work / "independent_eqy.py"), log=sha(log),
        ), indent=2) + "\n")


if __name__ == "__main__":
    main()
