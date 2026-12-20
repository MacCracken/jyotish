"""frames.rs: rotation matrices, the ICRS, FK5 and VSOP87 ties."""
import published as P

from .calendar import julian_centuries
from .coords import mean_obliquity, normalize_degrees
from .num import PI, atan2, sin, sin_cos, sqrt, tan, to_degrees, to_radians
from .nutation import P06, OTHER, precession_equatorial

AS2R = PI / (180.0 * 3600.0)
E = P.erfa_frames()
FK5 = [float(x) for x in E["fk5"]]


def difference_of_precessions():
    """IAU 1976 less IAU 2006 general precession, t to t⁵, exact differences of the two published polynomials (A6)."""
    from fractions import Fraction as Q

    import mpfr_ref as M
    old, new = [Q(x) for x in P.meeus_others()["p"]] + [Q(0)] * 2, [Q(x) for x in P.erfa_p06e()["pa"]]
    return [M.round_exact(a - b) for a, b in zip(old, new)]


DP = difference_of_precessions()


def mat_mul(a, b):
    return tuple(tuple(a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] for j in range(3)) for i in range(3))


def mat_vec(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def transpose(m):
    return tuple(tuple(m[j][i] for j in range(3)) for i in range(3))


def r1(phi):
    s, c = sin_cos(phi)
    return (1.0, 0.0, 0.0), (0.0, c, s), (0.0, -s, c)


def r2(phi):
    s, c = sin_cos(phi)
    return (c, 0.0, -s), (0.0, 1.0, 0.0), (s, 0.0, c)


def r3(phi):
    s, c = sin_cos(phi)
    return (c, s, 0.0), (-s, c, 0.0), (0.0, 0.0, 1.0)


def rotation_from_vector(w):
    phi = sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2])
    s, c = sin_cos(phi)
    f = 1.0 - c
    x, y, z = (w[0] / phi, w[1] / phi, w[2] / phi) if phi > 0.0 else w
    return ((x * x * f + c, x * y * f + z * s, x * z * f - y * s), (y * x * f - z * s, y * y * f + c, y * z * f + x * s),
            (z * x * f + y * s, z * y * f - x * s, z * z * f + c))


def to_cartesian(lon_deg, lat_deg, r):
    sl, cl = sin_cos(to_radians(lon_deg))
    sb, cb = sin_cos(to_radians(lat_deg))
    return r * cb * cl, r * cb * sl, r * sb


def to_spherical(v):
    rxy = sqrt(v[0] * v[0] + v[1] * v[1])
    r = sqrt(rxy * rxy + v[2] * v[2])
    return normalize_degrees(to_degrees(atan2(v[1], v[0]))), to_degrees(atan2(v[2], rxy)), r


def frame_bias_matrix():
    eps0, dpsi, deps, dra0 = (float(E[k]) * AS2R for k in ("eps0", "dpbias", "debias", "dra0"))
    return mat_mul(mat_mul(r1(-deps), r2(dpsi * sin(eps0))), r3(dra0))


def precession_matrix(jd_tt):
    zeta, z, theta = precession_equatorial(julian_centuries(jd_tt))
    return mat_mul(mat_mul(r3(-to_radians(z)), r2(to_radians(theta))), r3(-to_radians(zeta)))


def icrs_to_mean_equator_matrix(jd_tt):
    return mat_mul(precession_matrix(jd_tt), frame_bias_matrix())


def equator_to_ecliptic_matrix(eps_deg):
    return r1(to_radians(eps_deg))


def icrs_to_mean_ecliptic_matrix(jd_tt):
    return mat_mul(equator_to_ecliptic_matrix(mean_obliquity(julian_centuries(jd_tt))), icrs_to_mean_equator_matrix(jd_tt))


def icrs_to_ecliptic_of_date(v, jd_tt):
    return to_spherical(mat_vec(icrs_to_mean_ecliptic_matrix(jd_tt), v))


def fk5_to_icrs_matrix():
    return rotation_from_vector([x * AS2R for x in FK5])


def fk5_to_icrs(ra_deg, dec_deg):
    return to_spherical(mat_vec(fk5_to_icrs_matrix(), to_cartesian(ra_deg, dec_deg, 1.0)))[:2]


def icrs_to_fk5(ra_deg, dec_deg):
    return to_spherical(mat_vec(transpose(fk5_to_icrs_matrix()), to_cartesian(ra_deg, dec_deg, 1.0)))[:2]


def vsop87_to_fk5(lon_deg, lat_deg, jd):
    t = julian_centuries(jd)
    k = OTHER["fk5"]
    s, c = sin_cos(to_radians(lon_deg - k[0] * t - k[1] * t * t))
    dlon = k[2] + k[3] * (c + s) * tan(to_radians(lat_deg))
    dlat = k[3] * (c - s)
    return normalize_degrees(lon_deg + dlon / 3600.0), lat_deg + dlat / 3600.0


def vsop87d_to_iau2006(lon_deg, lat_deg, jd):
    lon, lat = vsop87_to_fk5(lon_deg, lat_deg, jd)
    t = julian_centuries(jd)
    dp = ((((DP[4] * t + DP[3]) * t + DP[2]) * t + DP[1]) * t + DP[0]) * t / 3600.0
    return normalize_degrees(lon - dp), lat


__all__ = ["P06"]
