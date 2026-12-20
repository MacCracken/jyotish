"""Correctly rounded results from the system MPFR library: the primitives of jyotish's bits gate (ADR 003, ADR 004).

    python3 -I -B scripts/oracle/mpfr_ref.py               # the self-checks
    python3 -I -B scripts/oracle/mpfr_ref.py --check .     # every class-C golden row of a single primitive against MPFR

MPFR (libmpfr.so.6, 4.x) is called through ctypes, so no Python package is needed. It runs at 53 bits with binary64's
exponent range (emin = -1073, emax = 1024) and `mpfr_subnormalize`, so subnormal results, overflow and exact ties round
once, exactly as IEEE round-to-nearest-even does. The binding is falak 2.0.1's scripts/oracle/mpfr_ref.py (tara's and
bhava's before it), cut to what jyotish calls. No Rust anywhere.

Interface (binary64 in, binary64 out):
- `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, and `atan2(y, x)`, `hypot(x, y)`; `powi(x, 2)`, the one power 1.1.0 has, is `x * x`;
- `from_decimal(text)`: a decimal text's nearest binary64, as rustc rounds a float literal;
- `round_exact(q)`: the nearest binary64 of an exact rational;
- `bits`, `from_bits`, `same` (bit-identical, or both NaN), `VERSION`.
"""
import ctypes
import ctypes.util
import math
import pathlib
import re
import struct
import sys
from fractions import Fraction

_m = ctypes.CDLL(ctypes.util.find_library("mpfr") or "libmpfr.so.6")

# mpfr_t on LP64: _mpfr_prec (long), _mpfr_sign (int, padded), _mpfr_exp (long), _mpfr_d (limb *).
_T = ctypes.c_byte * 32
_P = ctypes.c_void_p
_RNDN = 0

ONE_ARG = ("sin", "cos", "tan", "asin", "acos", "atan")
TWO_ARG = ("atan2", "hypot")

_m.mpfr_get_version.restype = ctypes.c_char_p
_m.mpfr_set_emin.argtypes = [ctypes.c_long]
_m.mpfr_set_emax.argtypes = [ctypes.c_long]
_m.mpfr_init2.argtypes = [_P, ctypes.c_long]
_m.mpfr_set_d.argtypes = [_P, ctypes.c_double, ctypes.c_int]
_m.mpfr_get_d.argtypes = [_P, ctypes.c_int]
_m.mpfr_get_d.restype = ctypes.c_double
_m.mpfr_subnormalize.argtypes = [_P, ctypes.c_int, ctypes.c_int]
_m.mpfr_subnormalize.restype = ctypes.c_int
# mpfr_strtofr returns the ternary value mpfr_subnormalize needs to round a subnormal text once.
_m.mpfr_strtofr.argtypes = [_P, ctypes.c_char_p, _P, ctypes.c_int, ctypes.c_int]
_m.mpfr_strtofr.restype = ctypes.c_int
for _n in ONE_ARG:
    getattr(_m, "mpfr_" + _n).argtypes = [_P, _P, ctypes.c_int]
    getattr(_m, "mpfr_" + _n).restype = ctypes.c_int
for _n in TWO_ARG:
    getattr(_m, "mpfr_" + _n).argtypes = [_P, _P, _P, ctypes.c_int]
    getattr(_m, "mpfr_" + _n).restype = ctypes.c_int

_a, _b, _r = _T(), _T(), _T()
for _v in (_a, _b, _r):
    _m.mpfr_init2(ctypes.byref(_v), 53)
PREC, EMIN, EMAX = 53, -1073, 1024
_m.mpfr_set_emin(EMIN)
_m.mpfr_set_emax(EMAX)

VERSION = _m.mpfr_get_version().decode()


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def from_bits(b):
    return struct.unpack("<d", struct.pack("<Q", b))[0]


def same(x, y):
    """Bit-identical, or both NaN (a NaN's payload is not a rounding)."""
    return (x != x and y != y) or bits(x) == bits(y)


def _one(name):
    fn, pa, pr = getattr(_m, "mpfr_" + name), ctypes.byref(_a), ctypes.byref(_r)

    def call(x):
        _m.mpfr_set_d(pa, x, _RNDN)
        _m.mpfr_subnormalize(pr, fn(pr, pa, _RNDN), _RNDN)
        return _m.mpfr_get_d(pr, _RNDN)
    call.__name__ = name
    return call


def _two(name):
    fn, pa, pb, pr = getattr(_m, "mpfr_" + name), ctypes.byref(_a), ctypes.byref(_b), ctypes.byref(_r)

    def call(x, y):
        _m.mpfr_set_d(pa, x, _RNDN)
        _m.mpfr_set_d(pb, y, _RNDN)
        _m.mpfr_subnormalize(pr, fn(pr, pa, pb, _RNDN), _RNDN)
        return _m.mpfr_get_d(pr, _RNDN)
    call.__name__ = name
    return call


for _n in ONE_ARG:
    globals()[_n] = _one(_n)
for _n in TWO_ARG:
    globals()[_n] = _two(_n)


_DECIMAL = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")


def from_decimal(text):
    if not _DECIMAL.fullmatch(text):
        raise ValueError(f"from_decimal: {text!r} is not a decimal text")
    p = ctypes.byref(_r)
    _m.mpfr_subnormalize(p, _m.mpfr_strtofr(p, text.encode(), None, 10, _RNDN), _RNDN)
    return _m.mpfr_get_d(p, _RNDN)


# ── an independent reference for the self-checks: exact rationals, and series in exact arithmetic ────────────────────

def round_exact(q):
    """The nearest binary64 to the exact rational q, ties to even, subnormals and overflow included."""
    if q == 0:
        return 0.0
    a = abs(q)
    e = a.numerator.bit_length() - a.denominator.bit_length()
    while Fraction(2) ** e > a:
        e -= 1
    while Fraction(2) ** (e + 1) <= a:
        e += 1
    unit = Fraction(2) ** (max(e + 1, EMIN + PREC - 1) - PREC)
    n, rem = divmod(a, unit)
    if rem * 2 > unit or (rem * 2 == unit and n % 2 == 1):
        n += 1
    v = n * unit
    v = math.inf if v >= Fraction(2) ** EMAX else float(v)
    return -v if q < 0 else v


_ONE = 10 ** 110              # fixed point: the reference's numbers are integers over this


def _atan_fixed(q):
    """atan of an exact |q| <= 1 in fixed point: halved twice by atan q = 2 atan(q / (1 + sqrt(1 + q^2))), then its series."""
    x = int(q * _ONE)
    for _ in range(2):
        x = x * _ONE // (_ONE + math.isqrt(_ONE * _ONE + x * x))
    s, t, k = 0, x, 0
    while t:
        s += t // (2 * k + 1) if k % 2 == 0 else -(t // (2 * k + 1))
        t, k = t * x // _ONE * x // _ONE, k + 1
    return 4 * s


_PI = 4 * (4 * _atan_fixed(Fraction(1, 5)) - _atan_fixed(Fraction(1, 239)))          # Machin


def _exact_ref(fn, x):
    """fn(x) from series in fixed point with 110 decimals, rounded exactly; refuses a value too close to a boundary."""
    q = Fraction(x)
    if fn in ("sin", "cos", "tan"):
        def series(k):
            s, t = 0, int(q * _ONE) if k else _ONE
            while t:
                s, t, k = s + t, int(-t * q * q / ((k + 1) * (k + 2))), k + 2
            return s
        v = Fraction(series(1), series(0)) if fn == "tan" else Fraction(series(1 if fn == "sin" else 0), _ONE)
    elif fn == "atan":
        a = abs(q)
        v = _atan_fixed(a) if a <= 1 else _PI // 2 - _atan_fixed(1 / a)
        v = Fraction(v if q >= 0 else -v, _ONE)
    else:                                                    # asin x = 2 atan(x / (1 + sqrt(1 - x^2)))
        root = math.isqrt(int((1 - q * q) * _ONE * _ONE))
        v = 2 * _atan_fixed(q * _ONE / (_ONE + root))
        v = Fraction(v if fn == "asin" else _PI // 2 - v, _ONE)
    slack = Fraction(1, 10 ** 95)
    lo, hi = round_exact(v - slack), round_exact(v + slack)
    if lo != hi:
        raise AssertionError(f"_exact_ref: {fn}({x}) lies too close to a rounding boundary")
    return lo


def self_checks():
    g = globals()
    inf, nan = math.inf, math.nan
    # Specials (C99 Annex F, as glibc's).
    for fn, x, want in (("sin", -0.0, -0.0), ("sin", inf, nan), ("cos", inf, nan), ("cos", 0.0, 1.0), ("tan", -0.0, -0.0), ("sin", nan, nan),
                        ("asin", 1.5, nan), ("asin", -0.0, -0.0), ("asin", 1.0, math.pi / 2), ("acos", 1.0, 0.0), ("acos", 1.5, nan),
                        ("acos", -1.0, math.pi), ("atan", inf, math.pi / 2), ("atan", -0.0, -0.0), ("sin", 5e-324, 5e-324)):
        assert same(g[fn](x), want), (fn, x, g[fn](x))
    for y, x, want in ((0.0, 1.0, 0.0), (-0.0, 1.0, -0.0), (0.0, -1.0, math.pi), (-0.0, -1.0, -math.pi), (0.0, -0.0, math.pi),
                       (1.0, 0.0, math.pi / 2), (1.0, inf, 0.0), (inf, inf, math.pi / 4), (nan, 1.0, nan)):
        assert same(atan2(y, x), want), (y, x)
    for x, y, want in ((3.0, 4.0, 5.0), (inf, nan, inf), (-0.0, -0.0, 0.0), (1e300, 1e300, 1.4142135623730952e300)):
        assert same(hypot(x, y), want), (x, y)
    # Every function against series that share nothing with MPFR.
    for x in (2.0 ** -30, 0.1, -0.37, 0.5, 0.7853981633974483, 0.999, 1.0 - 2.0 ** -40):
        for fn in ONE_ARG:
            assert g[fn](x) == _exact_ref(fn, x), (fn, x)
    for x in (1.5, -3.0, 22.0, 100.0):
        for fn in ("sin", "cos", "tan", "atan"):
            assert g[fn](x) == _exact_ref(fn, x), (fn, x)
    for y, x in ((0.3, 0.7), (1e-5, 3.0), (2.0, 5.0)):      # in the first quadrant atan2 is the exact quotient's atan
        v = Fraction(_atan_fixed(Fraction(y) / Fraction(x)), _ONE)
        assert atan2(y, x) == round_exact(v), (y, x)
        h, u = Fraction(hypot(x, y)), Fraction(math.ulp(hypot(x, y)))
        assert (h - u / 2) ** 2 <= Fraction(x) ** 2 + Fraction(y) ** 2 <= (h + u / 2) ** 2, (x, y)
    # A decimal text rounds once: just above and below the midpoint 5·2^-1075.
    assert from_decimal("1.2351641146031164e-323") == 3 * 5e-324
    assert from_decimal("1.2351641146031163e-323") == 2 * 5e-324
    assert from_decimal("1.8e308") == inf and bits(from_decimal("-0.0")) == 1 << 63
    for bad in ("1_000.0", "1.0f64", "", "0x10", "1e"):
        try:
            from_decimal(bad)
        except ValueError:
            continue
        raise AssertionError(f"from_decimal accepted {bad!r}")


# ── the golden corpus's class-C rows ────────────────────────────────────────────────────────────────────────────────

# Golden function name → its model: one call of one primitive.
CR_FN = {f"f64::{n}": globals()[n] for n in ONE_ARG + TWO_ARG}


def check(root):
    """Every class-C row of a single primitive, recomputed here. Rows of other functions are counted, not judged: their
    models are gen.py's. Returns the number of failures."""
    golden = pathlib.Path(root) / "tests" / "golden"
    if not golden.is_dir():
        raise SystemExit(f"mpfr_ref: no {golden} (write it first: scripts/oracle/gen.py --write .)")
    rows = bad = other = 0
    for path in sorted(golden.glob("*.tsv")):
        for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            if not line or line.startswith("#"):
                continue
            fn, cls, ins, outs, _ = line.split("\t", 4)
            if cls != "C":
                continue
            if fn not in CR_FN:
                other += 1
                continue
            rows += 1
            args = [int(t[2:]) if t[0] == "i" else from_bits(int(t[2:], 16)) for t in ins.split(" ")]
            if not same(CR_FN[fn](*args), from_bits(int(outs[2:], 16))):
                bad += 1
                print(f"FAILED {path.name}:{n}: {fn}{tuple(args)}")
    print(f"mpfr_ref --check: {rows} single-primitive class C rows, {bad} failed; {other} others (MPFR {VERSION})")
    return bad


def main(argv):
    self_checks()
    if argv[1:2] == ["--check"]:
        return 1 if check(argv[2] if len(argv) > 2 else ".") else 0
    if argv[1:]:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    print(f"mpfr_ref: self-checks pass (MPFR {VERSION})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
