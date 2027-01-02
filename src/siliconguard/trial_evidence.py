"""Recalculate the repair pilot from original archives on a separate runner."""
import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from .artifacts import sha
from .core import numeric
from .measurements import inspect_metrics
from .recipes import check_resolved, configure, recipe
from .strict import read_json
from .study import ARMS, compare, recommend, summary

DESIGN = "sg_alu32"
COUNTS = ("design__max_slew_violation__count", "design__max_fanout_violation__count",
          "route__antenna_violation__count", "magic__drc_error__count",
          "design__lvs_error__count")


def verify_arm(path, pin, action, golden):
    if sha(path) != pin["sha256"]:
        raise ValueError(f"archive hash mismatch for {action}")
    prefix = action + "/"
    final = prefix + "runs/baseline/final/"
    with ZipFile(path) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate archive paths")
        record = read_json(z.read(prefix + "manifest.json"))
        execution = record["execution"]
        if (record["design"] != DESIGN or record["action"] != action
                or record["settings"] != recipe(action).settings()
                or any(record[k] != pin[k] for k in ("revision", "run"))
                or record["status"] != "FLOW_EXECUTED_NOT_VERIFIED"
                or type(execution["exit_code"]) is not int or execution["exit_code"] != 0):
            raise ValueError(f"wrong producer, flow or arm configuration for {action}")
        hashes = record["final_hashes"]
        if {n.removeprefix(final) for n in names if n.startswith(final)} != set(hashes):
            raise ValueError(f"bad final inventory for {action}")
        for base, files in ((prefix, record["input_hashes"]), (final, hashes)):
            for name, digest in files.items():
                if sha256(z.read(base + name)).hexdigest() != digest:
                    raise ValueError(f"{action}: invalid digest for {name}")
        resolved = z.read(prefix + "runs/baseline/resolved.json")
        if sha256(resolved).hexdigest() != record["resolved_hash"]:
            raise ValueError(f"{action}: invalid resolved configuration digest")
        check_resolved(read_json(resolved), action)
        base = read_json(z.read(prefix + "config.json"))
        if base != configure(golden, action):
            raise ValueError(f"{action}: settings outside the selected repair recipe")
        rtl = f"rtl/{DESIGN}/{DESIGN}.v"
        input_digest = record["input_hashes"][DESIGN + ".v"]
        if record["frozen"][rtl] != input_digest or input_digest != sha(Path(rtl)):
            raise ValueError(f"{action}: golden RTL drift")
        raw = z.read(final + "metrics.json")
        screen = inspect_metrics(raw)
        screen.update(action=action, revision=record["revision"], run=record["run"],
                      final_hashes=hashes, frozen=record["frozen"], elapsed_s=execution["elapsed_s"])
        if screen != read_json(z.read(prefix + "screen.json")):
            raise ValueError(f"{action}: recorded screen and recomputed screen differ")
        raw_counts = json.loads(raw)
        # The strict screen remains rejected if any nonfinite scalar exists.
        counts = {k: raw_counts.get(k) if numeric(raw_counts.get(k)) else None for k in COUNTS}
    return screen, counts


def main():
    pins = read_json(Path("environment/trials-53149685896.json").read_bytes())
    config = read_json(Path(f"configs/designs/{DESIGN}.json").read_bytes())
    if set(pins) != set(ARMS):
        raise ValueError("pinned arm set is incomplete")
    rows, counts = {}, {}
    for action in ARMS:
        rows[action], counts[action] = verify_arm(Path(f"{action}.zip"), pins[action], action, config)
    case = compare(DESIGN, rows)
    result = summary(case)
    result.update(provenance=pins, advice=recommend([], case),
                  measurements={name: {**counts[name], "observations": rows[name]}
                                for name in ARMS})
    raw = json.dumps(result, indent=2, allow_nan=False)
    Path("comparison.json").write_text(raw + "\n")
    for action in ARMS:
        print(action, rows[action]["status"], json.dumps(counts[action], sort_keys=True))
    print(json.dumps({"rejected": case.rejected, "attempts": result["attempts"],
                      "comparable": result["comparable"], "advisor": result["advice"]}))
    return int(result["comparable"] == 0)


if __name__ == "__main__":
    raise SystemExit(main())
