"""Stage the preserved ALU and bind independent DRC/LVS to its input bytes."""
import json
import os
import shutil

from .artifacts import inventory, sha
from .physical import ROOT, checked_lock, container
from .replay import original
from .runner import run


def main():
    lock = checked_lock()
    work = ROOT / "evidence/layout"
    final = work / "final"
    original(ROOT / "alu-baseline-evidence.zip", final)
    shutil.copyfile(ROOT / "rtl/sg_alu32/sg_alu32.v", work / "sg_alu32.v")
    shutil.copyfile(ROOT / "configs/designs/sg_alu32.json", work / "config.json")
    shutil.copyfile(ROOT / "eda/layout_checks.py", work / "layout_checks.py")
    frozen = inventory(work)
    log = work / "physical-checks.log"
    try:
        run(container(work, lock) + ["python3", "layout_checks.py"], log, timeout=1600)
    finally:
        print(log.read_text(errors="replace")[-4500:])
        if any(sha(work / name) != digest for name, digest in frozen.items()):
            raise ValueError("archived input altered")
        (work / "proof-inputs.json").write_text(json.dumps({
            "revision": os.environ["GITHUB_SHA"], "lock": lock, "inputs": frozen,
            "log_sha256": sha(log),
        }, indent=2) + "\n")


if __name__ == "__main__":
    main()
