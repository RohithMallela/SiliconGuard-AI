"""Independently validate four explicit-contact PDNSim cases and both rails."""
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

from .artifacts import canonical, sha
from .core import numeric
from .explicit_sources import CASES
from .replay_evidence import NUMBER, RAILS, voltages
from .strict import read_json


def sources(raw, net, count):
    ports = [tuple(map(float, line.split(","))) for line in raw.decode().splitlines()]
    v = 1.8 if net == "VPWR" else 0.0
    if (len(set(ports)) != count or len(ports) != count
            or any(len(port) != 4 or not all(map(numeric, port))
                   or port[2] <= 0 or port[3] != v for port in ports)):
        raise ValueError("invalid physical source coordinates")
    return ports


def main():
    pin = read_json(Path("environment/explicit-source-53237807809.json").read_bytes())
    original = read_json(Path("environment/alu-52853860316.json").read_bytes())["final_hashes"]
    path = Path("geometry.zip")
    if sha(path) != pin["sha256"]:
        raise ValueError("untrusted geometry archive")
    results, distributions = {}, {}
    with ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("ambiguous scenario file inventory")
        meta = read_json(archive.read("source-scenarios.json"))
        if (meta["revision"] != pin["revision"] or meta["issues"]
                or meta["checkpoint"] != sha256(canonical(original)).hexdigest()
                or meta["scripts"] != {p: sha(Path("eda/tcl") / p)
                                       for p in ("replay.tcl", "explicit_sources.tcl")}
                or set(meta["scenarios"]) != set(CASES)):
            raise ValueError("source manifest mismatch")
        present = {"source-scenarios.json"}
        for case, pattern in CASES.items():
            record = meta["scenarios"][case]
            split = "held_out" if case == "G17" else "optimization"
            if (record["status"] != "MEASURED_GEOMETRY_ONLY" or record["pattern"] != pattern
                    or record["split"] != split):
                raise ValueError(f"{case}: scenario binding mismatch")
            log_path = f"{case}/grid.log"
            present.add(log_path)
            log = archive.read(log_path)
            if sha256(log).hexdigest() != record["log"]:
                raise ValueError("source log hash mismatch")
            log = log.decode()
            if "[ERROR" in log or "SG_EXPLICIT_END" not in log.splitlines():
                raise ValueError("source command failed")
            worst = re.findall(rf"^Worstcase IR drop:\s+({NUMBER}) V$", log, re.MULTILINE)
            if len(worst) != 2:
                raise ValueError("missing rail summaries")
            results[case] = {"split": split, "source_pattern": pattern, "rails": {}}
            for net, reported in zip(RAILS, map(float, worst), strict=True):
                if (f"SG_EXPLICIT_SOURCE {net} {pattern} " not in log
                        or f"All shapes on net {net} are connected." not in log):
                    raise ValueError(f"power grid source or connection missing for {net}")
                files = {}
                for ext in ("vsrc", "csv"):
                    name = net + "." + ext
                    member = f"{case}/{name}"
                    present.add(member)
                    files[ext] = archive.read(member)
                    if sha256(files[ext]).hexdigest() != record["outputs"][name]:
                        raise ValueError(f"source data hash mismatch at {member}")
                ports = sources(files["vsrc"], net, 2 if case == "G10" else 1)
                nodes, maximum = voltages(files["csv"], net, 1.8)
                if not numeric(reported) or reported < 0 or abs(reported-maximum) > 0.00000051 + 0.005*reported:
                    raise ValueError(f"{case}/{net}: independent voltage summary differs")
                if any(nodes.keys() != other.keys() or nodes == other
                       for (name, rail), other in distributions.items() if rail == net):
                    raise ValueError(f"{case}/{net}: node coverage changed or voltages repeated")
                distributions[case, net] = nodes
                results[case]["rails"][net] = {
                    "ports_um_v": ports, "nodes": len(nodes), "reported_worst_mv": reported*1000,
                    "worst_csv_mv": maximum*1000,
                }
        if set(names) != present:
            raise ValueError("unexpected unverified files in geometry archive")
    output = dict(status="DISTINCT_STATIC_SOURCE_GEOMETRY", archive=pin, conditions=results)
    raw = json.dumps(output, indent=2, allow_nan=False) + "\n"
    Path("geometry-audit.json").write_text(raw)
    print(raw)


if __name__ == "__main__":
    main()
