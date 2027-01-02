"""Compare a fixed OpenDB post-CTS topology repair to an unchanged fork."""
import json
import os
import shutil

from .artifacts import Store, inventory, sha
from .measurements import inspect_metrics
from .physical import ROOT, checked_lock, container, freeze
from .resume import DESIGN, command, record_diagnostics
from .runner import run


def main():
    lock = checked_lock()
    inputs = freeze(DESIGN)
    home = ROOT / "evidence/topology"
    source = home / "post-cts"
    source.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(ROOT / f"configs/designs/{DESIGN}.json", source / "config.json")
    shutil.copyfile(ROOT / f"rtl/{DESIGN}/{DESIGN}.v", source / f"{DESIGN}.v")
    prefix_log = home / "standard-cts.log"
    try:
        run(command(source, lock) + ["--run-tag", "tree", "--to", "OpenROAD.CTS", "config.json"],
            prefix_log, timeout=1000)
    finally:
        record_diagnostics(prefix_log)
    matches = [p for p in (source / "runs/tree").glob("*openroad-cts/state_out.json")]
    if len(matches) != 1:
        raise ValueError("missing immutable post-CTS state")
    stage = matches[0].relative_to(source)
    original = json.loads(matches[0].read_bytes())
    store = Store(home / "store")
    identity = store.capture(source)
    checkpoint = store.verify(identity)
    script = ROOT / "eda/tcl/split_clock_leaves.tcl"
    results = {}
    for arm in ("control", "split"):
        work = home / arm
        store.restore(identity, work)
        log = home / f"{arm}.log"
        try:
            initial = stage
            if arm == "split":
                shutil.copyfile(script, work / "split_clock_leaves.tcl")
                raw = original["odb"]
                if not raw.startswith("/work/") or raw.removeprefix("/work/") not in checkpoint:
                    raise ValueError("unexpected checkpoint database")
                base = container(work, lock)
                edit_log = home / "split-topology.log"
                try:
                    run(base[:-1] + ["-e", f"SG_CTS_ODB={raw}", base[-1],
                                    "openroad", "-no_init", "-exit", "split_clock_leaves.tcl"],
                        edit_log, timeout=120)
                finally:
                    record_diagnostics(edit_log)
                edit = edit_log.read_text().splitlines()
                if "SG_SPLIT_END" not in edit or not any(s.startswith("SG_SPLIT ") for s in edit):
                    raise ValueError("clock topology repair incomplete")
                changed = {"odb": "repaired.odb", "def": "repaired.def",
                           "nl": "repaired.nl.v", "pnl": "repaired.pnl.v"}
                if any(not (work / path).stat().st_size for path in changed.values()):
                    raise ValueError("missing ECO view")
                repair_state = {**original, **{k: "/work/" + v for k, v in changed.items()}}
                initial = "repair-state.json"
                (work / initial).write_text(json.dumps(repair_state) + "\n")
            execution = run(command(work, lock) + ["--run-tag", "routed", "--from", "OpenROAD.STAMidPNR-1",
                            "--with-initial-state", f"/work/{initial}", "config.json"], log, timeout=1700)
            if any(sha(work / path) != digest for path, digest in checkpoint.items()):
                raise ValueError("checkpoint drift during ECO")
            final = work / "runs/routed/final"
            digests = inventory(final)
            if not {f"gds/{DESIGN}.gds", f"odb/{DESIGN}.odb", f"sdc/{DESIGN}.sdc"} <= set(digests):
                raise ValueError("incomplete physical release view")
            screened = inspect_metrics((final / "metrics.json").read_bytes())
            results[arm] = dict(status=screened["status"], issues=screened["errors"],
                                execution=execution, final_hashes=digests)
            (work / "screen.json").write_text(json.dumps(screened, indent=2, allow_nan=False) + "\n")
        except (OSError, RuntimeError, ValueError) as error:
            results[arm] = dict(status="FAILED", issues=[str(error)])
        finally:
            record_diagnostics(log)
    if inventory(source) != store.verify(identity) or inputs != freeze(DESIGN):
        raise ValueError("golden checkpoint or frozen inputs changed")
    output = dict(revision=os.environ["GITHUB_SHA"], stage=str(stage), lock=lock, initial=identity,
                  fixed_action_sha256=sha(script), results=results)
    data = json.dumps(output, indent=2, allow_nan=False)
    (home / "topology.json").write_text(data + "\n")
    print(data)
    return int(any(result["status"] != "REPORT_SCREEN_ONLY" for result in results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
