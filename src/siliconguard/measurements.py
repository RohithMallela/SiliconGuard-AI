"""Read OpenLane 2.3.10 final reports. Diagnostic output never grants eligibility."""
import hashlib
import itertools
import json
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile

from .artifacts import sha
from .core import numeric
from .strict import read_json

CORNERS = tuple(f"{rc}_{pvt}" for rc, pvt in itertools.product(
    ("min", "nom", "max"), ("ff_n40C_1v95", "tt_025C_1v80", "ss_100C_1v60")))
ZERO_COUNTS = (
    "design__lint_error__count", "design__inferred_latch__count",
    "design__instance_unmapped__count", "synthesis__check_error__count",
    "design__max_slew_violation__count", "design__max_cap_violation__count",
    "design__max_fanout_violation__count", "design__power_grid_violation__count",
    "route__antenna_violation__count", "route__drc_errors",
    "design__disconnected_pin__count", "design__critical_disconnected_pin__count",
    "timing__unannotated_net_filtered__count", "design__xor_difference__count",
    "magic__drc_error__count", "klayout__drc_error__count",
    "magic__illegal_overlap__count", "design__lvs_error__count", "flow__errors__count",
)


def inspect_metrics(raw):
    """Return a strict diagnostic for a flat OpenLane metrics JSON document."""
    errors = []
    try:
        data = read_json(raw)
    except ValueError as exc:
        # Continue collecting failure reasons, retaining the rejection unconditionally.
        errors.append(f"invalid JSON metrics: {exc}")
        data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("metrics object required")
    for name, v in data.items():
        if isinstance(v, (int, float)) and not numeric(v):
            errors.append(f"invalid number {name}")

    def field(key, *, positive=False, zero=False):
        value = data.get(key)
        if not numeric(value):
            errors.append(f"missing or invalid {key}")
            return None
        if value < 0 or (positive and value <= 0) or (zero and value != 0):
            errors.append(f"{key}={value}")
        return value

    for k in ZERO_COUNTS:
        field(k, zero=True)
    timing = {}
    for corner in CORNERS:
        row = {}
        for mode in ("setup", "hold"):
            for suffix in ("__ws", "_r2r__ws", "__tns", "_vio__count"):
                key = mode + suffix
                row[key] = field(f"timing__{key}__corner:{corner}",
                                 zero=suffix in ("__tns", "_vio__count"))
        for kind in ("slew", "cap", "fanout"):
            field(f"design__max_{kind}_violation__count__corner:{corner}", zero=True)
        timing[corner] = row
    area = field("design__instance__area", positive=True)
    power = field("power__total", positive=True)
    drop = {net: field(f"design_powergrid__drop__worst__net:{net}__corner:nom_tt_025C_1v80")
            for net in ("VPWR", "VGND")}
    return {"status": "REJECTED" if errors else "REPORT_SCREEN_ONLY",
            "errors": errors, "timing_ns_and_counts": timing, "area_um2": area,
            "power_w": power, "nominal_drop_v": drop}


def read_bundle(archive, design, expected, *, final=None):
    if sha(archive) != expected["sha256"]:
        raise ValueError("wrong ZIP digest")
    with ZipFile(archive) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or z.testzip() is not None:
            raise ValueError("bad ZIP inventory")
        manifest = read_json(z.read(design + "/manifest.json"))
        if (manifest["design"] != design or manifest["status"] != "FLOW_EXECUTED_NOT_VERIFIED"
                or type(manifest["execution"]["exit_code"]) is not int
                or manifest["execution"]["exit_code"] != 0):
            raise ValueError("execution mismatch")
        for k in ("revision", "run", "versions", "frozen", "input_hashes", "final_hashes"):
            if expected[k] != manifest[k]:
                raise ValueError("provenance mismatch " + k)
        prefix = design + "/runs/baseline/final/"
        if {name[len(prefix):] for name in names if name.startswith(prefix)} != set(expected["final_hashes"]):
            raise ValueError("output inventory mismatch")
        for base, hashes in ((design + "/", expected["input_hashes"]),
                             (prefix, expected["final_hashes"])):
            for name, digest in hashes.items():
                with z.open(base + name) as src:
                    if hashlib.file_digest(src, "sha256").hexdigest() != digest:
                        raise ValueError("file hash mismatch " + name)
        print("Matched inputs and", len(expected["final_hashes"]), "final files")
        resolved = design + "/runs/baseline/resolved.json"
        if resolved in names:
            config = json.loads(z.read(resolved))
            print("Resolved repair settings", {k: v for k, v in config.items()
                                               if "RESIZER" in k or "REPAIR" in k})
        if final is not None:
            final.mkdir(parents=True, exist_ok=False)
            for name in expected["final_hashes"]:
                destination = final / name
                if not destination.resolve().is_relative_to(final.resolve()):
                    raise ValueError("archive path outside staging")
                destination.parent.mkdir(parents=True, exist_ok=True)
                with z.open(prefix + name) as src, destination.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
        return inspect_metrics(z.read(prefix + "metrics.json"))


if __name__ == "__main__":
    design = sys.argv[1]
    pins = read_json(Path("environment/physical-53148869869.json").read_bytes())
    expected = pins[design]
    report = read_bundle(Path("bundle.zip"), design, expected)
    report.update(design=design, source=expected["revision"], archive=expected["sha256"])
    raw = json.dumps(report, indent=2, allow_nan=False)
    print(raw)
    Path("screen.json").write_text(raw + "\n")
    if report["errors"]:
        raise SystemExit(1)
