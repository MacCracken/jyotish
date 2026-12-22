"""The exact values of the formulas between the sky's series and the functions' results (ADR 003): degrees in, degrees out.

Each is written from its definition or its published text: ΔT's polynomials are parsed from NASA's page as it prints them, chapter 54's sums are
tables of (coefficient, power of E, multiples of M, M′ and F₁), the cusps of Placidus are the points whose semi-arcs stand in their ratio, and a
topocentric place is a difference of vectors from the ellipsoid.
"""
import functools
import html
import math
import re
from fractions import Fraction as Q

import published as P
import theories as T

from model import apparent as model_apparent
from model import aberration as model_aberration
from model import falak as model_falak

from . import real as R
from . import sky as S
from .real import Real, asin, atan2, cos, sin, sqrt, tan


def degrees(lon, lat, *rest):
    return (lon / S.deg(), lat / S.deg(), *rest)


def cartesian(lon, lat, r=1):
    return S.car(lon * S.deg(), lat * S.deg(), r)


def spherical(x, y, z):
    return degrees(*S.sph([Real(c) for c in (x, y, z)]))


# ── dates and ΔT ─────────────────────────────────────────────────────────────────────────────────────────────────────

def day_number(y, m, d):
    """The Julian day number of a proleptic Gregorian date, by counting days from 0000-03-01."""
    y, m = (y, m) if m > 2 else (y - 1, m + 12)
    return 365 * y + y // 4 - y // 100 + y // 400 + (153 * (m - 3) + 2) // 5 + d + 1721119


def civil(n):
    """The date of a day number: the year by bisection over day_number."""
    y = (n - 1721060) * 400 // 146097
    while day_number(y, 1, 1) > n:
        y -= 1
    while day_number(y + 1, 1, 1) <= n:
        y += 1
    m = next(k for k in range(12, 0, -1) if day_number(y, k, 1) <= n)
    return y, m, n - day_number(y, m, 1) + 1


def gregorian_to_jd(y, m, d, hour, minute, second):
    return day_number(y, m, d) - Q(1, 2) + (3600 * hour + 60 * minute + Real(second)) / 86400


def jd_to_gregorian(jd):
    x = Real(jd) + Q(1, 2)
    n = R.floor(x)
    s = (x - n) * 86400
    minutes = R.floor(s / 60)
    return (*civil(int(float(n))), int(float(minutes)) // 60, int(float(minutes)) % 60), s - 60 * minutes


def jd_to_unix(jd):
    """Whole seconds: the nearest if a millisecond or less away, else those begun."""
    s = (Q(jd) - Q("2440587.5")) * 86400
    near = math.floor(s + Q(1, 2))
    return near if abs(s - near) < Q(1, 1000) else math.floor(s)


def decimal_year(jd):
    return 2000 + (Real(jd) - S.J2000) / Q("365.25")


@functools.cache
def nasa():
    """[(first year, last year, expression in t, zero, divisor)]: the page's text, its expressions as Python's."""
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", P.text("deltatpoly2004.html"))))
    t = t[t.index("Before the year -500, calculate"):t.index("References")]
    out = []
    for m in re.finditer(r"[Bb]etween years ([-+]?\d+) and ([-+]?\d+),.*?ΔT = (.*?) where: [ut] = \(?y\s*[-/]\s*(\d+)\)?(?:/(\d+))?", t):
        expr = re.sub(r"(\d+(?:\.\d+)?)", r"N('\1')", re.sub(r"[ut]\s*\^\s*(\d)", lambda x: "t" + "*t" * (int(x[1]) - 1), m[3]))
        expr = re.sub(r"\bu\b", "t", re.sub(r"/ ?N", "/N", expr))
        if not re.fullmatch(r"(?:N\('[\d.]+'\)|[-+*/ t])+", expr):
            raise ValueError(expr)
        zero, scale = int(m[4]), int(m[5] or 1)
        out.append((int(m[1]), int(m[2]), re.sub(r"N\('", "N('", expr), *((0, zero) if zero == 100 and not m[5] else (zero, scale))))
    return out


def long_term(y):
    return -20 + 32 * ((y - 1820) / 100) ** 2


def delta_t(year):
    """Observed where the USNO has it, linear between; NASA's polynomials and its lunar correction before; a cubic to the parabola of 2150 after."""
    y, obs = Real(year), observed()
    first, last = obs[0], obs[-1]
    if y < first[0]:
        if y < -500:
            value = long_term(y)
        else:
            a, b, expr, zero, scale = next(s for s in nasa() if s[0] <= float(y) < s[1])
            value = _polynomial(expr, (y - zero) / scale)
        return value - Q("0.000012932") * (y - 1955) ** 2
    if y <= last[0]:
        return observed_at(y)
    if y >= 2150:
        return long_term(y)
    h, s = 2150 - last[0], (y - last[0]) / (2150 - last[0])
    slope0, slope1 = (last[1] - observed_at(last[0] - 2)) / 2, Q(64, 10000) * (2150 - 1820)
    return ((1 + 2 * s) * (1 - s) ** 2 * last[1] + s * (1 - s) ** 2 * h * slope0 + s * s * (3 - 2 * s) * long_term(Real(2150)) + s * s * (s - 1) * h * slope1)


def _polynomial(expr, t):
    # A product or quotient of NASA's binds as Python's does: the text is numbers, t and + - * / alone, by nasa().
    return eval(expr, {"__builtins__": {}}, {"N": lambda x: R.held(Real(Q(x))), "t": t})


@functools.cache
def observed():
    return [(Real(y), Real(Q(d))) for y, d in T.observed()]


def observed_at(y):
    obs, lo, hi = observed(), 0, len(observed()) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if obs[mid][0] <= y:
            lo = mid
        else:
            hi = mid
    (a, p), (b, q) = obs[lo], obs[hi]
    return p + (q - p) * (y - a) / (b - a)


def tt_to_ut1(jd):
    return Real(jd) - delta_t(decimal_year(jd)) / 86400


# ── precession, coordinates ──────────────────────────────────────────────────────────────────────────────────────────

def true_obliquity(t):
    return S.obliquity(t) + S.nutation_b(t)[1] * S.arcsec()


def precession_equatorial(t):
    t = Real(t)
    return S.poly(S.reals("zeta"), t) / 3600, S.poly(S.reals("z"), t) / 3600, S.poly(S.reals("theta"), t) * t / 3600


def precession_ecliptic(t):
    t = Real(t)
    return S.poly(S.reals("pia"), t) * t / 3600, S.poly(S.reals("bpia"), t) / 3600


def precess_from_j2000(lon, lat, t):
    return spherical(*S.turn(S.ecliptic_of_date(Real(t)), cartesian(lon, lat)))[:2]


def precess_to_j2000(lon, lat, t):
    return spherical(*S.turn(S.back(S.ecliptic_of_date(Real(t))), cartesian(lon, lat)))[:2]


def annual_precession_rate(jd):
    t = S.cent(jd)
    return sum(((k + 1) * c * t ** k for k, c in enumerate(S.reals("pa"))), Real(0)) / 3600 / 100


def meeus_angle(name, t):
    t = Real(t)
    return S.poly(S.reals(name), t) * t / 3600


def frame_bias():
    """dα₀, ξ₀ = δψ sin ε₀ and η₀ in arcseconds, as IERS's Conventions print them; ξ₀ to the six places printed, which the case's tolerance allows."""
    e = S.reals("fr_eps0") * S.arcsec()
    return S.reals("fr_dra0"), S.reals("fr_dpbias") * sin(e), S.reals("fr_debias")


def to_equator(lon, lat, eps):
    return degrees(*S.to_equator(lon * S.deg(), lat * S.deg(), eps * S.deg()))


# ── the Sun, the Moon and the planets ───────────────────────────────────────────────────────────────────────────────

def annual_aberration(sun_lon, lon, lat, eps, jd):
    return degrees(*S.aberration(*(Real(x) * S.deg() for x in (sun_lon, lon, lat)), S.cent(jd)))


def apply_aberration(lon, lat, sun_lon, eps, jd):
    dlon, dlat = annual_aberration(sun_lon, lon, lat, eps, jd)
    return lon + dlon, lat + dlat


def light_time_correction(jd, planet, earth):
    """(λ, β, Δ, τ): the light time that its own distance takes."""
    jd, tau = Real(jd), Real(0)
    e = cartesian(*earth(jd))
    for _ in range(14):
        rho = [a - b for a, b in zip(cartesian(*planet(R.held(jd - tau) if _ == 13 else jd - tau)), e)]
        tau = R.norm(rho) / S.LIGHT
    return (*spherical(*rho), tau)


def geocentric(hl, hb, hr, el, eb, er):
    return spherical(*(a - b for a, b in zip(cartesian(hl, hb, hr), cartesian(el, eb, er))))


def _sun_mean(t):
    return R.held(S.poly(S.reals("sun_L0"), t)) * S.deg(), R.held(S.poly(S.reals("sun_M"), t)) * S.deg(), S.poly(S.reals("sun_e"), t)


def equation_of_time(jd):
    """Smart's formula, Meeus 28.3, in minutes."""
    t = S.cent(jd)
    l0, m, e = _sun_mean(t)
    y = tan(S.obliquity(t) / 2) ** 2
    rad = y * sin(2 * l0) - 2 * e * sin(m) + 4 * e * y * sin(m) * cos(2 * l0) - y * y * sin(4 * l0) / 2 - 5 * e * e * sin(2 * m) / 4
    return rad / S.deg() * 4


def _centre(t, m):
    c = S.reals("sun_C")
    return ((c[0] + c[1] * t + c[2] * t * t) * sin(m) + (c[3] - c[4] * t) * sin(2 * m) + c[6] * sin(3 * m)) * S.deg()


def solar_longitude_meeus(jd):
    t = S.cent(jd)
    l0, m, _ = _sun_mean(t)
    a, node = S.reals("sun_apparent"), S.reals("sun_node")
    return (l0 + _centre(t, m)) / S.deg() - a[0] - a[1] * sin((node[0] + node[1] * t) * S.deg())


def solar_distance_meeus(jd):
    t = S.cent(jd)
    _, m, e = _sun_mean(t)
    return S.reals("sun_a") * (1 - e * e) / (1 + e * cos(m + _centre(t, m)))


@functools.cache
def _m47():
    num = lambda x: Real(Q(x.split("/")[0]) / Q(x.split("/")[1])) if "/" in x else Real(Q(x))  # noqa: E731
    s = P.meeus_moon_series()
    poly = {k: [num(x) for x in s[k]] for k in ("L", "D", "M", "Mp", "F", "E")}
    poly["M"][2] = Real(Q("-0.0001536"))                                  # the book's; its transcription has −0.0001535 (constants.py)
    lr, b = P.meeus_moon_go()["lr"], P.meeus_moon_go()["b"]
    return poly, [(k, int(x), int(y)) for k, (x, y) in lr.items()], [(k, int(v if isinstance(v, str) else v[0])) for k, v in b.items()]


def moon47(jd):
    """Chapter 47: longitude and latitude in degrees, the distance in km."""
    poly, lr, bs = _m47()
    t = S.cent(jd)
    v = {k: S.poly(c, t) if k == "E" else R.held(S.poly(c, t)) * S.deg() for k, c in poly.items()}
    a1, a2, a3 = ((Q(x) + Q(y) * t) * S.deg() for x, y in (("119.75", "131.849"), ("53.09", "479264.29"), ("313.45", "481266.484")))
    arg = lambda k: k[0] * v["D"] + k[1] * v["M"] + k[2] * v["Mp"] + k[3] * v["F"]  # noqa: E731
    sl = sr = sb = Real(0)
    for k, x, y in lr:
        a, e = arg(k), v["E"] ** abs(k[1])
        sl, sr = sl + x * e * sin(a), sr + y * e * cos(a)
    for k, x in bs:
        sb = sb + x * v["E"] ** abs(k[1]) * sin(arg(k))
    lp, mp, f = v["L"], v["Mp"], v["F"]
    sl = sl + 3958 * sin(a1) + 1962 * sin(lp - f) + 318 * sin(a2)
    sb = sb - 2235 * sin(lp) + 382 * sin(a3) + 175 * sin(a1 - f) + 175 * sin(a1 + f) + 127 * sin(lp - mp) - 115 * sin(lp + mp)
    return lp / S.deg() + sl / 10 ** 6, sb / 10 ** 6, Q("385000.56") + sr / 1000


def keplerian(body, jd):
    """JPL's approximate elements: both bodies' places by its steps 1 to 5, and the geocentric place carried to the date's equinox."""
    t = S.cent(jd)

    def place(rows):
        a, e, i, l, peri, node = (Real(Q(x)) + Q(y) * t for x, y in rows)  # noqa: E741
        l, peri = R.held(l), R.held(peri)                                  # noqa: E741
        i, peri, node, m = i * S.deg(), peri * S.deg(), node * S.deg(), (l - peri) * S.deg()
        m = R.wrap(m)
        ea = R.newton(lambda x: x - e * sin(x) - m, lambda x: 1 - e * cos(x), m + e * sin(m))
        v = [a * (cos(ea) - e), a * sqrt(1 - e * e) * sin(ea), Real(0)]
        return S.turn(S.mul(S.rot(2, -node), S.rot(0, -i), S.rot(2, -(peri - node))), v)
    rows = P.jpl_table1_pluto() if body == "Pluto" else P.jpl_table1()[body]
    v = [a - b for a, b in zip(place(rows), place(P.jpl_table1()["EM Bary"]))]
    return spherical(*S.turn(S.ecliptic_of_date(t), v))


def deflection_args(r, direction, lg):
    """A body's place from the Earth and the Sun, unit vectors as binary64 has them, some beside the Sun's limb."""
    em, d, e = r.uniform(0.98, 1.02), lg(r, 0.3, 40.0), direction(r)
    p = direction(r)
    if r.random() < 0.4:
        k = lg(r, 1e-4, 0.1)
        p = tuple(-a + k * b for a, b in zip(e, p))
    n = math.dist(p, (0, 0, 0))
    p = tuple(x / n for x in p)
    q = tuple(a * em + b * d for a, b in zip(e, p))
    n = math.dist(q, (0, 0, 0))
    return (*p, *(x / n for x in q), *e, em)


# ── refraction, parallax, physical data ──────────────────────────────────────────────────────────────────────────────

def _refraction(h, num, add, scale):
    low = sqrt(Real(Q(num))) - Q(add)
    h = h if h > low else low
    return scale / tan((h + Q(num) / (h + Q(add))) * S.deg()) / 60


def bennett(h):
    return _refraction(Real(h), "7.31", "4.4", Real(1))


def saemundsson(h):
    return _refraction(Real(h), "10.3", "5.11", Real(Q("1.02")))


def geocentric_params(lat, height):
    """The observer over the Earth's equatorial radius, from WGS-84's ellipsoid: ((N b²/a² + h) sin φ, (N + h) cos φ)."""
    f = 1 / Q(P.erfa_frames()["f"])
    ratio, phi, h = (1 - f) ** 2, Real(lat) * S.deg(), Real(height) / 1000 / S.EARTH_KM
    n = 1 / sqrt(cos(phi) ** 2 + ratio * sin(phi) ** 2)
    return (n * ratio + h) * sin(phi), (n + h) * cos(phi)


def topocentric(lon, lat, km, lst, eps, obs_lat, obs_lon, height):
    rho_sin, rho_cos = geocentric_params(obs_lat, height)
    theta, e = Real(lst) * S.deg(), Real(eps) * S.deg()
    observer = S.turn(S.rot(0, e), [S.EARTH_KM * x for x in (rho_cos * cos(theta), rho_cos * sin(theta), rho_sin)])
    return spherical(*(a - b for a, b in zip(cartesian(lon, lat, Real(km)), observer)))[:2]


def correct_lunar_position(jd, obs_lat, obs_lon, height):
    t = S.cent(jd)
    lon, lat, km = S.elp(t)
    dpsi, eps = S.nutation_b(t)[0] * S.arcsec() / S.deg(), true_obliquity(t)
    gast = S.gmst(R.held(tt_to_ut1(jd))) + dpsi * cos(eps)
    seen = topocentric(lon / S.deg() + dpsi, lat / S.deg(), km, gast + obs_lon, eps / S.deg(), obs_lat, obs_lon, height)
    return seen[0] - dpsi, seen[1]


def _body(body, t):
    """(the body's geocentric vector, the Sun's), geometric, in au."""
    sun = S.car(*S.sun(t))
    if body == "Moon":
        lon, lat, km = S.elp(t)
        return S.car(lon, lat, km / S.AU_KM), sun
    return S.geocentric(body, t), sun


def _radius(body):
    ids = {"Sun": 10, "Moon": 301, "Mercury": 199, "Venus": 299, "Mars": 499, "Jupiter": 599, "Saturn": 699, "Uranus": 799, "Neptune": 899, "Pluto": 999}
    return Q(P.wgccre2015()[ids[body]].rstrip("."))


def diameter(body, jd):
    """Twice the angle whose sine is the radius over the distance, in arcseconds."""
    t = S.cent(jd)
    d = S.vsop("Earth", t, "R")[0] if body == "Sun" else S.elp(t, "R")[0] / S.AU_KM if body == "Moon" else R.norm(S.geocentric(body, t))
    return 2 * asin(_radius(body) / (d * S.AU_KM)) / S.arcsec()


def elongation(body, jd):
    return S.angle_between(*_body(body, S.cent(jd)))


def phase_angle(body, jd):
    """The angle at the body between the Sun and the Earth."""
    v, sun = _body(body, S.cent(jd))
    return S.angle_between([a - b for a, b in zip(sun, v)], [-a for a in v])


def two_directions(r, lon, lat, lg, sgn):
    """Two directions, one time in three together and one in six opposite, down to a nanodegree."""
    a, b = lon(r), lat(r)
    pick = r.randrange(6)
    if pick > 2:
        return a, b, lon(r), lat(r)
    k = lg(r, 1e-9, 1.0)
    c, d = a + sgn(r) * k * r.random(), max(-90.0, min(90.0, b + sgn(r) * k * r.random()))
    return (a, b, c, d) if pick < 2 else (a, b, c + 180.0, -d)


def separation(lon1, lat1, lon2, lat2):
    return S.angle_between(cartesian(lon1, lat1), cartesian(lon2, lat2))


def cos_separation(lon1, lat1, lon2, lat2):
    b, c, d = math.radians(lat1), math.radians(lat2), math.radians(lon1 - lon2)
    return math.sin(b) * math.sin(c) + math.cos(b) * math.cos(c) * math.cos(d)


def circle_separation(a, b):
    return abs(R.wrap((Real(a) - b) * S.deg())) / S.deg()


def aspects(a, b):
    """[(name, separation, orb, strength)], the strongest first: Ptolemy's five angles, with the orbs 1.1.0 documents."""
    sep, out = circle_separation(a, b), []
    for name, angle, limit in (("Conjunction", 0, 10), ("Sextile", 60, 6), ("Square", 90, 8), ("Trine", 120, 8), ("Opposition", 180, 10)):
        orb = abs(sep - angle)
        if orb <= limit:
            out.append((name, sep, orb, 1 - orb / limit))
    return sorted(out, key=lambda x: -float(x[3]))


def star_at(ra, dec, pm_ra, pm_dec, jd):
    years = (Real(jd) - S.J2000) / Q("365.25")
    return ra + pm_ra * years / 3600 / cos(dec * S.deg()), dec + pm_dec * years / 3600


# ── the chart ────────────────────────────────────────────────────────────────────────────────────────────────────────

def lahiri(jd):
    """The mean ayanamsa of 1956-03-21, the precession from there to J2000.0 in Lieske's polynomial, and from J2000.0 in IAU 2006's."""
    t0, true, nut = (Q(x) for x in P.lahiri())
    return true - nut - meeus_angle("m_p", S.cent(Real(t0))) + S.general_precession(S.cent(jd)) / S.deg()


def ascendant(lst, lat, eps):
    """The point of the ecliptic on the eastern horizon: of the two where it meets the horizon, the one whose direction is east of the meridian."""
    th, f, e = (Real(x) * S.deg() for x in (lst, lat, eps))
    lam = atan2(cos(th) * cos(f), -(sin(th) * cos(e) * cos(f) + sin(f) * sin(e)))
    east = cos(th) * sin(lam) * cos(e) - sin(th) * cos(lam)
    return lam / S.deg() if east > 0 else lam / S.deg() + 180


def midheaven(lst, eps):
    th, e = Real(lst) * S.deg(), Real(eps) * S.deg()
    return atan2(sin(th), cos(th) * cos(e)) / S.deg()


def houses(system, lst, lat, eps, start=None):
    """The twelve cusps, the ascendant and the midheaven, degrees."""
    asc, mc = ascendant(lst, lat, eps), midheaven(lst, eps)
    if system == "Equal":
        cusps = [asc + 30 * k for k in range(12)]
    elif system == "WholeSign":
        cusps = [30 * (R.floor(R.mod(asc, Real(360)) / 30) + k) for k in range(12)]
    elif system == "Porphyry":
        turn = lambda x: R.mod(x, Real(360))  # noqa: E731
        corner, cusps = [asc, mc + 180, asc + 180, mc], []
        for k in range(4):
            arc = turn(corner[(k + 1) % 4] - corner[k])
            cusps += [corner[k] + arc * j / 3 for j in range(3)]
    else:
        cusps = [None] * 12
        cusps[0], cusps[3], cusps[6], cusps[9] = asc, mc + 180, asc + 180, mc
        for n, part, above in ((10, 1, True), (11, 2, True), (1, 2, False), (2, 1, False)):
            cusps[n] = _placidus(lst, lat, eps, Q(part, 3), above, start[n])
            cusps[(n + 6) % 12] = cusps[n] + 180
    return [*cusps, asc, mc]


def _placidus(lst, lat, eps, part, above, start):
    """The point of the ecliptic that has gone `part` of its semi-arc: of the diurnal one from the meridian above, or of the nocturnal one to the
    meridian below. Solved in right ascension, where tan δ = tan ε sin α."""
    th, k, e = Real(lst) * S.deg(), tan(Real(lat) * S.deg()) * tan(Real(eps) * S.deg()), Real(eps) * S.deg()
    x = Real(start) * S.deg()
    a = atan2(sin(x) * cos(e), cos(x))
    lead = (lambda a: asin(k * sin(a)))
    arc = (lambda a: th + part * (R.pi() / 2 + lead(a))) if above else (lambda a: th + R.pi() - part * (R.pi() / 2 - lead(a)))
    a = R.newton(lambda a: R.wrap(a - arc(a)), lambda a: 1 - part * k * cos(a) / sqrt(1 - (k * sin(a)) ** 2), a)
    return atan2(sin(a), cos(a) * cos(e)) / S.deg()


# ── motion ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def near(body, t):
    """The light time of the model's distance, beside the solution."""
    return () if body in ("Sun", "Moon") else (model_apparent.aberrated(body, float(t))[2] / model_aberration.C_AU_DAY,)


def daily_motion(body, jd):
    h = Q(1, 10) if body == "Moon" else Q(1)
    a, b = (S.apparent(body, R.held(Real(jd) + k * h), *near(body, float(Real(jd) + k * h)))[0] for k in (-1, 1))
    return R.wrap(b - a) / S.deg() / (2 * h)


def motion_state(body, jd):
    """Stationary under the threshold 1.1.0 documents for the body, and then named by the motion five days before."""
    limit = {"Mercury": "0.10", "Venus": "0.06", "Mars": "0.04", "Jupiter": "0.012"}[body]
    v = daily_motion(body, jd)
    if abs(v) < Q(limit):
        return "StationaryRetrograde" if daily_motion(body, Real(jd) - 5) > 0 else "StationaryDirect"
    return "Direct" if v > 0 else "Retrograde"


def elongation_turn(jd):
    """The Moon's elongation in longitude, as a part of a turn."""
    return R.mod((S.aberrated("Moon", jd)[0] - S.aberrated("Sun", jd)[0]) / R.tau(), Real(1))


def lunation(jd):
    """Brown's number: 953 began at the new moon of 2000 January 6. The mean month counts, and the elongation says how far the true one is gone."""
    months = (Real(jd) - Q("2451550.09766")) / Q("29.530588853") - elongation_turn(jd)
    return int(float(R.floor(months + Q(1, 2)))) + 953


# ── eclipses: Meeus, chapter 54 ─────────────────────────────────────────────────────────────────────────────────────

# (coefficient, power of E, multiples of M, M′, F₁)
_JDE = [("0.0161", 0, 0, 2, 0), ("-0.0097", 0, 0, 0, 2), ("0.0073", 1, -1, 1, 0), ("-0.0050", 1, 1, 1, 0), ("-0.0023", 0, 0, 1, -2), ("0.0021", 1, 2, 0, 0), ("0.0012", 0, 0, 1, 2),
        ("0.0006", 1, 1, 2, 0), ("-0.0004", 0, 0, 3, 0), ("-0.0003", 1, 1, 0, 2), ("-0.0002", 1, 1, 0, -2), ("-0.0002", 1, -1, 2, 0)]
_P = [("0.2070", 1, 1, 0, 0), ("0.0024", 1, 2, 0, 0), ("-0.0392", 0, 0, 1, 0), ("0.0116", 0, 0, 2, 0), ("-0.0073", 1, 1, 1, 0), ("0.0067", 1, -1, 1, 0), ("0.0118", 0, 0, 0, 2)]
_Q = [("-0.0048", 1, 1, 0, 0), ("0.0020", 1, 2, 0, 0), ("-0.3299", 0, 0, 1, 0), ("-0.0060", 1, 1, 1, 0), ("0.0041", 1, -1, 1, 0)]
_U = [("0.0046", 1, 1, 0, 0), ("-0.0182", 0, 0, 1, 0), ("0.0004", 0, 0, 2, 0), ("-0.0005", 0, 1, 1, 0)]


def no_moon(s):
    return [None] if s is None else s[:3]


def syzygy(k, solar):
    """(JDE, γ, u), or None where |sin F| > 0.36."""
    e54, k = P.meeus_eclipse(), Real(k)
    t = k / Q("1236.85")

    def angle(name, rate):
        c = [Real(Q(x)) for x in e54[name]]
        return R.held(c[0] + c[1] * k + sum((x * t ** (n + 2) for n, x in enumerate(c[2:])), Real(0))) * rate
    f = angle("F", S.deg())
    if abs(sin(f)) > Q("0.36"):
        return [None]
    m, mp, om, a1 = (angle(n, S.deg()) for n in ("M", "Mp", "Om", "A1"))
    ecc = 1 - Q("0.002516") * t - Q("0.0000074") * t * t
    f1 = f - Q("0.02665") * S.deg() * sin(om)

    def total(rows, fn):
        return sum((Q(c) * ecc ** p * fn(x * m + y * mp + z * f1) for c, p, x, y, z in rows), Real(0))
    c = ("-0.4075", "0.1721") if solar else ("-0.4065", "0.1727")
    jde = (Q("2451550.09766") + Q("29.530588861") * k + Q("0.00015437") * t ** 2 - Q("0.000000150") * t ** 3 + Q("0.00000000073") * t ** 4
           + total([(c[0], 0, 0, 1, 0), (c[1], 1, 1, 0, 0), *_JDE], sin) + Q("0.0003") * sin(a1) - Q("0.0002") * sin(om))
    p, q = total(_P, sin), Q("5.2207") + total(_Q, cos)
    return jde, (p * cos(f1) + q * sin(f1)) * (1 - Q("0.0048") * abs(cos(f1))), Q("0.0059") + total(_U, cos)


# ── the kernel's arithmetic ──────────────────────────────────────────────────────────────────────────────────────────

def chebyshev(s, *c):
    """Σ cₖ Tₖ(s) and its derivative, by cos kθ and sin kθ: T′ₖ = k Uₖ₋₁."""
    s = Real(s)
    t, u = [Real(1), s], [Real(1), 2 * s]
    while len(t) < len(c):
        t.append(2 * s * t[-1] - t[-2])
        u.append(2 * s * u[-1] - u[-2])
    return sum((a * b for a, b in zip(c[1:], t[1:])), Real(c[0])), sum((k * a * u[k - 1] for k, a in enumerate(c) if k), Real(0))


def tdb_minus_tt(jd):
    g = (Q("357.53") + Q("0.98560028") * (Real(jd) - S.J2000)) * S.deg()
    return Q("0.001657") * sin(g) + Q("0.000014") * sin(2 * g)


def relativistic_aberration(*a):
    """ERFA ab: the proper direction of a source, with the Sun's potential."""
    p, v, s = [Real(x) for x in a[:3]], [Real(x) for x in a[3:6]], Real(a[6])
    bm1, pdv, w2 = sqrt(1 - R.dot(v, v)), R.dot(p, v), S.reals("fr_srs") / s
    return S.unit([bm1 * x + (1 + pdv / (1 + bm1)) * y + w2 * (y - pdv * x) for x, y in zip(p, v)])


# ── the orbital bridge (ADR 008): Kepler's equation and the two-body state, at 256 bits ─────────────────────────────

AU_M = Q(149597870700)                                                         # IAU 2012 Resolution B2, exact


def mu_sun():
    """falak's μ☉ (m³/s²), DE440's GMS au³/d², as the binary64 the bridge is given: the value is the definition here (A25)."""
    return Real(Q(model_falak.MU_SUN))


def eccentric_anomaly(m, e):
    """E of E − e sin E = M, for M in (−π, π]: f grows, is negative at −π and positive at π, so bisection and then Newton's steps."""
    def f(x):
        return x - e * sin(x) - m
    ea = R.bisect(f, -R.pi(), R.pi(), 80)
    return R.newton(f, lambda x: 1 - e * cos(x), ea)


def true_anomaly(m, e):
    """ν at the mean anomaly m on an ellipse of eccentricity e: tan(ν/2) = √((1 + e)/(1 − e)) tan(E/2), by halves that stay finite at E = ±π."""
    m, e = R.wrap(Real(m)), Real(e)
    ea = eccentric_anomaly(m, e)
    return 2 * atan2(sqrt(1 + e) * sin(ea / 2), sqrt(1 - e) * cos(ea / 2))


def kepler_state(body, jd):
    """A planet's heliocentric state on the ecliptic and equinox of J2000 by JPL's approximate elements: its position (au) and velocity
    (au a day), with the mean motion √(μ☉/a³) and Ė = n/(1 − e cos E)."""
    t = S.cent(jd)
    rows = P.jpl_table1_pluto() if body == "Pluto" else P.jpl_table1()[body]
    a, e, i, l, peri, node = (Real(Q(x)) + Q(y) * t for x, y in rows)  # noqa: E741
    l, peri = R.held(l), R.held(peri)                                  # noqa: E741
    m = R.wrap((l - peri) * S.deg())
    ea = eccentric_anomaly(m, e)
    b = sqrt(1 - e * e)
    rate = sqrt(mu_sun() * 86400 * 86400 / (AU_M * AU_M * AU_M) / (a * a * a)) / (1 - e * cos(ea))
    turn = S.mul(S.rot(2, -node * S.deg()), S.rot(0, -i * S.deg()), S.rot(2, -(peri - node) * S.deg()))
    position = S.turn(turn, [a * (cos(ea) - e), a * b * sin(ea), Real(0)])
    velocity = S.turn(turn, [-a * sin(ea) * rate, a * b * cos(ea) * rate, Real(0)])
    return [*position, *velocity]


def orbital_period_days(a):
    """Kepler's third law for a body of the Sun: 2π √(a³/μ☉), in days (A26)."""
    r = Real(a) * AU_M
    return 2 * R.pi() * sqrt(r * r * r / mu_sun()) / 86400


def orbital_speed_km_s(r, a):
    """Vis-viva: √(μ☉ (2/r − 1/a)), in km/s."""
    return sqrt(mu_sun() * (2 / (Real(r) * AU_M) - 1 / (Real(a) * AU_M))) / 1000

