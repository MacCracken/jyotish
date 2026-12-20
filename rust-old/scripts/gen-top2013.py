#!/usr/bin/env python3
"""Generate src/top2013/<planet>.rs from the official TOP2013 data file.

TOP2013 (Simon, Francou, Fienga & Manche 2013, A&A 557, A49) is IMCCE's
analytical theory of Jupiter, Saturn, Uranus, Neptune and Pluto, fitted to
the INPOP10a numerical integration. It gives the six elliptic variables
(a, λ, k, h, q, p) as Poisson series

    Σ_α T^α Σ_i (C_i cos(k_i μ T) + S_i sin(k_i μ T)),   0 ≤ α ≤ 12,

with T in thousands of Julian years (TDB) from J2000.0 and μ = (n5 − n6)/880,
referred to the dynamical equinox and ecliptic of J2000.0.

The tables in src/top2013/ are a *truncation* of TOP2013 with two error
budgets per planet: TARGET over |T| ≤ SPAN (1500–2500 CE) and WIDE_TARGET
over |T| ≤ WIDE_SPAN (−2000…+6000 CE; 1000–3000 CE for Pluto — the
Poisson terms grow as T^α, so a
truncation tuned only to the central millennium diverges by tens of
arcseconds there). All terms of a planet are ranked by

    w_v · √(C² + S²) · max(SPAN^α / TARGET, WIDE_SPAN^α / WIDE_TARGET),

where w_v converts a unit error in variable v into the corresponding
heliocentric displacement in radians (1/a for a, 1 for λ, 2 for k, h, q, p),
and the shortest prefix of the ranking that meets both budgets against the
*full* theory is kept. The error is the position difference |Δr|/r in
arcseconds (it includes the radial component), measured on dense grids —
every bound printed in the summary and in the generated headers is measured,
not estimated.

Before truncating, the script reproduces the reference results distributed
with the theory (TOP2013.ctl, produced by IMCCE's TOP2013.f) from the full
series and fails if any printed digit disagrees.

Data: TOP2013.dat and TOP2013.ctl from IMCCE
      ftp://ftp.imcce.fr/pub/ephem/planets/top2013/

Usage:
    python3 scripts/gen-top2013.py <TOP2013.dat> <TOP2013.ctl> [--write]

Without --write it only checks the reference values and prints the term
counts and measured errors. Requires numpy.
"""

import math
import sys
from pathlib import Path

import numpy as np

PLANETS = {
    5: ("jupiter", "Jupiter"),
    6: ("saturn", "Saturn"),
    7: ("uranus", "Uranus"),
    8: ("neptune", "Neptune"),
    9: ("pluto", "Pluto"),
}

# Mean motions (rad per thousand Julian years) and μ, from TOP2013.f.
FREQ = {
    5: 0.5296909622785881e03,
    6: 0.2132990811942489e03,
    7: 0.7478166163181234e02,
    8: 0.3813297236217556e02,
    9: 0.2533566020437000e02,
}
DMU = (FREQ[5] - FREQ[6]) / 880.0

# Gravitational parameters (INPOP10a, au³/day²) from TOP2013.f (ELLXYZ),
# used only to check the velocities of TOP2013.ctl.
GMSOL = 2.9591220836841438269e-04
GMP = {
    5: 2.8253458420837780000e-07,
    6: 8.4597151856806587398e-08,
    7: 1.2920249167819693900e-08,
    8: 1.5243589007842762800e-08,
    9: 2.1886997654259696800e-12,
}

ARCSEC = math.pi / (180 * 3600)
# Largest multiplier k supported by the exp(i k μ T) table in src/top2013/mod.rs.
MAX_ARG = 1 << 19
J2000 = 2451545.0
DAYS_PER_KYR = 365250.0

# Truncation budgets: maximum heliocentric displacement (arcsec) from the
# full theory over |T| ≤ SPAN (1500–2500 CE) and |T| ≤ WIDE_SPAN thousand
# years. The budgets follow each planet's own agreement with JPL DE441:
# Jupiter, Saturn and Neptune agree to ≲ 0.01″ near the present, so 0.05″;
# Uranus's INPOP10a orbit is already ≈ 0.1–0.4″ from DE441 in 1960–2030,
# so 0.1″. Pluto's series converge slowly (0.2″ would take > 10000 terms)
# and its orbit is only ≈ 0.4″ (1960–2030) to ≈ 30″ (1500–2500) from DE441,
# so 0.5″, with the wide window limited to 1000–3000 CE.
SPAN = 0.5
TARGET = {5: 0.05, 6: 0.05, 7: 0.1, 8: 0.05, 9: 0.5}
WIDE_SPAN = {5: 4.0, 6: 4.0, 7: 4.0, 8: 4.0, 9: 1.0}
WIDE_TARGET = {5: 1.0, 6: 2.0, 7: 2.0, 8: 2.0, 9: 10.0}
# Scan grids (ranking prefix search) and independent, denser check grids;
# the wide grids are scaled by WIDE_SPAN.
SELECT_GRID = np.linspace(-SPAN, SPAN, 1501)
SELECT_WIDE = np.linspace(-1.0, 1.0, 2001)
CHECK_GRID = np.linspace(-SPAN, SPAN, 20011)
WIDE_GRID = np.linspace(-1.0, 1.0, 40009)

# Rotation from the TOP2013 ecliptic frame to the ICRF equator (README):
# ε = 23° 26′ 21.41136″, φ = −0.05188″.
EPS = (23 + 26 / 60 + 21.41136 / 3600) * math.pi / 180
PHI = -0.05188 * ARCSEC


def parse(path):
    """Return {(planet, variable, power): [(k, C, S), ...]} for TOP2013.dat."""
    series = {}
    cur = None
    with open(path) as f:
        for line in f:
            if line.startswith(" TOP2013"):
                # format (21x,i2,12x,i2,7x,i2,2x,i6)
                ip, iv, it = int(line[21:23]), int(line[35:37]), int(line[44:46])
                cur = series.setdefault((ip, iv, it), [])
                continue
            # format (1x,i8,2a26); the exponent letter sits in column 23
            # of each 26-character field.
            k = int(line[1:9])
            c = float(line[9:31] + "e" + line[32:35])
            s = float(line[35:57] + "e" + line[58:61])
            cur.append((k, c, s))
    return series


def planet_terms(series, ip):
    """Flat term list [(variable 1–6, power, k, C, S)] for one planet.

    The secular term of λ (variable 2, power 1, k = 0) is the mean motion;
    TOP2013.f skips it and adds FREQ·T instead, and so do we.
    """
    terms = []
    for (p, iv, it), lst in sorted(series.items()):
        if p != ip:
            continue
        for k, c, s in lst:
            if iv == 2 and it == 1 and k == 0:
                assert c == FREQ[ip], (ip, c)
                continue
            terms.append((iv, it, k, c, s))
    return terms


def evaluate(terms, grid):
    """Elliptic variables (6, len(grid)) from a term list; λ without FREQ·T."""
    out = np.zeros((6, len(grid)))
    if not terms:
        return out
    arr = np.asarray(terms, dtype=float)  # columns: variable, power, k, C, S
    tpow = grid[None, :] ** np.arange(13)[:, None]
    chunk = max(64, int(2e7) // len(grid))
    for i in range(0, len(arr), chunk):
        a = arr[i:i + chunk]
        arg = (a[:, 2:3] * DMU) * grid[None, :]  # (k·μ)·T, as TOP2013.f
        # One-hot (variable, power) rows let a matrix product do the sums.
        row = ((a[:, 0] - 1) * 13 + a[:, 1]).astype(int)
        onehot = np.zeros((78, len(a)))
        onehot[row, np.arange(len(a))] = 1.0
        acc = (onehot * a[:, 3]) @ np.cos(arg) + (onehot * a[:, 4]) @ np.sin(arg)
        out += (acc.reshape(6, 13, -1) * tpow[None]).sum(1)
    return out


def ellxyz(ip, el, velocities=False):
    """TOP2013.f ELLXYZ: elliptic variables → ecliptic rectangular coordinates."""
    xa, xl, xk, xh, xq, xp = el
    xfi = np.sqrt(1 - xk * xk - xh * xh)
    xki = np.sqrt(1 - xq * xq - xp * xp)
    u = 1 / (1 + xfi)
    z = xk + 1j * xh
    ex = np.abs(z)
    ex2, ex3 = ex * ex, ex * ex * ex
    z1 = np.conj(z)
    gl = np.fmod(xl, 2 * math.pi)
    gm = gl - np.arctan2(xh, xk)
    e = gl + (ex - 0.125 * ex3) * np.sin(gm) + 0.5 * ex2 * np.sin(2 * gm) + 0.375 * ex3 * np.sin(3 * gm)
    for _ in range(12):
        zteta = np.exp(1j * e)
        z3 = z1 * zteta
        dl = gl - e + z3.imag
        rsa = 1 - z3.real
        e = e + dl / rsa
    zz1 = u * z * z3.imag
    zz2 = zz1.imag - 1j * zz1.real
    zto = (-z + zteta + zz2) / rsa
    xcw, xsw = zto.real, zto.imag
    xm = xp * xcw - xq * xsw
    xr = xa * rsa
    pos = np.array([xr * (xcw - 2 * xp * xm), xr * (xsw + 2 * xq * xm), -2 * xr * xki * xm])
    if not velocities:
        return pos
    rgm = math.sqrt(GMP[ip] + GMSOL)
    xms = xa * (xh + xsw) / xfi
    xmc = xa * (xk + xcw) / xfi
    xn = rgm / xa**1.5
    vel = np.array([
        xn * ((2 * xp * xp - 1) * xms + 2 * xp * xq * xmc),
        xn * ((1 - 2 * xq * xq) * xmc - 2 * xp * xq * xms),
        2 * xn * xki * (xp * xms + xq * xmc),
    ])
    return pos, vel


def to_icrf(v):
    """README rotation: TOP2013 ecliptic → ICRF equator."""
    ce, se, cp, sp = math.cos(EPS), math.sin(EPS), math.cos(PHI), math.sin(PHI)
    rot = np.array([[cp, -sp * ce, sp * se], [sp, cp * ce, -cp * se], [0, se, ce]])
    return rot @ v


def elements(terms, ip, grid):
    el = evaluate(terms, grid)
    el[1] = np.mod(el[1] + FREQ[ip] * grid, 2 * math.pi)
    return el


def check_reference(series, ctl):
    """Reproduce TOP2013.ctl (f16.10 output of TOP2013.f) from the full series."""
    blocks = {}
    planet = None
    lines = Path(ctl).read_text().splitlines()
    names = {v[1].upper(): k for k, v in PLANETS.items()}
    i = 0
    while i < len(lines):
        line = lines[i]
        if "PLANETARY EPHEMERIS TOP2013" in line:
            planet = names[line.split()[-1]]
        elif "Julian Date JD" in line:
            jd = float(line.split()[3])
            rows = [[float(x) for x in lines[i + j].split()] for j in (1, 2, 3)]
            blocks.setdefault(planet, []).append((jd, rows))
            i += 3
        i += 1
    worst = 0.0
    count = 0
    for ip, rows in blocks.items():
        terms = planet_terms(series, ip)
        jds = np.array([jd for jd, _ in rows])
        grid = (jds - J2000) / DAYS_PER_KYR
        el = elements(terms, ip, grid)
        pos, vel = ellxyz(ip, el, velocities=True)
        eq_pos, eq_vel = to_icrf(pos), to_icrf(vel)
        for n, (_, (r_el, r_ecl, r_eq)) in enumerate(rows):
            got = list(el[:, n]) + list(pos[:, n]) + list(vel[:, n]) + list(eq_pos[:, n]) + list(eq_vel[:, n])
            want = r_el + r_ecl + r_eq
            for g, w in zip(got, want):
                d = abs(round(g, 10) - w)
                worst = max(worst, abs(g - w))
                count += 1
                if d > 1.5e-10:
                    sys.exit(f"TOP2013.ctl mismatch: planet {ip} row {n}: {g!r} vs {w!r}")
    print(f"TOP2013.ctl reproduced: {count} values, max |Δ| {worst:.2e} (printed to 1e-10)")


def angular_error(pos, ref):
    """|Δr|/r (arcsec) and the L, B (arcsec), R (au) components."""
    r = np.sqrt((ref**2).sum(0))
    dv = np.sqrt(((pos - ref) ** 2).sum(0)) / r / ARCSEC

    def sph(v):
        return np.arctan2(v[1], v[0]), np.arctan2(v[2], np.hypot(v[0], v[1])), np.sqrt((v**2).sum(0))

    l1, b1, r1 = sph(pos)
    l0, b0, r0 = sph(ref)
    dl = (np.mod(l1 - l0 + math.pi, 2 * math.pi) - math.pi) / ARCSEC
    db = (b1 - b0) / ARCSEC
    return dv, dl, db, r1 - r0


def weight(iv, a0):
    return 1.0 / a0 if iv == 1 else (1.0 if iv == 2 else 2.0)


def truncate(terms, ip, check_ref, wide_ref):
    """Shortest prefix of the weighted ranking within both budgets.

    The ranking is scanned on the coarse SELECT grids; the chosen prefix is
    then verified on the dense CHECK/WIDE grids (`check_ref`, `wide_ref` =
    full-theory positions there) and extended until it passes there too.
    """
    target, wide_target, wide_span = TARGET[ip], WIDE_TARGET[ip], WIDE_SPAN[ip]
    a0 = next(t[3] for t in terms if t[0] == 1 and t[1] == 0 and t[2] == 0)

    def key(t):
        scale = max(SPAN ** t[1] / target, wide_span ** t[1] / wide_target)
        return -weight(t[0], a0) * math.hypot(t[3], t[4]) * scale

    ranked = sorted(terms, key=key)
    grid = np.concatenate([SELECT_GRID, SELECT_WIDE * wide_span])
    n_near = len(SELECT_GRID)
    full_pos = ellxyz(ip, elements(terms, ip, grid))
    # Checkpoints on a geometric ladder of term counts; partial sums are
    # accumulated incrementally so every term is evaluated once.
    marks = sorted({min(len(ranked), int(round(1.01**j))) for j in range(1, 3000)})
    acc = np.zeros((6, len(grid)))
    errs = []
    prev = 0
    for n in marks:
        acc += evaluate(ranked[prev:n], grid)
        prev = n
        el = acc.copy()
        el[1] = np.mod(el[1] + FREQ[ip] * grid, 2 * math.pi)
        dv = angular_error(ellxyz(ip, el), full_pos)[0]
        errs.append((n, dv[:n_near].max(), dv[n_near:].max()))
        if n == len(ranked):
            break
    # Candidates: counts from which every larger checkpoint meets both.
    ok = []
    for n, e, e_wide in reversed(errs):
        if e > target or e_wide > wide_target:
            break
        ok.append(n)
    for n in reversed(ok):
        kept = ranked[:n]
        if (measure(check_ref, kept, ip, CHECK_GRID)[0] <= target
                and measure(wide_ref, kept, ip, WIDE_GRID * wide_span)[0] <= wide_target):
            return kept
    return ranked


def measure(ref, kept, ip, grid):
    """Max |Δr|/r, |ΔL|, |ΔB| (arcsec) and |ΔR| (au) of `kept` against `ref`."""
    pos = ellxyz(ip, elements(kept, ip, grid))
    dv, dl, db, dr = angular_error(pos, ref)
    return dv.max(), np.abs(dl).max(), np.abs(db).max(), np.abs(dr).max()


def fmt_f64(x):
    s = repr(float(x))
    return s if ("." in s or "e" in s or "inf" in s or "nan" in s) else s + ".0"


def wide_label(ip):
    lo, hi = 2000 - 1000 * WIDE_SPAN[ip], 2000 + 1000 * WIDE_SPAN[ip]
    return f"{lo:+.0f}…{hi:+.0f}".replace("+", "") if lo >= 0 else f"{lo:+.0f}…{hi:+.0f}".replace("-", "−")


def render(ip, kept, full_count, stats, wide):
    name, title = PLANETS[ip]
    # Group by multiplier k (ascending); within a group by variable, power.
    groups = {}
    for iv, it, k, c, sn in kept:
        groups.setdefault(k, []).append((13 * (iv - 1) + it, c, sn))
    args = sorted(groups)
    assert args[-1] < MAX_ARG and all(len(groups[k]) < 65536 for k in args)
    out = [
        f"//! TOP2013 coefficients for {title}.",
        "//!",
        "//! Elliptic variables a, λ, k, h, q, p as Poisson series in T (thousands",
        "//! of Julian years, TDB, from J2000.0), referred to the dynamical equinox",
        "//! and ecliptic of J2000.0, grouped by argument k·μ·T.",
        "//!",
        "//! Generated by `scripts/gen-top2013.py` from the IMCCE file TOP2013.dat",
        "//! (Simon, Francou, Fienga & Manche 2013, A&A 557, A49). Do not edit by",
        "//! hand.",
        "//!",
        f"//! Truncated to {len(kept)} of {full_count} terms ({len(args)} distinct arguments);",
        "//! maximum heliocentric deviation from the full series (|Δr|/r, measured):",
        f"//! 1500–2500 CE {stats[0]:.4f}″ (L {stats[1]:.4f}″, B {stats[2]:.4f}″, R {stats[3]:.1e} au);",
        f"//! {wide_label(ip)} CE {wide[0]:.3f}″ (L {wide[1]:.3f}″, B {wide[2]:.3f}″, R {wide[3]:.1e} au).",
        "",
        "use super::{Term, Theory};",
        "",
        "/// `(k, number of terms)` for each multiplier k of μ.",
        "#[rustfmt::skip]",
        f"static ARGS: [(u32, u16); {len(args)}] = [",
    ]
    for i in range(0, len(args), 8):
        out.append("    " + " ".join(f"({k}, {len(groups[k])})," for k in args[i:i + 8]))
    out += [
        "];",
        "",
        "/// Terms in the order of `ARGS`; `slot` = 13 · variable (a, λ, k, h, q, p) + power.",
        "#[rustfmt::skip]",
        f"static TERMS: [Term; {len(kept)}] = [",
    ]
    for k in args:
        for slot, c, sn in sorted(groups[k]):
            out.append(f"    Term {{ c: {fmt_f64(c)}, s: {fmt_f64(sn)}, slot: {slot} }},")
    out += [
        "];",
        "",
        f"/// TOP2013 series for {title}.",
        "pub(super) static THEORY: Theory = Theory {",
        f"    freq: {fmt_f64(FREQ[ip])},",
        "    args: &ARGS,",
        "    terms: &TERMS,",
        "};",
    ]
    return "\n".join(out) + "\n"


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    series = parse(sys.argv[1])
    check_reference(series, sys.argv[2])
    write = "--write" in sys.argv[3:]
    root = Path(__file__).resolve().parent.parent
    print(f"budgets (″): {TARGET} over |T| ≤ {SPAN} kyr; {WIDE_TARGET} over |T| ≤ {WIDE_SPAN} kyr")
    for ip, (name, title) in PLANETS.items():
        full = planet_terms(series, ip)
        check_ref = ellxyz(ip, elements(full, ip, CHECK_GRID))
        wide_grid = WIDE_GRID * WIDE_SPAN[ip]
        wide_ref = ellxyz(ip, elements(full, ip, wide_grid))
        kept = truncate(full, ip, check_ref, wide_ref)
        stats = measure(check_ref, kept, ip, CHECK_GRID)
        wide = measure(wide_ref, kept, ip, wide_grid)
        nargs = len({t[2] for t in kept})
        print(
            f"{title:8s} {len(kept):5d}/{len(full):6d} terms {nargs:4d} args  "
            f"1500–2500: {stats[0]:.4f}″ (L {stats[1]:.4f} B {stats[2]:.4f} R {stats[3]:.1e})  "
            f"{wide_label(ip)}: {wide[0]:.3f}″ (L {wide[1]:.3f} B {wide[2]:.3f} R {wide[3]:.1e})"
        )
        if write:
            (root / "src" / "top2013" / f"{name}.rs").write_text(
                render(ip, kept, len(full) + 1, stats, wide))


if __name__ == "__main__":
    main()
