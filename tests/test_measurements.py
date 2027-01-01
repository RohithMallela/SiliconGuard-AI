"""Synthetic schema tests, isolated from archived observations."""
import json

import pytest

from siliconguard.measurements import CORNERS, ZERO_COUNTS, inspect_metrics


def fixture():
    data = dict.fromkeys(ZERO_COUNTS, 0)
    data.update(design__instance__area=1, power__total=1)
    for corner in CORNERS:
        for mode in ("setup", "hold"):
            for suffix in ("__ws", "_r2r__ws", "__tns", "_vio__count"):
                data[f"timing__{mode}{suffix}__corner:{corner}"] = 0
        for check in ("fanout", "cap", "slew"):
            data[f"design__max_{check}_violation__count__corner:{corner}"] = 0
    for net in ("VPWR", "VGND"):
        data[f"design_powergrid__drop__worst__net:{net}__corner:nom_tt_025C_1v80"] = 0
    return data


def test_full_coverage_is_only_a_screen():
    result = inspect_metrics(json.dumps(fixture()))
    assert result["status"] == "REPORT_SCREEN_ONLY"
    assert len(result["timing_ns_and_counts"]) == 9


@pytest.mark.parametrize("key", ZERO_COUNTS)
def test_counts_fail_closed(key):
    data = fixture()
    for bad in (None, True, 1, -1, "0", float("inf")):
        data[key] = bad
        report = inspect_metrics(json.dumps(data))
        assert report["status"] == "REJECTED"
        json.dumps(report, allow_nan=False)


@pytest.mark.parametrize("corner", CORNERS)
def test_no_aggregate_substitution(corner):
    data = fixture()
    data["timing__hold__ws"] = 1
    del data[f"timing__hold__ws__corner:{corner}"]
    assert inspect_metrics(json.dumps(data))["errors"]


def test_nonfinite_r2r_and_duplicate_keys():
    data = fixture()
    data["timing__setup_r2r__ws__corner:min_ff_n40C_1v95"] = float("inf")
    report = inspect_metrics(json.dumps(data))
    assert any("r2r" in e for e in report["errors"])
    duplicate = '{"power__total":100,' + json.dumps(fixture())[1:]
    assert "duplicate" in inspect_metrics(duplicate)["errors"][0]
