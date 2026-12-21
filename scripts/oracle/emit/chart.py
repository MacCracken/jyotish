"""The golden module `zodiac`, by its model, which the truth gate holds to the exact values. The signs, with their elements, modalities and
cusps from what 1.1.0 documents of each and not from its formulas, are class A; a sign from a longitude and the mean ayanamsa, class B;
whatever has the nutation in it, class C.
"""
import math
import random
import re

import golden as G
import rustsrc as R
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
        m.row("zodiac::tropical_sign", "B", f(x), sign_at(ZO.tropical_sign(x)))
    dates = [2451545.0, 2435553.5, 2460310.5, 2488070.0, 1e300, *SPECIAL] + [rng.uniform(990557.5, 3912515.5) for _ in range(60)]
    for jd in dates:
        m.row("zodiac::lahiri_ayanamsa", "B", f(jd), f(ZO.lahiri_ayanamsa(jd)))
        m.row("zodiac::lahiri_ayanamsa_true", "C", f(jd), f(ZO.lahiri_ayanamsa_true(jd)))
    pairs = [(x, jd) for jd in dates[:3] for x in (0.0, 23.85, 45.0, 123.456, 200.0, 359.9999)] + [(math.nan, 2451545.0), (math.inf, 2451545.0), (45.0, math.nan), (45.0, 1e300)]
    pairs += [(rng.uniform(0.0, 360.0), rng.uniform(990557.5, 3912515.5)) for _ in range(120)]
    for x, jd in pairs:
        m.row("zodiac::tropical_to_sidereal", "C", f(x, jd), f(ZO.tropical_to_sidereal(x, jd)))
        m.row("zodiac::sidereal_to_tropical", "C", f(x, jd), f(ZO.sidereal_to_tropical(x, jd)))
        m.row("zodiac::sidereal_sign", "C", f(x, jd), sign_at(ZO.sidereal_sign(x, jd)))
    return m
