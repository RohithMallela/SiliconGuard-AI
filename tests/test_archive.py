"""Synthetic archive tests. No measured values."""
import json
from zipfile import ZipFile

import pytest

from siliconguard.archive import audit
from siliconguard.artifacts import sha
from siliconguard.strict import read_json


@pytest.mark.parametrize("raw", ['{"k":1,"k":1}', '{"a":{"k":1,"k":2}}',
                                 '[NaN]', '[1e999]', '[-Infinity]'])
def test_strict_json(raw):
    with pytest.raises(ValueError):
        read_json(raw)


@pytest.mark.parametrize("fault", [None, "digest", "content", "manifest", "member",
                                   "golden", "log", "missing", "duplicate", "infinite"])
def test_audit(tmp_path, fault):
    root = tmp_path
    for name in ("rtl/sg_alu32/sg_alu32.v", "configs/designs/sg_alu32.json", "metrics"):
        p = root / name
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_bytes(b'{"bad":Infinity}' if fault == "infinite" else b'{"fixture":true}')
    archive = root / "fixture.zip"
    digest = sha(root / "metrics")
    expected = dict(input_hashes={"config.json": digest, "sg_alu32.v": digest},
                    final_hashes={"metrics.json": digest})
    manifest = dict(expected, status="FLOW_EXECUTED_NOT_VERIFIED",
                    execution={"exit_code": 0}, design="sg_alu32")
    if fault == "manifest":
        manifest["final_hashes"] = {}
    with ZipFile(archive, "w") as z:
        z.writestr("flow.log", "" if fault == "log" else "fixture")
        z.writestr("manifest.json", json.dumps(manifest))
        if fault != "missing":
            z.writestr("runs/baseline/final/metrics.json",
                       b'{}' if fault == "content" else p.read_bytes())
        if fault == "member":
            z.writestr("../file", "extra")
        if fault == "duplicate":
            with pytest.warns(UserWarning):
                z.writestr("flow.log", "extra")
    expected["sha256"] = "wrong" if fault == "digest" else sha(archive)
    if fault == "golden":
        (root / "rtl/sg_alu32/sg_alu32.v").write_text("changed")
    if fault:
        with pytest.raises(ValueError):
            audit(archive, root, expected)
    else:
        assert audit(archive, root, expected) == {"fixture": True}
