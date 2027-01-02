"""Independently reopen a pinned MAC or RV32I layout and retain each failure."""
import argparse
import json
from pathlib import Path

from .artifacts import sha
from .measurements import read_bundle
from .physical import ROOT
from .replay import measure
from .strict import read_json

RUNS = {"sg_mac": 53148869869, "sg_rv32": 53149463718}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("design", choices=RUNS)
    p.add_argument("archive", type=Path)
    args = p.parse_args()
    design = args.design
    expected = read_json((ROOT / f"environment/physical-{RUNS[design]}.json").read_bytes())[design]
    if sha(ROOT / "rtl" / design / f"{design}.v") != expected["input_hashes"][f"{design}.v"]:
        raise ValueError("golden RTL changed")
    if sha(ROOT / "configs/designs" / f"{design}.json") != expected["input_hashes"]["config.json"]:
        raise ValueError("golden design configuration changed")
    out = ROOT / "evidence" / design
    out.mkdir(parents=True, exist_ok=False)
    final = out / "original"
    diagnostic = read_bundle(args.archive, design, expected, final=final)
    (out / "screen.json").write_text(json.dumps(diagnostic, indent=2, allow_nan=False) + "\n")
    print(design, diagnostic["status"], json.dumps(diagnostic["errors"]), flush=True)
    measure(final, design, out / "reports")
    return int(bool(diagnostic["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
