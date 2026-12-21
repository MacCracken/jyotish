"""The golden modules `calendar` and `delta_t`: civil dates, Julian dates, sidereal time and TT − UT1, by their models
(model/calendar.py, model/delta_t.py), which the truth gate holds to the exact values. Integers and errors are class A; the rest B.

A refused input's row has the error's variant and its Display text, which is 1.1.0's message byte for byte.
"""
import math
import random

import golden as G
import mpfr_ref as M
from emit import error as EE
from model import calendar as CA
from model import delta_t as DT
from model.num import JyotishError

I64 = (-2 ** 63, 2 ** 63 - 1)
I32 = (-2 ** 31, 2 ** 31 - 1)
SPECIAL = [0.0, -0.0, math.inf, -math.inf, math.nan, 5e-324, 1e300, -1e300, 1.7976931348623157e308, -1.7976931348623157e308]


def outcome(fn, *args, kinds):
    """The tokens of what `fn` gives: its values by `kinds` (i, f), or its error's variant and text."""
    try:
        got = fn(*args)
    except JyotishError as e:
        return [G.err(e.kind), G.s(EE.display(e.kind, e.message))]
    got = got if isinstance(got, tuple) else (got,)
    return [G.i(x) if k == "i" else G.f(x) for k, x in zip(kinds, got, strict=True)]


def given(shape, fn, *args):
    """The tokens of what `fn` gives, as `shape` makes them, or of its refusal."""
    try:
        return shape(fn(*args))
    except JyotishError:
        return outcome(fn, *args, kinds="")


def ulps(x, k):
    o = M.bits(x)
    o = o if o < 1 << 63 else -(o & (1 << 63) - 1)
    o += k
    y = M.from_bits(o if o >= 0 else -o | 1 << 63)
    return y if math.isfinite(y) else x


def emit_calendar():
    m = G.Module("calendar")
    rng = random.Random(1582)
    dates = [(2000, 1, 1), (1970, 1, 1), (1582, 10, 15), (1582, 10, 4), (2024, 2, 29), (-4713, 11, 24), (-4800, 2, 29), (-4801, 2, 28), (-4801, 3, 1),
             (1900, 2, 29), (1900, 3, 13), (1500, 2, 29), (-100, 2, 29), (1901, 2, 29), (2000, 2, 30), (2001, 2, 29), (2000, 4, 31), (2000, 0, 1), (2000, 13, 1),
             (2000, 1, 0), (2000, 1, 32), (0, 1, 1), (100, 3, 1), *[(y, m_, d) for y in I32 for m_, d in ((1, 1), (12, 31), (2, 29))]]
    dates += [(rng.randrange(-10 ** 6, 10 ** 6), rng.randrange(1, 13), rng.randrange(1, 32)) for _ in range(200)]
    dates += [(rng.randrange(*I32), rng.randrange(0, 15), rng.randrange(0, 33)) for _ in range(60)]
    for y, mo, d in dates:
        m.row("calendar::gregorian_to_jdn", "A", [G.i(y), G.i(mo), G.i(d)], outcome(CA.gregorian_to_jdn, y, mo, d, kinds="i"))
        m.row("calendar::julian_to_jdn", "A", [G.i(y), G.i(mo), G.i(d)], outcome(CA.julian_to_jdn, y, mo, d, kinds="i"))
    jdns = [0, -1, 1, -32045, 2299160, 2299161, 2451545, -CA.MAX_JDN, CA.MAX_JDN, -CA.MAX_JDN - 1, CA.MAX_JDN + 1, *I64, -700_000_000_000, 700_000_000_000,
            -1_000_000_007, 1_000_000_007]
    jdns += [rng.randrange(-3_000_000, 3_000_000) for _ in range(120)] + [rng.randrange(-CA.MAX_JDN, CA.MAX_JDN) for _ in range(80)]
    for n in jdns:
        m.row("calendar::jdn_to_gregorian", "A", [G.i(n)], outcome(CA.jdn_to_gregorian, n, kinds="iii"))
        m.row("calendar::jdn_to_julian", "A", [G.i(n)], outcome(CA.jdn_to_julian, n, kinds="iii"))
        m.row("calendar::day_of_week", "A", [G.i(n)], outcome(CA.day_of_week, n, kinds="i"))
    for y in [2000, 2024, 1600, 1900, 2100, 2023, 4, 100, 3, 0, -1, -4, -100, -400, *I32] + [rng.randrange(*I32) for _ in range(30)]:
        m.row("calendar::is_gregorian_leap_year", "A", [G.i(y)], [G.i(CA.is_gregorian_leap_year(y))])
        m.row("calendar::is_julian_leap_year", "A", [G.i(y)], [G.i(CA.is_julian_leap_year(y))])
    stamps = [0, -1, 1, -86401, 1711324800, 1_700_015_838, *I64, 2 ** 53, 2 ** 53 + 1, -2 ** 53 - 1] + [rng.randrange(-10 ** 11, 10 ** 11) for _ in range(120)]
    for t in stamps:
        m.row("calendar::unix_to_jd", "B", [G.i(t)], [G.f(CA.unix_to_jd(t))])
    jds = SPECIAL + [CA.JD_UNIX_EPOCH - 0.5 / 86400.0, 2451545.0, 2451544.5, 2446895.5, 2299160.5, -0.5, 1e15, -1e15, 2 ** 63 * 86400.0]
    jds += [CA.unix_to_jd(rng.randrange(-10 ** 10, 10 ** 10)) for _ in range(120)] + [rng.uniform(-1e7, 1e7) for _ in range(120)]
    jds += [ulps(CA.unix_to_jd(t), k) for t in (0, 1, -1, 1711324800) for k in (-3, -1, 1, 3)]
    for jd in jds:
        m.row("calendar::jd_to_unix", "A", [G.f(jd)], outcome(CA.jd_to_unix, jd, kinds="i"))
        m.row("calendar::jd_to_gregorian", "B", [G.f(jd)], outcome(CA.jd_to_gregorian, jd, kinds="iiiiif"))
        m.row("calendar::julian_centuries", "B", [G.f(jd)], [G.f(CA.julian_centuries(jd))])
        m.row("calendar::gmst_degrees", "B", [G.f(jd)], [G.f(CA.gmst_degrees(jd))])
        m.row("calendar::gmst_hours", "B", [G.f(jd)], [G.f(CA.gmst_hours(jd))])
        m.row("calendar::gmst_degrees_tt", "B", [G.f(jd)], [G.f(CA.gmst_degrees_tt(jd))])
        lon = rng.uniform(-180.0, 180.0)
        m.row("calendar::local_sidereal_time", "B", [G.f(jd), G.f(lon)], [G.f(CA.local_sidereal_time(jd, lon))])
        m.row("calendar::local_sidereal_time_tt", "B", [G.f(jd), G.f(lon)], [G.f(CA.local_sidereal_time_tt(jd, lon))])
    times = [(2000, 1, 1, 12, 0, 0.0), (2000, 1, 1, 0, 0, 0.0), (2000, 1, 1, 24, 0, 0.0), (2000, 1, 1, 0, 60, 0.0), (2000, 1, 1, 0, 0, 60.0),
             (2000, 1, 1, 0, 0, 61.0), (2000, 1, 1, 0, 0, -0.0), (2000, 1, 1, 0, 0, math.nan), (2000, 1, 1, 0, 0, math.inf), (2000, 1, 1, 0, 0, -5e-324),
             (2000, 13, 1, 0, 0, 0.0), (2000, 1, 1, 23, 59, 59.999999999), (-4713, 11, 24, 12, 0, 0.0), (2000, 2, 30, 0, 0, 0.0), (2000, 1, 1, 99, 99, 99.0)]
    times += [(rng.randrange(-5000, 5000), rng.randrange(1, 13), rng.randrange(1, 29), rng.randrange(24), rng.randrange(60), rng.uniform(0.0, 60.0)) for _ in range(200)]
    for y, mo, d, h, mi, sec in times:
        m.row("calendar::gregorian_to_jd", "B", [G.i(y), G.i(mo), G.i(d), G.i(h), G.i(mi), G.f(sec)],
              outcome(CA.gregorian_to_jd, y, mo, d, h, mi, sec, kinds="f"))
    return m


def emit_delta_t():
    m = G.Module("delta_t")
    rng = random.Random(1955)
    first, last = DT.OBSERVED[0][0], DT.OBSERVED[-1][0]
    edges = [-500.0, 500.0, 1600.0, 1700.0, 1800.0, 1860.0, 1900.0, 1920.0, 1941.0, first, last, DT.LONG_TERM_JOIN, 1950.0, 2000.0, 2024.5]
    years = [x for e in edges for x in (ulps(e, -1), e, ulps(e, 1), e - 0.001, e + 0.001)] + SPECIAL + [-1e6, 1e6, -100000.0, 3000.0]
    years += [rng.uniform(-3000.0, 2500.0) for _ in range(300)] + [rng.uniform(first, last) for _ in range(200)] + [y for y, _ in DT.OBSERVED[::7]]
    for y in years:
        m.row("delta_t::delta_t", "B", [G.f(y)], [G.f(DT.delta_t(y))])
    jds = SPECIAL + [2451545.0, 2299160.5, 2460000.5] + [rng.uniform(0.0, 3.5e6) for _ in range(200)] + [rng.uniform(2435000.0, 2470000.0) for _ in range(100)]
    for jd in jds:
        m.row("delta_t::delta_t_jd", "B", [G.f(jd)], [G.f(DT.delta_t_jd(jd))])
        m.row("delta_t::ut1_to_tt", "B", [G.f(jd)], [G.f(DT.ut1_to_tt(jd))])
        m.row("delta_t::tt_to_ut1", "B", [G.f(jd)], [G.f(DT.tt_to_ut1(jd))])
        m.row("delta_t::tt_to_unix", "A", [G.f(jd)], [G.i(DT.tt_to_unix(jd))])
    return m
