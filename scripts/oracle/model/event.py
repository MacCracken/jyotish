"""event.rs: seasons, conjunctions and oppositions."""
import math

from . import calendar
from .apparent import aberrated_lon_lat, apparent_longitude
from .aspect import angular_separation
from .coords import normalize_degrees
from .num import abs_, ceil, ephemeris_error, fixed, invalid, max_, shown, to_int
from .summing import find_root
from .transit import half_turn

SEASONS = {"VernalEquinox": 0.0, "SummerSolstice": 90.0, "AutumnalEquinox": 180.0, "WinterSolstice": 270.0}
TEXT = {"VernalEquinox": "Vernal Equinox", "SummerSolstice": "Summer Solstice", "AutumnalEquinox": "Autumnal Equinox", "WinterSolstice": "Winter Solstice"}
MEAN_MOTION = {"Moon": 13.176358, "Mercury": 4.092339, "Venus": 1.602131, "Sun": 0.985609, "Mars": 0.524033, "Jupiter": 0.083091, "Saturn": 0.033460,
               "Uranus": 0.011733, "Neptune": 0.005981, "Pluto": 0.003972}


def next_season(season, jd):
    if not math.isfinite(jd):
        raise invalid(f"non-finite Julian Date {shown(jd)}")
    target = SEASONS[season]

    def sun(t):
        return apparent_longitude("Sun", t)

    def f(t):
        return half_turn(sun(t) - target)
    start = jd
    for _ in range(2):
        ahead = target - sun(start)
        if ahead <= 0.0:
            ahead += 360.0
        estimate = start + ahead
        lo, hi = estimate - 20.0, estimate + 20.0
        result = find_root(f, lo, hi, f(lo), f(hi), 1e-8)
        if result >= jd:
            return result
        start = jd + 300.0
    raise ephemeris_error(f"no {TEXT[season]} found after JD {shown(jd)}")


def seasons_of_year(jd):
    if not math.isfinite(jd):
        raise invalid(f"non-finite Julian Date {shown(jd)}")
    jan1 = calendar.gregorian_to_jd(calendar.jd_to_gregorian(jd)[0], 1, 1, 0, 0, 0.0)
    return [(s, next_season(s, jan1)) for s in SEASONS]


def synodic_search_span(body1, body2):
    if "Moon" in (body1, body2):
        return 0.5, 40.0
    synodic = 360.0 / abs_(MEAN_MOTION[body1] - MEAN_MOTION[body2])
    window = max_(1.15 * synodic, 800.0)
    return 10.0 if window > 20000.0 else 5.0, window


def synodic_diff(body1, body2, jd, target_sep):
    return half_turn(normalize_degrees(aberrated_lon_lat(body1, jd)[0] - aberrated_lon_lat(body2, jd)[0]) - target_sep)


def find_synodic_event(body1, body2, jd, opposition):
    if body1 == body2:
        raise invalid(f"conjunction/opposition needs two different bodies, got {body1} twice")
    target = 180.0 if opposition else 0.0
    step, window = synodic_search_span(body1, body2)
    prev, d_prev = jd, synodic_diff(body1, body2, jd, target)
    for _ in range(to_int(ceil(window / step), 0, 2 ** 64 - 1)):
        curr = prev + step
        d_curr = synodic_diff(body1, body2, curr, target)
        if d_prev * d_curr < 0.0 and abs_(d_prev) < 90.0 and abs_(d_curr) < 90.0:
            at = find_root(lambda t: synodic_diff(body1, body2, t, target), prev, curr, d_prev, d_curr, 1e-8)
            sep = angular_separation(aberrated_lon_lat(body1, at)[0], aberrated_lon_lat(body2, at)[0])
            if abs_(sep - target) < 10.0:
                return body1, body2, at, sep, opposition
        d_prev, prev = d_curr, curr
    raise invalid(f"no {body1}–{body2} {'opposition' if opposition else 'conjunction'} within {fixed(window, 0)} days")


def next_conjunction(body1, body2, jd):
    return find_synodic_event(body1, body2, jd, False)


def next_opposition(body1, body2, jd):
    return find_synodic_event(body1, body2, jd, True)
