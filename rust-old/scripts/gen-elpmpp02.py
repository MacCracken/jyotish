#!/usr/bin/env python3
"""Generate src/elp2000/data.rs from the official ELP/MPP02 series.

ELP/MPP02 (Chapront & Francou 2003, A&A 404, 735) is the semi-analytical
lunar theory of the Paris Observatory. This script

1. parses the six official files ELP_MAIN.S1-3 (main problem, Fourier
   series) and ELP_PERT.S1-3 (perturbations, Poisson series t^0..t^3);
2. applies the corrections to the constants exactly as the reference Fortran
   driver ELPMPP02.for does (subroutines INITIAL and READFILE), for the
   constant set selected by FIT below;
3. checks that its full-series evaluator reproduces the check values printed
   in the explanatory note elpmpp02.pdf (Table 8, ten dates, both fits) and
   refuses to continue otherwise;
4. truncates each coordinate (V, U, r) by amplitude, measuring the maximum
   deviation from the full series over 1500-2500 CE, and emits the kept terms
   as Rust tables.

Every bound printed in the summary (and recorded in the generated file) is
measured against the full series, not estimated.

Data: https://polac.obspm.fr/pub/2_lunar_solutions/2_elpmpp02/
      (SYRTE - Paris Observatory Lunar Analysis Center; formerly
      ftp://cyrano-se.obspm.fr/pub/2_lunar_solutions/2_elpmpp02/)

Usage:
    python3 scripts/gen-elpmpp02.py <dir-with-ELP-files> [--write] [--curve]
                                    [--target ARCSEC] [--cache DIR]

Without --write it only verifies the evaluator and prints term counts and
measured errors. --curve prints the error-vs-terms trade-off for a range of
targets; --target overrides the truncation target (distance: 2 km per
arcsec); --cache stores the grid evaluations (a few minutes of numpy) in DIR
for later runs. Requires numpy.
"""

import math
import sys
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Constant set: 0 = fit to LLR observations, ELP/MPP02(LLR) (the authors'
#               recommended solution and the Fortran default),
#               1 = fit to DE405 + secular corrections, ELP/MPP02(405).
# Measured against JPL DE441 on the IAU 2006 mean ecliptic and equinox of date
# (λ = V + p_A), the LLR set is the closer one: 0.002″ vs 0.036″ rms in
# longitude over 1968-2025, 0.14″ vs 0.16″ rms over 1500-2500 CE.
FIT = 0

# Truncation budget over |t| <= SPAN Julian centuries from J2000 (1500-2500).
SPAN = 5.0
TARGET_ARCSEC = 0.1  # longitude V and latitude U
TARGET_KM = 0.2  # distance r
# Evaluation grid for the truncation error. The Moon's series contain
# periods from ~5 days to millennia, so the error is sampled at many
# irregularly spaced epochs (deterministic, so output is reproducible).
N_GRID = 20000
N_CHECK = 20000

# ---------------------------------------------------------------------------
# Constants of ELPMPP02.for (subroutine INITIAL), transcribed in the same
# order of operations so that the check values are reproduced to the last
# printed digit.
# ---------------------------------------------------------------------------

CPI = 3.141592653589793
RAD = 648000.0 / CPI  # arcseconds per radian
DEG = CPI / 180.0
A405 = 384747.9613701725
AELP = 384747.980674318
SC = 36525.0
ARCSEC = math.pi / (180.0 * 3600.0)


def dms(ideg, imin, sec):
    return (ideg + imin / 60.0 + sec / 3600.0) * DEG


def constants(icor):
    """Return the ELPCST common block of ELPMPP02.for for `icor` (0 LLR, 1 DE405)."""
    bp = [[0.311079095, -0.103837907],
          [-0.4482398e-2, 0.6682870e-3],
          [-0.110248500e-2, -0.129807200e-2],
          [0.1056062e-2, -0.1780280e-3],
          [0.50928e-4, -0.37342e-4]]
    dprec = -0.29965
    am = 0.074801329
    alpha = 0.002571881
    dtasm = (2.0 * alpha) / (3.0 * am)
    xa = (2.0 * alpha) / 3.0
    if icor != 1:
        dw1_0, dw2_0, dw3_0 = -0.10525, 0.16826, -0.10760
        deart_0, dperi, dw1_1 = -0.04012, -0.04854, -0.32311
        dgam, de, deart_1, dep = 0.00069, +0.00005, 0.01442, 0.00226
        dw2_1, dw3_1, dw1_2 = 0.08017, -0.04317, -0.03794
    else:
        dw1_0, dw2_0, dw3_0 = -0.07008, 0.20794, -0.07215
        deart_0, dperi, dw1_1 = -0.00033, -0.00749, -0.35106
        dgam, de, deart_1, dep = 0.00085, -0.00006, 0.00732, 0.00224
        dw2_1, dw3_1, dw1_2 = 0.08017, -0.04317, -0.03743

    w = [[0.0] * 5 for _ in range(3)]
    w[0][0] = dms(218, 18, 59.95571 + dw1_0)
    w[0][1] = (1732559343.73604 + dw1_1) / RAD
    w[0][2] = (-6.8084 + dw1_2) / RAD
    w[0][3] = 0.66040e-2 / RAD
    w[0][4] = -0.31690e-4 / RAD
    w[1][0] = dms(83, 21, 11.67475 + dw2_0)
    w[1][1] = (14643420.3171 + dw2_1) / RAD
    w[1][2] = (-38.2631) / RAD
    w[1][3] = -0.45047e-1 / RAD
    w[1][4] = 0.21301e-3 / RAD
    w[2][0] = dms(125, 2, 40.39816 + dw3_0)
    w[2][1] = (-6967919.5383 + dw3_1) / RAD
    w[2][2] = (6.3590) / RAD
    w[2][3] = 0.76250e-2 / RAD
    w[2][4] = -0.35860e-4 / RAD
    eart = [dms(100, 27, 59.13885 + deart_0), (129597742.29300 + deart_1) / RAD,
            -0.020200 / RAD, 0.90000e-5 / RAD, 0.15000e-6 / RAD]
    peri = [dms(102, 56, 14.45766 + dperi), 1161.24342 / RAD, 0.529265 / RAD,
            -0.11814e-3 / RAD, 0.11379e-4 / RAD]
    if icor == 1:
        w[0][3] = w[0][3] - 0.00018865 / RAD
        w[0][4] = w[0][4] - 0.00001024 / RAD
        w[1][2] = w[1][2] + 0.00470602 / RAD
        w[1][3] = w[1][3] - 0.00025213 / RAD
        w[2][2] = w[2][2] - 0.00261070 / RAD
        w[2][3] = w[2][3] - 0.00010712 / RAD

    x2 = w[1][1] / w[0][1]
    x3 = w[2][1] / w[0][1]
    y2 = am * bp[0][0] + xa * bp[4][0]
    y3 = am * bp[0][1] + xa * bp[4][1]
    d21, d22, d23, d24, d25 = x2 - y2, w[0][1] * bp[1][0], w[0][1] * bp[2][0], \
        w[0][1] * bp[3][0], y2 / am
    d31, d32, d33, d34, d35 = x3 - y3, w[0][1] * bp[1][1], w[0][1] * bp[2][1], \
        w[0][1] * bp[3][1], y3 / am
    cw2_1 = d21 * dw1_1 + d25 * deart_1 + d22 * dgam + d23 * de + d24 * dep
    cw3_1 = d31 * dw1_1 + d35 * deart_1 + d32 * dgam + d33 * de + d34 * dep
    w[1][1] = w[1][1] + cw2_1 / RAD
    w[2][1] = w[2][1] + cw3_1 / RAD

    # Delaunay arguments D, F, l, l'.
    dl = [[0.0] * 5 for _ in range(4)]
    for i in range(5):
        dl[0][i] = w[0][i] - eart[i]
        dl[1][i] = w[0][i] - w[2][i]
        dl[2][i] = w[0][i] - w[1][i]
        dl[3][i] = eart[i] - peri[i]
    dl[0][0] = dl[0][0] + CPI

    # Planetary mean longitudes (VSOP2000), linear only.
    p = [[0.0] * 5 for _ in range(8)]
    p0 = [dms(252, 15, 3.216919), dms(181, 58, 44.758419), dms(100, 27, 59.138850),
          dms(355, 26, 3.642778), dms(34, 21, 5.379392), dms(50, 4, 38.902495),
          dms(314, 3, 4.354234), dms(304, 20, 56.808371)]
    p1 = [538101628.66888, 210664136.45777, 129597742.29300, 68905077.65936,
          10925660.57335, 4399609.33632, 1542482.57845, 786547.89700]
    for i in range(8):
        p[i][0] = p0[i]
        p[i][1] = p1[i] / RAD

    zeta = [w[0][0], w[0][1] + (5029.0966 + dprec) / RAD, w[0][2], w[0][3], w[0][4]]

    delnu = (+0.55604 + dw1_1) / RAD / w[0][1]
    dele = (+0.01789 + de) / RAD
    delg = (-0.08066 + dgam) / RAD
    delnp = (-0.06424 + deart_1) / RAD / w[0][1]
    delep = (-0.12879 + dep) / RAD

    return dict(w=w, eart=eart, peri=peri, zeta=zeta, dl=dl, p=p, delnu=delnu,
                dele=dele, delg=delg, delnp=delnp, delep=delep, dtasm=dtasm, am=am)


# Laskar (1986) P, Q polynomials (ELPMPP02.for, end of INITIAL).
PQ_P = [0.10180391e-04, 0.47020439e-06, -0.5417367e-09, -0.2507948e-11, 0.463486e-14]
PQ_Q = [-0.113469002e-03, 0.12372674e-06, 0.1265417e-08, -0.1371808e-11, -0.320334e-14]

# ---------------------------------------------------------------------------
# Parsing (READFILE)
# ---------------------------------------------------------------------------


def parse_main(path):
    """[(ilu[4], A, B[1..5])] from an ELP_MAIN.Sn file (format 4i3,2x,f13.5,5f12.2)."""
    lines = path.read_text().splitlines()
    n = int(lines[0][25:35])
    out = []
    for line in lines[1:1 + n]:
        ilu = [int(line[3 * i:3 * i + 3]) for i in range(4)]
        a = float(line[14:27])
        b = [float(line[27 + 12 * j:39 + 12 * j]) for j in range(5)]
        out.append((ilu, a, b))
    assert len(out) == n, path
    return out


def parse_pert(path):
    """{power: [(S, C, ifi[13])]} from an ELP_PERT.Sn file (i5,2d20.13,16i3)."""
    lines = path.read_text().splitlines()
    out = {}
    k = 0
    while k < len(lines) and lines[k].strip():
        n, it = int(lines[k][25:35]), int(lines[k][35:45])
        terms = []
        for line in lines[k + 1:k + 1 + n]:
            s = float(line[5:25].replace("D", "E"))
            c = float(line[25:45].replace("D", "E"))
            ifi = [int(line[45 + 3 * i:48 + 3 * i]) for i in range(16)]
            assert ifi[13:] == [0, 0, 0], line
            terms.append((s, c, ifi[:13]))
        out[it] = terms
        k += 1 + n
    return out


class Series:
    """One coordinate's terms in evaluable form.

    Each term: amplitude `amp`, time power `pw`, phase `ph` (radians) and
    integer multipliers `mult[13]` of (D, F, l, l', Me, V, T, Ma, J, S, U, N, ζ),
    so that the term is amp · t^pw · sin(ph + Σ mult_i · arg_i(t)).
    Main-problem terms have pw = 0 and only the four Delaunay multipliers.
    """

    def __init__(self):
        self.amp, self.pw, self.ph, self.mult, self.main = [], [], [], [], []
        # The same terms as S·sin φ + C·cos φ with φ = Σ mult_i · arg_i(t):
        # the form evaluated by the Rust code (no phase constant).
        self.sc = []

    def arrays(self):
        return (np.array(self.amp), np.array(self.pw), np.array(self.ph),
                np.array(self.mult, dtype=np.int64), np.array(self.main))


def build(data_dir, icor):
    """Build the three Series (V, U, r) with the corrections of `icor` applied."""
    c = constants(icor)
    series = []
    for iv in (1, 2, 3):
        s = Series()
        for ilu, a, b in parse_main(data_dir / f"ELP_MAIN.S{iv}"):
            tgv = b[0] + c["dtasm"] * b[4]
            if iv == 3:
                a = a - 2.0 * a * c["delnu"] / 3.0
            cm = a + tgv * (c["delnp"] - c["am"] * c["delnu"]) \
                + b[1] * c["delg"] + b[2] * c["dele"] + b[3] * c["delep"]
            s.amp.append(cm)
            s.pw.append(0)
            s.ph.append(CPI / 2.0 if iv == 3 else 0.0)
            s.mult.append(ilu + [0] * 9)
            s.main.append(True)
            s.sc.append((0.0, cm) if iv == 3 else (cm, 0.0))
        for it, terms in parse_pert(data_dir / f"ELP_PERT.S{iv}").items():
            for sn, cs, ifi in terms:
                pha = math.atan2(cs, sn)
                if pha < 0.0:
                    pha += 2.0 * CPI
                s.amp.append(math.sqrt(cs * cs + sn * sn))
                s.pw.append(it)
                s.ph.append(pha)
                s.mult.append(ifi)
                s.main.append(False)
                s.sc.append((sn, cs))
        series.append(s)
    return c, series


def arg_polys(c):
    """5×13 polynomial coefficients (rad, t in centuries) of the 13 arguments."""
    rows = [c["dl"][i] for i in range(4)] + [c["p"][i] for i in range(8)] + [c["zeta"]]
    return np.array(rows).T  # shape (5, 13)


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------


def fortran_eval(c, series, tj):
    """Full-series (V, U, r) exactly as EVALUATE in ELPMPP02.for (scalar)."""
    t = [1.0, tj / SC]
    t += [t[1] * t[1]]
    t += [t[2] * t[1]]
    t += [t[3] * t[1]]
    polys = arg_polys(c)
    v = []
    for s in series:
        amp, pw, ph, mult, _ = s.arrays()
        f = mult @ polys.T  # (n, 5): fmpb / fper(k) without the phase
        f[:, 0] += ph
        y = f[:, 0] + f[:, 1] * t[1] + f[:, 2] * t[2] + f[:, 3] * t[3] + f[:, 4] * t[4]
        tp = np.array(t)[pw]
        v.append(math.fsum(amp * tp * np.sin(y)))
    w = c["w"][0]
    lon = v[0] / RAD + w[0] + w[1] * t[1] + w[2] * t[2] + w[3] * t[3] + w[4] * t[4]
    return lon, v[1] / RAD, v[2] * A405 / AELP


def to_j2000(lon, lat, r, tj):
    """Rotate (V, U, r) to the inertial mean ecliptic and equinox of J2000."""
    t1 = tj / SC
    # Same expression order as ELPMPP02.for.
    pw = (PQ_P[0] + PQ_P[1] * t1 + PQ_P[2] * t1 ** 2 + PQ_P[3] * t1 ** 3 + PQ_P[4] * t1 ** 4) * t1
    qw = (PQ_Q[0] + PQ_Q[1] * t1 + PQ_Q[2] * t1 ** 2 + PQ_Q[3] * t1 ** 3 + PQ_Q[4] * t1 ** 4) * t1
    cw, sw = r * math.cos(lat), r * math.sin(lat)
    x1, x2, x3 = cw * math.cos(lon), cw * math.sin(lon), sw
    ra = 2.0 * math.sqrt(1 - pw * pw - qw * qw)
    pwqw, pw2, qw2 = 2.0 * pw * qw, 1.0 - 2.0 * pw * pw, 1.0 - 2.0 * qw * qw
    pwra, qwra = pw * ra, qw * ra
    return (pw2 * x1 + pwqw * x2 + pwra * x3,
            pwqw * x1 + qw2 * x2 - qwra * x3,
            -pwra * x1 + qwra * x2 + (pw2 + qw2 - 1) * x3)


# Check values: elpmpp02.pdf Table 8 / ELPMPP02.for test driver
# (JD TDB, X, Y, Z in km, ecliptic and equinox of J2000).
CHECK = {
    0: [(2444239.5, 43890.28240, 381188.72745, -31633.38165),
        (2446239.5, -313664.59645, 212007.26674, 33744.75120),
        (2448239.5, -273220.06067, -296859.76822, -34604.35700),
        (2450239.5, 171613.14280, -318097.33750, 31293.54824),
        (2452239.5, 396530.00635, 47487.92249, -36085.30903)],
    1: [(2500000.5, 274034.59103, 252067.53689, -18998.75519),
        (2300000.5, 353104.31359, -195254.11808, 34943.54592),
        (2100000.5, -19851.27674, -385646.17717, -27597.66134),
        (1900000.5, -370342.79254, -37574.25533, -4527.91840),
        (1700000.5, -164673.04720, 367791.71329, 31603.98027)],
}


def verify(data_dir):
    """Reproduce Table 8 of elpmpp02.pdf; return the max deviation in km."""
    worst = 0.0
    for icor, rows in CHECK.items():
        c, series = build(data_dir, icor)
        for jd, *xyz in rows:
            tj = jd - 2451545.0
            got = to_j2000(*fortran_eval(c, series, tj), tj)
            dev = max(abs(g - e) for g, e in zip(got, xyz))
            worst = max(worst, dev)
            print(f"  icor={icor} JD {jd:9.1f}  X {got[0]:15.5f} Y {got[1]:15.5f} "
                  f"Z {got[2]:15.5f}  max|Δ| {dev * 1e5:.2f}e-5 km")
    return worst


def vec_eval(series_arrays, polys, t):
    """Vectorised evaluation of one coordinate's full series on a time grid
    `t` (centuries). Returns the series sum (arcsec or km) without W1 / scale
    factors."""
    amp, pw, ph, mult, _ = series_arrays
    args = np.stack([sum(polys[k, i] * t ** k for k in range(5)) for i in range(13)])  # (13, G)
    args = np.mod(args, 2.0 * np.pi)
    total = np.zeros_like(t)
    for lo in range(0, len(amp), 2000):
        sl = slice(lo, lo + 2000)
        phi = ph[sl, None] + mult[sl].astype(float) @ args
        total += (amp[sl, None] * t[None, :] ** pw[sl, None] * np.sin(phi)).sum(0)
    return total


def grid(n, span, seed):
    rng = np.random.default_rng(seed)
    return np.sort(rng.uniform(-span, span, n))


def drop_profile(series_arrays, polys, t):
    """Order terms by weighted amplitude A·SPAN^n (ascending) and return
    (order, prof) where prof[k] = max over the grid `t` of |sum of the k+1
    smallest terms|, i.e. the truncation error after dropping them."""
    amp, pw, ph, mult, _ = series_arrays
    weight = np.abs(amp) * SPAN ** pw
    order = np.argsort(weight, kind="stable")
    args = np.mod(np.stack([sum(polys[k, i] * t ** k for k in range(5)) for i in range(13)]),
                  2.0 * np.pi)
    running = np.zeros_like(t)
    prof = np.empty(len(order))
    chunk = 128
    for lo in range(0, len(order), chunk):
        idx = order[lo:lo + chunk]
        phi = ph[idx, None] + mult[idx].astype(float) @ args
        contrib = amp[idx, None] * t[None, :] ** pw[idx, None] * np.sin(phi)
        cum = running[None, :] + np.cumsum(contrib, axis=0)
        prof[lo:lo + len(idx)] = np.max(np.abs(cum), axis=1)
        running = cum[-1]
    return order, prof


def keep_mask(order, prof, target):
    """Terms to keep: drop the smallest terms up to (not including) the first
    one that pushes the measured error above `target`."""
    bad = np.nonzero(prof > target)[0]
    n_drop = bad[0] if len(bad) else len(prof)
    keep = np.ones(len(order), dtype=bool)
    keep[order[:n_drop]] = False
    return keep


NAMES = ["D", "F", "l", "l′", "Me", "V", "T", "Ma", "J", "S", "U", "N", "ζ"]
TEST_JDS = [2444239.5, 2446239.5, 2448239.5, 2450239.5, 2452239.5,  # Table 8 (LLR)
            2451545.0, 2448724.5, 2268923.5, 2634167.5]  # J2000, Meeus 47.a, 1500, 2500


class Table:
    """The kept terms of one coordinate, in the layout of the Rust tables.

    terms[n] = [(pairs, S, C)]: t^n·(S·sin φ + C·cos φ), φ = Σ m_j·arg_j over
    the non-zero (j, m_j) in `pairs`. Main-problem terms go to n = 0 with
    S = A (V, U) or C = A (r) and are merged with a t^0 perturbation of the
    same argument, if any. Within each power the terms are sorted by number
    of factors (so that the evaluation loop is predictable), then by
    decreasing amplitude."""

    def __init__(self, s, keep):
        amp, pw, _, mult, _ = s.arrays()
        merged = {}
        for i in np.nonzero(keep)[0]:
            pairs = tuple((j, int(mult[i][j])) for j in range(13) if mult[i][j] != 0)
            key = (int(pw[i]), pairs or ((0, 0),))  # a constant term: one unit factor
            sn, cs = merged.get(key, (0.0, 0.0))
            merged[key] = (sn + s.sc[i][0], cs + s.sc[i][1])
        self.terms = {n: [] for n in range(4)}
        for (n, pairs), (sn, cs) in merged.items():
            self.terms[n].append((list(pairs), sn, cs))
        for n in range(4):
            self.terms[n].sort(key=lambda x: (len(x[0]), -math.hypot(x[1], x[2])))
        self.count = int(keep.sum())  # official terms kept
        self.entries = sum(len(v) for v in self.terms.values())  # after merging

    def kmax(self):
        k = [0] * 13
        for terms in self.terms.values():
            for pairs, _, _ in terms:
                for j, m in pairs:
                    k[j] = max(k[j], abs(m))
        return k

    def factors(self):
        return max(len(p) for terms in self.terms.values() for p, _, _ in terms)


def horner(c, t):
    return c[0] + t * (c[1] + t * (c[2] + t * (c[3] + t * c[4])))


def rust_eval(c, tables, kmax, t):
    """The truncated series evaluated exactly as src/elp2000/mod.rs does:
    e^{ik·arg} tables by repeated complex multiplication, one product of
    table entries per term. Returns (ΣV″, ΣU″, Σr km)."""
    polys = arg_polys(c)

    def mul(a, b):
        return complex(a.real * b.real - a.imag * b.imag, a.real * b.imag + a.imag * b.real)

    powers = []
    for j in range(13):
        a = horner(polys[:, j], t)
        z = complex(math.cos(a), math.sin(a))
        p = [complex(1.0, 0.0)]
        for _ in range(kmax[j]):
            p.append(mul(p[-1], z))
        powers.append(p)

    def e(j, m):
        return powers[j][m] if m >= 0 else powers[j][-m].conjugate()

    out = []
    for tab in tables:
        per = []
        for n in range(4):
            acc = []
            for pairs, sn, cs in tab.terms[n]:
                z = e(*pairs[0])
                for jm in pairs[1:]:
                    z = mul(z, e(*jm))
                acc.append(sn * z.imag + cs * z.real)
            per.append(math.fsum(acc))
        out.append(per[0] + t * (per[1] + t * (per[2] + t * per[3])))
    return out


def table_grid(tab, polys, t):
    """Vectorised evaluation of a Table on a time grid (same sum as rust_eval)."""
    args = np.stack([horner(polys[:, j], t) for j in range(13)])
    total = np.zeros_like(t)
    for n in range(4):
        terms = tab.terms[n]
        if not terms:
            continue
        m = np.zeros((len(terms), 13))
        for i, (pairs, _, _) in enumerate(terms):
            for j, k in pairs:
                m[i, j] = k
        sn = np.array([x[1] for x in terms])
        cs = np.array([x[2] for x in terms])
        for lo in range(0, len(terms), 2000):
            phi = m[lo:lo + 2000] @ args
            total += t ** n * (sn[lo:lo + 2000, None] * np.sin(phi)
                               + cs[lo:lo + 2000, None] * np.cos(phi)).sum(0)
    return total


def _parallel(fn, jobs):
    """Run fn(*job) for each job, one process per job (the grid evaluations
    of the three coordinates are independent)."""
    import multiprocessing
    with multiprocessing.get_context("fork").Pool(len(jobs)) as pool:
        return pool.starmap(fn, jobs)


def full_sums(c, series, t):
    """Full-series sums (ΣV″, ΣU″, Σr km) on the grid `t`."""
    polys = arg_polys(c)
    return _parallel(vec_eval, [(s.arrays(), polys, t) for s in series])


def measure(c, full, tables, t):
    """max and rms |truncated − full| per coordinate on the grid `t`, where
    `full` holds the full-series sums on that grid."""
    polys = arg_polys(c)
    res = []
    for f, tab in zip(full, tables):
        d = table_grid(tab, polys, t) - f
        res.append((np.max(np.abs(d)), np.sqrt(np.mean(d * d))))
    return res


def fmt_f(x):
    r = repr(float(x))
    return r if ("." in r or "e" in r or "inf" in r or "nan" in r) else r + ".0"


def render(c, tables, kmax, nfac, err_win, err_long, full_counts, vectors, target):
    total = sum(t.count for t in tables)
    fit = "LLR" if FIT != 1 else "405"
    lines = [
        "//! ELP/MPP02 lunar series (Chapront & Francou 2003), truncated.",
        "//!",
        "//! Generated by `scripts/gen-elpmpp02.py` from the official files",
        "//! ELP_MAIN.S1–S3 and ELP_PERT.S1–S3 (SYRTE, Paris Observatory). Do not edit",
        "//! by hand.",
        "//!",
        f"//! Constants: ELP/MPP02({fit}) — the corrections of `icor = {FIT}` in",
        "//! ELPMPP02.for, applied to the main-problem amplitudes and to the",
        "//! polynomials of the arguments.",
        "//!",
        f"//! Truncated to {total} of {sum(full_counts)} terms (V {tables[0].count}/{full_counts[0]},"
        f" U {tables[1].count}/{full_counts[1]}, r {tables[2].count}/{full_counts[2]};",
        f"//! target {target:g}″ / {target * TARGET_KM / TARGET_ARCSEC:g} km), stored as"
        f" {sum(t.entries for t in tables)} entries after merging main-problem",
        "//! and perturbation terms of the same argument.",
        f"//! Maximum (rms) deviation from the full series, measured at {N_CHECK} epochs:",
        f"//! - 1500–2500 CE: V {err_win[0][0]:.3f}″ ({err_win[0][1]:.3f}″),"
        f" U {err_win[1][0]:.3f}″ ({err_win[1][1]:.3f}″), r {err_win[2][0]:.3f} km"
        f" ({err_win[2][1]:.3f} km);",
        f"//! - −1000–5000 CE: V {err_long[0][0]:.3f}″ ({err_long[0][1]:.3f}″),"
        f" U {err_long[1][0]:.3f}″ ({err_long[1][1]:.3f}″), r {err_long[2][0]:.3f} km"
        f" ({err_long[2][1]:.3f} km).",
        "//!",
        "//! Each entry `Term::new(&[(j, m), …], S, C)` is S·sin φ + C·cos φ with",
        "//! φ = Σ m·argⱼ over the arguments D, F, l, l′, Me, V, T, Ma, J, S, U, N, ζ",
        "//! (indices 0–12); main-problem amplitudes are S for V, U and C for r.",
        "",
        "use super::Term;",
        "",
        "/// Polynomial coefficients (radians; t in Julian centuries TDB from J2000.0)",
        "/// of the arguments D, F, l, l′ (Delaunay), Me, V, T, Ma, J, S, U, N",
        "/// (planetary mean longitudes, VSOP2000) and ζ (W1 + precession), with the",
        "/// fitted corrections applied.",
        "#[rustfmt::skip]",
        "pub(super) const ARG_POLY: [[f64; 5]; 13] = [",
    ]
    polys = arg_polys(c)
    for j in range(13):
        lines.append(f"    [{', '.join(fmt_f(x) for x in polys[:, j])}], // {NAMES[j]}")
    lines += [
        "];",
        "",
        "/// W1, the Moon's mean longitude on the inertial mean ecliptic of date from",
        "/// the departure point γ′2000 (radians; t in Julian centuries TDB).",
        "#[rustfmt::skip]",
        f"pub(super) const W1_POLY: [f64; 5] = [{', '.join(fmt_f(x) for x in c['w'][0])}];",
        "",
        "/// Largest |multiplier| of each argument in the kept terms.",
        f"pub(super) const KMAX: [usize; 13] = [{', '.join(str(k) for k in kmax)}];",
        "",
        "/// Largest number of factors (non-zero multipliers) of a term.",
        f"pub(super) const MAX_FACTORS: usize = {nfac};",
        "",
    ]
    for name, tab, what, unit in (("V", tables[0], "longitude V", "arcsec"),
                                  ("U", tables[1], "latitude U", "arcsec"),
                                  ("R", tables[2], "distance r", "km")):
        for n in range(4):
            lines += [f"/// {what}, coefficients of t^{n} ({unit}).", "#[rustfmt::skip]",
                      f"const {name}{n}: &[Term] = &["]
            for pairs, sn, cs in tab.terms[n]:
                k = ", ".join(f"({j}, {m})" for j, m in pairs)
                lines.append(f"    Term::new(&[{k}], {fmt_f(sn)}, {fmt_f(cs)}),")
            lines += ["];", ""]
        lines += [f"/// The {what} series, by power of t.",
                  f"pub(super) const {name}: [&[Term]; 4] = [{name}0, {name}1, {name}2, {name}3];",
                  ""]
    lines += [
        "/// Test vectors: (JD TDB, ΣV″, ΣU″, Σr km) of exactly these truncated",
        "/// tables, evaluated by the generator (before W1 and the a0 scale).",
        "#[cfg(test)]",
        "#[rustfmt::skip]",
        "pub(super) const TRUNCATED_VECTORS: &[(f64, f64, f64, f64)] = &[",
    ]
    for jd, v in vectors:
        lines.append(f"    ({fmt_f(jd)}, {fmt_f(v[0])}, {fmt_f(v[1])}, {fmt_f(v[2])}),")
    lines += ["];", ""]
    return "\n".join(lines)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    data = Path(sys.argv[1])
    opts = sys.argv[2:]
    write = "--write" in opts
    target = TARGET_ARCSEC
    if "--target" in opts:
        target = float(opts[opts.index("--target") + 1])
    print("verifying the full-series evaluator against elpmpp02.pdf Table 8")
    worst = verify(data)
    # Table 8 prints 1e-5 km; one date (JD 1900000.5, t = -15.5 cy) differs
    # by one unit in the last digit, the double-precision rounding level of
    # the ~1.3e5 rad mean-longitude argument at that epoch.
    if worst > 1.0e-5:
        sys.exit(f"check values not reproduced (max deviation {worst} km)")
    print(f"  all 10 check values reproduced (max |Δ| {worst * 1e5:.2f}e-5 km)")

    c, series = build(data, FIT)
    polys = arg_polys(c)
    tg = grid(N_GRID, SPAN, 1)
    t_win = grid(N_CHECK, SPAN, 2)
    t_long = grid(N_CHECK, 30.0, 3)
    cache = None
    if "--cache" in opts:  # reuse the expensive grid evaluations between runs
        cache = Path(opts[opts.index("--cache") + 1]) / f"elpmpp02-{FIT}-{N_GRID}-{N_CHECK}.npz"
    if cache is not None and cache.exists():
        z = np.load(cache)
        profiles = [(z[f"o{i}"], z[f"p{i}"]) for i in range(3)]
        full_win = [z[f"w{i}"] for i in range(3)]
        full_long = [z[f"l{i}"] for i in range(3)]
    else:
        profiles = _parallel(drop_profile, [(s.arrays(), polys, tg) for s in series])
        full_win = full_sums(c, series, t_win)
        full_long = full_sums(c, series, t_long)
        if cache is not None:
            np.savez(cache, **{f"o{i}": profiles[i][0] for i in range(3)},
                     **{f"p{i}": profiles[i][1] for i in range(3)},
                     **{f"w{i}": full_win[i] for i in range(3)},
                     **{f"l{i}": full_long[i] for i in range(3)})
    full_counts = [len(s.amp) for s in series]
    targets = [target, target, TARGET_KM * target / TARGET_ARCSEC]

    if "--curve" in opts:
        print("target″  V     U     r     total  max ΔV″  max ΔU″  max Δr km (1500–2500)")
        for tgt in (1.0, 0.5, 0.3, 0.2, 0.15, 0.1, 0.07, 0.05, 0.03):
            tabs = [Table(s, keep_mask(o, p, tgt * k)) for s, (o, p), k in
                    zip(series, profiles, (1.0, 1.0, TARGET_KM / TARGET_ARCSEC))]
            e = measure(c, full_win, tabs, t_win)
            print(f"{tgt:6.2f} {tabs[0].count:5d} {tabs[1].count:5d} {tabs[2].count:5d} "
                  f"{sum(t.count for t in tabs):6d}  {e[0][0]:.3f}    {e[1][0]:.3f}    {e[2][0]:.3f}")

    tables = [Table(s, keep_mask(o, p, tgt)) for s, (o, p), tgt in
              zip(series, profiles, targets)]
    kmax = [max(k) for k in zip(*(t.kmax() for t in tables))]
    nfac = max(t.factors() for t in tables)
    err_win = measure(c, full_win, tables, t_win)
    err_long = measure(c, full_long, tables, t_long)
    vectors = [(jd, rust_eval(c, tables, kmax, (jd - 2451545.0) / SC)) for jd in TEST_JDS]

    total = sum(t.count for t in tables)
    print(f"ELP/MPP02({'LLR' if FIT != 1 else '405'}) truncated to {total} of "
          f"{sum(full_counts)} terms (target {target:g}″ / {targets[2]:g} km), "
          f"{sum(t.entries for t in tables)} entries")
    for name, tab, ew, el, unit in zip("VUr", tables, err_win, err_long, ("″", "″", " km")):
        print(f"  {name}: {tab.count:5d} terms ({tab.entries} entries; t^0..t^3 "
              f"{'/'.join(str(len(tab.terms[n])) for n in range(4))})  "
              f"1500–2500 max {ew[0]:.3f}{unit} rms {ew[1]:.3f}{unit}   "
              f"−1000–5000 max {el[0]:.3f}{unit} rms {el[1]:.3f}{unit}")
    print(f"  KMAX {kmax}  factors/term {nfac}")
    if write:
        root = Path(__file__).resolve().parent.parent
        out = root / "src" / "elp2000" / "data.rs"
        out.write_text(render(c, tables, kmax, nfac, err_win, err_long, full_counts, vectors,
                              target))
        print(f"wrote {out}")


if __name__ == "__main__":
    main()
