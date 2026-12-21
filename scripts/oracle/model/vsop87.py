"""vsop87/mod.rs: the planets' ecliptic places of date, from VSOP87D."""
import functools

import theories as T

from .calendar import julian_centuries
from .coords import normalize_degrees, rad_to_deg
from .num import cos, finite_at, invalid
from .summing import Kahan

ABBR = {name.capitalize(): abbr for abbr, name in T.VSOP.items()}


@functools.cache
def series(body):
    """(L, B, R), each a list of the powers' terms."""
    t = T.port_vsop(ABBR[body])
    return tuple([t[f"{v}{k}"] for k in range(6) if f"{v}{k}" in t] for v in "LBR")


def evaluate_series(sub_series, tau):
    result, power = Kahan(), 1.0
    for terms in sub_series:
        sub = Kahan()
        for a, b, c in terms:
            sub.add(a * cos(b + c * tau))
        result.add(sub.sum() * power)
        power *= tau
    return result.sum()


def millennia(jd):
    return julian_centuries(jd) / 10.0


def earth_longitude(jd):
    return normalize_degrees(rad_to_deg(evaluate_series(series("Earth")[0], millennia(jd))))


def earth_latitude(jd):
    return rad_to_deg(evaluate_series(series("Earth")[1], millennia(jd)))


def earth_radius(jd):
    return evaluate_series(series("Earth")[2], millennia(jd))


def earth_heliocentric(jd):
    return earth_longitude(jd), earth_latitude(jd), earth_radius(jd)


def planet_heliocentric(planet, jd):
    t = julian_centuries(jd)
    tau = t / 10.0
    if planet in ("Sun", "Moon", "Pluto"):
        raise invalid(f"{planet} is not supported by VSOP87")
    l, b, r = (evaluate_series(s, tau) for s in series(planet))  # noqa: E741
    return finite_at(jd, normalize_degrees(rad_to_deg(l)), rad_to_deg(b), r)
