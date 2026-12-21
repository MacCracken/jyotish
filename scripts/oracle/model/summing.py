"""num.rs: Kahan's compensated sum, and the bracketed root finder every search uses."""
import math

from .num import NAN, abs_, invalid, max_, min_, shown


class Kahan:
    __slots__ = ("total", "comp")

    def __init__(self):
        self.total = self.comp = 0.0

    def add(self, value):
        y = value - self.comp
        t = self.total + y
        self.comp = (t - self.total) - y
        self.total = t

    def sum(self):
        return self.total


def search_start(jd, tol):
    """Where a search from `jd` begins, for an event found to `tol` days: far enough on that one it gave before is behind it (ADR 002 A19)."""
    if not math.isfinite(jd):
        raise invalid(f"Julian date must be finite, got {shown(jd)}")
    margin = 2.0 * tol + abs_(jd) * 2.0 ** -50
    if margin > 0.0078125:
        raise invalid(f"JD {shown(jd)} is too far off to search from")
    return jd + margin


def comes_back(before, at, after):
    """Whether a curve with these three values, a step apart, may have passed zero and come back between them: they are of one sign, the middle one is the
    least, and it is no more than their second difference. A parabola goes an eighth of that further."""
    return ((before < 0.0) == (at < 0.0) == (after < 0.0) and abs_(at) <= abs_(before) and abs_(at) <= abs_(after)
            and abs_(at) <= abs_(before - 2.0 * at + after))


def find_root(f, a, b, fa, fb, tol):
    """The Illinois method, with a halving where the secant leaves the bracket."""
    if fa == 0.0:
        return a
    if fb == 0.0:
        return b
    retained, prev = 0, NAN
    for _ in range(200):
        secant = (a * fb - b * fa) / (fb - fa)
        lo, hi = min_(a, b), max_(a, b)
        c = secant if lo < secant < hi else 0.5 * (a + b)
        fc = f(c)
        if fc == 0.0 or abs(b - a) < tol or abs(c - prev) < 0.5 * tol:
            return c
        prev = c
        if (fc < 0.0) == (fb < 0.0):
            b, fb = c, fc
            if retained == -1:
                fa *= 0.5
            retained = -1
        else:
            a, fa = c, fc
            if retained == 1:
                fb *= 0.5
            retained = 1
    return 0.5 * (a + b)
