"""nutation.rs and nutation/iau2000a.rs: IAU 2000B, 2000A and 2006A, and the precessions."""
import published as P
import theories as T

from .calendar import julian_centuries
from .coords import mean_obliquity, normalize_degrees
from .num import PI, TAU, atan2, cos, fmod, hypot, rem_euclid, sin, sin_cos, to_degrees, to_radians
from .summing import Kahan

TURNAS, AS2R = 1296000.0, PI / (180.0 * 3600.0)
ARGS = {k: [float(x) for x in v] for k, v in P.erfa_arguments().items()}
P06 = {k: [float(x) for x in v] for k, v in P.erfa_p06e().items()}
TERMS_2000B = T.iau2000b()
LUNISOLAR, PLANETARY = ([[float(x) for x in r] for r in t] for t in T.iau2000a())
OTHER = {k: [float(x) for x in v] if isinstance(v, list) else v for k, v in P.meeus_others().items()}


def _linear(k, t):
    return rem_euclid(ARGS[k][0] + ARGS[k][1] * t, TURNAS) * AS2R


def el(t): return _linear("b_el", t)
def elp(t): return _linear("b_elp", t)
def f_arg(t): return _linear("b_f", t)
def d_arg(t): return _linear("b_d", t)
def om(t): return _linear("b_om", t)


def nutation_components(jd):
    t = julian_centuries(jd)
    l, lp, f, d, omega = el(t), elp(t), f_arg(t), d_arg(t), om(t)
    psi, eps = Kahan(), Kahan()
    for nl, nlp, nf, nd, nom, ps, pst, pc, ec, ect, es in TERMS_2000B:
        arg = float(nl) * l + float(nlp) * lp + float(nf) * f + float(nd) * d + float(nom) * omega
        s, c = sin(arg), cos(arg)
        psi.add((float(ps) + float(pst) * t) * s + float(pc) * c)
        eps.add((float(ec) + float(ect) * t) * c + float(es) * s)
    return psi.sum() * 1e-7 + ARGS["b_offsets"][0] * 1e-3, eps.sum() * 1e-7 + ARGS["b_offsets"][1] * 1e-3


def nutation_longitude(jd):
    return nutation_components(jd)[0] / 3600.0


def nutation_obliquity(jd):
    return nutation_components(jd)[1] / 3600.0


def true_obliquity(jd):
    return mean_obliquity(julian_centuries(jd)) + nutation_obliquity(jd)


def _arcsec(k, t):
    c = ARGS[k]
    return fmod(c[0] + t * (c[1] + t * (c[2] + t * (c[3] + t * c[4]))), TURNAS) * AS2R


def _argument(n, args):
    acc = 0.0
    for k, x in zip(n, args):
        acc = acc + k * x
    return fmod(acc, TAU)


def nut00a(t):
    ls = [_arcsec(k, t) for k in ("fal03", "a_elp", "faf03", "a_d", "faom03")]
    dp, de = Kahan(), Kahan()
    for r in LUNISOLAR:
        a = r[5:]
        s, c = sin_cos(_argument(r[:5], ls))
        dp.add((a[0] + a[1] * t) * s + a[2] * c)
        de.add((a[3] + a[4] * t) * c + a[5] * s)
    lin = lambda k: fmod(ARGS[k][0] + ARGS[k][1] * t, TAU)  # noqa: E731
    pl = [lin("a_al"), lin("a_af"), lin("a_ad"), lin("a_aom"), *(lin(f"fa{k}03") for k in ("me", "ve", "e", "ma", "ju", "sa", "ur")), lin("a_alne"),
          (ARGS["fapa03"][0] + ARGS["fapa03"][1] * t) * t]
    dq, df = Kahan(), Kahan()
    for r in PLANETARY:
        a = r[13:]
        s, c = sin_cos(_argument(r[:13], pl))
        dq.add(a[0] * s + a[1] * c)
        df.add(a[2] * s + a[3] * c)
    return dp.sum() * 1e-7 + dq.sum() * 1e-7, de.sum() * 1e-7 + df.sum() * 1e-7


def nut06a(t):
    dp, de = nut00a(t)
    fj2 = ARGS["nut06a"][0] * t
    return dp + dp * (ARGS["nut06a"][1] + fj2), de + de * fj2


def nutation_components_2000a(jd):
    return nut00a(julian_centuries(jd))


def nutation_components_2006a(jd):
    return nut06a(julian_centuries(jd))


def true_obliquity_2006a(jd):
    return mean_obliquity(julian_centuries(jd)) + nutation_components_2006a(jd)[1] / 3600.0


def precession_longitude(t):
    c = P06["pa"]
    return (((((c[4] * t + c[3]) * t + c[2]) * t + c[1]) * t + c[0]) * t) / 3600.0


def precession_equatorial(t):
    """(ζ, z, θ) in degrees."""
    t2 = t * t
    t3 = t2 * t
    t4 = t3 * t
    t5 = t4 * t
    z, ze, th = P06["zeta"], P06["z"], P06["theta"]
    return ((z[0] + z[1] * t + z[2] * t2 + z[3] * t3 + z[4] * t4 + z[5] * t5) / 3600.0,
            (ze[0] + ze[1] * t + ze[2] * t2 + ze[3] * t3 + ze[4] * t4 + ze[5] * t5) / 3600.0,
            (th[0] * t + th[1] * t2 + th[2] * t3 + th[3] * t4 + th[4] * t5) / 3600.0)


def precession_ecliptic(t):
    """(π, Π) in degrees."""
    t2 = t * t
    t3 = t2 * t
    t4 = t3 * t
    t5 = t4 * t
    p, b = P06["pia"], P06["bpia"]
    return ((p[0] * t + p[1] * t2 + p[2] * t3 + p[3] * t4 + p[4] * t5) / 3600.0,
            (b[0] + b[1] * t + b[2] * t2 + b[3] * t3 + b[4] * t4 + b[5] * t5) / 3600.0)


def precess_ecliptic_from_j2000(lon_deg, lat_deg, t):
    """The latitude by atan2, as F3 has the declination."""
    eta_deg, big_pi_deg = precession_ecliptic(t)
    p = precession_longitude(t)
    eta, big_pi, lon0, lat0 = to_radians(eta_deg), to_radians(big_pi_deg), to_radians(lon_deg), to_radians(lat_deg)
    sin_d, cos_d = sin_cos(big_pi - lon0)
    a = cos(eta) * cos(lat0) * sin_d - sin(eta) * sin(lat0)
    b = cos(lat0) * cos_d
    c = cos(eta) * sin(lat0) + sin(eta) * cos(lat0) * sin_d
    return normalize_degrees(p + big_pi_deg - to_degrees(atan2(a, b))), to_degrees(atan2(c, hypot(a, b)))


def precess_ecliptic_to_j2000(lon_deg, lat_deg, t):
    """The inverse of precess_ecliptic_from_j2000."""
    eta_deg, big_pi_deg = precession_ecliptic(t)
    eta, u, lat = to_radians(eta_deg), to_radians(big_pi_deg + precession_longitude(t) - lon_deg), to_radians(lat_deg)
    sin_u, cos_u = sin_cos(u)
    a = cos(eta) * cos(lat) * sin_u + sin(eta) * sin(lat)
    b = cos(lat) * cos_u
    c = cos(eta) * sin(lat) - sin(eta) * cos(lat) * sin_u
    return normalize_degrees(big_pi_deg - to_degrees(atan2(a, b))), to_degrees(atan2(c, hypot(a, b)))


def frame_bias():
    return -0.0146, -0.016617, -0.0068192


def precess_longitude(lon_j2000, jd):
    return normalize_degrees(lon_j2000 + precession_longitude(julian_centuries(jd)))


def deprecess_longitude(lon_epoch, jd):
    return normalize_degrees(lon_epoch - precession_longitude(julian_centuries(jd)))


def annual_precession_rate(jd):
    t, c = julian_centuries(jd), P06["pa"]
    return ((((5.0 * c[4] * t + 4.0 * c[3]) * t + 3.0 * c[2]) * t + 2.0 * c[1]) * t + c[0]) / 3600.0 / 100.0


def precession_longitude_meeus(t):
    c = OTHER["p"]
    return (c[0] * t + c[1] * t * t + c[2] * t * t * t) / 3600.0


def precession_equatorial_meeus(t):
    """Meeus 21.3 in its own arcseconds (C2)."""
    return tuple((c[0] * t + c[1] * t * t + c[2] * t * t * t) / 3600.0 for c in (OTHER["zeta"], OTHER["z"], OTHER["theta"]))
