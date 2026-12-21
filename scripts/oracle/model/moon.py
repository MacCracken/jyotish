"""moon.rs: ELP/MPP02 under its public names, and Meeus's chapter 47."""
import published as P

from . import elp2000
from .calendar import julian_centuries
from .coords import deg_to_rad, normalize_degrees, normalize_radians
from .delta_t import tt_to_unix
from .elp2000 import lunar_coordinates, lunar_distance_au, lunar_distance_km, lunar_latitude, lunar_longitude  # noqa: F401
from .num import cos, finite_at, sin
from .summing import Kahan


def lunar_position(jd):
    lon, lat, d = elp2000.lunar_coordinates(jd)
    return finite_at(jd, "Moon", lon, lat, d / 149597870.7, tt_to_unix(jd))


def _num(x):
    """A coefficient; `1/538841` is a quotient."""
    a, _, b = x.partition("/")
    return float(a) / float(b) if b else float(a)


M47 = {k: [_num(x) for x in v] for k, v in P.meeus_moon_series().items() if k in ("L", "D", "M", "Mp", "F", "E", "l", "b")}
M47["M"][2] = -0.0001536                                                  # the book's and ERFA's; meeus_moon_series's source has −0.0001535
LONGITUDE_DISTANCE_TERMS = [(*k, int(s), int(c)) for k, (s, c) in P.meeus_moon_go()["lr"].items()]
LATITUDE_TERMS = [(*k, int(b if isinstance(b, str) else b[0])) for k, b in P.meeus_moon_go()["b"].items()]


def horner(c, t):
    acc = c[-1]
    for x in reversed(c[:-1]):
        acc = acc * t + x
    return acc


def mean_longitude(t): return normalize_degrees(horner(M47["L"], t))
def mean_elongation(t): return normalize_degrees(horner(M47["D"], t))
def sun_mean_anomaly(t): return normalize_degrees(horner(M47["M"], t))
def moon_mean_anomaly(t): return normalize_degrees(horner(M47["Mp"], t))
def argument_of_latitude(t): return normalize_degrees(horner(M47["F"], t))
def eccentricity_correction(t): return horner(M47["E"], t)


def e_power(e, m):
    return 1.0 if m == 0 else e if abs(m) == 1 else e * e                 # the tables' multiples are at most 2


def _args(t):
    return (deg_to_rad(mean_elongation(t)), deg_to_rad(sun_mean_anomaly(t)), deg_to_rad(moon_mean_anomaly(t)), deg_to_rad(argument_of_latitude(t)),
            eccentricity_correction(t))


def _arg(r, d, m, mp, f):
    return float(r[0]) * d + float(r[1]) * m + float(r[2]) * mp + float(r[3]) * f


def lunar_longitude_meeus(jd):
    t = julian_centuries(jd)
    lp = mean_longitude(t)
    d, m, mp, f, e = _args(t)
    acc = Kahan()
    for r in LONGITUDE_DISTANCE_TERMS:
        acc.add(float(r[4]) * e_power(e, r[1]) * sin(_arg(r, d, m, mp, f)))
    a1 = normalize_radians(deg_to_rad(119.75 + 131.849 * t))
    a2 = normalize_radians(deg_to_rad(53.09 + 479264.290 * t))
    acc.add(3958.0 * sin(a1) + 1962.0 * sin(deg_to_rad(lp) - f) + 318.0 * sin(a2))
    return normalize_degrees(lp + acc.sum() / 1000000.0)


def lunar_latitude_meeus(jd):
    t = julian_centuries(jd)
    lp = mean_longitude(t)
    d, m, mp, f, e = _args(t)
    acc = Kahan()
    for r in LATITUDE_TERMS:
        acc.add(float(r[4]) * e_power(e, r[1]) * sin(_arg(r, d, m, mp, f)))
    a1 = normalize_radians(deg_to_rad(119.75 + 131.849 * t))
    a3 = normalize_radians(deg_to_rad(313.45 + 481266.484 * t))
    lp = deg_to_rad(lp)
    acc.add(-2235.0 * sin(lp) + 382.0 * sin(a3) + 175.0 * sin(a1 - f) + 175.0 * sin(a1 + f) + 127.0 * sin(lp - mp) - 115.0 * sin(lp + mp))
    return acc.sum() / 1000000.0


def lunar_distance_km_meeus(jd):
    t = julian_centuries(jd)
    d, m, mp, f, e = _args(t)
    acc = Kahan()
    for r in LONGITUDE_DISTANCE_TERMS:
        acc.add(float(r[5]) * e_power(e, r[1]) * cos(_arg(r, d, m, mp, f)))
    return 385000.56 + acc.sum() / 1000.0
