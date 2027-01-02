"""Read-only audit of the original OpenLane ALU upload. Never extract or execute it."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from .artifacts import sha
from .strict import read_json


def audit(archive, root, expected):
    if sha(archive) != expected["sha256"]:
        raise ValueError("archive digest mismatch")
    prefix = "runs/baseline/final/"
    hashes = expected["final_hashes"]
    members = {prefix + path for path in hashes} | {"manifest.json", "flow.log"}
    with ZipFile(archive) as z:
        if len(z.infolist()) != len(members) or set(z.namelist()) != members:
            raise ValueError("unexpected, duplicate or missing member")
        if sum(i.file_size for i in z.infolist()) > 512 * 1024**2:
            raise ValueError("archive too large")
        if z.testzip() is not None or not z.getinfo("flow.log").file_size:
            raise ValueError("bad CRC or empty log")
        manifest = read_json(z.read("manifest.json"))
        if (manifest["status"] != "FLOW_EXECUTED_NOT_VERIFIED"
                or manifest["design"] != "sg_alu32"
                or type(manifest["execution"]["exit_code"]) is not int
                or manifest["execution"]["exit_code"] != 0
                or manifest["input_hashes"] != expected["input_hashes"]
                or manifest["final_hashes"] != hashes):
            raise ValueError("manifest disagrees with recorded execution")
        actual = {"sg_alu32.v": sha(root / "rtl/sg_alu32/sg_alu32.v"),
                  "config.json": sha(root / "configs/designs/sg_alu32.json")}
        if actual != expected["input_hashes"]:
            raise ValueError("golden design drift")
        for name, digest in hashes.items():
            with z.open(prefix + name) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError(f"content mismatch {name}")
        print(f"Archive integrity only. Matched {len(hashes)} final outputs.", flush=True)
        raw = z.read(prefix + "metrics.json")
        try:
            metrics = read_json(raw)
        except ValueError:
            # Diagnostic only. The original parse exception must still fail this job.
            for key, value in json.loads(raw).items():
                print(json.dumps([key, str(value)]), flush=True)
            raise
        if not isinstance(metrics, dict) or not metrics:
            raise ValueError("empty metrics")
    return metrics


if __name__ == "__main__":
    root = Path.cwd()
    record = read_json((root / "environment/alu-52853860316.json").read_bytes())
    metrics = audit(Path("alu-baseline-evidence.zip"), root, record)
    print(json.dumps({k: v for k, v in metrics.items()
                      if k.startswith(("timing__", "design__", "power__", "ir__", "magic__",
                                       "klayout__", "route__", "netgen__", "antenna__"))
                      and ("__corner:" not in k or "nom_tt" in k)}, sort_keys=True, indent=2))
