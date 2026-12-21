"""The golden module `elp2000`: the Moon by ELP/MPP02, by the model (model/elp2000.py), which the truth gate holds to the exact sums of the
published terms. Class C.
"""
import functools
import math
import random

import golden as G
from model import elp2000 as EM


def f(*xs):
    return [G.f(x) for x in xs]


def emit():
    m = G.Module("elp2000")
    rng = random.Random(2003)
    jds = [2451545.0, 2448724.5, 2444239.5, 2446239.5, 2448239.5, 2450239.5, 2452239.5, 2268923.5, 2634166.5, 625000.0, 4270000.0, 1e300, -1e300,
           math.nan, math.inf, -math.inf]
    jds += [rng.uniform(2268923.5, 2634166.5) for _ in range(40)] + [rng.uniform(990557.5, 3912515.5) for _ in range(20)]
    powers, series = EM.Powers, EM.Powers.series
    powers.series, EM.Powers = functools.cache(series), functools.cache(powers)       # the five functions of a date share its sums
    for jd in jds:
        m.row("elp2000::lunar_coordinates", "C", f(jd), f(*EM.lunar_coordinates(jd)))
        for name in ("lunar_longitude", "lunar_latitude", "lunar_distance_km", "lunar_distance_au"):
            m.row(f"elp2000::{name}", "C", f(jd), f(getattr(EM, name)(jd)))
    powers.series, EM.Powers = series, powers
    return m
