"""Probe P7: every accuracy jyotish 1.1.0 documents, against JPL's DE441 and DE440, NASA's eclipses and ERFA (port plan §6).

    python3 -I -B scripts/probes/p7_accuracy.py .

- apparent places of ten bodies on 920 dates of 1950–2050 (the Moon on 3,638), where 1.1.0 looked at 40, on Horizons' own ecliptic and with that
  convention taken out;
- the kernel reader's claim, with DE440 itself;
- event times of 2024–2026: stations, seasons, phases, elongations; rising and setting of the Sun and the Moon over 30 days at three latitudes;
- 452 solar and 457 lunar eclipses of 1901–2100;
- nutation, frames, sidereal time and TDB − TT against ERFA; the Meeus forms against DE441.
It exits 1 if a claim fails that holds today, and names the claims that fail in 1.1.0: each is a row for the maintainer.

The models here are 1.1.0's formulas in Python binary64 as its text writes them, with its own tables: a measurement, not the bits gate. Run
where published.py --fetch has been; it builds ERFA and the series evaluator with gcc.
"""
import concurrent.futures
import ctypes as C
import functools
import html
import math
import re
import struct
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
sys.path.insert(0, str(ROOT / "scripts" / "oracle"))
import erfa_ref as E  # noqa: E402
import published as P  # noqa: E402
import rustsrc as R  # noqa: E402
import theories as T  # noqa: E402

DEG, AS = math.pi / 180, math.pi / 648000
AU, C_AUD = 149597870.7, 173.14463272
SRS = 1.97412574336e-8
P06 = {k: [float(x) for x in v] for k, v in P.erfa_p06e().items()}
OUTER = ("jupiter", "saturn", "uranus", "neptune", "pluto")
cent = lambda jd: (jd - 2451545.0) / 36525.0  # noqa: E731
wrap = lambda x: (x + 180.0) % 360.0 - 180.0  # noqa: E731


def poly(c, t):
    out = 0.0
    for x in reversed(c):
        out = out * t + x
    return out


# ── 1.1.0's series ──────────────────────────────────────────────────────────────────────────────────────────────────

class Linear:
    """theories.linear with its arrays kept."""

    def __init__(self, terms, slots):
        slot, power, f, c, s = (list(x) for x in zip(*terms))
        self.n, self.slots = len(terms), slots
        self.cols = [(C.c_double * self.n)(*c), (C.c_double * self.n)(*s), (C.c_double * self.n)(*f), (C.c_int * self.n)(*power), (C.c_int * self.n)(*slot)]

    def part(self, t):
        m = len(t)
        out = (C.c_double * (self.slots * m))()
        T.evaluator().sum_linear(self.n, *self.cols, m, (C.c_double * m)(*t), out)
        return [out[k * m:(k + 1) * m] for k in range(self.slots)]

    def __call__(self, t):
        if len(t) < 64:
            return self.part(t)
        with concurrent.futures.ThreadPoolExecutor(T.WORKERS) as pool:
            parts = list(pool.map(self.part, T._split(t)))
        return [[x for p in parts for x in p[k]] for k in range(self.slots)]


@functools.cache
def vsop(name):
    file = f"vsop87/{name}.rs"
    return Linear([("LBR".index(n[0]), int(n[1]), c, a * math.cos(b), -a * math.sin(b)) for n, *_ in R.tables(file) if not n.endswith("_SERIES")
                   for a, b, c in R.table(file, n)], 3)


@functools.cache
def top(name):
    p = {v: k for k, v in T.TOP.items()}[name]
    return Linear(T.top_terms(T.top_kept(p)), 6), float(T.top2013_freq()[p])


@functools.cache
def elp():
    rows = {c: [(n, tuple(dict(map(tuple, k)).get(j, 0) for j in range(13)), s, co) for n in range(4) for k, s, co in R.table("elp2000/data.rs", f"{c}{n}")] for c in "VUR"}
    return rows, R.table("elp2000/data.rs", "ARG_POLY"), R.table("elp2000/data.rs", "W1_POLY")


@functools.cache
def nut_terms():
    return R.table("nutation.rs", "IAU2000B_TERMS"), [[float(x) for x in P.erfa_arguments()[f"b_{k}"]] for k in ("el", "elp", "f", "d", "om")]


@functools.lru_cache(200000)
def nutation(jd):
    """(Δψ, Δε) in arcseconds, IAU 2000B as 1.1.0 sums it."""
    t = cent(jd)
    rows, args = nut_terms()
    a = [((c[0] + c[1] * t) % 1296000.0) * AS for c in args]
    psi, eps = [], []
    for r in rows:
        x = sum(n * y for n, y in zip(r[:5], a))
        s, c = math.sin(x), math.cos(x)
        psi.append((r[5] + r[6] * t) * s + r[7] * c)
        eps.append((r[8] + r[9] * t) * c + r[10] * s)
    return math.fsum(psi) * 1e-7 - 0.135e-3, math.fsum(eps) * 1e-7 + 0.388e-3


# ── rotations ───────────────────────────────────────────────────────────────────────────────────────────────────────

def r1(a): c, s = math.cos(a), math.sin(a); return [[1, 0, 0], [0, c, s], [0, -s, c]]
def r2(a): c, s = math.cos(a), math.sin(a); return [[c, 0, -s], [0, 1, 0], [s, 0, c]]
def r3(a): c, s = math.cos(a), math.sin(a); return [[c, s, 0], [-s, c, 0], [0, 0, 1]]
def mm(a, b): return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
def mv(m, v): return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]
def tr(m): return [list(r) for r in zip(*m)]
def car(lon, lat, r=1.0): return [r * math.cos(lat * DEG) * math.cos(lon * DEG), r * math.cos(lat * DEG) * math.sin(lon * DEG), r * math.sin(lat * DEG)]
def sph(v): return math.atan2(v[1], v[0]) / DEG % 360.0, math.atan2(v[2], math.hypot(v[0], v[1])) / DEG, math.sqrt(sum(x * x for x in v))


OBL = [float(x) for x in P.erfa_obl06()]
BIAS = mm(mm(r1(0.0068192 * AS), r2(-0.041775 * AS * math.sin(84381.448 * AS))), r3(-0.0146 * AS))
TOP_ICRS = (lambda e, f: [[math.cos(f), -math.sin(f) * math.cos(e), math.sin(f) * math.sin(e)], [math.sin(f), math.cos(f) * math.cos(e), -math.cos(f) * math.sin(e)],
                          [0.0, math.sin(e), math.cos(e)]])((23 + 26 / 60 + 21.41136 / 3600) * DEG, -0.05188 * AS)
TOP_J2000 = mm(mm(r1(OBL[0] * AS), BIAS), TOP_ICRS)


@functools.lru_cache(100000)
def icrs_to_ecl(jd):
    """1.1.0's matrix: ICRS to the mean ecliptic and equinox of date."""
    t = cent(jd)
    z, ze, th = poly(P06["zeta"], t), poly(P06["z"], t), poly(P06["theta"], t) * t
    return mm(r1(poly(OBL, t) * AS), mm(mm(mm(r3(-ze * AS), r2(th * AS)), r3(-z * AS)), BIAS))


def to_iau2006(lon, lat, jd):
    """1.1.0's vsop87d_to_iau2006."""
    t = cent(jd)
    lp = (lon - 1.397 * t - 0.00031 * t * t) * DEG
    lon2 = lon + (-0.09033 + 0.03916 * (math.cos(lp) + math.sin(lp)) * math.tan(lat * DEG)) / 3600
    return (lon2 - ((-0.00008564 * t + 0.0056952) * t + 0.300405) * t / 3600) % 360, lat + 0.03916 * (math.cos(lp) - math.sin(lp)) / 3600


def precess(lon, lat, t):
    """1.1.0's precess_ecliptic_from_j2000."""
    eta, pi, p = poly(P06["pia"], t) * t * AS, poly(P06["bpia"], t) / 3600, poly(P06["pa"], t) * t / 3600
    d, b = pi * DEG - lon * DEG, lat * DEG
    a = math.cos(eta) * math.cos(b) * math.sin(d) - math.sin(eta) * math.sin(b)
    return ((p + pi - math.atan2(a, math.cos(b) * math.cos(d)) / DEG) % 360,
            math.asin(math.cos(eta) * math.sin(b) + math.sin(eta) * math.cos(b) * math.sin(d)) / DEG)


def helio(name, jds):
    if name in OUTER:
        f, n = top(name)
        t = [(jd - 2451545.0) / 365250.0 for jd in jds]
        el = f(t)
        out = []
        for j, x in enumerate(t):
            e = [r[j] for r in el]
            e[1] = (e[1] + n * x) % (2 * math.pi)
            lon, lat, r = sph(mv(TOP_J2000, T.ellxyz(*e)))
            out.append((*precess(lon, lat, 10 * x), r))
        return out
    l, b, r = vsop(name)([(jd - 2451545.0) / 365250.0 for jd in jds])
    return [(*to_iau2006(x / DEG % 360, y / DEG, jd), z) for x, y, z, jd in zip(l, b, r, jds)]


def moon_geometric(jds):
    """(λ, β, km) on the mean ecliptic of date."""
    rows, args, w1 = elp()
    t = [cent(jd) for jd in jds]
    v, u, r = (T.elp_sums(rows[k], args, t) for k in "VUR")
    return [((a / 3600 + poly(w1, x) / DEG + poly(P06["pa"], x) * x / 3600) % 360, b / 3600, c * 384747.9613701725 / 384747.980674318) for a, b, c, x in zip(v, u, r, t)]


def apparent(name, jds, nut=True):
    """1.1.0's apparent (λ, β, au) of a body at each date (TT)."""
    if name == "moon":
        tau0 = 384400.0 / 299792.458 / 86400.0
        out = [(lon + 13.176358 * (tau0 - d / AU / C_AUD), lat, d / AU) for lon, lat, d in moon_geometric([jd - tau0 for jd in jds])]
    else:
        earth = helio("earth", jds)
        if name == "sun":
            out = [(lon + 180.0 - 20.4898 / (3600.0 * r), -lat, r) for lon, lat, r in earth]
        else:
            es, tau = [car(*e) for e in earth], [0.0] * len(jds)
            for _ in range(3):
                h = helio(name, [jd - x for jd, x in zip(jds, tau)])
                rho = [[a - b for a, b in zip(car(*p), e)] for p, e in zip(h, es)]
                tau = [math.sqrt(sum(x * x for x in v)) / C_AUD for v in rho]
            out = []
            for v, e, (elon, _, er) in zip(rho, es, earth):
                unit = lambda w: [x / math.sqrt(sum(y * y for y in w)) for x in w]  # noqa: E731
                p = deflect(unit(v), unit([a + b for a, b in zip(v, e)]), unit(e), er)
                lon, lat, _ = sph(p)
                s, w = (elon + 180.0 - lon) * DEG, (102.93735 - lon) * DEG
                out.append((lon + 20.49552 / 3600 * (-math.cos(s) + 0.016708634 * math.cos(w)) / math.cos(lat * DEG),
                            lat - 20.49552 / 3600 * math.sin(lat * DEG) * (math.sin(s) - 0.016708634 * math.sin(w)), math.sqrt(sum(x * x for x in v))))
    return [((lon + (nutation(jd)[0] / 3600 if nut else 0.0)) % 360, lat, d) for (lon, lat, d), jd in zip(out, jds)]


def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def dot(a, b): return sum(x * y for x, y in zip(a, b))


def deflect(p, q, e, em):
    w = SRS / em / max(dot(q, [a + b for a, b in zip(q, e)]), 1e-6 / max(em * em, 1.0))
    return [a + w * b for a, b in zip(p, cross(p, cross(e, q)))]


# ── JPL ─────────────────────────────────────────────────────────────────────────────────────────────────────────────

@functools.cache
def horizons(name):
    """[(JD, range au, λ, β)], or of an altitude table [(JD, azimuth, altitude)]."""
    t = P.text(f"horizons_{name}.txt")
    rows = [[c.strip() for c in r.split(",")] for r in t[t.index("$$SOE") + 5:t.index("$$EOE")].strip().splitlines()]
    if "_el" in name:                                          # date, Sun and Moon flags, azimuth, altitude
        return [(float(r[0]), float(r[3]), float(r[4])) for r in rows]
    return [(float(r[0]), float(r[3]), float(r[5]), float(r[6])) for r in rows]


class Kernel:
    """DE440's SPK file: types 2 alone, the J2000 frame, every body chained to the barycentre."""

    def __init__(self, path):
        self.f = open(path, "rb")
        head = self.f.read(1024)
        assert head[:8] == b"DAF/SPK " and head[88:96] == b"LTL-IEEE"
        self.seg, rec = {}, struct.unpack_from("<i", head, 76)[0]
        while rec:
            self.f.seek(1024 * (rec - 1))
            b = self.f.read(1024)
            nxt, _, n = struct.unpack_from("<3d", b)
            for k in range(int(n)):
                _, _, target, center, frame, kind, start, end = struct.unpack_from("<2d6i", b, 24 + 40 * k)
                assert frame == 1 and kind == 2
                self.f.seek(8 * (end - 4))
                self.seg[target] = center, start, *struct.unpack("<4d", self.f.read(32))
            rec = int(nxt)

    def state(self, body, et):
        """(km, km/s) from the barycentre."""
        pos, vel = [0.0] * 3, [0.0] * 3
        while body:
            body, start, init, length, size, n = self.seg[body]
            k = min(int((et - init) / length), int(n) - 1)
            self.f.seek(8 * (start - 1 + k * int(size)))
            w = struct.unpack(f"<{int(size)}d", self.f.read(8 * int(size)))
            x, m = (et - w[0]) / w[1], (int(size) - 2) // 3
            t, d = [1.0, x], [0.0, 1.0]
            for _ in range(m - 2):
                t.append(2 * x * t[-1] - t[-2])
                d.append(2 * t[-2] + 2 * x * d[-1] - d[-2])
            for i in range(3):
                c = w[2 + i * m:2 + (i + 1) * m]
                pos[i] += math.fsum(a * b for a, b in zip(c, t))
                vel[i] += math.fsum(a * b for a, b in zip(c, d)) / w[1]
        return pos, vel


def kernel_apparent(k, body, jd):
    """1.1.0's SpkFile::apparent_position up to the direction in the ICRS."""
    g = (357.53 + 0.98560028 * (jd - 2451545.0)) * DEG
    et = (jd - 2451545.0) * 86400 + 0.001657 * math.sin(g) + 0.000014 * math.sin(2 * g)
    (e, ev), (s, _), tau = k.state(399, et), k.state(10, et), 0.0
    for _ in range(5):
        b = k.state(body, et - tau)[0]
        rho = [x - y for x, y in zip(b, e)]
        tau = math.sqrt(dot(rho, rho)) / 299792.458
    unit = lambda w: [x / math.sqrt(dot(w, w)) for x in w]  # noqa: E731
    se = [x - y for x, y in zip(e, s)]
    em, p = math.sqrt(dot(se, se)) / AU, unit(rho)
    if body != 10:
        p = deflect(p, unit([x - y for x, y in zip(b, s)]), unit(se), em)
    beta = [x / 299792.458 for x in ev]
    pd, b1 = dot(p, beta), math.sqrt(1 - dot(beta, beta))
    return unit([x * b1 + (1 + pd / (1 + b1)) * y + SRS / em * (y - pd * x) for x, y in zip(p, beta)])


# ── the report ──────────────────────────────────────────────────────────────────────────────────────────────────────

FAILED, KNOWN = [], []


def claim(what, got, limit, known=None):
    """One documented accuracy. `known` names the row of a claim that fails in 1.1.0."""
    ok = got <= limit
    if not ok:
        (KNOWN if known else FAILED).append(f"{what}: {got:.4g} past {limit:g}" + (f" ({known})" if known else ""))
    return "holds" if ok else "FAILS" + (f", {known}" if known else "")


def spread(d):
    return math.sqrt(sum(x * x for x in d) / len(d)), max(map(abs, d))


DOC = {"sun": (0.040, 0.15), "moon": (0.039, 0.075), "mercury": (0.044, 0.19), "venus": (0.071, 0.44), "mars": (0.053, 0.23), "jupiter": (0.042, 0.09),
       "saturn": (0.044, 0.09), "uranus": (0.108, 0.28), "neptune": (0.048, 0.10), "pluto": (None, 1.0)}


KERNEL = {"sun": 10, "moon": 301, "mercury": 199, "venus": 299, "mars": 4, "jupiter": 5, "saturn": 6, "uranus": 7, "neptune": 8, "pluto": 9}
FIRST, LAST = 2440000.5, 2460422.5                             # 1968-05-24 to 2024-04-22, the span of 1.1.0's 40 dates


@functools.cache
def de440():
    return Kernel(P.DOWNLOADS / "de440s.bsp")


@functools.lru_cache(None)
def direction(body, jd):
    """DE440's apparent direction in the ICRS, by 1.1.0's kernel formulas."""
    return tuple(kernel_apparent(de440(), body, jd))


@functools.cache
def behind_the_sun(name):
    """The dates of a table when the planet is within 0.3° of the Sun's centre, where the deflection formula says nothing and Horizons goes another way."""
    sun = {r[0]: car(*r[2:]) for r in horizons("sun")}
    return {jd for jd, _, lon, lat in horizons(name) if jd in sun and name not in ("sun", "moon") and math.dist(sun[jd], car(lon, lat)) < 0.3 * DEG}


def places():
    """Each place twice: against Horizons, as 1.1.0 measured it, its ecliptic being another; and against DE440 on 1.1.0's own ecliptic."""
    print("Apparent places, arcsec, rms / max of Δλ·cos β and Δβ")
    print("                  against Horizons, 1968–2024     1950–2050        against DE440 on one ecliptic, 1950–2050   documented")
    for name, (rms0, max0) in DOC.items():
        rows = [r for r in horizons(name) if (name != "pluto" or 2448622.5 <= r[0] <= 2461406.5) and r[0] not in behind_the_sun(name)]
        got = apparent(name, [r[0] for r in rows])
        span, raw, pure = [], [], []
        for (jd, _, lon, lat), (a, b, _) in zip(rows, got):
            d = [wrap(a - lon) * math.cos(lat * DEG) * 3600, (b - lat) * 3600]
            raw += d
            span += d if FIRST <= jd <= LAST else []
            x, y, _ = sph(mv(icrs_to_ecl(jd), direction(KERNEL[name], jd)))
            pure += [wrap(a - nutation(jd)[0] / 3600 - x) * math.cos(y * DEG) * 3600, (b - y) * 3600]
        (r, m), (r1_, m1), (r2_, m2) = spread(span), spread(raw), spread(pure)
        doc = f"{rms0} / {max0}" if rms0 else f"< {max0}"
        if rms0:
            verdict = claim(f"{name}, rms over 1968–2024", r, rms0 * 1.1, "V2") + " rms, " + claim(f"{name}, max over 1968–2024", m, max0 * 1.1, "V2") + " max"
        else:
            verdict = claim(f"{name}, max over 1992–2026", m1, max0, "V2")
        print(f"  {name:8} {len(span) // 2:5} dates  {r:.3f} / {m:.3f}   {len(rows):5} dates  {r1_:.3f} / {m1:.3f}        {r2_:.3f} / {m2:.3f}        {doc}: {verdict}")


def small_rotation(pairs):
    """The rotation vector w with b = a + w × a over pairs of unit vectors, by least squares."""
    n, r = [[0.0] * 3 for _ in range(3)], [0.0] * 3
    for a, b in pairs:
        for i in range(3):
            for j in range(3):
                n[i][j] += (1.0 if i == j else 0.0) - a[i] * a[j]
        c = cross(a, [y - x for x, y in zip(a, b)])
        r = [x + y for x, y in zip(r, c)]
    det = dot(n[0], cross(n[1], n[2]))
    return [dot(r, cross(n[(i + 1) % 3], n[(i + 2) % 3])) / det for i in range(3)]


def kernel():
    """Horizons' frame at a date is one rotation for every body, whatever its convention: it is fitted out, and what is left is the reader's."""
    print("The kernel reader: DE440 by 1.1.0's formulas against Horizons (DE441), mas")
    names = ("sun", "mercury", "venus", "mars")
    tables = {n: {r[0]: r for r in horizons(n)} for n in names}
    left, every = [], []
    for jd in list(tables["sun"])[::2]:
        pairs = []
        for n in names:
            if jd in behind_the_sun(n):
                continue
            p = mv(mm(r3(-nutation(jd)[0] * AS), icrs_to_ecl(jd)), direction(KERNEL[n], jd))
            pairs.append((p, car(*tables[n][jd][2:])))
        w = small_rotation(pairs)
        left += [math.dist(b, [x + y for x, y in zip(a, cross(w, a))]) / AS * 1000 for a, b in pairs]
        if FIRST <= jd <= LAST:
            every += pairs
    w = small_rotation(every)
    fixed = [math.dist(b, [x + y for x, y in zip(a, cross(w, a))]) / AS * 1000 for a, b in every]
    print(f"  with each date's frame fitted out: {spread(left)[0]:.2f} rms, {spread(left)[1]:.2f} max over {len(left)} places of 1950–2050")
    print(f"  with one rotation for 1968–2024, {', '.join(f'{x / AS * 1000:+.1f}' for x in w)} mas about x, y, z: {spread(fixed)[0]:.2f} rms, {spread(fixed)[1]:.2f} max")
    print(f"  documented: < 2 mas, 0.66 rms, once a fixed rotation of ~50 mas is accounted for: {claim('the kernel reader, rms mas', spread(fixed)[0], 2.0)}")
    print(f"  left out: {sum(len(behind_the_sun(n)) for n in names)} places within 0.3° of the Sun")


class Curve:
    """A body's λ and β from its six-hourly table, by the polynomial through the eight nearest dates; λ runs on."""

    def __init__(self, name):
        rows = horizons(f"{name}_6h")
        self.t, self.lon, self.lat, self.r = [r[0] for r in rows], [rows[0][2]], [r[3] for r in rows], [r[1] for r in rows]
        for r in rows[1:]:
            self.lon.append(self.lon[-1] + wrap(r[2] - self.lon[-1]))

    def at(self, t, ys=None):
        ys = self.lon if ys is None else ys
        i = max(0, min(len(self.t) - 8, int((t - self.t[0]) * 4) - 3))
        x = (t - self.t[0]) * 4 - i
        out = 0.0
        for a in range(8):
            w = 1.0
            for b in range(8):
                if b != a:
                    w *= (x - b) / (a - b)
            out += w * ys[i + a]
        return out

    def rate(self, t, h=0.02):
        return (8 * (self.at(t + h) - self.at(t - h)) - (self.at(t + 2 * h) - self.at(t - 2 * h))) / (12 * h)


def roots(f, t0, t1, step, tol=1e-7):
    out, a, fa = [], t0, f(t0)
    while a + step <= t1:
        b = a + step
        fb = f(b)
        if (fa < 0) != (fb < 0) and abs(fa - fb) < 180:
            lo, hi, flo = a, b, fa
            while hi - lo > tol:
                m = (lo + hi) / 2
                fm = f(m)
                if (fm < 0) == (flo < 0):
                    lo, flo = m, fm
                else:
                    hi = m
            out.append((lo + hi) / 2)
        a, fa = b, fb
    return out


def events():
    t0, t1 = 2460320.5, 2461396.5
    print("Stations of 2024–2026 on DE441's longitudes: 1.1.0's definition (no motion between a day before and a day after) minus the station, minutes")
    for name in ("mercury", "venus", "mars", "jupiter", "saturn"):
        c = Curve(name)
        true = roots(c.rate, t0, t1, 2.0)
        old = [min(roots(lambda t: c.at(t + 1) - c.at(t - 1), s - 3, s + 3, 1.0), key=lambda x: abs(x - s)) for s in true]      # noqa: B023
        app = lambda t: apparent(name, [t - 0.05, t + 0.05])  # noqa: E731, B023
        new = [min(roots(lambda t: (lambda a: wrap(a[1][0] - a[0][0]))(app(t)), s - 0.6, s + 0.6, 0.4, 1e-5), key=lambda x: abs(x - s), default=math.nan) for s in true]   # noqa: B023
        d, e = [(a - b) * 1440 for a, b in zip(old, true)], [(a - b) * 1440 for a, b in zip(new, true)]
        print(f"  {name:8} {len(true):2} stations: worst {max(map(abs, d)):6.2f}, mean {sum(map(abs, d)) / len(d):6.2f}; with the rate itself, on 1.1.0's own series: worst {max(map(abs, e)):.2f}")
        claim(f"{name}'s stations, minutes (documented tolerance 0.1 s)", max(map(abs, d)), 0.1 / 60, "S1")
    sun, moon = Curve("sun"), Curve("moon")
    ours = lambda n, t: apparent(n, [t])[0][0]  # noqa: E731
    d = []
    for q in range(4):
        for s in roots(lambda t: wrap(sun.at(t) - 90 * q), t0, t1, 5.0):                                                        # noqa: B023
            d.append((roots(lambda t: wrap(ours("sun", t) - 90 * q), s - 0.02, s + 0.02, 0.02, 1e-6)[0] - s) * 86400)           # noqa: B023
    print(f"Equinoxes and solstices: {len(d)}, off by at most {max(map(abs, d)):.1f} s; documented: well under a minute: {claim('seasons, s', max(map(abs, d)), 60)}")
    d = []
    for q in range(4):
        for s in roots(lambda t: wrap(moon.at(t) - sun.at(t) - 90 * q), t0, t1, 2.0):                                           # noqa: B023
            d.append((roots(lambda t: wrap(ours("moon", t) - ours("sun", t) - 90 * q), s - 0.01, s + 0.01, 0.01, 1e-6)[0] - s) * 86400)   # noqa: B023
    print(f"Lunar phases: {len(d)}, off by at most {max(map(abs, d)):.2f} s")
    for name in ("mercury", "venus"):
        c = Curve(name)

        def sep(t, a=None, b=None):
            (l1, b1), (l2, b2) = a or (c.at(t), c.at(t, c.lat)), b or (sun.at(t), sun.at(t, sun.lat))                            # noqa: B023
            u, v = car(l1, b1), car(l2, b2)
            return math.atan2(math.sqrt(dot(cross(u, v), cross(u, v))), dot(u, v)) / DEG

        def mine(t):
            return sep(t, apparent(name, [t])[0][:2], apparent("sun", [t])[0][:2])                                               # noqa: B023
        slope = lambda f, h: lambda t: f(t + h) - f(t - h)  # noqa: E731
        tops = [s for s in roots(slope(sep, 0.05), t0, t1, 2.0) if sep(s) > 15]
        d = [(min(roots(slope(mine, 0.05), s - 0.4, s + 0.4, 0.2, 1e-4), key=lambda x: abs(x - s)) - s) * 1440 for s in tops]          # noqa: B023
        print(f"Greatest elongations of {name}: {len(d)}, off by at most {max(map(abs, d)):.1f} min")


def rising():
    """1.1.0's three-day interpolation, and the place at the moment, against DE441's altitudes."""
    print("Rising and setting, 30 days from 2025-01-01 at 0° E: seconds from DE441 (airless altitude −34′ less the semidiameter)")
    dt = 69.14 / 86400
    for body in ("sun", "moon"):
        curve = Curve(body)

        @functools.lru_cache(None)
        def place(jd):                                                    # geometric, on the mean equinox: what 1.1.0 uses here
            if body == "moon":                                            # noqa: B023
                lon, lat, d = moon_geometric([jd])[0]
            else:
                lon, lat, d = helio("earth", [jd])[0]
                lon, lat = lon + 180, 0.0
            v = mv(r1(-poly(OBL, cent(jd)) * AS), car(lon, lat))
            return (*sph(v)[:2], d)
        for phi in (0, 45, 60):
            rows = horizons(f"{body}_el{phi}")
            el = {round((r[0] - 2460676.5) * 144): r[2] for r in rows}
            old, new = [], []

            def height(ut):                                               # DE441's altitude of the upper limb above the refracted horizon
                x = (ut - 2460676.5) * 144
                i = max(0, min(len(rows) - 4, int(x) - 1))                 # noqa: B023
                y = 0.0
                for a in range(4):
                    w = 1.0
                    for b in range(4):
                        w *= (x - i - b) / (a - b) if b != a else 1.0
                    y += w * el[i + a]                                    # noqa: B023
                r = curve.at(ut + dt, curve.r) * AU                        # noqa: B023
                rad = 1737.4 if body == "moon" else 695700.0               # noqa: B023
                topo = r - (6378.137 * math.sin(y * DEG) if body == "moon" else 0.0)                                              # noqa: B023
                return y + 34 / 60 + math.asin(rad / topo) / DEG if body == "moon" else y + 50 / 60                               # noqa: B023

            def alt(ra, dec, ut):
                g = 280.46061837 + 360.98564736629 * (ut - 2451545.0)
                h = (g - ra) * DEG
                return math.asin(math.sin(phi * DEG) * math.sin(dec * DEG) + math.cos(phi * DEG) * math.cos(dec * DEG) * math.cos(h)) / DEG   # noqa: B023
            for day in range(1, 29):
                j0 = 2460676.5 + day
                p3 = [place(j0 + k) for k in (-1, 0, 1)]

                def interp(ut):
                    n, out = ut - j0 + dt, []                             # noqa: B023
                    for k in (0, 1):
                        a, b = p3[1][k] - p3[0][k], p3[2][k] - p3[1][k]   # noqa: B023
                        a, b = wrap(a), wrap(b)
                        out.append(p3[1][k] + n * (a + b + n * (b - a)) / 2)   # noqa: B023
                    return out
                h0 = 0.125 if body == "moon" else -0.8333
                for t in roots(lambda ut: alt(*interp(ut), ut) - h0, j0, j0 + 1, 1 / 48):                                        # noqa: B023
                    true = roots(height, t - 0.02, t + 0.02, 0.02)
                    if not true:
                        continue
                    old.append((t - true[0]) * 86400)

                    def direct(ut):
                        if body == "sun":                                 # noqa: B023 — apparent places, apparent sidereal time
                            (lon, lat, d), (psi, eps) = apparent("sun", [ut + dt])[0], nutation(ut + dt)
                            e = (poly(OBL, cent(ut + dt)) + eps) * AS
                            ra, dec, _ = sph(mv(r1(-e), car(lon, lat)))
                            return alt(ra - psi * math.cos(e) / 3600, dec, ut) + 50 / 60 - 8.794 / 3600
                        ra, dec, d = place(ut + dt)
                        want = math.asin(6378.137 / d) / DEG * 0.7275 - 34 / 60 if body == "moon" else -50 / 60                  # noqa: B023
                        return alt(ra, dec, ut) - want
                    got = roots(direct, t - 0.02, t + 0.02, 0.02)
                    if got:
                        new.append((got[0] - true[0]) * 86400)
            print(f"  {body:4} at {phi:2}° N: {len(old):2} events, 1.1.0 worst {max(map(abs, old)):5.1f}, rms {spread(old)[0]:4.1f}; the "
                  + ("place at the moment and its parallax" if body == "moon" else "apparent place at the moment, with parallax") + f": worst {max(map(abs, new)):4.1f}, rms {spread(new)[0]:4.1f}")


# ── eclipses ────────────────────────────────────────────────────────────────────────────────────────────────────────

def nasa(kind):
    """[(JD TD, type letter, γ, magnitudes)] of 1901–2100."""
    out, months = [], dict(zip("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), range(1, 13)))
    for c in ("1901-2000", "2001-2100"):
        for line in html.unescape(re.sub(r"<[^>]+>", "", P.text(f"{kind}{c}.html"))).splitlines():
            m = re.match(r"\s*\d{5}\s+(\d{4}) (\w{3}) (\d\d)\s+(\d\d):(\d\d):(\d\d)\s+-?\d+\s+-?\d+\s+\d+\s+(\S+)\s+(\S+)\s+(-?\d\.\d+)\s+(.*)", line)
            if m:
                y, mo, d, h, mi, s = int(m[1]), months[m[2]], *(int(m[k]) for k in (3, 4, 5, 6))
                a = (14 - mo) // 12
                jdn = d + (153 * (mo + 12 * a - 3) + 2) // 5 + 365 * (y + 4800 - a) + (y + 4800 - a) // 4 - (y + 4800 - a) // 100 + (y + 4800 - a) // 400 - 32045
                out.append((jdn - 0.5 + (h + (mi + s / 60) / 60) / 24, m[7], float(m[9]), [float(x) for x in m[10].split()[:2] if re.match(r"-?\d", x) and "S" not in x and "N" not in x]))
    return out


def syzygy(k, solar):
    """Meeus ch. 54 as 1.1.0 has it: (JDE, γ, u), or None."""
    e = {a: [float(x) for x in b] if isinstance(b, list) else b for a, b in P.meeus_eclipse().items()}
    t = k / 1236.85
    lin = lambda c: c[0] + c[1] * k + sum(x * t ** (n + 2) for n, x in enumerate(c[2:]))  # noqa: E731
    f = lin(e["F"]) * DEG
    if abs(math.sin(f)) > 0.36:
        return None
    m, mp, om, ec = lin(e["M"]) * DEG, lin(e["Mp"]) * DEG, lin(e["Om"]) * DEG, poly(e["E"], t)
    f1, a1 = f - 0.02665 * DEG * math.sin(om), lin(e["A1"]) * DEG
    c = e["solar_c"] if solar else e["lunar_c"]
    s, co = math.sin, math.cos
    jde = (2451550.09766 + 29.530588861 * k + 0.00015437 * t ** 2 - 0.00000015 * t ** 3 + 0.00000000073 * t ** 4 + c[0] * s(mp) + c[1] * ec * s(m) + 0.0161 * s(2 * mp)
           - 0.0097 * s(2 * f1) + 0.0073 * ec * s(mp - m) - 0.0050 * ec * s(mp + m) - 0.0023 * s(mp - 2 * f1) + 0.0021 * ec * s(2 * m) + 0.0012 * s(mp + 2 * f1)
           + 0.0006 * ec * s(2 * mp + m) - 0.0004 * s(3 * mp) - 0.0003 * ec * s(m + 2 * f1) + 0.0003 * s(a1) - 0.0002 * ec * s(m - 2 * f1) - 0.0002 * ec * s(2 * mp - m) - 0.0002 * s(om))
    p = 0.2070 * ec * s(m) + 0.0024 * ec * s(2 * m) - 0.0392 * s(mp) + 0.0116 * s(2 * mp) - 0.0073 * ec * s(mp + m) + 0.0067 * ec * s(mp - m) + 0.0118 * s(2 * f1)
    q = 5.2207 - 0.0048 * ec * co(m) + 0.0020 * ec * co(2 * m) - 0.3299 * co(mp) - 0.0060 * ec * co(mp + m) + 0.0041 * ec * co(mp - m)
    g = (p * co(f1) + q * s(f1)) * (1 - 0.0048 * abs(co(f1)))
    return jde, g, 0.0059 + 0.0046 * ec * co(m) - 0.0182 * co(mp) + 0.0004 * co(2 * mp) - 0.0005 * co(m + mp)


def eclipses():
    print("Eclipses of 1901–2100 against NASA's catalogue")
    for solar in (True, False):
        table, mine = nasa("SE" if solar else "LE"), []
        for n in range(-1230, 1250):
            z = syzygy(n if solar else n + 0.5, solar)
            if not z:
                continue
            jde, g, u = z
            a = abs(g)
            if solar:
                if a > 1.5433 + u:
                    continue
                if a < 0.9972:
                    ty = "T" if u < 0 else "A" if u > 0.0047 or u >= 0.00464 * math.sqrt(1 - g * g) else "H"
                    near = moon_geometric([jde])[0][2] - 6378.14 * math.sqrt(1 - g * g)
                    mag = 358473400.0 / near / (959.63 / helio("earth", [jde])[0][2])
                else:
                    ty, mag = ("P" if a >= 0.9972 + abs(u) else "T" if u < 0 else "A"), (1.5433 + u - a) / (0.5461 + 2 * u)
            else:
                pen, um = (1.5573 + u - a) / 0.545, (1.0128 - u - a) / 0.545
                if pen <= 0:
                    continue
                ty, mag = ("T", um) if um >= 1 else ("P", um) if um > 0 else ("N", pen)
            mine.append((jde, ty, g, mag))
        first, last = table[0][0] - 5, table[-1][0] + 5
        mine = [x for x in mine if first < x[0] < last]
        dt, dg, dm, types, missed = [], [], [], [], []
        for jd, ty, g, mags in table:
            x = min(mine, key=lambda m: abs(m[0] - jd))                   # noqa: B023
            if abs(x[0] - jd) > 2:
                missed.append((jd, ty[0], g, mags[0]))
                continue
            dt.append((x[0] - jd) * 1440)
            dg.append(x[2] - g)
            want = mags[0] if solar or ty[0] == "N" else mags[1]
            if x[1] == ty[0]:
                dm.append(x[3] - want)
            else:
                types.append((round(jd, 2), ty, x[1], g, mags))
        extra = len(mine) - len(dt)
        kind = "solar" if solar else "lunar"
        print(f"  {kind}: {len(table)} in the catalogue, {len(dt)} found, {extra} extra; time off by at most {max(map(abs, dt)):.1f} min, rms {spread(dt)[0]:.2f}; "
              f"γ {max(map(abs, dg)):.4f}, rms {spread(dg)[0]:.4f}; magnitude {max(map(abs, dm)):.4f}, rms {spread(dm)[0]:.4f}")
        for jd, ty, g, mag in missed:
            print(f"    missed: JD {jd:.2f} {ty} γ {g} magnitude {mag}")
        for x in types:
            print(f"    type: JD {x[0]} is {x[1]}, 1.1.0 says {x[2]}; γ {x[3]}, magnitudes {x[4]}")
        claim(f"{kind} eclipses, minutes", max(map(abs, dt)), 5)
        claim(f"{kind} eclipses, rms of γ", spread(dg)[0], 0.001, None if solar else "V6")


# ── ERFA, and the Meeus forms ───────────────────────────────────────────────────────────────────────────────────────

def against_erfa():
    print("Against ERFA 2.0.1")
    mas = 648000e3 / math.pi
    year = lambda y: 2451545.0 + (y - 2000) * 365.25  # noqa: E731
    for what, a, b in (("1995–2050", 1995, 2050), ("1900–2100", 1900, 2100)):
        d = []
        for k in range(2000):
            jd = year(a + (b - a) * k / 1999)
            (p, e), (q, f) = E.nutation("00b", jd), E.nutation("00a", jd)
            d.append(((p - q) * mas, (e - f) * mas))
        pole = max(math.hypot(x * math.sin(23.44 * DEG), y) for x, y in d)
        lim = (1.0, 2.5, 0.94) if a == 1995 else None
        psi, eps = max(abs(x) for x, _ in d), max(abs(y) for _, y in d)
        v = f": {claim('IAU 2000B, pole mas', pole, 1.0, 'V4')}" if lim else " (documented: ~1 mas)"
        print(f"  IAU 2000B − 2000A over {what}: pole {pole:.2f} mas, Δψ {psi:.2f}, Δε {eps:.2f}{v}")
    d = max(abs(x - y) * mas for jd in map(year, range(1900, 2101)) for x, y in zip(E.nutation("00a", jd), E.nutation("06a", jd)))
    print(f"  IAU 2006A − 2000A over 1900–2100: {d:.3f} mas; documented ≤ 0.06: {claim('2006A, mas', d, 0.06, 'V4')}")
    d = max(abs(a * AS - b) * mas for jd in map(year, range(1800, 2201)) for a, b in zip(nutation(jd), E.nutation("00b", jd)))
    print(f"  1.1.0's IAU 2000B by its table: {d:.1e} mas from ERFA's: {claim('2000B by its table', d, 1e-6)}")
    d, wide = (max(abs(a - b) * mas for y in range(*span) for r, s in zip(icrs_to_ecl(year(y)), E.matrix("Ecm06", year(y))) for a, b in zip(r, s))
               for span in ((1900, 2101, 5), (1000, 3001, 10)))
    print(f"  the ICRS to the mean ecliptic of date: {d:.1e} mas an element over 1900–2100, {wide:.2f} over 1000–3000; documented 0.2 (bp06): {claim('frames, mas', d, 0.2)}")
    d = max(abs(wrap((280.46061837 + 360.98564736629 * (jd - 2451545.0) + 0.000387933 * cent(jd) ** 2 - cent(jd) ** 3 / 38710000) % 360
                     - E.call("eraGmst82", *E.two(jd)) / DEG)) * 3600 for jd in (year(1900) + 36.5 * k for k in range(2000)))
    print(f"  sidereal time, 1900–2100: {d:.1e}″ from gmst82")
    d = max(abs(0.001657 * math.sin(g) + 0.000014 * math.sin(2 * g) - E.call("eraDtdb", *E.two(jd), 0.0, 0.0, 0.0, 0.0)) * 1e6
            for jd in (year(1900) + 36.5 * k for k in range(2000)) for g in [(357.53 + 0.98560028 * (jd - 2451545.0)) * DEG])
    print(f"  TDB − TT, two terms, 1900–2100: at most {d:.0f} µs from dtdb, {d * 30 / 1e3:.1f} m of the Earth's motion")


def meeus():
    print("The Meeus forms against DE441, 1950–2050")
    m = P.meeus_sun()
    L0, M, e, Cc = ([float(x) for x in m[k]] for k in ("L0", "M", "e", "C"))
    d = []
    for jd, _, lon, _ in horizons("sun"):
        t = cent(jd)
        a = poly(M, t) * DEG
        s = poly(L0, t) + (Cc[0] + t * (Cc[1] + t * Cc[2])) * math.sin(a) + (Cc[3] - 0.000101 * t) * math.sin(2 * a) + 0.000289 * math.sin(3 * a)
        d.append(wrap(s - 0.00569 - 0.00478 * math.sin((125.04 - 1934.136 * t) * DEG) - lon) * 3600)
    print(f"  the Sun: {spread(d)[0]:.1f}″ rms, {spread(d)[1]:.1f}″ max; documented ~36″: {claim('the Sun of chapter 25', spread(d)[1], 36)}")
    s, lr, b = P.meeus_moon_series(), P.meeus_moon_go()["lr"], P.meeus_moon_go()["b"]
    num = lambda c: [float(x.split("/")[0]) / float(x.split("/")[1]) if "/" in x else float(x) for x in c]  # noqa: E731
    args = {k: num(s[k]) for k in ("L", "D", "M", "Mp", "F", "E")}
    args["M"][2] = -0.0001536
    d = []
    for jd, _, lon, lat in horizons("moon"):
        t = cent(jd)
        l, dd, mm_, mp, f = (poly(args[k], t) * DEG for k in ("L", "D", "M", "Mp", "F"))
        ec = poly(args["E"], t)
        a1, a2, a3 = ((float(x) + float(y) * t) * DEG for x, y in s["A"])
        x = math.fsum(float(c[0]) * ec ** abs(k[1]) * math.sin(k[0] * dd + k[1] * mm_ + k[2] * mp + k[3] * f) for k, c in lr.items())
        y = math.fsum(float(c) * ec ** abs(k[1]) * math.sin(k[0] * dd + k[1] * mm_ + k[2] * mp + k[3] * f) for k, c in b.items())
        x += 3958 * math.sin(a1) + 1962 * math.sin(l - f) + 318 * math.sin(a2)
        y += -2235 * math.sin(l) + 382 * math.sin(a3) + 175 * (math.sin(a1 - f) + math.sin(a1 + f)) + 127 * math.sin(l - mp) - 115 * math.sin(l + mp)
        d.append(wrap(l / DEG + x / 1e6 + nutation(jd)[0] / 3600 - lon) * 3600)
        d.append((y / 1e6 - lat) * 3600)
    print(f"  the Moon: {spread(d)[0]:.1f}″ rms, {spread(d)[1]:.1f}″ max; documented ≈2″ and ≈6″: {claim('the Moon of chapter 47, rms', spread(d)[0], 2.5)}, "
          f"{claim('the Moon of chapter 47, max', spread(d)[1], 7, 'V5')}")


def main():
    if not R.RUST.is_dir() or not P.have(*P.SOURCES):
        print("p7_accuracy: SKIP the published files or rust-old/ are not here (published.py --fetch .)")
        return 0
    for part in (places, kernel, events, rising, eclipses, against_erfa, meeus):
        part()
        sys.stdout.flush()
    for what, rows in (("fails in 1.1.0, and has its row", KNOWN), ("FAILS, and held before", FAILED)):
        for r in rows:
            print(f"{what}: {r}")
    print(f"p7_accuracy: {len(KNOWN)} documented claims fail in 1.1.0; {len(FAILED)} others fail")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
