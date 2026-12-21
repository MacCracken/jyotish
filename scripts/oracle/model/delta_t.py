"""delta_t.rs: TT − UT1, with Espenak and Meeus's own correction for ELP/MPP02's lunar acceleration before 1955 (A4)."""
import bisect

import published as P
import theories as T

from .calendar import jd_to_unix

LONG_TERM_JOIN = 2150.0
OBSERVED = [(float(y), float(d)) for y, d in T.observed()]
YEARS = [y for y, _ in OBSERVED]
CORRECTION = float(P.espenak_meeus()["correction"][0])


def long_term_parabola(year):
    u = (year - 1820.0) / 100.0
    return -20.0 + 32.0 * u * u


def observed_delta_t(year):
    i = max(1, min(len(OBSERVED) - 1, bisect.bisect_right(YEARS, year)))
    (y0, d0), (y1, d1) = OBSERVED[i - 1], OBSERVED[i]
    return d0 + (d1 - d0) * (year - y0) / (y1 - y0)


def predicted_delta_t(year):
    y0, p0 = OBSERVED[-1]
    m0 = (p0 - observed_delta_t(y0 - 2.0)) / 2.0
    y1 = LONG_TERM_JOIN
    p1 = long_term_parabola(y1)
    m1 = 0.64 * (y1 - 1820.0) / 100.0
    h = y1 - y0
    s = (year - y0) / h
    s2, s3 = s * s, s * s * s
    return (2.0 * s3 - 3.0 * s2 + 1.0) * p0 + (s3 - 2.0 * s2 + s) * h * m0 + (-2.0 * s3 + 3.0 * s2) * p1 + (s3 - s2) * h * m1


def historic_delta_t(year):
    """The polynomials before 1955, as printed."""
    if year < -500.0:
        return long_term_parabola(year)
    if year < 500.0:
        u = year / 100.0
        return 10583.6 + u * (-1014.41 + u * (33.78311 + u * (-5.952053 + u * (-0.1798452 + u * (0.022174192 + u * 0.0090316521)))))
    if year < 1600.0:
        u = (year - 1000.0) / 100.0
        return 1574.2 + u * (-556.01 + u * (71.23472 + u * (0.319781 + u * (-0.8503463 + u * (-0.005050998 + u * 0.0083572073)))))
    if year < 1700.0:
        t = year - 1600.0
        return 120.0 + t * (-0.9808 + t * (-0.01532 + t / 7129.0))
    if year < 1800.0:
        t = year - 1700.0
        return 8.83 + t * (0.1603 + t * (-0.0059285 + t * (0.00013336 - t / 1174000.0)))
    if year < 1860.0:
        t = year - 1800.0
        return 13.72 + t * (-0.332447 + t * (0.0068612 + t * (0.0041116 + t * (-0.00037436 + t * (0.0000121272 + t * (-0.0000001699 + t * 0.000000000875))))))
    if year < 1900.0:
        t = year - 1860.0
        return 7.62 + t * (0.5737 + t * (-0.251754 + t * (0.01680668 + t * (-0.0004473624 + t / 233174.0))))
    if year < 1920.0:
        t = year - 1900.0
        return -2.79 + t * (1.494119 + t * (-0.0598939 + t * (0.0061966 - t * 0.000197)))
    if year < 1941.0:
        t = year - 1920.0
        return 21.20 + t * (0.84493 + t * (-0.076100 + t * 0.0020936))
    t = year - 1950.0
    return 29.07 + t * (0.407 + t * (-1.0 / 233.0 + t / 2547.0))


def delta_t(year):
    if OBSERVED[0][0] <= year <= OBSERVED[-1][0]:
        return observed_delta_t(year)
    if OBSERVED[-1][0] < year < LONG_TERM_JOIN:
        return predicted_delta_t(year)
    if year < OBSERVED[0][0]:
        d, printed = year - 1955.0, historic_delta_t(year)
        got = printed - CORRECTION * d * d
        return printed if got != got else got                                   # past f64's range: ∞ − ∞
    return long_term_parabola(year)


def jd_to_decimal_year(jd):
    return 2000.0 + (jd - 2451545.0) / 365.25


def delta_t_jd(jd):
    return delta_t(jd_to_decimal_year(jd))


def ut1_to_tt(jd):
    return jd + delta_t_jd(jd) / 86400.0


def tt_to_ut1(jd):
    return jd - delta_t_jd(jd) / 86400.0


def tt_to_unix(jd):
    return jd_to_unix(tt_to_ut1(jd))
