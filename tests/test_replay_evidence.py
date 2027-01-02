import pytest

from siliconguard.replay_evidence import report_number, voltages

HEADER = b"Instance,Terminal,Layer,X location,Y location,Voltage\n"


@pytest.mark.parametrize("bad", [
    b"",
    b"a,VGND,li1,1,2,1.8\n",
    b"a,VPWR,li1,1,2,1.81\n",
    b"a,VPWR,li1,1,2,1.8\n" * 2,
    b"a,VPWR,li1,nan,2,1.8\n",
    b"a,VPWR,li1,1,2,inf\n",
    b"a,VPWR,li1,1,2\n",
])
def test_invalid_voltage_evidence(bad):
    with pytest.raises(ValueError):
        voltages(HEADER + bad, "VPWR", 1.8)


def test_rail_extrema_and_terminal_locations():
    power = HEADER + b"a,VPWR,li1,0,2,1.7998\na,VPWR,li1,1,2,1.7999\n"
    ground = HEADER + b"a,VGND,li1,0,2,0.0001\na,VGND,li1,1,2,0.0002\n"
    for data, net in ((power, "VPWR"), (ground, "VGND")):
        samples, worst = voltages(data, net, 1.8)
        assert len(samples) == 2
        assert worst == pytest.approx(0.0002)


def test_ambiguous_slack_fails_closed():
    assert report_number("worst slack 1.0", r"worst slack (.*)") == 1.0
    for value in ("", "worst slack 1.0\nworst slack 2.0", "worst slack Infinity"):
        with pytest.raises(ValueError):
            report_number(value, r"worst slack (.*)")
