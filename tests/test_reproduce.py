import pytest
from siliconguard.reproduce import compare_files


def test_all_differences_accounted_for():
    left = {"a": "1", "b": "2", "c": "3"}
    right = {"a": "1", "c": "4", "d": "3"}
    assert compare_files(left, right) == {
        "same": ["a"], "missing": ["b"], "different": ["c"], "added": ["d"]
    }
    with pytest.raises(ValueError):
        compare_files({}, right)

def test_gds_date_and_geometry_diagnostics_do_not_change_hash_gate():
    from siliconguard.reproduce import gds_records
    def stream(date, layer):
        return (b"\x00\x1c\x01\x02" + bytes([date])*24 +
                b"\x00\x06\x0d\x02\x00" + bytes([layer]) + b"\x00\x04\x04\x00")
    a, b, c = stream(1, 2), stream(3, 2), stream(1, 3)
    assert list(gds_records(a)) == list(gds_records(b))
    assert list(gds_records(a)) != list(gds_records(c))
    assert compare_files({"layout": a}, {"layout": b})["different"] == ["layout"]
    for broken in (a[:-1], a[:-4], a + b"x", b"\x00\x00"):
        with pytest.raises(ValueError):
            list(gds_records(broken))

def test_date_filter_only_matches_complete_lines(tmp_path):
    from zipfile import ZipFile
    from siliconguard.reproduce import differences
    files = ["a.spef", "b.sdf"]
    (tmp_path / files[0]).write_text('*DATE "old"\n*D_NET abc\n')
    (tmp_path / files[1]).write_text('  (DATE "old")\n(CELL foo)\n')
    with ZipFile(tmp_path / "test.zip", "w") as z:
        z.writestr("sg_alu32/runs/baseline/final/a.spef", '*DATE "new"\n*D_NET abc\n')
        z.writestr("sg_alu32/runs/baseline/final/b.sdf", '(DATE "new") (CELL changed)\n')
        result = differences(tmp_path, files, z)
        assert result["a.spef"] == "same lines excluding dates"
        assert result["b.sdf"] == "line content differs"
