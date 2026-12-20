"""The events the searches name, solved on the exact series (ADR 003), and the kernel's places.

Each starts beside the model's event and takes one exact secant step of 1e-5 day. A search ends within 1e-6 day of its event, so the step's own error is the
event's curvature times 1e-11 day: far under a millisecond. A start that is not beside the event gives a step as long as its error, which the gate reports.
"""
import functools
from fractions import Fraction as Q
from pathlib import Path

from model import apparent as model_apparent
from model import spk as model_spk

from . import formulas as X
from . import real as R
from . import sky as S
from .real import Real

STEP, TINY = Q(1, 100000), Q(1, 10 ** 9)


def root(f, t):
    t = Real(t)
    a, b = f(t), f(t + STEP)
    return t - a * STEP / (b - a)


def rate(f):
    """The derivative, by a difference over 1e-9 day: at 256 bits its error is the third derivative's 1e-18."""
    return lambda t: (f(t + TINY) - f(t - TINY)) / (2 * TINY)


def longitude(body, apparent=True):
    """λ(t) of one body in degrees, near the first date it is asked for: the light time there serves the others."""
    start = []

    def at(t):
        if not start:
            start.append(X.near(body, t))
        return (S.apparent if apparent else S.aberrated)(body, t, *start[0])[0] / S.deg()
    return at


def degrees_off(x, target=0):
    return R.wrap((x - target) * S.deg()) / S.deg()


def signed_elongation(body):
    start = []

    def at(t):
        if not start:
            start.append(X.near(body, t))
        a, b = S.aberrated(body, t, *start[0]), S.aberrated("Sun", t)
        psi = S.angle_between(S.car(*a[:2]), S.car(*b[:2])) / S.deg()
        return -psi if R.wrap(a[0] - b[0]) < 0 else psi
    return at


def station(body, got):
    """Where the rate of the apparent longitude is zero, and the elongation then."""
    lon = longitude(body)
    turned = []

    def unwrapped(t):
        x = lon(t)
        if not turned:
            turned.append(x)
        return turned[0] + degrees_off(x, turned[0])
    t = root(rate(unwrapped), got[0])
    return t, signed_elongation(body)(t)


def greatest_elongation(body, got):
    e = signed_elongation(body)
    t = root(rate(e), got[0])
    return t, e(t)


def beside_the_sun(body, got, angle):
    """Where the longitudes of the body and the Sun differ by 0 or 180°."""
    a, b = longitude(body, False), longitude("Sun", False)
    t = root(lambda t: degrees_off(a(t) - b(t), angle), got[0])
    return t, signed_elongation(body)(t)


def ingress(body, got):
    lon, sign = longitude(body), got[0]
    cusp = 30 * model_signs().index(sign)
    direct = abs(degrees_off(lon(Real(got[1])) - cusp)) < 15
    return sign, root(lambda t: degrees_off(lon(t), cusp if direct else cusp + 30), got[1])


def model_signs():
    from model.zodiac import SIGNS
    return SIGNS


def lunar_phase(phase, got):
    from model.phase import TARGET
    target = int(TARGET[phase])
    return root(lambda t: degrees_off(X.S.aberrated("Moon", t)[0] / S.deg() - S.aberrated("Sun", t)[0] / S.deg(), target), got[0]), Real(target)


def season(name, got):
    from model.event import SEASONS
    return [root(lambda t: degrees_off(S.apparent("Sun", t)[0] / S.deg(), int(SEASONS[name])), got[0])]


def synodic(a, b, opposition, got):
    x, y, target = longitude(a, False), longitude(b, False), 180 if opposition else 0
    return root(lambda t: degrees_off(x(t) - y(t), target), got[0]), Real(target)


# ── eclipses ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def next_eclipse(jd, solar):
    """(type, JDE, magnitude, γ) of the first syzygy after jd that chapter 54 calls an eclipse."""
    k = R.floor((Real(jd) - Q("2451550.09766")) / Q("29.530588861")) - 2 + (0 if solar else Q(1, 2))
    for _ in range(60):
        s = X.syzygy(k, solar)
        if s[0] is not None and s[0] > jd:
            got = (solar_type if solar else lunar_type)(*s)
            if got:
                return got[0], s[0], got[1], s[1]
        k = k + 1
    raise ArithmeticError("no eclipse")


def lunar_type(jde, gamma, u):
    g = abs(gamma)
    umbral, penumbral = (Q("1.0128") - u - g) / Q("0.5450"), (Q("1.5573") + u - g) / Q("0.5450")
    if penumbral <= 0:
        return None
    return ("LunarTotal", umbral) if umbral >= 1 else ("LunarPartial", umbral) if umbral > 0 else ("LunarPenumbral", penumbral)


def solar_type(jde, gamma, u):
    g = abs(gamma)
    if g > Q("1.5433") + u:
        return None
    if g >= Q("0.9972"):                                                   # not central
        kind = "SolarPartial" if g >= Q("0.9972") + abs(u) else "SolarTotal" if u < 0 else "SolarAnnular"
        return kind, (Q("1.5433") + u - g) / (Q("0.5461") + 2 * u)
    kind = "SolarTotal" if u < 0 else "SolarAnnular" if u > Q("0.0047") or u >= Q("0.00464") * R.sqrt(1 - g * g) else "SolarHybrid"
    t = S.cent(R.held(jde))                                                # the date the two distances are taken at
    moon = S.elp(t, "R")[0] - Q("6378.14") * R.sqrt(1 - g * g)
    return kind, Q(358473400) / moon / (Q("959.63") / S.vsop("Earth", t, "R")[0])


# ── rise and set ─────────────────────────────────────────────────────────────────────────────────────────────────────

def rise_set_transit(body, y, m, d, lat, lon, got):
    """The moments the centre stands at the standard altitude, or on the meridian: apparent places at the moment, apparent sidereal time, the
    altitude from the parallax (Meeus, chapter 15). An event the model has not is left to presence.py's scan."""
    jd0 = Real(X.day_number(y, m, d)) - Q(1, 2)
    dt = X.delta_t(X.decimal_year(jd0)) / 86400
    phi = Real(lat) * S.deg()

    def sky(ut):
        tt = ut + dt
        t = S.cent(tt)
        near = model_apparent.aberrated(body, float(tt))[2] / 173.14463267424034 if body not in ("Sun", "Moon") else None
        lam, beta, au = S.aberrated(body, tt, near)
        psi, deps = (x * S.arcsec() for x in S.nutation_b(t))
        eps = S.obliquity(t) + deps
        ra, dec = S.to_equator(lam + psi, beta, eps)
        hour = R.wrap((S.gmst(ut) + lon) * S.deg() + psi * R.cos(eps) - ra)
        pi = R.asin(S.EARTH_KM / (au * S.AU_KM))
        limit = Q("0.7275") * pi - Q(34, 60) * S.deg() if body == "Moon" else pi - Q(50 if body == "Sun" else 34, 60) * S.deg()
        return hour, R.asin(R.sin(phi) * R.sin(dec) + R.cos(phi) * R.cos(dec) * R.cos(hour)) - limit
    rise, transit, down = got
    return [None if rise is None else root(lambda t: sky(t)[1], rise), None if transit is None else root(lambda t: sky(t)[0], transit),
            None if down is None else root(lambda t: sky(t)[1], down)]


# ── the kernel ───────────────────────────────────────────────────────────────────────────────────────────────────────

KERNEL = Path(__file__).resolve().parents[1] / "downloads" / "de440s.bsp"


def kernel_here():
    return KERNEL.exists()


@functools.cache
def kernel():
    return model_spk.SpkFile(KERNEL.read_bytes())


def _segment(target, et):
    k = kernel()
    i = next(i for i in reversed(range(len(k.segments))) if k.segments[i].target == target and k.segments[i].start_et <= et <= k.segments[i].end_et)
    return k.segments[i], k.layouts[i]


def _from_center(target, et):
    """(centre, position and velocity): the record that holds the date, its polynomials summed exactly."""
    s, lay = _segment(target, float(et))
    i = min(lay.n_records - 1, max(0, int(float(R.floor((Real(et) - lay.init) / lay.intlen)))))
    import struct
    rec = struct.unpack(f"{kernel().e}{lay.rsize}d", kernel().data[(lay.first_word + i * lay.rsize) * 8:][:lay.rsize * 8])
    x = (Real(et) - rec[0]) / rec[1]
    got = [X.chebyshev(x, *rec[2 + a * lay.ncoef:2 + (a + 1) * lay.ncoef]) for a in range(3)]
    return s.center, [p for p, _ in got] + [v / rec[1] for _, v in got]


def barycentric(target, et):
    out = [Real(0)] * 6
    while target != 0:
        target, v = _from_center(target, et)
        out = [a + b for a, b in zip(out, v)]
    return out


def state(target, center, et):
    target = kernel().planet_id({v: k for k, v in model_spk.NAIF.items()}[target]) if target % 100 == 99 and target != 399 else target
    return [a - b for a, b in zip(barycentric(target, et), barycentric(center, et))]


def kernel_apparent(body, jd):
    """Light time solved, the Sun's deflection, the relativistic aberration, and the rotation to the true ecliptic of date."""
    t, n = S.cent(jd), kernel().planet_id(body)
    et = R.held((Real(jd) - S.J2000) * 86400 + X.tdb_minus_tt(jd))
    earth, sun = barycentric(399, et), barycentric(10, et)
    tau = Real(0)
    for k in range(9):
        pos = barycentric(n, R.held(et - tau) if k == 8 else et - tau)
        rho = [a - b for a, b in zip(pos[:3], earth[:3])]
        tau = R.norm(rho) / Q("299792.458")
    p, e = S.unit(rho), [a - b for a, b in zip(earth[:3], sun[:3])]
    em = R.norm(e) / S.AU_KM
    if body != "Sun":
        p = S.deflection(p, S.unit([a - b for a, b in zip(pos[:3], sun[:3])]), S.unit(e), em)
    beta = [v / Q("299792.458") for v in earth[3:]]
    bm1, pdv, w2 = R.sqrt(1 - R.dot(beta, beta)), R.dot(p, beta), S.reals("fr_srs") / em
    p = S.unit([bm1 * x + (1 + pdv / (1 + bm1)) * v + w2 * (v - pdv * x) for x, v in zip(p, beta)])
    lon, lat, _ = S.sph(S.turn(S.icrs_to_ecliptic(t), p))
    return X.degrees(lon + S.nutation_b(t)[0] * S.arcsec(), lat, R.norm(rho) / S.AU_KM)
