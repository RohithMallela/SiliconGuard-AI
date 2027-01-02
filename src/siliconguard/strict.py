"""Common input validation for machine-produced evidence."""
import json
import math


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key {key}")
        obj[key] = value
    return obj


def _finite(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(f"non-finite value {text}")
    return value


def read_json(raw):
    return json.loads(raw, object_pairs_hook=_unique,
                      parse_float=_finite, parse_constant=_finite)
