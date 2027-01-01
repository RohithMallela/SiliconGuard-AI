"""Synthetic-only experiment and leakage tests."""
from dataclasses import replace
import pytest

from siliconguard.measurements import CORNERS
from siliconguard.study import ARMS, compare, cross_validate, recommend, summary


def rows(design):
    return {arm: dict(action=arm, frozen={f"rtl/{design}/{design}.v": design},
                      fixture=True, run=design, revision="test", status="REPORT_SCREEN_ONLY",
                      errors=[], power_w=1, area_um2=10, elapsed_s=1,
                      timing_ns_and_counts={c: {"setup__ws": 1, "hold__ws": .1} for c in CORNERS},
                      nominal_drop_v={"VPWR": drop, "VGND": .1})
            for arm, drop in zip(ARMS, [1, .9, .8, 1.1])}


def sample(name):
    return compare(name, rows(name), fixture=True)


def test_disjoint_and_one_attempt():
    cases = list(map(sample, "abcd"))
    assert all(r["fixed"] == .9 and r["knn"] == .8 for r in cross_validate(cases))
    result = recommend(cases[:3], replace(cases[3], losses=(0, 2, None)))
    assert result["proposal"] == {"action": "route"}
    assert result["status"] == "FIXTURE_ONLY"
    assert recommend(cases[:2], cases[3])["status"] == "ABSTAIN"


@pytest.mark.parametrize("field", ["run", "source", "design"])
def test_leakage(field):
    case = sample("a")
    with pytest.raises(ValueError, match="leakage"):
        recommend([replace(case, **{field: "b"})], sample("b"))


def test_missing_or_failed_arms_remain_visible():
    data = rows("a")
    del data["route"]
    data["slew30"].update(status="REJECTED", errors=["hold"])
    data["route30"]["area_um2"] = 11
    case = compare("a", data, fixture=True)
    assert case.losses == (None, None, None)
    assert case.missing == ("route",)
    assert case.rejected == ("slew30", "route30")
    assert summary(case)["attempts"] == 3
    assert summary(case)["comparable"] == 0


def test_failed_control_can_never_generate_improvement():
    data = rows("a")
    data["control"].update(status="REJECTED", errors=["Infinity"])
    case = compare("a", data, fixture=True)
    assert case.losses == (None, None, None)
    assert recommend(list(map(sample, "bcd")), case)["status"] == "ABSTAIN"


def test_mixed_epochs_and_synthetic_data():
    data = rows("a")
    with pytest.raises(ValueError, match="fixture"):
        compare("a", data)
    data["route"]["run"] = "other"
    with pytest.raises(ValueError, match="unpaired"):
        compare("a", data, fixture=True)

def test_no_mixed_training():
    with pytest.raises(ValueError, match="fixture"):
        recommend([sample("a")], replace(sample("b"), fixture=False), k=1)
