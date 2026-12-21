"""phase.rs: lunar phases on apparent longitudes, and Brown's lunation number."""
import published as P

from .apparent import aberrated_lon_lat
from .coords import normalize_degrees
from .num import abs_, invalid, round_, to_int, total_key
from .summing import find_root, search_start
from .transit import half_turn

TARGET = {"NewMoon": 0.0, "FirstQuarter": 90.0, "FullMoon": 180.0, "LastQuarter": 270.0}
SYNODIC_MONTH, LUNATION_953_EPOCH = 29.530588853, 2451550.09766


def phase_angle(jd):
    return normalize_degrees(aberrated_lon_lat("Moon", jd)[0] - aberrated_lon_lat("Sun", jd)[0])


def current_phase(jd):
    e = phase_angle(jd)
    if not 45.0 <= e < 315.0:
        return "NewMoon"
    return "FirstQuarter" if e < 135.0 else "FullMoon" if e < 225.0 else "LastQuarter"


def next_phase(phase, jd):
    target, step = TARGET[phase], SYNODIC_MONTH / 4.0 / 2.0

    def off(t):
        return half_turn(phase_angle(t) - target)
    prev = search_start(jd, 1e-8)
    d_prev = off(prev)
    for _ in range(14):
        curr = prev + step
        d_curr = off(curr)
        if (d_prev < 0.0) != (d_curr < 0.0) and abs_(d_prev) < 90.0 and abs_(d_curr) < 90.0:
            at = find_root(off, prev, curr, d_prev, d_curr, 1e-8)
            e = phase_angle(at)
            miss = (360.0 - e if e > 180.0 else e) if target == 0.0 else abs_(e - target)
            if miss < 5.0 and at > jd:
                return phase, at, e
        d_prev, prev = d_curr, curr
    raise invalid("lunar phase search did not converge within 45 days")


def next_four_phases(jd):
    return sorted((next_phase(p, jd) for p in TARGET), key=lambda x: total_key(x[1]))


def lunation_number(jd):
    mean = (jd - LUNATION_953_EPOCH) / SYNODIC_MONTH
    return to_int(round_(mean - phase_angle(jd) / 360.0), -2 ** 31, 2 ** 31 - 1) + 953


__all__ = ["P"]
