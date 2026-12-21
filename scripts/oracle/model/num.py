"""The model's primitives: what Rust's f64 methods mean at the accuracy standard (ADR 004), and jyotish's error values.

Three backends, chosen per process with `use`:
- "cr" (the default, the reference): every transcendental correctly rounded by MPFR;
- "libm": 1.1.0 as it ran on x86_64 Linux, with glibc's functions. Measured, never gated (class F);
- "count": "cr", counting the calls of each primitive in COUNTS (P6).

`max_`, `min_` and `clamp` follow Rust: max and min ignore a NaN operand, and of equal operands (±0 included) they give the
second. `div` gives the infinity or NaN that Python's `/` raises for. (falak 2.0.1's model/num.py, cut to what jyotish calls.)
"""
import collections
import ctypes
import math

import golden as G
import mpfr_ref as M

PI, TAU = math.pi, 2 * math.pi
INFINITY, NAN = math.inf, math.nan
RADS_PER_DEG, DEGS_PER_RAD = PI / 180.0, 180.0 / PI        # f64::to_radians and to_degrees multiply by these
COUNTS = collections.Counter()
NAMES = {n: n for n in ("sin", "cos", "tan", "asin", "acos", "atan", "atan2", "hypot")}
_impl = {}


def use(backend):
    if backend == "libm":
        lib = ctypes.CDLL("libm.so.6")
        for name, c in NAMES.items():
            fn = getattr(lib, c)
            fn.argtypes, fn.restype = [ctypes.c_double] * (2 if name in ("atan2", "hypot") else 1), ctypes.c_double
            _impl[name] = fn
        return
    for name, c in NAMES.items():
        _impl[name] = getattr(M, c)
    if backend == "count":
        for name, fn in list(_impl.items()):
            def counted(*args, name=name, fn=fn):
                COUNTS[name] += 1
                return fn(*args)
            _impl[name] = counted


use("cr")


def sin(x): return _impl["sin"](x)
def cos(x): return _impl["cos"](x)
def tan(x): return _impl["tan"](x)
def asin(x): return _impl["asin"](x)
def acos(x): return _impl["acos"](x)
def atan(x): return _impl["atan"](x)
def atan2(y, x): return _impl["atan2"](y, x)
def hypot(x, y): return _impl["hypot"](x, y)
def sin_cos(x):
    """One call of ganita's sincos: counted once."""
    if "sin_cos" in COUNTS or _impl["sin"].__name__ == "counted":
        COUNTS["sin_cos"] += 1
        return M.sin(x), M.cos(x)
    return sin(x), cos(x)


def sqrt(x):
    return NAN if x != x or x < 0.0 else math.sqrt(x)


def div(a, b):
    if b != 0.0:
        return a / b
    if a == 0.0 or a != a or b != b:
        return NAN
    return math.copysign(INFINITY, math.copysign(1.0, a) * math.copysign(1.0, b))


def abs_(x):
    return math.fabs(x)


def floor(x):
    return x if not math.isfinite(x) else math.copysign(float(math.floor(x)), x) if x != 0 and math.floor(x) == 0 else float(math.floor(x)) if x else x


def ceil(x):
    return x if not math.isfinite(x) or x == 0.0 else math.copysign(float(math.ceil(x)), x)


def rem_euclid(x, y):
    if not math.isfinite(x) or y == 0.0:
        return NAN
    r = math.fmod(x, y)
    return r + math.fabs(y) if r < 0.0 else r


def copysign(x, y):
    return math.copysign(x, y)


def signum(x):
    return x if x != x else math.copysign(1.0, x)


def to_radians(x):
    return x * RADS_PER_DEG


def to_degrees(x):
    return x * DEGS_PER_RAD


def max_(a, b):
    return b if a != a else a if b != b or a > b else b


def min_(a, b):
    return b if a != a else a if b != b or a < b else b


def clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def is_finite(x):
    return math.isfinite(x)


def fmod(x, y):
    """Rust's `%` of f64s."""
    return NAN if not math.isfinite(x) or y == 0.0 or y != y else math.fmod(x, y)


def round_(x):
    """Rust's round: half away from zero."""
    if not math.isfinite(x) or abs(x) >= 2.0 ** 52:
        return x
    t = float(math.trunc(x))
    return math.copysign(t + math.copysign(1.0, x) if abs(x - t) >= 0.5 else t, x)


def to_int(x, lo, hi):
    """Rust's saturating `as` cast: a NaN is 0."""
    return 0 if x != x else lo if x <= lo else hi if x >= hi else int(x)


def total_key(x):
    """A sort key in the order of f64::total_cmp."""
    b = M.bits(x)
    return -(b & (1 << 63) - 1) - 1 if b >> 63 else b


# ── errors (error.rs) ───────────────────────────────────────────────────────────────────────────────────────────────

class JyotishError(Exception):
    """An Err value: its variant, and its message as 1.1.0 writes it after the variant's own words."""

    def __init__(self, kind, message):
        super().__init__(f"{kind}: {message}")
        self.kind, self.message = kind, message


def shown(x):
    """Rust's `{}` of an f64."""
    return G.rust_display(x)


def fixed(x, n):
    """Rust's `{:.n}` of an f64."""
    return G.rust_fixed(x, n)


def invalid(message):
    return JyotishError("InvalidParameter", message)


def math_error(message):
    return JyotishError("MathError", message)


def ephemeris_error(message):
    return JyotishError("EphemerisError", message)


def finite_at(jd, *values):
    """The values, when every number of them is finite: a success never holds another (ADR 002 row 22)."""
    if all(is_finite(x) for x in values if isinstance(x, float)):
        return values if len(values) != 1 else values[0]
    raise math_error(f"no finite result at JD {shown(jd)}") if is_finite(jd) else invalid(f"Julian date must be finite, got {shown(jd)}")
