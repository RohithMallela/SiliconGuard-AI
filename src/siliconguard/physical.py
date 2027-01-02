"""Pinned, offline OpenLane runs. Only fixed design and flow parameters reach tools."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .artifacts import inventory, sha
from .recipes import check_resolved, configure, recipe
from .runner import DESIGNS, run

ROOT = Path(__file__).resolve().parents[2]
LOCK = ROOT / "environment/toolchain.lock.json"
PDK = Path.home() / ".volare"


def checked_lock():
    lock = json.loads(LOCK.read_text())
    if not (os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and os.environ.get("RUNNER_OS") == "Linux"
            and os.environ.get("GITHUB_REPOSITORY") == "RohithMallela/SiliconGuard-AI"):
        raise RuntimeError("requires public project GitHub-hosted Linux runner")
    if (PDK / lock["pdk"]).resolve(strict=True).parent.name != lock["pdk_revision"]:
        raise ValueError("PDK revision mismatch")
    return lock


def container(work, lock):
    return ["docker", "run", "--rm", "--network", "none", "--user",
            f"{os.getuid()}:{os.getgid()}", "-v", f"{PDK}:{PDK}:ro",
            "-v", f"{work}:/work", "-w", "/work", "-e", f"PDK_ROOT={PDK}",
            "-e", "HOME=/tmp", lock["container_digest"]]


def freeze(design):
    if design not in DESIGNS:
        raise ValueError("unsupported design")
    paths = [LOCK, Path(__file__), Path(__file__).with_name("recipes.py"), ROOT / "rtl" / design / f"{design}.v",
             ROOT / "configs/designs" / f"{design}.json",
             ROOT / "configs/policies/pilot.json", ROOT / "configs/scenarios/pilot.json"]
    return {str(p.relative_to(ROOT)): sha(p) for p in paths}


def execute(design, output, action="control"):
    tag = "baseline"
    selected = recipe(action)
    frozen = freeze(design)
    lock = checked_lock()
    work = output.resolve()
    work.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(ROOT / "rtl" / design / f"{design}.v", work / f"{design}.v")
    shutil.copyfile(ROOT / "configs/designs" / f"{design}.json", work / "config.json")
    if action != "control":
        config = json.loads((work / "config.json").read_bytes())
        (work / "config.json").write_text(json.dumps(configure(config, action), indent=2) + "\n")
    initial = inventory(work)
    prefix = container(work, lock)
    record = dict(status="INCOMPLETE", revision=os.environ["GITHUB_SHA"],
                  run=os.environ["GITHUB_RUN_ID"], design=design, frozen=frozen,
                  input_hashes=initial, lock=lock, action=action, settings=selected.settings())
    try:
        versions = {}
        for tool, arg in [("openroad", "-version"), ("yosys", "-V"), ("openlane", "--version")]:
            versions[tool] = subprocess.check_output(prefix + [tool, arg], text=True, timeout=60).strip()
            print(tool, versions[tool], flush=True)
        record["versions"] = versions
        if versions["yosys"] != lock["yosys"]:
            raise ValueError("Yosys version mismatch")
        if versions["openlane"].splitlines()[0] != "OpenLane v" + lock["openlane_pilot"]:
            raise ValueError("OpenLane version mismatch")
        if versions["openroad"] != lock["openroad"]:
            raise ValueError("OpenROAD version mismatch")
        command = prefix + ["openlane", "--manual-pdk", "--pdk", lock["pdk"],
                            "--run-tag", tag, "/work/config.json"]
        record["execution"] = run(command, work / "flow.log", timeout=4200)
        final = work / "runs" / tag / "final"
        files = inventory(final)
        resolved = work / "runs" / tag / "resolved.json"
        if resolved.is_file():
            config = json.loads(resolved.read_bytes())
            check_resolved(config, action)
            record["resolved_hash"] = sha(resolved)
            print("Resolved resizer settings", {k: val for k, val in config.items()
                                                if "RESIZER" in k or "REPAIR" in k})
        else:
            raise ValueError("resolved configuration missing")
        required = [f"gds/{design}.gds", f"odb/{design}.odb", f"nl/{design}.nl.v",
                    f"sdc/{design}.sdc", f"def/{design}.def", f"spice/{design}.spice",
                    "metrics.json", "metrics.csv"]
        required.extend(f"spef/{rc}/{design}.{rc}.spef" for rc in ("min", "nom", "max"))
        for name in required:
            if name not in files or not (final / name).stat().st_size:
                raise ValueError(f"missing or empty {name}")
        if freeze(design) != frozen or any(sha(work / k) != v for k, v in initial.items()):
            raise ValueError("golden input drift")
        record.update(status="FLOW_EXECUTED_NOT_VERIFIED", final_hashes=files)
        print(json.dumps(record, indent=2))
    finally:
        (work / "manifest.json").write_text(json.dumps(record, indent=2) + "\n")
        if (work / "flow.log").exists():
            print((work / "flow.log").read_text(errors="replace")[-3600:])


if __name__ == "__main__":
    execute(sys.argv[1], ROOT / "evidence" / sys.argv[1])
