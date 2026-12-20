"""The sky in exact arithmetic: the published series, polynomials and rotations the functions name, evaluated at 256 bits (ADR 003).

Written from the sources, not from the Rust: the equinoctial variables by the standard rotation, precession and refraction as published, light
time as the solution of its equation, a planet's retarded place on the equinox of the date it is seen. Angles are radians inside; a place is
(longitude, latitude, distance) and a function that ends in `_deg` gives degrees. The tables are the ones the port holds, as printed.
"""
import functools
import math
from fractions import Fraction as Q

import published as P
import theories as T

from . import real as R
from .real import Real, atan2, cos, cross, dot, norm, sin

J2000 = 2451545
AU_KM, EARTH_KM = Q("149597870.7"), Q("6378.137")
LIGHT = Q(299792458 * 86400) / Q("149597870700")                         # au a day, exactly


@functools.cache
def reals(name):
    """The published coefficients as Reals, by name."""
    src = {"obl": P.erfa_obl06, "gmst": P.erfa_gmst82, "lahiri": P.lahiri}
    if name in src:
        return [Real(Q(x)) for x in src[name]()]
    for table in (P.erfa_p06e(), P.erfa_arguments(), {f"sun_{k}": v for k, v in P.meeus_sun().items()}, {f"m_{k}": v for k, v in P.meeus_others().items()},
                  {f"fr_{k}": v for k, v in P.erfa_frames().items()}):
        if name in table:
            v = table[name]
            return [Real(Q(x)) for x in v] if isinstance(v, (list, tuple)) else Real(Q(v))
    raise KeyError(name)


def poly(c, t):
    out = Real(0)
    for x in reversed(c):
        out = out * t + x
    return out


def deg():
    return R.pi() / 180


def arcsec():
    return R.pi() / 648000


def cent(jd):
    return (Real(jd) - J2000) / 36525


def car(lon, lat, r=1):
    c = cos(lat)
    return [r * c * cos(lon), r * c * sin(lon), r * sin(lat)]


def sph(v):
    return atan2(v[1], v[0]), atan2(v[2], R.sqrt(v[0] * v[0] + v[1] * v[1])), norm(v)


def rot(axis, a):
    """The rotation of the axes by a about x, y or z: Rx, Ry, Rz of the IAU's papers."""
    c, s, i, j = cos(a), sin(a), (axis + 1) % 3, (axis + 2) % 3
    m = [[Real(int(p == q)) for q in range(3)] for p in range(3)]
    m[i][i], m[j][j], m[i][j], m[j][i] = c, c, s, -s
    return m


def mul(*ms):
    out = ms[0]
    for b in ms[1:]:
        out = [[dot(row, [b[k][j] for k in range(3)]) for j in range(3)] for row in out]
    return out


def turn(m, v):
    return [dot(row, v) for row in m]


def back(m):
    return [list(r) for r in zip(*m)]


# ── precession, nutation, frames ──────────────────────────────────────────────────────────────────────────────────

def obliquity(t):
    return poly(reals("obl"), t) * arcsec()


def general_precession(t):
    return poly(reals("pa"), t) * t * arcsec()


def ecliptic_of_date(t):
    """From the mean ecliptic and equinox of J2000.0 to that of date: Rz(−Π − p) Rx(π) Rz(Π), Capitaine et al. 2003."""
    pi, node, p = poly(reals("pia"), t) * t * arcsec(), poly(reals("bpia"), t) * arcsec(), general_precession(t)
    return mul(rot(2, -(node + p)), rot(0, pi), rot(2, node))


def equator_of_date(t):
    """Rz(−z) Ry(θ) Rz(−ζ)."""
    return mul(rot(2, -poly(reals("z"), t) * arcsec()), rot(1, poly(reals("theta"), t) * t * arcsec()), rot(2, -poly(reals("zeta"), t) * arcsec()))


def frame_bias():
    """ERFA bi00 and bp00: Rx(−δε) Ry(δψ sin ε₀) Rz(dα₀)."""
    s = arcsec()
    return mul(rot(0, -reals("fr_debias") * s), rot(1, reals("fr_dpbias") * s * sin(reals("fr_eps0") * s)), rot(2, reals("fr_dra0") * s))


def icrs_to_ecliptic(t):
    return mul(rot(0, obliquity(t)), equator_of_date(t), frame_bias())


def fk5():
    """The rotation by the vector of Hipparcos's tie, by Rodrigues's formula."""
    w = [x * arcsec() for x in reals("fr_fk5")]
    return rodrigues(w)


def rodrigues(w):
    phi = norm(w)
    if phi == 0:
        return mul(rot(0, Real(0)))
    n = [x / phi for x in w]
    c, s = cos(phi), sin(phi)
    cross_m = [[Real(0), n[2], -n[1]], [-n[2], Real(0), n[0]], [n[1], -n[0], Real(0)]]
    return [[n[i] * n[j] * (1 - c) + (c if i == j else 0) + s * cross_m[i][j] for j in range(3)] for i in range(3)]


def nutation_b(t, hold=False):
    """IAU 2000B in arcseconds: the luni-solar terms, with the fixed offsets for the planetary ones. `hold`: the five arguments at the date are
    numbers the model itself names, so they round like inputs (real.held)."""
    keep = R.held if hold else (lambda x: x)
    a = [keep(poly(reals(k), t)) * arcsec() for k in ("b_el", "b_elp", "b_f", "b_d", "b_om")]
    psi = eps = Real(0)
    for *n, ps, pst, pc, ec, ect, es in T.iau2000b():
        x = sum((k * y for k, y in zip(n, a) if k), Real(0))
        s, c = sin(x), cos(x)
        psi, eps = psi + (ps + pst * t) * s + pc * c, eps + (ec + ect * t) * c + es * s
    off = reals("b_offsets")
    return psi / 10 ** 7 + off[0] / 1000, eps / 10 ** 7 + off[1] / 1000


def nutation_a(t, p06=False, hold=False):
    """IAU 2000A in arcseconds, and with the corrections to IAU 2006 precession."""
    keep = R.held if hold else (lambda x: x)
    ls = [keep(poly(reals(k), t)) * arcsec() for k in ("fal03", "a_elp", "faf03", "a_d", "faom03")]
    pl = [poly(reals(k), t) for k in ("a_al", "a_af", "a_ad", "a_aom", "fame03", "fave03", "fae03", "fama03", "faju03", "fasa03", "faur03", "a_alne")]
    pl.append(poly(reals("fapa03"), t) * t)
    psi = eps = Real(0)
    a, b = T.iau2000a()
    for r in a:
        x, v = sum((k * y for k, y in zip(r[:5], ls) if k), Real(0)), r[5:]
        s, c = sin(x), cos(x)
        psi, eps = psi + (v[0] + v[1] * t) * s + v[2] * c, eps + (v[3] + v[4] * t) * c + v[5] * s
    for r in b:
        x, v = sum((k * y for k, y in zip(r[:13], pl) if k), Real(0)), r[13:]
        s, c = sin(x), cos(x)
        psi, eps = psi + v[0] * s + v[1] * c, eps + v[2] * s + v[3] * c
    psi, eps = psi / 10 ** 7, eps / 10 ** 7
    if p06:
        j2, k = reals("nut06a")[0] * t, reals("nut06a")[1]
        psi, eps = psi * (1 + k + j2), eps * (1 + j2)
    return psi, eps


# ── the theories ───────────────────────────────────────────────────────────────────────────────────────────────────

@functools.cache
def vsop_rows(abbr):
    return {v: [[tuple(Real(Q(x)) for x in r) for r in T.port_vsop_rows(abbr).get(f"{v}{k}", [])] for k in range(6)] for v in "LBR"}


_sums = {}                                                                # the last few series summed: a row's moves ask for the same date again


def vsop(body, t, parts="LBR"):
    """VSOP87D on its own equinox of date: the sums of τ^k A cos(B + C τ). The argument of each term is a number the theory names and binary64
    rounds, so each sum is held by what the half ulps of its arguments move it, and by its own (real.held_by)."""
    out = []
    for v in parts:
        k = body, v, R.key(t)
        if k not in _sums:
            if len(_sums) > 400:
                _sums.clear()
            _sums[k] = _vsop_sum(body, v, t / 10)
        out.append(R.held_by(*_sums[k]))
    return out


def _vsop_sum(body, v, tau):
    total, power, width, x = Real(0), Real(1), 0.0, float(tau)
    for k, rows in enumerate(vsop_rows({n.capitalize(): a for a, n in T.VSOP.items()}[body])[v]):
        s = Real(0)
        for a, b, c in rows:
            phi = b + c * tau
            s = s + a * cos(phi)
            p = float(phi)
            width += abs(float(a) * math.sin(p) * x ** k) * math.ulp(p) / 2
        total, power = total + s * power, power * tau
    return total, Real(width + math.ulp(float(total)) / 2)                 # and the sum itself, which is kept unreduced in one number


def to_fk5(lon, lat, t):
    """Meeus 32.3."""
    k, s = reals("m_fk5"), arcsec()
    x = lon - (k[0] * t + k[1] * t * t) * deg()
    return lon + (k[2] + k[3] * (cos(x) + sin(x)) * R.tan(lat)) * s, lat + k[3] * (cos(x) - sin(x)) * s


def to_iau2006(lon, lat, t):
    """FK5's equinox less the difference of the IAU 1976 and IAU 2006 general precessions."""
    lon, lat = to_fk5(lon, lat, t)
    return lon - (poly(reals("m_p"), t) * t * arcsec() - general_precession(t)), lat


@functools.cache
def top_rows(n):
    return [(k, [(slot // 13, slot % 13, Real(Q(c)), Real(Q(s))) for slot, c, s in rows]) for k, rows in T.port_top_rows(n)]


def top_elements(body, t):
    """a, λ, k, h, q, p of TOP2013, t in centuries."""
    n = {v.capitalize(): k for k, v in T.TOP.items()}[body]
    f, t = {k: Real(Q(x)) for k, x in T.top2013_freq().items()}, t / 10
    mu, powers = (f[5] - f[6]) / 880 * t, [t ** k for k in range(13)]
    el = [[Real(0)] * 13 for _ in range(6)]
    for k, rows in top_rows(n):
        c, s = cos(mu * k), sin(mu * k)
        for v, p, a, b in rows:
            el[v][p] = el[v][p] + a * c + b * s
    out = [sum((x * p for x, p in zip(row, powers)), Real(0)) for row in el]
    out[1] = out[1] + f[n] * t
    return out


def equinoctial(a, lam, k, h, q, p):
    """The place of the elements k + ih = e exp iϖ, q + ip = sin(i/2) exp iΩ: the textbook form of Broucke and Cefola."""
    f = lam
    f = R.newton(lambda x: x - k * sin(x) + h * cos(x) - lam, lambda x: 1 - k * cos(x) - h * sin(x), f)
    beta = 1 / (1 + R.sqrt(1 - h * h - k * k))
    x = a * ((1 - h * h * beta) * cos(f) + h * k * beta * sin(f) - k)
    y = a * ((1 - k * k * beta) * sin(f) + h * k * beta * cos(f) - h)
    c = R.sqrt(1 - p * p - q * q)
    return [(1 - 2 * p * p) * x + 2 * p * q * y, 2 * p * q * x + (1 - 2 * q * q) * y, 2 * c * (q * y - p * x)]


def top_to_icrs():
    """TOP2013's README: Rz(−φ) Rx(−ε)."""
    d, m, s, phi = (Real(Q(x)) for x in P.top2013_rotation())
    return mul(rot(2, -phi * arcsec()), rot(0, -(d + m / 60 + s / 3600) * deg()))


def top_icrs(body, t):
    return turn(top_to_icrs(), equinoctial(*top_elements(body, t)))


@functools.cache
def elp_rows():
    num = lambda q: Real(q)  # noqa: E731
    args, w1, rows, scale = T.port_elp_rows()
    return [list(map(num, a)) for a in args], list(map(num, w1)), {n: [(k, num(s), num(c)) for k, s, c in r] for n, r in rows.items()}, num(scale)


def elp(t, parts="VUR"):
    """The Moon on the mean ecliptic and equinox of date: longitude, latitude in radians, distance in km."""
    args, w1, rows, scale = elp_rows()
    a, out = [poly(p, t) for p in args], []
    for v in parts:
        total = Real(0)
        for k in range(4):
            s = Real(0)
            for factors, b, c in rows[f"{v}{k}"]:
                x = sum((m * a[j] for j, m in factors), Real(0))
                s = s + b * sin(x) + c * cos(x)
            total = total + s * t ** k
        out.append(total * arcsec() + poly(w1, t) + general_precession(t) if v == "V" else total * arcsec() if v == "U" else total * scale)
    return out


# ── places ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def earth(t):
    lon, lat, r = vsop("Earth", t)
    return (*to_iau2006(lon, lat, t), r)


def planet(body, t, equinox=None):
    """The heliocentric vector at t on the mean ecliptic and equinox of `equinox`, t's own without one."""
    to = t if equinox is None else equinox
    if body in ("Mercury", "Venus", "Mars"):
        lon, lat, r = vsop(body, t)
        v = car(*to_iau2006(lon, lat, t), r)
        return v if equinox is None else turn(mul(ecliptic_of_date(to), back(ecliptic_of_date(t))), v)
    return turn(mul(ecliptic_of_date(to), rot(0, obliquity(Real(0))), frame_bias()), top_icrs(body, t))


def geocentric(body, t):
    return [a - b for a, b in zip(planet(body, t), car(*earth(t)))]


def sun(t):
    lon, lat, r = earth(t)
    return lon + R.pi(), -lat, r


def aberration(sun_lon, lon, lat, t):
    """Meeus 23.2: (Δλ, Δβ)."""
    e, w, kappa = poly(reals("sun_e"), t), poly(reals("sun_perihelion"), t) * deg(), reals("sun_kappa") * arcsec()
    return (-kappa * cos(sun_lon - lon) + e * kappa * cos(w - lon)) / cos(lat), -kappa * sin(lat) * (sin(sun_lon - lon) - e * sin(w - lon))


def deflection(p, q, e, em):
    """ERFA ld: the unit vector p of a body in the direction q from the Sun, seen from e at em au, with its limit near the Sun."""
    limit = reals("fr_ldsun") / (em * em if em > 1 else Real(1))
    d = dot(q, [a + b for a, b in zip(q, e)])
    w = reals("fr_srs") / em / (d if d > limit else limit)
    return [a + w * b for a, b in zip(p, cross(p, cross(e, q)))]


def unit(v):
    n = norm(v)
    return [x / n for x in v]


def aberrated(body, jd, start=None):
    """(λ, β, Δ) with light time, deflection and aberration, on the mean ecliptic and equinox of jd. `start` is a light time near the planet's,
    in days: the equation is contracted by v/c at a step, so two steps from a binary64 one are exact for every purpose here."""
    jd = Real(jd)
    t = cent(jd)
    if body == "Sun":
        lon, lat, r = sun(t)
        return lon + reals("sun_aberration") * arcsec() / r, lat, r
    if body == "Moon":
        # 1.1.0's documented form: the place at the mean light time, and the mean motion for the rest.
        mean = Real(384400) / (Q("299792.458") * 86400)
        lon, lat, km = elp(cent(R.held(jd - mean)))
        au = km / AU_KM
        return lon + Q("13.176358") * deg() * (mean - au / LIGHT), lat, au
    e_lon, e_lat, e_r = earth(t)
    e = car(e_lon, e_lat, e_r)
    tau = Real(start if start is not None else 0)
    for _ in range(2 if start is not None else 7):
        q = planet(body, cent(R.held(jd - tau)), t)
        rho = [a - b for a, b in zip(q, e)]
        tau = norm(rho) / LIGHT
    p = deflection(unit(rho), unit(q), unit(e), e_r)
    lon, lat, _ = sph(p)
    dlon, dlat = aberration(e_lon + R.pi(), lon, lat, t)
    return lon + dlon, lat + dlat, norm(rho)


def apparent(body, jd, start=None):
    lon, lat, r = aberrated(body, jd, start)
    return lon + nutation_b(cent(jd))[0] * arcsec(), lat, r


def to_equator(lon, lat, eps):
    """(right ascension, declination) of an ecliptic direction."""
    return sph(turn(rot(0, -eps), car(lon, lat)))[:2]


def angle_between(u, v):
    return atan2(norm(cross(u, v)), dot(u, v))


# ── time ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def gmst(jd, day=None):
    """The IAU 1982 mean sidereal time in degrees at jd UT1: its seconds at 0h, and the UT itself."""
    t = cent(jd)
    return poly(reals("gmst"), t) / 240 + 180 + 360 * (Real(jd) - J2000)
