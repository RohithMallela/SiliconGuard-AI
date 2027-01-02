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


def test_clock_recipes_keep_timing_and_fanout_constraints_frozen():
    from siliconguard.recipes import CTS_EXPERIMENT

    base = {"CLOCK_PERIOD": 25, "MAX_FANOUT_CONSTRAINT": 10, "MAX_TRANSITION_CONSTRAINT": 0.75}
    for action in CTS_EXPERIMENT:
        config = configure(base, action.name)
        assert {k: config[k] for k in base} == base
        assert config["CTS_SINK_CLUSTERING_SIZE"] <= base["MAX_FANOUT_CONSTRAINT"]
        assert config["RUN_POST_GRT_DESIGN_REPAIR"]
        with pytest.raises(ValueError, match="advisor"):
            proposal(json.dumps({"action": action.name}))
        check_resolved(config, action.name)
