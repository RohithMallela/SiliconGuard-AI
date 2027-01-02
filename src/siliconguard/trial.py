"""One isolated measured design per runner. Always persist rejection diagnostics."""
import json
import sys

from .artifacts import inventory
from .measurements import inspect_metrics
from .physical import ROOT, execute, freeze
from .recipes import recipe
from .strict import read_json


def conduct(action):
    selected = recipe(action)
    output = ROOT / "evidence" / selected.name
    execute("sg_alu32", output, selected.name)
    record = read_json((output / "manifest.json").read_bytes())
    final = output / "runs/baseline/final"
    if record["frozen"] != freeze("sg_alu32") or inventory(final) != record["final_hashes"]:
        raise ValueError("trial inputs or measured outputs changed")
    screen = inspect_metrics((final / "metrics.json").read_bytes())
    screen.update(action=action, revision=record["revision"], run=record["run"],
                  final_hashes=record["final_hashes"], frozen=record["frozen"],
                  elapsed_s=record["execution"]["elapsed_s"])
    (output / "screen.json").write_text(json.dumps(screen, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in screen.items()
                      if k not in ("timing_ns_and_counts", "final_hashes", "frozen")}, indent=2))
    if screen["errors"]:
        raise SystemExit("Rejected by physical report screen")


if __name__ == "__main__":
    conduct(sys.argv[1])
