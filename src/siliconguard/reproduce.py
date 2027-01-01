"""Re-read both ALU archives on a clean runner; never infer release from a job exit."""
import json
from pathlib import Path

from .artifacts import inventory
from .measurements import inspect_metrics, read_bundle
from .replay import original
from .strict import read_json


def compare_files(first, second):
    if not first or not second:
        raise ValueError("empty evidence")
    return {
        "same": sorted(k for k in first.keys() & second.keys() if first[k] == second[k]),
        "different": sorted(k for k in first.keys() & second.keys() if first[k] != second[k]),
        "missing": sorted(first.keys() - second.keys()),
        "added": sorted(second.keys() - first.keys()),
    }


def reproduce():
    first = read_json(Path("environment/alu-52853860316.json").read_bytes())
    second = read_json(Path("environment/physical-53148869869.json").read_bytes())["sg_alu32"]
    if str(first["run"]) == str(second["run"]) or first["sha256"] == second["sha256"]:
        raise ValueError("two distinct runs required")
    old = Path("evidence/original")
    original(Path("alu-baseline-evidence.zip"), old)
    first_screen = inspect_metrics((old / "metrics.json").read_bytes())
    second_screen = read_bundle(Path("bundle.zip"), "sg_alu32", second)
    # Every hash in both lists has now been checked against the archive bytes.
    delta = compare_files(inventory(old), second["final_hashes"])
    blockers = []
    if first["input_hashes"] != second["input_hashes"]:
        blockers.append("DESIGN_INPUT_MISMATCH")
    for field in ("different", "missing", "added"):
        if delta[field]:
            blockers.append("OUTPUTS_" + field.upper())
    if first_screen["errors"] or second_screen["errors"]:
        blockers.append("PHYSICAL_SCREEN_REJECTED")
    if not first.get("versions") or first.get("versions") != second.get("versions"):
        blockers.append("IDENTICAL_TOOLCHAIN_UNPROVEN")
    if not first.get("frozen") or first.get("frozen") != second.get("frozen"):
        blockers.append("IDENTICAL_CONTRACT_UNPROVEN")
    captured = read_json(Path("dashboard/site/evidence/sg_alu32.json").read_bytes())
    if captured != dict(second_screen, source=second["revision"], design="sg_alu32",
                        archive=second["sha256"]):
        blockers.append("DISPLAYED_EVIDENCE_MISMATCH")
    return dict(status="BLOCKED" if blockers else "REPRODUCTION_ONLY",
                runs=[first["run"], second["run"]], blockers=blockers, outputs=delta,
                original_errors=first_screen["errors"], repeat_errors=second_screen["errors"])


if __name__ == "__main__":
    result = reproduce()
    report = json.dumps(result, indent=2, allow_nan=False)
    print(report)
    Path("reproduction.json").write_text(report + "\n")
    if result["blockers"]:
        raise SystemExit(1)
