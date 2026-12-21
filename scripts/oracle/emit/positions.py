"""The golden modules `sun`, `moon`, `planetary`, `aberration` and `apparent`: the geometric places, the equation of time, the Meeus forms,
light-time, aberration and the apparent places, by their models, which the truth gate holds to the exact values. Class C; the refusals, with 1.1.0's messages, class A. A position is its body, its three numbers and its
timestamp.
"""
import functools
import math
import random

import golden as G
from emit.calendar import given, outcome
from model import aberration as AB
from model import apparent as AP
from model import elp2000 as EM
from model import moon as MO
from model import planetary as PL
from model import sun as SU
from model.num import JyotishError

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
        m.row("sun::solar_position", "C", f(jd), given(position, SU.solar_position, jd))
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
            m.row("moon::lunar_position", "C", f(jd), given(position, MO.lunar_position, jd))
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
            m.row("planetary::heliocentric", "C", at, given(lambda v: f(*v), PL.heliocentric, p, jd))
            m.row("planetary::compute_position", "C", at, given(position, PL.compute_position, p, jd))
            m.row("planetary::compute_position_meeus", "C", at, given(position, PL.compute_position_meeus, p, jd))
            on = jd + rng.uniform(-1.0, 1.0)
            m.row("planetary::heliocentric_on", "C", [*at, G.f(on)], given(lambda v: f(*v), PL.heliocentric_on, p, jd, on))
        if k < 8:
            m.row("planetary::compute_all_positions", "C", f(jd), given(lambda all_: [x for q in all_ for x in position(q)], PL.compute_all_positions, jd))
    for p, jd in [("Sun", 2451545.0), ("Moon", 2451545.0), ("Sun", math.nan), ("Jupiter", math.nan), ("Pluto", math.inf)]:
        for name in ("heliocentric", "compute_position"):
            m.row(f"planetary::{name}", "A", [G.e("Planet", p), G.f(jd)], outcome(getattr(PL, name), p, jd, kinds=""))
    for p in ("Sun", "Moon"):
        m.row("planetary::compute_position_meeus", "A", [G.e("Planet", p), G.f(2451545.0)], outcome(PL.compute_position_meeus, p, 2451545.0, kinds=""))
    for jd in (math.nan, -math.inf):
        m.row("planetary::compute_all_positions", "A", f(jd), outcome(PL.compute_all_positions, jd, kinds=""))
        for p in ("Mercury", "Venus", "Mars"):
            m.row("planetary::compute_position", "A", [G.e("Planet", p), G.f(jd)], outcome(PL.compute_position, p, jd, kinds=""))
        for p in PL.PLANETS:
            m.row("planetary::compute_position_meeus", "A", [G.e("Planet", p), G.f(jd)], outcome(PL.compute_position_meeus, p, jd, kinds=""))
    for name, fn in whole.items():
        setattr(PL, name, fn)
    for _ in range(150):
        h = (rng.uniform(0.0, 360.0), rng.uniform(-20.0, 20.0), rng.uniform(0.3, 50.0), rng.uniform(0.0, 360.0), rng.uniform(-0.01, 0.01), rng.uniform(0.98, 1.02))
        m.row("planetary::heliocentric_to_geocentric", "C", f(*h), f(*PL.heliocentric_to_geocentric(*h)))
    anomalies = [(1.5, 0.0), (1.0, 0.01), (0.5, 0.9), (0.0, 1.0), (math.nan, 0.1), (math.inf, 0.2), (3.0, 1.0), (0.001, 0.999)]
    for x, e in anomalies + [(rng.uniform(-7.0, 7.0), rng.uniform(0.0, 0.97)) for _ in range(120)]:
        m.row("planetary::solve_kepler", "C", f(x, e), f(PL.solve_kepler(x, e)))
    return m


def direction(rng):
    z, t = rng.uniform(-1.0, 1.0), rng.uniform(0.0, 2.0 * math.pi)
    s = math.sqrt(1.0 - z * z)
    return s * math.cos(t), s * math.sin(t), z


def unit(v):
    n = math.dist(v, (0.0, 0.0, 0.0))
    return tuple(x / n for x in v)


def orbit_at(*c):
    """A heliocentric place that moves evenly: (λ, β, r) at J2000.0, each with its rate a day. The dispatcher has the same."""
    return lambda t: (c[0] + c[1] * (t - 2451545.0), c[2] + c[3] * (t - 2451545.0), c[4] + c[5] * (t - 2451545.0))


def emit_aberration():
    m = G.Module("aberration")
    rng = random.Random(23)
    for d in [0.0, -0.0, 1.0, 5.0, math.nan, math.inf] + [10.0 ** rng.uniform(-3.0, 2.0) for _ in range(60)]:
        m.row("aberration::light_time", "B", f(d), f(AB.light_time(d)))
    for k in range(200):
        em, d, e = rng.uniform(0.98, 1.02), 10.0 ** rng.uniform(-0.5, 1.6), direction(rng)
        p = direction(rng)
        if k % 5 < 2:                                                         # beside the Sun, the limb and closer
            p = unit(tuple(-a + 10.0 ** rng.uniform(-4.0, -1.0) * b for a, b in zip(e, p)))
        q = unit(tuple(a * em + b * d for a, b in zip(e, p)))
        m.row("aberration::deflect_by_sun", "B", f(*p, *q, *e, em), f(*AB.deflect_by_sun(p, q, e, em)))
    for p, q, e, em in (((1.0, 0.0, 0.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), 1.0), ((0.0, 1.0, 0.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 0.5),
                        ((math.nan, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 1.0)):
        m.row("aberration::deflect_by_sun", "B", f(*p, *q, *e, em), f(*AB.deflect_by_sun(p, q, e, em)))
    places = [(280.0, 100.0, 5.0, 23.44, 2451545.0), (280.0, 100.0, 0.0, 23.44, 2451545.0), (45.0, 45.0, 90.0, 23.44, 2451545.0), (45.0, 45.0, -90.0, 23.44, 2451545.0),
              (0.0, 0.0, 89.9999999999, 23.44, 2268923.5), (10.0, 20.0, 1.0, 23.44, math.nan), (math.inf, 0.0, 0.0, 23.44, 2451545.0), (10.0, 20.0, 1.0, math.nan, 2451545.0)]
    places += [(rng.uniform(-360.0, 720.0), rng.uniform(-360.0, 720.0), rng.choice((rng.uniform(-8.0, 8.0), rng.uniform(-89.0, 89.0))), rng.uniform(22.0, 25.0),
                rng.choice((rng.uniform(2268923.5, 2634166.5), rng.uniform(990557.5, 3912515.5)))) for _ in range(250)]
    for sun, lon, lat, eps, jd in places:
        m.row("aberration::annual_aberration", "C", f(sun, lon, lat, eps, jd), f(*AB.annual_aberration(sun, lon, lat, eps, jd)))
        m.row("aberration::apply_aberration", "C", f(lon, lat, sun, eps, jd), f(*AB.apply_aberration(lon, lat, sun, eps, jd)))
    orbits = [(2451545.0, 100.0, 0.0, 2.0, 0.0, 1.5, 0.0, 280.0, 0.0, 0.0, 0.0, 1.0, 0.0), (math.nan, 100.0, 0.1, 2.0, 0.0, 1.5, 0.0, 280.0, 1.0, 0.0, 0.0, 1.0, 0.0)]
    for _ in range(150):
        row = [rng.uniform(2400000.5, 2500000.5)]
        for a in (10.0 ** rng.uniform(-0.5, 1.6), rng.uniform(0.98, 1.02)):
            row += [rng.uniform(0.0, 360.0), 0.9856 / (a * math.sqrt(a)), rng.uniform(-7.0, 7.0), rng.uniform(-1e-6, 1e-6), a, rng.uniform(-1e-7, 1e-7) * a]
        orbits.append(tuple(row))
    for jd, *c in orbits:
        m.row("aberration::light_time_correction", "C", f(jd, *c), given(lambda v: f(*v), AB.light_time_correction, jd, orbit_at(*c[:6]), orbit_at(*c[6:])))
    for v in [tuple(c) for c in ((rng.uniform(0.0, 360.0), rng.uniform(-20.0, 20.0), rng.uniform(0.3, 50.0), rng.uniform(0.0, 360.0), rng.uniform(-0.01, 0.01), rng.uniform(0.98, 1.02))
                                 for _ in range(60))]:
        m.row("aberration::geocentric_vector", "C", f(*v), f(*AB.geocentric_vector(*v)))
    return m


def emit_apparent():
    m = G.Module("apparent")
    rng = random.Random(33)
    kept = {name: getattr(AP, name) for name in ("aberrated", "heliocentric_on", "earth_heliocentric", "nutation_longitude")}
    for name, fn in kept.items():
        setattr(AP, name, functools.cache(fn))                                # the functions of a date share its sums
    typed = lambda p, kind: [*position(p), G.e("PositionType", kind)]  # noqa: E731

    def row(name, p, jd, shape):
        """A body's row: what the model gives, or its refusal. At 1e300 the light-time is no number, and TOP2013 refuses the second pass."""
        try:
            got = shape(getattr(AP, name)(p, jd))
        except JyotishError:
            got = outcome(getattr(AP, name), p, jd, kinds="")
        m.row(f"apparent::{name}", "C", [G.e("Planet", p), G.f(jd)], got)
    jds = [2451545.0, 2448724.5, 2415020.5, 2268923.5, 2634166.5, 1e300] + [rng.uniform(2268923.5, 2634166.5) for _ in range(12)]
    for k, jd in enumerate(jds):
        m.row("apparent::apparent_sun", "C", f(jd), given(lambda x: typed(x, "Apparent"), AP.apparent_sun, jd))
        m.row("apparent::apparent_moon", "C", f(jd), given(lambda x: typed(x, "Apparent"), AP.apparent_moon, jd))
        for p in PL.PLANETS:
            row("apparent_position", p, jd, lambda x: typed(x, "Apparent"))
        for p in ("Sun", "Moon", *PL.PLANETS) if k < 6 else ("Sun", "Moon", "Mars"):
            row("aberrated_lon_lat", p, jd, lambda x: f(*x))
            row("apparent_lon_lat", p, jd, lambda x: f(*x))
            row("apparent_longitude", p, jd, lambda x: f(x))
            if k < 3:
                row("geometric_position", p, jd, lambda x: typed(x, "Geometric"))
    nan = math.nan
    for p, jd in (("Sun", 2451545.0), ("Moon", 2451545.0), ("Moon", nan), ("Jupiter", nan), ("Pluto", -math.inf)):
        m.row("apparent::apparent_position", "A", [G.e("Planet", p), G.f(jd)], outcome(AP.apparent_position, p, jd, kinds=""))
    for name in ("aberrated_lon_lat", "apparent_lon_lat", "apparent_longitude", "geometric_position"):
        m.row(f"apparent::{name}", "A", [G.e("Planet", "Saturn"), G.f(nan)], outcome(getattr(AP, name), "Saturn", nan, kinds=""))
    m.row("apparent::apparent_position", "A", [G.e("Planet", "Mars"), G.f(nan)], outcome(AP.apparent_position, "Mars", nan, kinds=""))
    m.row("apparent::apparent_sun", "A", f(nan), outcome(AP.apparent_sun, nan, kinds=""))
    m.row("apparent::apparent_moon", "A", f(math.inf), outcome(AP.apparent_moon, math.inf, kinds=""))
    for name, fn in kept.items():
        setattr(AP, name, fn)
    return m
