"""Compare two independent runners using the same immutable experiment inputs."""

import argparse
import json
import os
from pathlib import Path

from .artifacts import inventory, sha
from .measurements import inspect_metrics
from .physical import ROOT, freeze
from .reproduce import compare_files, gds_records
from .strict import read_json

DESIGN = "sg_alu32"
FINAL = Path("runs/baseline/final")


def read_attempt(directory):
    record = read_json((directory / "manifest.json").read_bytes())
    status = record["status"]
    execution = record["execution"]
    if (status != "FLOW_EXECUTED_NOT_VERIFIED" or record.get("action") != "control"
            or record["design"] != DESIGN or type(execution["exit_code"]) is not int
            or execution["exit_code"] != 0):
        raise ValueError(f"missing completed control evidence in {directory}")
    if record["frozen"] != freeze(DESIGN):
        raise ValueError(f"experiment inputs changed in {directory}")
    if any(sha(directory / name) != digest for name, digest in record["input_hashes"].items()):
        raise ValueError(f"input bytes changed in {directory}")
    if (record["resolved_hash"] != sha(directory / "runs/baseline/resolved.json")
            or record["final_hashes"] != inventory(directory / FINAL)):
        raise ValueError(f"final or resolved artifact drift in {directory}")
    return record


def check(left, right):
    records = [read_attempt(path) for path in (left, right)]
    one, two = records
    if any(one[field] != two[field] for field in
           ("revision", "run", "versions", "frozen", "input_hashes", "lock", "settings")):
        raise ValueError("experiments are unpaired")
    if one["revision"] != os.environ["GITHUB_SHA"] or one["run"] != os.environ["GITHUB_RUN_ID"]:
        raise ValueError("run or source mismatch")
    delta = compare_files(one["final_hashes"], two["final_hashes"])
    screens = [inspect_metrics((path / FINAL / "metrics.json").read_bytes()) for path in (left, right)]
    metadata_only_gds = []
    for name in delta["different"]:
        if name.endswith(".gds"):
            a, b = (list(gds_records((path / FINAL / name).read_bytes())) for path in (left, right))
            if a == b:
                metadata_only_gds.append(name)
    issues = []
    if any(delta[field] for field in ("different", "added", "missing")):
        issues.append("BYTE_REPRODUCIBILITY")
    if any(screen["errors"] for screen in screens):
        issues.append("PHYSICAL_REPORT_SCREEN")
    return {
        "status": "BLOCKED" if issues else "REPRODUCTION_ONLY",
        "issues": issues, "revision": one["revision"], "run": one["run"],
        "outputs": delta, "gds_equal_except_dates_and_padding": metadata_only_gds,
        "physical_errors": [screen["errors"] for screen in screens],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    args = parser.parse_args()
    result = check(args.left, args.right)
    raw = json.dumps(result, indent=2, allow_nan=False) + "\n"
    output = ROOT / "repeated-baseline.json"
    output.write_text(raw)
    print(raw)
    return int(bool(result["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
