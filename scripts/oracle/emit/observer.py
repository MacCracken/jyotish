"""The golden modules `star` and `refraction`, by their models, which the truth gate holds to the exact values. The catalogue, its texts and
what is found in it are class A; places and refractions, class C.
"""
import math
import random

import golden as G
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
