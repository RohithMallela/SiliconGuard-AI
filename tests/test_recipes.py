import json
import pytest
from siliconguard.recipes import MENU, proposal, configure, check_resolved


@pytest.mark.parametrize("bad", ['{"action":"control"}', '{"action":"route","cmd":"exec"}',
                                 '{"action":"route","action":"slew30"}',
                                 '{"action":"route;exit"}', '[]', '{"action":true}'])
def test_no_arbitrary_instructions(bad):
    with pytest.raises(ValueError):
        proposal(bad)


@pytest.mark.parametrize("action", MENU)
def test_only_repair_options_change(action):
    base = {"CLOCK_PERIOD": 25, "VERILOG_FILES": ["dir::gold.v"]}
    changed = configure(base, action.name)
    assert {k: changed[k] for k in base} == base
    assert set(changed) - set(base) <= {"DESIGN_REPAIR_MAX_SLEW_PCT", "RUN_POST_GRT_DESIGN_REPAIR"}
    if action.name != "control":
        assert proposal(json.dumps(dict(action=action.name))) == action
    else:
        assert changed == base
    check_resolved(action.settings(), action.name)
    with pytest.raises(ValueError):
        check_resolved({**action.settings(), "RUN_POST_GRT_DESIGN_REPAIR": 1}, action.name)
    with pytest.raises(ValueError):
        configure({**base, "DESIGN_REPAIR_MAX_SLEW_PCT": 15}, action.name)
