"""The golden modules `zodiac`, `house` and `aspect`, by their models, which the truth gate holds to the exact values. The signs, with their
elements, modalities and cusps, and the aspects' angles, from what 1.1.0 documents of each and not from its formulas, are class A, and so are
the refusals; a sign from a longitude, the mean ayanamsa and the aspects found, class B; the houses, and whatever has the nutation in it,
class C.
"""
import math
import random
import re

import golden as G
import rustsrc as R
from emit.calendar import given, outcome
from model import aspect as AS
from model import house as HO
from model import zodiac as ZO

SPECIAL = [math.nan, math.inf, -math.inf]


def f(*xs):
    return [G.f(x) for x in xs]


def documented():
    """({sign: its element}, {sign: its modality}, {sign: its first degree}), from the comments on the variants of the spec's three enums."""
    text = (R.SRC / "zodiac.rs").read_text(encoding="utf-8")
    of = {}
    for ty, _, _, _, variants in R.enums("zodiac.rs"):
        for name, *_ in variants:
            doc = re.search(rf"/// {name} \(([^)]*)\)\n\s*{name},", text)
            if doc is None:
                raise ValueError(f"chart.py: {ty}::{name} has no comment of the usual form")
            of.setdefault(ty, {})[name] = doc[1]
    parted = [{s: name for name, signs in of[ty].items() for s in signs.split(", ")} for ty in ("Element", "Modality")]
    first = {s: float(span.split("°")[0]) for s, span in of["Sign"].items()}
    if any(set(d) != set(ZO.SIGNS) for d in (*parted, first)):
        raise ValueError("chart.py: the comments of zodiac.rs do not name the twelve signs")
    return (*parted, first)


def emit_zodiac():
    m = G.Module("zodiac")
    rng = random.Random(12)
    element, modality, first = documented()
    sign_at = lambda got: [G.e("Sign", got[0]), G.f(got[1])]  # noqa: E731
    for k, s in enumerate(next(value for _, name, _, _, value, _ in R.consts("zodiac.rs") if name == "SIGNS")):
        m.row("zodiac::SIGNS", "A", [G.i(k)], [G.e("Sign", s)])
        at = [G.e("Sign", s)]
        m.row("Sign::index", "A", at, [G.i(k)])
        m.row("Sign::cusp_longitude", "A", at, f(first[s]))
        m.row("Sign::element", "A", at, [G.e("Element", element[s])])
        m.row("Sign::modality", "A", at, [G.e("Modality", modality[s])])
    for ty, _, _, _, variants in R.enums("zodiac.rs"):
        for name, *_ in variants:
            m.row(f"{ty}::to_string", "A", [G.e(ty, name)], [G.s(name)])
    cusps = [30.0 * k for k in range(-13, 26)]
    lons = [y for x in cusps for y in (math.nextafter(x, -math.inf), x, math.nextafter(x, math.inf))]
    lons += [-1e-15, -0.0, 5e-324, 45.0, 359.99, 1e16, 1e300, -1e300, *SPECIAL] + [rng.uniform(-720.0, 1080.0) for _ in range(150)]
    for x in lons:
        m.row("zodiac::tropical_sign", "B", f(x), given(sign_at, ZO.tropical_sign, x))
    dates = [2451545.0, 2435553.5, 2460310.5, 2488070.0, 1e300, *SPECIAL] + [rng.uniform(990557.5, 3912515.5) for _ in range(60)]
    for jd in dates:
        m.row("zodiac::lahiri_ayanamsa", "B", f(jd), f(ZO.lahiri_ayanamsa(jd)))
        m.row("zodiac::lahiri_ayanamsa_true", "C", f(jd), f(ZO.lahiri_ayanamsa_true(jd)))
    pairs = [(x, jd) for jd in dates[:3] for x in (0.0, 23.85, 45.0, 123.456, 200.0, 359.9999)] + [(math.nan, 2451545.0), (math.inf, 2451545.0), (45.0, math.nan), (45.0, 1e300)]
    pairs += [(rng.uniform(0.0, 360.0), rng.uniform(990557.5, 3912515.5)) for _ in range(120)]
    for x, jd in pairs:
        m.row("zodiac::tropical_to_sidereal", "C", f(x, jd), f(ZO.tropical_to_sidereal(x, jd)))
        m.row("zodiac::sidereal_to_tropical", "C", f(x, jd), f(ZO.sidereal_to_tropical(x, jd)))
        m.row("zodiac::sidereal_sign", "C", f(x, jd), given(sign_at, ZO.sidereal_sign, x, jd))
    return m


def emit_house():
    m = G.Module("house")
    rng = random.Random(4)
    corners = [(197.693, 51.5, 23.44), (0.0, 51.533, 23.45), (0.0, 0.0, 23.44), (90.0, 0.0, 23.44), (180.0, 45.0, 23.44), (270.0, 45.0, 23.44), (270.0, -45.0, 23.44),
               (100.0, 40.0, 23.44), (10.0, -33.9, 23.44), (300.0, 20.0, 23.44), (2451545.0, 51.5, -0.1), (45.0, 30.0, 0.0), (-720.5, 12.0, 23.4)]
    places = corners + [(rng.uniform(0.0, 360.0), rng.uniform(-66.0, 66.0), rng.uniform(22.5, 24.5)) for _ in range(140)]
    edge = [(x, s * lat, 23.44) for x in (0.0, 77.0, 180.0, 269.5) for s in (1.0, -1.0) for lat in (66.5, 66.55, math.nextafter(90.0 - 23.44, 0.0))]
    beyond = [(197.693, 66.56, 23.44), (197.693, 66.6, 23.44), (197.693, -66.6, 23.44), (197.693, 80.0, 23.44), (10.0, 90.0, 23.44), (10.0, -90.0, 23.44), (10.0, 0.0, 90.0), (10.0, 51.5, -40.0),
              (10.0, math.inf, 23.44), (10.0, 51.5, math.inf), (math.nan, 51.5, 23.44), (math.inf, -12.25, 23.44), (10.0, math.nan, 23.44), (10.0, 51.5, math.nan)]
    # Past the polar circles, where the formula gives the point that sets for a part of the day (A22).
    polar = [(15.0 * k, s * lat, 23.44) for k in range(24) for s in (1.0, -1.0) for lat in (69.65, 85.0)]
    for lst, lat, eps in places + edge + beyond + polar:
        m.row("house::ascendant", "C", f(lst, lat, eps), f(HO.ascendant(lst, lat, eps)))
        m.row("house::midheaven", "C", f(lst, eps), f(HO.midheaven(lst, eps)))
        for system in HO.SYSTEMS:
            refused = system == "Placidus" and (lst, lat, eps) in beyond + polar
            m.row("house::compute_houses", "A" if refused else "C", [G.e("HouseSystem", system), *f(lst, lat, eps)], outcome(HO.compute_houses, system, lst, lat, eps, kinds="f" * 14))
    return m


def emit_aspect():
    m = G.Module("aspect")
    rng = random.Random(5)
    text = (R.SRC / "aspect.rs").read_text(encoding="utf-8")
    kinds = next(value for _, name, _, _, value, _ in R.consts("aspect.rs") if name == "ALL")
    for k, kind in enumerate(kinds):
        exact = float(re.search(rf"/// {kind} \((\d+)°\)\n\s*{kind},", text)[1])
        m.row("AspectKind::ALL", "A", [G.i(k)], [G.e("AspectKind", kind)])
        m.row("AspectKind::angle", "A", [G.e("AspectKind", kind)], f(exact))
        m.row("AspectKind::default_orb", "A", [G.e("AspectKind", kind)], f(AS.ORB[kind]))
        m.row("AspectKind::to_string", "A", [G.e("AspectKind", kind)], [G.s(kind)])
    one = lambda a: [G.e("AspectKind", a[0]), *f(*a[1:])]  # noqa: E731
    best = lambda a: one(a) if a else ["n:"]  # noqa: E731
    every = lambda got: [G.i(len(got)), *(t for a in got for t in one(a))]  # noqa: E731
    pairs = [(0.0, 0.0), (0.0, 180.0), (10.0, 350.0), (350.0, 10.0), (100.0, 103.0), (0.0, 120.5), (10.0, 191.0), (0.0, 88.0), (0.0, 62.0), (0.0, 45.0), (0.0, 120.0), (0.0, 128.0), (0.0, 0.5),
             (10.0, 129.0), (0.0, 10.0), (0.0, math.nextafter(10.0, 11.0)), (0.0, 66.0), (0.0, 98.0), (0.0, 170.0), (0.0, 1e300), (-1e-15, 0.0), *((x, 1.0) for x in SPECIAL)]
    pairs += [(a, a + rng.choice((0.0, 60.0, 90.0, 120.0, 180.0, -90.0)) + rng.uniform(-12.0, 12.0)) for a in (rng.uniform(0.0, 360.0) for _ in range(160))]
    for a, b in pairs:
        m.row("aspect::angular_separation", "B", f(a, b), f(AS.angular_separation(a, b)))
        m.row("aspect::find_aspect", "B", f(a, b), best(AS.find_aspect(a, b)))
        m.row("aspect::find_all_aspects", "B", f(a, b), every(AS.find_all_aspects(a, b)))
    wide = [[("Sextile", 30.0), ("Square", 30.0)], [("Square", 30.0), ("Sextile", 30.0)], [("Trine", 0.0), ("Trine", 45.0), ("Trine", 45.0)], [(k, 180.0) for k in kinds],
            [(k, 360.0) for k in reversed(kinds)], [("Opposition", math.inf), ("Conjunction", 200.0)], [("Square", -1.0), ("Square", math.nan), ("Square", 5.0)], []]
    lists = [((0.0, 75.0), w) for w in wide] + [((10.0, 10.0), [("Conjunction", 0.0)]), ((10.0, 190.0), [("Opposition", 0.0)]), ((10.0, 10.5), [("Conjunction", 0.0)]), ((0.0, 120.0), wide[2]),
                                                ((0.0, 5.0), [("Conjunction", 1.0)]), ((0.0, 0.5), [("Conjunction", 1.0)]), ((math.nan, 0.0), wide[3])]
    lists += [((rng.uniform(0.0, 360.0), float(rng.randrange(360))), [(rng.choice(kinds), rng.choice((rng.uniform(0.0, 90.0), 60.0, 0.0))) for _ in range(rng.randrange(1, 12))]) for _ in range(150)]
    for (a, b), orbs in lists:
        given = [*f(a, b), *(t for k, x in orbs for t in (G.e("AspectKind", k), G.f(x)))]
        m.row("aspect::find_aspect_with_orbs", "B", given, best(AS.find_aspect_with_orbs(a, b, orbs)))
        m.row("aspect::find_all_aspects_with_orbs", "B", given, every(AS.find_all_aspects_with_orbs(a, b, orbs)))
    return m
