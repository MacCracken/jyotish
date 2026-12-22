"""What the orbital bridge calls of falak 2.1.1 (ADR 008), written again from falak's own model at that tag, in its operation order.

The bridge runs falak's code, so these must give falak's bits: the golden rows of `orbital` replay through falak's bundle, and a slip here fails
them. falak's constants are read from its bundle in lib/, to the bit, as falak's stellar model reads tara's. Only what the bridge calls is here:
the elliptic Kepler solver to the true anomaly, the checked elements, the state they give, the period and the speed.
"""
import functools
import math
import re
from pathlib import Path

from .num import PI, TAU, abs_, atan, cos, div, is_finite, min_, rem_euclid, shown, sin, sqrt, tan

_FALAK = (Path(__file__).resolve().parents[3] / "lib/falak.cyr").read_text(encoding="utf-8")


def constant(name):
    """A constant of falak's bundle: `const NAME = <decimal>;`, as the binary64 the compiler makes of it."""
    return float(re.search(rf"(?m)^const {name} = ([\d.]+);", _FALAK)[1])


MU_SUN, AU_METRES, SECONDS_PER_DAY = constant("FALAK_MU_SUN"), constant("FALAK_AU_METRES"), constant("FALAK_SECONDS_PER_DAY")
EPSILON = 2.220446049250313e-16                                              # F64_EPSILON
MAX_ITERATIONS = 100
WORDS = {"InvalidParameter": "invalid parameter", "MathError": "math error", "ConvergenceError": "convergence error", "NonFinite": "non-finite input in "}
assert TAU == 6.283185307179586 and PI == 3.141592653589793                  # falak's _FALAK_TAU and _FALAK_PI


class FalakError(Exception):
    """An Err of falak's: its variant, its message, and for a convergence error the iterations, for a value that is not finite the value."""

    def __init__(self, kind, message, iterations=0, value=0.0):
        super().__init__(f"{kind}: {message}")
        self.kind, self.message, self.iterations, self.value = kind, message, iterations, value

    def display(self):
        """falak_error_display: Rust's `{}` of the error."""
        if self.kind == "NonFinite":
            return f"{WORDS[self.kind]}{self.message}: {shown(self.value)}"
        tail = f" (after {self.iterations} iterations)" if self.kind == "ConvergenceError" else ""
        return f"{WORDS[self.kind]}: {self.message}{tail}"


def invalid(message):
    return FalakError("InvalidParameter", message)


def require_finite(value, context):
    if not math.isfinite(value):
        raise FalakError("NonFinite", context, value=value)


def require_all_finite(values, context):
    for v in values:
        require_finite(v, context)


def ensure_finite(value, context):
    if math.isfinite(value):
        return value
    raise FalakError("MathError", f"{context}: result is {shown(value)}")


def finite(context):
    """falak's rule: a function that can fail does, with ensure_finite's error, where a result holds a NaN or an infinity."""
    def wrap(fn):
        @functools.wraps(fn)
        def checked(*args):
            out = fn(*args)
            flat = [out]
            while flat:
                x = flat.pop(0)
                if isinstance(x, (tuple, list)):
                    flat = [*x, *flat]
                elif isinstance(x, float):
                    ensure_finite(x, context)
            return out
        return checked
    return wrap


def require_positive(value, what):
    require_finite(value, what)
    if not value > 0.0:
        raise invalid(f"{what} must be positive, got {shown(value)}")


# ── kepler.rs ─────────────────────────────────────────────────────────────────────────────────────────────────────

@finite("orbital_period")
def orbital_period(semi_major_axis, mu):
    require_positive(semi_major_axis, "semi-major axis")
    require_positive(mu, "gravitational parameter")
    a = semi_major_axis
    return TAU * sqrt(a * a * a / mu)


@finite("vis_viva")
def vis_viva(radius, semi_major_axis, mu):
    require_positive(radius, "radius")
    require_positive(mu, "gravitational parameter")
    require_finite(semi_major_axis, "vis_viva: semi_major_axis")
    if semi_major_axis == 0.0:
        raise invalid("semi-major axis must be non-zero")
    v_sq = mu * (2.0 / radius - 1.0 / semi_major_axis)
    if v_sq < 0.0:
        raise invalid(f"radius {shown(radius)} is beyond the orbit's reach (r > 2a, a = {shown(semi_major_axis)})")
    return sqrt(v_sq)


def kepler_signed(mean_anomaly, eccentricity):
    """E in [−π, π]; an M already there is not reduced."""
    require_finite(mean_anomaly, "solve_kepler_elliptic: mean_anomaly")
    if not 0.0 <= eccentricity < 1.0:
        raise invalid(f"eccentricity must be in [0, 1) for elliptical, got {shown(eccentricity)}")
    e = eccentricity
    if abs_(mean_anomaly) <= PI:
        m, reflect = abs_(mean_anomaly), mean_anomaly < 0.0
    else:
        m_full = rem_euclid(mean_anomaly, TAU)
        m, reflect = (TAU - m_full, True) if m_full > PI else (m_full, False)

    def unfold(ecc_anom):
        return -ecc_anom if reflect else ecc_anom
    if m == 0.0:
        return 0.0
    one_minus_e = 1.0 - e
    direct = m / one_minus_e
    if e * direct * direct <= 0.0625 * EPSILON * one_minus_e:
        return unfold(direct)
    lo = m
    hi = min_(m + e, PI)
    ecc_anom = min_(m + 0.85 * e, hi)
    rel_tol = 8.0 * EPSILON
    for _ in range(MAX_ITERATIONS):
        if hi - lo <= rel_tol * hi:
            return unfold(0.5 * (lo + hi))
        linear = one_minus_e * ecc_anom
        cubic = e * x_minus_sin(ecc_anom)
        f = linear + cubic - m
        if abs_(f) <= 4.0 * EPSILON * (linear + cubic + m):
            return unfold(ecc_anom)
        if f > 0.0:
            hi = ecc_anom
        else:
            lo = ecc_anom
        half_sin = sin(0.5 * ecc_anom)
        newton = ecc_anom - div(f, one_minus_e + 2.0 * e * half_sin * half_sin)
        nxt = newton if lo <= newton <= hi else 0.5 * (lo + hi)
        step = abs_(nxt - ecc_anom)
        ecc_anom = nxt
        if step <= rel_tol * ecc_anom:
            return unfold(ecc_anom)
    raise FalakError("ConvergenceError", f"Kepler elliptic did not converge for M={shown(mean_anomaly)}, e={shown(eccentricity)}", MAX_ITERATIONS)


def x_minus_sin(x):
    return odd_series_tail(x, -1.0) if abs_(x) < 0.5 else x - sin(x)


def odd_series_tail(x, sign):
    x2 = x * x
    term = x * x2 / 6.0
    total = term
    k = 5.0
    while k < 18.0:
        term *= sign * x2 / ((k - 1.0) * k)
        total += term
        k += 2.0
    return total


def eccentric_to_true_anomaly(eccentric_anomaly, eccentricity):
    e = eccentricity
    half_e = eccentric_anomaly / 2.0
    factor = sqrt(div(1.0 + e, 1.0 - e))
    return 2.0 * atan(factor * tan(half_e))


def mean_to_true_anomaly(mean_anomaly, eccentricity):
    e_anom = kepler_signed(mean_anomaly, eccentricity)
    return eccentric_to_true_anomaly(e_anom, eccentricity)


def conic_denominator(e, true_anomaly):
    """1 + e cos ν as (1 − e) + 2e cos²(ν/2)."""
    half_cos = cos(0.5 * true_anomaly)
    d = (1.0 - e) + 2.0 * e * half_cos * half_cos
    if d > 0.0:
        return d
    plain = 1.0 + e * cos(true_anomaly)
    return plain if plain > 0.0 else d


def semi_latus_rectum_from(semi_major_axis, eccentricity):
    if eccentricity == 1.0:
        return semi_major_axis
    return semi_major_axis * ((1.0 - eccentricity) * (1.0 + eccentricity))


@finite("elements_to_state")
def elements_to_state(elements, mu):
    """(position, velocity) of the elements (a, e, i, Ω, ω, ν) for μ."""
    require_positive(mu, "gravitational parameter")
    a, e, i, omega_big, omega, nu = elements
    require_all_finite((a, e, i, omega_big, omega, nu), "elements_to_state")
    p = semi_latus_rectum_from(a, e)
    if p <= 0.0:
        raise invalid(f"semi-latus rectum must be positive, got {shown(p)} (a={shown(a)}, e={shown(e)})")
    half_cos = cos(0.5 * nu)
    denom = conic_denominator(e, nu)
    if denom <= 0.0:
        raise invalid(f"true anomaly {shown(nu)} is beyond the asymptotes for e={shown(e)}")
    r = p / denom
    r_pf = (r * cos(nu), r * sin(nu))
    sqrt_mu_p = sqrt(mu / p)
    v_pf = (-sqrt_mu_p * sin(nu), sqrt_mu_p * ((e - 1.0) + 2.0 * half_cos * half_cos))
    return from_perifocal(r_pf, v_pf, i, omega_big, omega)


def from_perifocal(r_pf, v_pf, i, omega_big, omega):
    cos_o, sin_o = cos(omega_big), sin(omega_big)
    cos_w, sin_w = cos(omega), sin(omega)
    cos_i, sin_i = cos(i), sin(i)
    r11 = cos_o * cos_w - sin_o * sin_w * cos_i
    r12 = -(cos_o * sin_w + sin_o * cos_w * cos_i)
    r21 = sin_o * cos_w + cos_o * sin_w * cos_i
    r22 = -(sin_o * sin_w - cos_o * cos_w * cos_i)
    r31 = sin_w * sin_i
    r32 = cos_w * sin_i
    return ((r11 * r_pf[0] + r12 * r_pf[1], r21 * r_pf[0] + r22 * r_pf[1], r31 * r_pf[0] + r32 * r_pf[1]),
            (r11 * v_pf[0] + r12 * v_pf[1], r21 * v_pf[0] + r22 * v_pf[1], r31 * v_pf[0] + r32 * v_pf[1]))


# ── orbit.rs ──────────────────────────────────────────────────────────────────────────────────────────────────────

def orbital_elements_new(semi_major_axis, eccentricity, inclination, raan, argument_of_periapsis, true_anomaly):
    """falak_orbital_elements_new: the elements, checked."""
    require_all_finite((semi_major_axis, eccentricity, inclination, raan, argument_of_periapsis, true_anomaly), "OrbitalElements::new")
    if eccentricity < 0.0:
        raise invalid(f"eccentricity must be non-negative, got {shown(eccentricity)}")
    if eccentricity < 1.0 and semi_major_axis <= 0.0:
        raise invalid(f"semi-major axis must be positive for elliptical orbits, got {shown(semi_major_axis)}")
    if eccentricity > 1.0 and semi_major_axis >= 0.0:
        raise invalid(f"semi-major axis must be negative for hyperbolic orbits, got {shown(semi_major_axis)}")
    if eccentricity == 1.0 and semi_major_axis <= 0.0:
        raise invalid("semi-latus rectum (stored as semi_major_axis) must be positive for parabolic orbits, "
                      f"got {shown(semi_major_axis)}")
    if not 0.0 <= inclination <= PI:
        raise invalid(f"inclination must be in [0, pi], got {shown(inclination)}")
    if eccentricity >= 1.0 and 1.0 + eccentricity * cos(true_anomaly) <= 0.0:
        raise invalid(f"true anomaly {shown(true_anomaly)} is beyond the asymptotes of an open orbit with e={shown(eccentricity)}")
    return (semi_major_axis, eccentricity, inclination, raan, argument_of_periapsis, true_anomaly)


__all__ = ["is_finite"]
