"""The complete admissible action space for the full-flow pilot."""
from dataclasses import dataclass
from .strict import read_json


@dataclass(frozen=True)
class Repair:
    name: str
    slew_margin: int
    post_route: bool
    cluster_size: int | None = None
    grt_slew_margin: int | None = None

    def settings(self):
        settings = {"DESIGN_REPAIR_MAX_SLEW_PCT": self.slew_margin,
                    "RUN_POST_GRT_DESIGN_REPAIR": self.post_route}
        if self.cluster_size is not None:
            settings["CTS_SINK_CLUSTERING_SIZE"] = self.cluster_size
        if self.grt_slew_margin is not None:
            settings["GRT_DESIGN_REPAIR_MAX_SLEW_PCT"] = self.grt_slew_margin
        return settings


MENU = (Repair("control", 20, False), Repair("slew30", 30, False),
        Repair("route", 20, True), Repair("route30", 30, True))


# Measured independently in a second experiment following the clock-net diagnostics.
CTS_EXPERIMENT = (Repair("cts8", 30, True, 8), Repair("cts6", 30, True, 6),
                  Repair("cts8grt", 30, True, 8, 35))


def recipe(name):
    for action in MENU + CTS_EXPERIMENT:
        if action.name == name:
            return action
    raise ValueError("unknown action")


def proposal(raw):
    obj = read_json(raw)
    if not isinstance(obj, dict) or set(obj) != {"action"}:
        raise ValueError("only an action ID is allowed")
    action = recipe(obj["action"])
    if action not in MENU[1:]:
        raise ValueError("action unavailable to the advisor")
    return action


def configure(base, name):
    action = recipe(name)
    if set(base).intersection(action.settings()):
        raise ValueError("conflicting frozen repair settings")
    # Preserve the original control bytes when launching the reference.
    return dict(base) if name == "control" else {**base, **action.settings()}


def check_resolved(config, name):
    for key, value in recipe(name).settings().items():
        if type(config.get(key)) is not type(value) or config[key] != value:
            raise ValueError("repair setting drift: " + key)
