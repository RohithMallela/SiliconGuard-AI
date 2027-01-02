"""Cross-check the pinned ALU replay independently of its OpenROAD driver."""

import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

from .artifacts import canonical, sha
from .core import numeric
from .measurements import CORNERS
from .replay import grids
from .strict import read_json

NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
RAILS = ("VPWR", "VGND")
HEADER = ["Instance", "Terminal", "Layer", "X location", "Y location", "Voltage"]


def report_number(report, label):
    values = re.findall(rf"^{label}$", report, re.MULTILINE)
    if len(values) != 1:
        raise ValueError(f"incomplete or ambiguous report field {label}")
    value = float(values[0])
    if not numeric(value):
        raise ValueError("nonfinite report value")
    return value


def timing(raw, corner):
    report = raw.decode()
    rc, pvt = corner.split("_", 1)
    marks = [f"SG_REPLAY sg_alu32 {rc} {pvt}", "SG_MAX", "SG_MIN",
             "SG_R2R", "SG_POWER", "SG_END"]
    lines = report.splitlines()
    if ([line for line in lines if line in marks] != marks
            or " time 1ns" not in lines or "[ERROR" in report):
        raise ValueError(f"invalid replay or time units at {corner}")
    setup, hold, r2r, power = ("\n".join(lines[lines.index(a)+1:lines.index(b)])
                               for a, b in zip(marks[1:], marks[2:]))
    setup_ns = report_number(setup, rf"worst slack ({NUMBER})")
    hold_ns = report_number(hold, rf"worst slack ({NUMBER})")
    tns_ns = report_number(setup, rf"tns ({NUMBER})")
    slack = [float(v) for v in re.findall(
        rf"^\s*({NUMBER})\s+slack \((?:MET|VIOLATED)\)$", r2r, re.MULTILINE)]
    if len(slack) != 2 or not all(map(numeric, slack)):
        raise ValueError(f"incomplete register path coverage at {corner}")
    if "Power (Watts)" not in power:
        raise ValueError("power units absent")
    power_w = report_number(power, rf"Total\s+{NUMBER}\s+{NUMBER}\s+{NUMBER}\s+({NUMBER})\s+100\.0%")
    area_um2 = report_number(power, rf"Design area ({NUMBER}) u\^2 .+")
    if power_w <= 0 or area_um2 <= 0:
        raise ValueError("nonpositive area or power")
    return {
        "setup_ns": setup_ns, "hold_ns": hold_ns, "setup_tns_ns": tns_ns,
        "r2r_setup_ns": slack[0], "r2r_hold_ns": slack[1],
        "power_w": power_w, "rounded_area_um2": area_um2,
        "unannotated_drivers": int(report_number(report, r"Found (\d+) unannotated drivers\.")),
        "partially_annotated_drivers": int(report_number(report, r"Found (\d+) partially unannotated drivers\.")),
    }


def voltages(raw, net, supply):
    reader = csv.reader(io.StringIO(raw.decode()), strict=True)
    if next(reader, None) != HEADER:
        raise ValueError("voltage CSV schema changed")
    output = {}
    for instance, terminal, layer, x, y, value in reader:
        coords = float(x), float(y)
        voltage = float(value)
        identity = instance, terminal, layer, *coords
        if (not instance or not layer or terminal != net or identity in output
                or not all(map(numeric, (*coords, voltage))) or not 0 <= voltage <= supply):
            raise ValueError(f"invalid or duplicate voltage row on {net}: {identity}")
        output[identity] = voltage
    if not output:
        raise ValueError(f"no voltage rows for {net}")
    worst = supply - min(output.values()) if net == "VPWR" else max(output.values())
    return output, worst


def inspect_archive(path, pin, original, scenario_file):
    if sha(path) != pin["sha256"]:
        raise ValueError("wrong replay archive")
    scenarios = list(grids(read_json(scenario_file.read_bytes())))
    timing_rows, geometry, distributions = {}, {}, {}
    issues = []
    with ZipFile(path) as archive:
        meta = read_json(archive.read("replay.json"))
        if (meta["revision"] != pin["revision"] or meta["design"] != "sg_alu32"
                or meta["inputs"] != original or meta["checkpoint"] != sha256(canonical(original)).hexdigest()
                or meta["scenarios"] != sha(scenario_file) or meta["failures"] != []
                or meta["status"] != "REPLAY_EXECUTED_NOT_VERIFIED"):
            raise ValueError("incorrect checkpoint, revision or scenario manifest")
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(meta["reports"]) | {"replay.json"}:
            raise ValueError("replay archive inventory mismatch")
        for name, digest in meta["reports"].items():
            if sha256(archive.read(name)).hexdigest() != digest:
                raise ValueError(f"report digest mismatch at {name}")

        proof = archive.read("equivalence.log").decode()
        if ("Of those cells 37 are proven and 0 are unproven." not in proof
                or "Equivalence successfully proven!" not in proof or "ERROR:" in proof):
            raise ValueError("incomplete equivalence proof")

        for corner in CORNERS:
            row = timing(archive.read(corner + ".log"), corner)
            timing_rows[corner] = row
            if min(row[k] for k in ("setup_ns", "hold_ns", "r2r_setup_ns", "r2r_hold_ns")) < 0 or row["setup_tns_ns"] != 0:
                issues.append(f"{corner}: timing violation")
            if row["unannotated_drivers"] or row["partially_annotated_drivers"]:
                issues.append(f"{corner}: parasitic annotation coverage requires review")

        for split, name, (rc, pvt, source) in scenarios:
            supply = {"tt_025C_1v80": 1.8, "ss_100C_1v60": 1.6, "ff_n40C_1v95": 1.95}[pvt]
            prefix = f"{split}/{name}/"
            log = archive.read(prefix + "grid.log").decode()
            if (f"SG_GRID {rc} {pvt} {source} {supply}" not in log.splitlines()
                    or "SG_END" not in log.splitlines() or "[ERROR" in log):
                raise ValueError(f"invalid scenario report {name}")
            reported = re.findall(rf"^Worstcase IR drop:\s+({NUMBER}) V$", log, re.MULTILINE)
            if len(reported) != len(RAILS):
                raise ValueError(f"missing rail summary {name}")
            geometry[name] = {"split": split, "rails": {}}
            for net, value in zip(RAILS, map(float, reported), strict=True):
                if f"All shapes on net {net} are connected." not in log:
                    raise ValueError(f"missing connectivity report {name}/{net}")
                samples, worst = voltages(archive.read(prefix + net + ".csv"), net, supply)
                # CSV rounds to 1 uV. Console rounds to three significant digits.
                if not numeric(value) or value < 0 or abs(value - worst) > 0.00000051 + 0.005 * value:
                    raise ValueError(f"CSV and console disagree for {name}/{net}")
                distributions[name, net] = samples
                geometry[name]["rails"][net] = {"nodes": len(samples), "csv_worst_v": worst,
                                                "reported_worst_v": value}
        for net in RAILS:
            reference = distributions[scenarios[0][1], net]
            if any(distributions[name, net].keys() != reference.keys() for _, name, _ in scenarios):
                issues.append(f"{net}: inconsistent voltage node coverage")
            for i, (split, name, _) in enumerate(scenarios):
                if split == "optimization":
                    for other_split, other, _ in scenarios[:i]:
                        if other_split == split and distributions[name, net] == distributions[other, net]:
                            issues.append(f"{net}: identical voltage outputs for {other} and {name}")
    return {"status": "BLOCKED" if issues else "REPLAY_CHECKS_ONLY", "issues": issues,
            "provenance": pin, "timing": timing_rows, "source_geometry": geometry,
            "equivalence_points": 37}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    path = parser.parse_args().archive
    pin = read_json(Path("environment/replay-53150101224.json").read_bytes())
    original = read_json(Path("environment/alu-52853860316.json").read_bytes())["final_hashes"]
    report = inspect_archive(path, pin, original, Path("configs/scenarios/source-models.json"))
    raw = json.dumps(report, indent=2, allow_nan=False) + "\n"
    Path("observations.json").write_text(raw)
    print(raw)
    return int(bool(report["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
