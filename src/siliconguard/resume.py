"""Resume the same pre-CTS OpenLane checkpoint in isolated candidate directories."""
import json
import os
from pathlib import Path
import shutil

from .artifacts import Store, inventory, sha
from .measurements import inspect_metrics
from .physical import ROOT, checked_lock, container, freeze
from .recipes import check_resolved, configure
from .runner import run
from .strict import read_json

DESIGN = "sg_alu32"
STAGE = "OpenROAD.DetailedPlacement"
NEXT = "OpenROAD.CTS"
ARMS = ("control", "cts8")


def command(work, lock):
    return container(work, lock) + ["openlane", "--manual-pdk", "--pdk", lock["pdk"]]


def record_diagnostics(path):
    if path.exists():
        print(path.name, path.read_text(errors="replace")[-2800:], flush=True)


def main():
    lock = checked_lock()
    frozen = freeze(DESIGN)
    home = ROOT / "evidence/resume"
    work = home / "placement"
    work.mkdir(parents=True, exist_ok=False)
    golden_config = ROOT / f"configs/designs/{DESIGN}.json"
    shutil.copyfile(golden_config, work / "config.json")
    shutil.copyfile(ROOT / f"rtl/{DESIGN}/{DESIGN}.v", work / f"{DESIGN}.v")
    log = home / "placement.log"
    run(command(work, lock) + ["--run-tag", "placed", "--to", STAGE, "config.json"],
        log, timeout=1000)
    matches = [p for p in (work / "runs/placed").glob("*/state_out.json")
               if p.parent.name.endswith("openroad-detailedplacement")]
    if len(matches) != 1:
        raise ValueError("cannot identify one final placement state")
    state = matches[0].relative_to(work)
    placement = json.loads(matches[0].read_bytes())
    for required in ("odb", "def", "nl"):
        view = placement.get(required)
        if not isinstance(view, str) or not view.startswith("/work/"):
            raise ValueError(f"missing local placement view {required}")
        actual = work / view.removeprefix("/work/")
        if not actual.resolve().is_relative_to(work.resolve()) or not actual.is_file():
            raise ValueError(f"invalid placement view {required}")
    store = Store(home / "store")
    checkpoint = store.capture(work)
    expected = store.verify(checkpoint)
    golden = read_json(golden_config.read_bytes())
    results = {}
    for arm in ARMS:
        candidate = home / arm
        store.restore(checkpoint, candidate)
        if inventory(candidate) != expected:
            raise ValueError("placement rollback mismatch")
        if arm != "control":
            (candidate / "config.json").write_text(json.dumps(configure(golden, arm), indent=2) + "\n")
        log = home / f"{arm}.log"
        try:
            execution = run(command(candidate, lock) + ["--run-tag", "resumed", "--from", NEXT,
                            "--with-initial-state", f"/work/{state}", "config.json"],
                            log, timeout=1700)
            # Verify the source stage remained intact even when the candidate failed its screen.
            for path, digest in expected.items():
                if path != "config.json" and sha(candidate / path) != digest:
                    raise ValueError(f"{arm}: restored placement files changed: {path}")
            final = candidate / "runs/resumed/final"
            resolved = read_json((final.parent / "resolved.json").read_bytes())
            check_resolved(resolved, arm)
            paths = inventory(final)
            for required in (f"gds/{DESIGN}.gds", f"odb/{DESIGN}.odb", f"sdc/{DESIGN}.sdc",
                             f"nl/{DESIGN}.nl.v", "metrics.json"):
                if required not in paths:
                    raise ValueError(f"{arm}: missing resumed output {required}")
            screen = inspect_metrics((final / "metrics.json").read_bytes())
            (candidate / "screen.json").write_text(json.dumps(screen, indent=2, allow_nan=False) + "\n")
            results[arm] = {"status": screen["status"], "errors": screen["errors"],
                            "execution": execution, "outputs": paths, "resolved": sha(final.parent / "resolved.json")}
        except (OSError, RuntimeError, ValueError) as error:
            results[arm] = {"status": "FLOW_FAILED", "error": str(error)}
        finally:
            record_diagnostics(log)
    restored = home / "rollback"
    store.restore(checkpoint, restored)
    if inventory(restored) != expected or inventory(work) != expected or freeze(DESIGN) != frozen:
        raise ValueError("original or rolled-back checkpoint drift")
    report = dict(revision=os.environ["GITHUB_SHA"], checkpoint=checkpoint, frozen=frozen,
                  placement_state=str(state), placement_sha256=expected[str(state)],
                  results=results, exact_rollback=True)
    payload = json.dumps(report, indent=2, allow_nan=False)
    (home / "resume.json").write_text(payload + "\n")
    for arm, result in results.items():
        print(arm, result["status"], result.get("error", result.get("errors")))
    return int(any(item["status"] != "REPORT_SCREEN_ONLY" for item in results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
