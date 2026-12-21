"""The golden modules `sun`, `moon` and `planetary`: the geometric places, the equation of time and the Meeus forms, by their models, which the
truth gate holds to the exact values. Class C; the refusals, with 1.1.0's messages, class A. A position is its body, its three numbers and its
timestamp.
"""
import functools
import math
import random

import golden as G
from emit.calendar import outcome
from model import elp2000 as EM
from model import moon as MO
from model import planetary as PL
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


def emit_planetary():
    m = G.Module("planetary")
    rng = random.Random(8)
    whole = {name: getattr(PL, name) for name in ("heliocentric", "earth_heliocentric")}
    for name, fn in whole.items():
        setattr(PL, name, functools.cache(fn))                                # the functions of a date share its sums
    jds = [2451545.0, 2415020.5, 2268923.5, 2634166.5, 990557.5, 3912515.5, 1e300] + [rng.uniform(2268923.5, 2634166.5) for _ in range(18)]
    for k, jd in enumerate(jds):
        m.row("planetary::earth_heliocentric", "C", f(jd), f(*PL.earth_heliocentric(jd)))
        for p in PL.PLANETS:
            at = [G.e("Planet", p), G.f(jd)]
            m.row("planetary::heliocentric", "C", at, f(*PL.heliocentric(p, jd)))
            m.row("planetary::compute_position", "C", at, position(PL.compute_position(p, jd)))
            m.row("planetary::compute_position_meeus", "C", at, position(PL.compute_position_meeus(p, jd)))
            on = jd + rng.uniform(-1.0, 1.0)
            m.row("planetary::heliocentric_on", "C", [*at, G.f(on)], f(*PL.heliocentric_on(p, jd, on)))
        if k < 8:
            m.row("planetary::compute_all_positions", "C", f(jd), [x for q in PL.compute_all_positions(jd) for x in position(q)])
    for p, jd in [("Sun", 2451545.0), ("Moon", 2451545.0), ("Sun", math.nan), ("Jupiter", math.nan), ("Pluto", math.inf)]:
        for name in ("heliocentric", "compute_position"):
            m.row(f"planetary::{name}", "A", [G.e("Planet", p), G.f(jd)], outcome(getattr(PL, name), p, jd, kinds=""))
    for p in ("Sun", "Moon"):
        m.row("planetary::compute_position_meeus", "A", [G.e("Planet", p), G.f(2451545.0)], outcome(PL.compute_position_meeus, p, 2451545.0, kinds=""))
    for jd in (math.nan, -math.inf):
        m.row("planetary::compute_all_positions", "A", f(jd), outcome(PL.compute_all_positions, jd, kinds=""))
        for p in ("Mercury", "Venus", "Mars"):
            m.row("planetary::compute_position", "C", [G.e("Planet", p), G.f(jd)], position(PL.compute_position(p, jd)))
        for p in PL.PLANETS:
            m.row("planetary::compute_position_meeus", "C", [G.e("Planet", p), G.f(jd)], position(PL.compute_position_meeus(p, jd)))
    for name, fn in whole.items():
        setattr(PL, name, fn)
    for _ in range(150):
        h = (rng.uniform(0.0, 360.0), rng.uniform(-20.0, 20.0), rng.uniform(0.3, 50.0), rng.uniform(0.0, 360.0), rng.uniform(-0.01, 0.01), rng.uniform(0.98, 1.02))
        m.row("planetary::heliocentric_to_geocentric", "C", f(*h), f(*PL.heliocentric_to_geocentric(*h)))
    anomalies = [(1.5, 0.0), (1.0, 0.01), (0.5, 0.9), (0.0, 1.0), (math.nan, 0.1), (math.inf, 0.2), (3.0, 1.0), (0.001, 0.999)]
    for x, e in anomalies + [(rng.uniform(-7.0, 7.0), rng.uniform(0.0, 0.97)) for _ in range(120)]:
        m.row("planetary::solve_kepler", "C", f(x, e), f(PL.solve_kepler(x, e)))
    return m
