"""The golden modules `sun` and `moon`: the geometric places, the equation of time and Meeus's forms, by their models, which the truth gate
holds to the exact values. Class C. A position is its body, its three numbers and its timestamp.
"""
import functools
import math
import random

import golden as G
from model import elp2000 as EM
from model import moon as MO
from model import sun as SU

SPECIAL = [math.nan, math.inf, -math.inf, 1e300]


def f(*xs):
    return [G.f(x) for x in xs]


def position(p):
    body, lon, lat, r, stamp = p
    return [G.e("Planet", body), *f(lon, lat, r), G.i(stamp)]


def dates(rng, near, wide):
    return ([2451545.0, 2448908.5, 2448724.5, 2415020.5, 2268923.5, 2634166.5, *SPECIAL] + [rng.uniform(2268923.5, 2634166.5) for _ in range(near)]
            + [rng.uniform(990557.5, 3912515.5) for _ in range(wide)])


def emit_sun():
    m = G.Module("sun")
    rng = random.Random(25)
    for jd in dates(rng, 60, 20):
        for name in ("solar_longitude", "solar_distance_au", "solar_latitude", "equation_of_time", "solar_longitude_meeus", "solar_distance_au_meeus"):
            m.row(f"sun::{name}", "C", f(jd), f(getattr(SU, name)(jd)))
        m.row("sun::solar_position", "C", f(jd), position(SU.solar_position(jd)))
    return m


def emit_moon():
    m = G.Module("moon")
    rng = random.Random(47)
    powers, series = EM.Powers, EM.Powers.series
    powers.series, EM.Powers = functools.cache(series), functools.cache(powers)       # the functions of a date share its sums
    for k, jd in enumerate(dates(rng, 60, 20)):
        for name in ("lunar_longitude_meeus", "lunar_latitude_meeus", "lunar_distance_km_meeus"):
            m.row(f"moon::{name}", "C", f(jd), f(getattr(MO, name)(jd)))
        if k < 30:
            for name in ("lunar_longitude", "lunar_latitude", "lunar_distance_km", "lunar_distance_au"):
                m.row(f"moon::{name}", "C", f(jd), f(getattr(MO, name)(jd)))
            m.row("moon::lunar_position", "C", f(jd), position(MO.lunar_position(jd)))
    powers.series, EM.Powers = series, powers
    return m
