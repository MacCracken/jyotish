"""calendar.rs: civil dates, Julian dates, sidereal time."""
import published as P

from .coords import normalize_degrees
from .num import NAN, abs_, floor, invalid, round_, shown, to_int

J2000_0, JD_UNIX_EPOCH, DAYS_PER_JULIAN_CENTURY, GREGORIAN_REFORM_JDN = 2451545.0, 2440587.5, 36525.0, 2299161
MAX_JDN, GREGORIAN_CYCLES, JULIAN_CYCLES = 780_000_000_000, 6_000_000, 600_000_000
I32, I64 = (-2 ** 31, 2 ** 31 - 1), (-2 ** 63, 2 ** 63 - 1)


def gmst_coefficients():
    """The IAU 1982 definition in degrees and days from J2000.0 (C1), each rounded once: constant, rate, T², T³."""
    from fractions import Fraction as Q

    import mpfr_ref as M
    a, b, c, d = (Q(x) / 240 for x in P.erfa_gmst82())
    return [M.round_exact(x) for x in (a + 180, 360 + b / 36525, c, d)]


GMST = gmst_coefficients()


def is_gregorian_leap_year(y):
    return (y % 4 == 0 and y % 100 != 0) or y % 400 == 0


def is_julian_leap_year(y):
    return y % 4 == 0


def validate_date_parts(year, month, day, leap):
    if not 1 <= month <= 12:
        raise invalid(f"month {month} not in 1..=12")
    top = 31 if month in (1, 3, 5, 7, 8, 10, 12) else 30 if month in (4, 6, 9, 11) else 29 if leap(year) else 28
    if not 1 <= day <= top:
        raise invalid(f"day {day} not valid for month {month} (max {top})")


def gregorian_to_jdn(year, month, day):
    validate_date_parts(year, month, day, is_gregorian_leap_year)
    a = (14 - month) // 12
    y, m = year + 4800 - a, month + 12 * a - 3
    ys = y + 400 * GREGORIAN_CYCLES
    return day + (153 * m + 2) // 5 + 365 * y + ys // 4 - ys // 100 + ys // 400 - 97 * GREGORIAN_CYCLES - 32045


def _clamp(jdn):
    return max(-MAX_JDN, min(MAX_JDN, jdn))


def jdn_to_gregorian(jdn):
    a = _clamp(jdn) + 32044 + 146_097 * GREGORIAN_CYCLES
    b = (4 * a + 3) // 146_097
    c = a - 146_097 * b // 4
    d = (4 * c + 3) // 1461
    e = c - 1461 * d // 4
    m = (5 * e + 2) // 153
    return 100 * b + d + m // 10 - 4800 - 400 * GREGORIAN_CYCLES, m + 3 - 12 * (m // 10), e - (153 * m + 2) // 5 + 1


def julian_to_jdn(year, month, day):
    validate_date_parts(year, month, day, is_julian_leap_year)
    a = (14 - month) // 12
    y, m = year + 4800 - a, month + 12 * a - 3
    return day + (153 * m + 2) // 5 + 365 * y + (y + 4 * JULIAN_CYCLES) // 4 - JULIAN_CYCLES - 32083


def jdn_to_julian(jdn):
    c = _clamp(jdn) + 32082 + 1461 * JULIAN_CYCLES
    d = (4 * c + 3) // 1461
    e = c - 1461 * d // 4
    m = (5 * e + 2) // 153
    return d + m // 10 - 4800 - 4 * JULIAN_CYCLES, m + 3 - 12 * (m // 10), e - (153 * m + 2) // 5 + 1


def unix_to_jd(timestamp):
    return JD_UNIX_EPOCH + float(timestamp) / 86400.0


def jd_to_unix(jd):
    s = (jd - JD_UNIX_EPOCH) * 86400.0
    r = round_(s)
    return to_int(r if abs_(s - r) < 1e-3 else floor(s), *I64)


def gregorian_to_jd(year, month, day, hour, minute, second):
    validate_time_parts(hour, minute, second)
    return float(gregorian_to_jdn(year, month, day)) - 0.5 + time_to_day_fraction(hour, minute, second)


def jd_to_gregorian(jd):
    shifted = jd + 0.5
    jdn_f = floor(shifted)
    frac = shifted - jdn_f if abs_(jdn_f) <= float(MAX_JDN) else NAN
    return (*jdn_to_gregorian(to_int(jdn_f, *I64)), *day_fraction_to_time(frac))


def julian_centuries(jd):
    return (jd - J2000_0) / DAYS_PER_JULIAN_CENTURY


def gmst_degrees(jd_ut1):
    t = julian_centuries(jd_ut1)
    return normalize_degrees(GMST[0] + GMST[1] * (jd_ut1 - J2000_0) + (GMST[3] * t + GMST[2]) * t * t)


def gmst_degrees_tt(jd_tt):
    from .delta_t import tt_to_ut1
    return gmst_degrees(tt_to_ut1(jd_tt))


def gmst_hours(jd_ut1):
    return gmst_degrees(jd_ut1) / 15.0


def local_sidereal_time(jd_ut1, longitude_deg):
    return normalize_degrees(gmst_degrees(jd_ut1) + longitude_deg)


def local_sidereal_time_tt(jd_tt, longitude_deg):
    from .delta_t import tt_to_ut1
    return local_sidereal_time(tt_to_ut1(jd_tt), longitude_deg)


def day_of_week(jdn):
    return jdn % 7


def time_to_day_fraction(hour, minute, second):
    return (float(hour) + float(minute) / 60.0 + second / 3600.0) / 24.0


def day_fraction_to_time(frac):
    total = frac * 86400.0
    hour = to_int(total / 3600.0, 0, 2 ** 32 - 1)
    minute = to_int((total - float(hour) * 3600.0) / 60.0, 0, 2 ** 32 - 1)
    return hour, minute, total - float(hour) * 3600.0 - float(minute) * 60.0


def validate_time_parts(hour, minute, second):
    if hour > 23:
        raise invalid(f"hour {hour} not in 0..=23")
    if minute > 59:
        raise invalid(f"minute {minute} not in 0..=59")
    if not 0.0 <= second <= 60.0:
        raise invalid(f"second {shown(second)} not in 0.0..=60.0")
