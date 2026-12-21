"""The golden modules `star`, `refraction`, `parallax` and `physical`, by their models, which the truth gate holds to the exact values. The
catalogue, its texts, what is found in it and the refusals are class A; the rest, class C.
"""
import functools
import math
import random

import golden as G
from emit.calendar import given, outcome
from model import parallax as PA
from model import physical as PH
from model import planetary as PL
from model import refraction as RE
from model import star as ST

SPECIAL = [math.nan, math.inf, -math.inf]


def f(*xs):
    return [G.f(x) for x in xs]


def emit_star():
    m = G.Module("star")
    rng = random.Random(57)
    cat = ST.catalogue()
    number = {s[0]: k for k, s in enumerate(cat)}
    for k, s in enumerate(cat):
        m.row("star::NAVIGATIONAL_STARS", "A", [G.i(k)], [G.s(s[0]), G.s(s[1]), *f(*s[2:])])
        m.row("Star::to_string", "A", [G.i(k)], [G.s(f"{s[0]} ({s[1]}, mag {G.rust_fixed(s[6], 2)})")])
        for jd in [2451545.0, 2460000.5, rng.uniform(990557.5, 3912515.5)] + (SPECIAL + [1e300] if k < 3 else []):
            m.row("Star::position_at", "C", [G.i(k), G.f(jd)], f(*ST.position_at(s, jd)))
    for star in [("", "", 10.0, 90.0, 1.0, 0.5, 0.0), ("", "", 10.0, -90.0, 1.0, -0.5, 0.0), ("", "", 359.9999, 89.9999999999, 9.0, 9.0, 0.0), ("", "", 1.0, 0.0, -9.0, 0.0, 0.0)]:
        for jd in (2451545.0, 2488070.0):
            m.row("Star::position_at<numbers>", "C", f(*star[2:6], jd), f(*ST.position_at(star, jd)))
    names = [s[0] for s in cat] + [s[0].upper() for s in cat[:20]] + [s[0].lower() for s in cat[20:40]]
    names += ["sIrIuS", "", "Siriu", "Siriuss", "nonexistent", " Sirius", "α CMa", "rigil kent", "rigilkent", "SIRIUS\x00", "vegå"]
    for name in names:
        got = ST.find_star(name)
        m.row("star::find_star", "A", [G.s(name)], [G.i(number[got[0]])] if got else ["n:"])
    for n in (0, 1, 3, 10, 57, 58, 59, 1000, 2 ** 63 - 1):
        m.row("star::brightest_stars", "A", [G.i(n)], [G.i(len(ST.brightest_stars(n))), *(G.i(number[s[0]]) for s in ST.brightest_stars(n))])
    return m


def emit_refraction():
    m = G.Module("refraction")
    rng = random.Random(16)
    lows = [RE.BENNETT_MIN_ALT, RE.SAEMUNDSSON_MIN_ALT]
    alts = [0.0, -0.0, 90.0, 10.0, 45.0, -0.575, -1.0, -5.0, -90.0, 180.0, *lows, *(math.nextafter(x, s) for x in lows for s in SPECIAL[1:])] + SPECIAL
    alts += [rng.uniform(-3.0, 90.0) for _ in range(120)] + [rng.uniform(-2.0, 2.0) for _ in range(60)]
    for h in alts:
        for name in ("refraction_bennett", "refraction_saemundsson", "apparent_to_true", "true_to_apparent"):
            m.row(f"refraction::{name}", "C", f(h), f(getattr(RE, name)(h)))
        p, t = rng.uniform(500.0, 1080.0), rng.uniform(-40.0, 45.0)
        m.row("refraction::refraction_with_conditions", "C", f(h, p, t), f(RE.refraction_with_conditions(h, p, t)))
    for p, t in ((0.0, 10.0), (-1.0, 10.0), (1010.0, -273.0), (1010.0, -273.1), (1010.0, 10.0), (math.nan, 10.0), (1010.0, math.nan), (math.inf, 10.0), (1010.0, math.inf)):
        m.row("refraction::refraction_with_conditions", "C", f(10.0, p, t), f(RE.refraction_with_conditions(10.0, p, t)))
    return m


def emit_parallax():
    m = G.Module("parallax")
    rng = random.Random(40)
    places = [(0.0, 0.0, 0.0), (90.0, 0.0, 0.0), (-90.0, 180.0, 2835.0), (51.5, -0.1, 0.0), (27.9881, 86.925, 8848.86), (math.nan, 0.0, 0.0), (45.0, 7.0, math.inf)]
    places += [(rng.uniform(-90.0, 90.0), rng.uniform(-180.0, 180.0), rng.choice((0.0, rng.uniform(-400.0, 9000.0)))) for _ in range(120)]
    for lat, _, h in places:
        m.row("Observer::geocentric_params", "C", f(lat, h), f(*PA.geocentric_params(lat, h)))
    for d in [384400.0, 6378.137, 6378.0, 0.0, -0.0, -384400.0, *SPECIAL] + [10.0 ** rng.uniform(3.81, 10.0) for _ in range(80)]:
        m.row("parallax::horizontal_parallax", "C", f(d), f(PA.horizontal_parallax(d) if d else PA.rad_to_deg(PA.asin(math.copysign(math.inf, d)))))
    for d in [1.0, 0.00257, 30.0, *SPECIAL] + [10.0 ** rng.uniform(-2.0, 1.7) for _ in range(60)]:
        m.row("parallax::horizontal_parallax_au", "C", f(d), f(PA.horizontal_parallax_au(d)))
    for h, p in [(0.0, 0.95), (90.0, 0.95), (-90.0, 0.95), (math.nan, 0.95), (10.0, math.nan)] + [(rng.uniform(-90.0, 90.0), rng.uniform(0.0, 1.03)) for _ in range(80)]:
        m.row("parallax::parallax_in_altitude", "C", f(h, p), f(PA.parallax_in_altitude(h, p)))
    moons = [(133.162, -3.229, 368410.0, 197.0, 23.44, 51.5, -0.1, 0.0), (120.0, 90.0, 384400.0, 30.0, 23.44, 45.0, 0.0, 0.0), (120.0, -90.0, 384400.0, 30.0, 23.44, 45.0, 0.0, 0.0),
             (100.0, 0.0, 384400.0, 100.0, 23.44, 0.0, 0.0, 0.0), (0.0, 0.0, math.inf, 0.0, 23.44, 0.0, 0.0, 0.0), (math.nan, 0.0, 384400.0, 0.0, 23.44, 0.0, 0.0, 0.0), (1.0, 2.0, 0.0, 3.0, 23.44, 4.0, 5.0, 0.0), (1.0, 2.0, -384400.0, 3.0, 23.44, 4.0, 5.0, 0.0),
              (1.0, 2.0, math.nan, 3.0, 23.44, 4.0, 5.0, 0.0)]
    moons += [(rng.uniform(0.0, 360.0), rng.uniform(-5.5, 5.5), rng.uniform(356000.0, 407000.0), rng.uniform(0.0, 360.0), rng.uniform(23.0, 24.0), *rng.choice(places[:5] + places[7:]))
              for _ in range(200)]
    for a in moons:
        m.row("parallax::topocentric_moon", "C", f(*a), given(lambda v: f(*v), PA.topocentric_moon, *a[:5], a[5:]))
    for jd in [2451545.0, 2448724.5, math.nan, 1e300] + [rng.uniform(2268923.5, 2634166.5) for _ in range(40)]:
        o = rng.choice(places[:5] + places[7:])
        m.row("parallax::correct_lunar_position", "C", f(jd, *o), given(lambda v: f(*v), PA.correct_lunar_position, jd, o))
    return m


def emit_physical():
    m = G.Module("physical")
    rng = random.Random(55)
    kept = [(PL, "heliocentric"), (PL, "earth_heliocentric"), (PH, "heliocentric"), (PH, "earth_heliocentric"), (PH, "lunar_coordinates"), (PH, "lunar_distance_km"),
            (PH, "solar_longitude"), (PH, "solar_latitude"), (PH, "solar_distance_au")]
    whole = [(mod, name, getattr(mod, name)) for mod, name in kept]
    for mod, name, fn in whole:
        setattr(mod, name, functools.cache(fn))                               # the functions of a date share its sums
    bodies = ("Sun", "Moon", *PL.PLANETS)
    names = ("apparent_diameter", "phase_angle", "illuminated_fraction", "elongation")
    for b in bodies:
        m.row("physical::equatorial_diameter_km", "A", [G.e("Planet", b)], f(PH.equatorial_diameter_km(b)))
        for jd in [2451545.0, 2448724.5, 2448976.5, 2453558.0] + [rng.uniform(2268923.5, 2634166.5) for _ in range(12)]:
            for name in names:
                m.row(f"physical::{name}", "C", [G.e("Planet", b), G.f(jd)], f(getattr(PH, name)(b, jd)))
    for b in ("Sun", "Moon", "Mars"):
        for name in names:
            m.row(f"physical::{name}", "C", [G.e("Planet", b), G.f(math.nan)], given(f, getattr(PH, name), b, math.nan))
    for name in names:
        m.row(f"physical::{name}", "A", [G.e("Planet", "Saturn"), G.f(math.inf)], outcome(getattr(PH, name), "Saturn", math.inf, kinds=""))
    for mod, name, fn in whole:
        setattr(mod, name, fn)
    pairs = [(10.0, 0.0, 10.0, 0.0), (10.0, 0.0, 190.0, 0.0), (0.0, 90.0, 123.0, 90.0), (0.0, 90.0, 5.0, -90.0), (0.0, 1e-9, 0.0, 0.0), (180.0, 1e-9, 0.0, 0.0), (math.nan, 0.0, 0.0, 0.0)]
    for p in pairs + [(rng.uniform(0.0, 360.0), rng.uniform(-90.0, 90.0), rng.uniform(0.0, 360.0), rng.uniform(-90.0, 90.0)) for _ in range(150)]:
        m.row("physical::separation", "C", f(*p), f(PH.separation(*p)))
    return m
