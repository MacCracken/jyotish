"""event.rs: seasons, conjunctions and oppositions."""
import math

from . import calendar
from .apparent import aberrated_lon_lat, apparent_longitude
from .aspect import angular_separation
from .coords import normalize_degrees
from .num import abs_, ceil, ephemeris_error, fixed, invalid, max_, shown, to_int
from .summing import comes_back, find_root, search_start
from .transit import half_turn, turning_point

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
    start = search_start(jd, 1e-8)
    for _ in range(2):
        ahead = target - sun(start)
        if ahead <= 0.0:
            ahead += 360.0
        estimate = start + ahead
        lo, hi = estimate - 20.0, estimate + 20.0
        result = find_root(f, lo, hi, f(lo), f(hi), 1e-8)
        if result > jd:
            return result
        start = jd + 300.0
    raise ephemeris_error(f"no {TEXT[season]} found after JD {shown(jd)}")


def seasons_of_year(jd):
    if not math.isfinite(jd):
        raise invalid(f"non-finite Julian Date {shown(jd)}")
    jan1 = calendar.gregorian_to_jd(calendar.jd_to_gregorian(jd)[0], 1, 1, 0, 0, 0.0)
    return [(s, next_season(s, jan1)) for s in SEASONS]


def seen_motion(body):
    """The mean motion in longitude from the Earth: Mercury and Venus go round with the Sun (A20)."""
    return MEAN_MOTION["Sun" if body in ("Mercury", "Venus") else body]


def synodic_search_span(body1, body2):
    if "Moon" in (body1, body2):
        return 0.5, 40.0
    apart = abs_(seen_motion(body1) - seen_motion(body2))
    window = 800.0 if apart == 0.0 else max_(1.3 * (360.0 / apart), 800.0)
    return 10.0 if window > 20000.0 else 5.0, window


def synodic_diff(body1, body2, jd, target_sep):
    return half_turn(normalize_degrees(aberrated_lon_lat(body1, jd)[0] - aberrated_lon_lat(body2, jd)[0]) - target_sep)


def find_synodic_event(body1, body2, jd, opposition):
    if body1 == body2:
        raise invalid(f"conjunction/opposition needs two different bodies, got {body1} twice")
    target = 180.0 if opposition else 0.0
    step, window = synodic_search_span(body1, body2)

    def diff(t):
        return synodic_diff(body1, body2, t, target)
    begin = search_start(jd, 1e-8)
    before, prev = begin - step, begin
    d_before, d_prev = diff(before), diff(prev)
    for _ in range(to_int(ceil(window / step), 0, 2 ** 64 - 1)):
        curr = prev + step
        d_curr = diff(curr)
        ends = None
        if comes_back(d_before, d_prev, d_curr):                          # past the target and back within a step or two (A21)
            turn = turning_point(diff, before, curr)
            if turn and turn[0] > begin and (turn[1] < 0.0) != (d_prev < 0.0):
                ends = (prev, d_prev, *turn) if before < begin else (before, d_before, *turn)
        elif (d_prev < 0.0) != (d_curr < 0.0) and abs_(d_prev) < 90.0 and abs_(d_curr) < 90.0:
            ends = prev, d_prev, curr, d_curr
        if ends:
            at = find_root(diff, ends[0], ends[2], ends[1], ends[3], 1e-8)
            sep = angular_separation(aberrated_lon_lat(body1, at)[0], aberrated_lon_lat(body2, at)[0])
            if abs_(sep - target) < 10.0:
                return body1, body2, at, sep, opposition
        before, prev, d_before, d_prev = prev, curr, d_prev, d_curr
    raise invalid(f"no {body1}–{body2} {'opposition' if opposition else 'conjunction'} within {fixed(window, 0)} days")


def next_conjunction(body1, body2, jd):
    return find_synodic_event(body1, body2, jd, False)


def next_opposition(body1, body2, jd):
    return find_synodic_event(body1, body2, jd, True)
