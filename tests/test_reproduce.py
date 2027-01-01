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
