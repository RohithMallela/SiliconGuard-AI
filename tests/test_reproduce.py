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
