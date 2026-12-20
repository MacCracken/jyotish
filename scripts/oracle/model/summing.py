"""num.rs: Kahan's compensated sum, and the bracketed root finder every search uses."""
from .num import NAN, max_, min_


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
