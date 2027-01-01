from copy import deepcopy
from pathlib import Path
import pytest

from siliconguard.replay import grids
from siliconguard.strict import read_json


def test_grid_splits():
    data = read_json(Path("configs/scenarios/source-models.json").read_bytes())
    assert [item[1] for item in grids(data)] == ["G00", "G01", "G02", "G07"]
    for change in ({"id": "../path"}, {"id": "G00"}, {"source": "FULL;exec"},
                   {"pvt": "bad"}, {"rc": "unknown"}, {"cmd": "exec"},
                   {"rc": "nom", "pvt": "tt_025C_1v80"}):
        wrong = deepcopy(data)
        wrong["held_out"][0].update(change)
        with pytest.raises(ValueError):
            list(grids(wrong))
