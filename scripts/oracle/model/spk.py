"""jpl/daf.rs and jpl/mod.rs: JPL's SPK kernels, types 2 and 3, from a file's bytes."""
import math
import struct
from typing import NamedTuple

from .aberration import SUN_SCHWARZSCHILD_AU, deflect_by_sun, dot
from .calendar import J2000_0
from .coords import normalize_degrees
from .delta_t import tt_to_unix
from .frames import icrs_to_mean_ecliptic_matrix, mat_vec, to_spherical
from .num import abs_, div, ephemeris_error, finite_at, fixed, floor, invalid, max_, min_, shown, sin, sqrt, to_radians
from .nutation import nutation_longitude
from .summing import Kahan

RECORD_BYTES, MAX_RECORD_WORDS, MAX_SUMMARIES, MAX_CHAIN = 1024, 10000, 25, 16
FTP_VALIDATION, FTP_OFFSET = b"FTPSTR:\r:\n:\r\n:\r\x00:\x81:\x10\xce:ENDFTP", 699
SUN, EARTH, SSB, SECONDS_PER_DAY, AU_KM, C_KM_S = 10, 399, 0, 86400.0, 149597870.7, 299792.458
NAIF = {"Sun": 10, "Moon": 301, "Mercury": 199, "Venus": 299, "Mars": 499, "Jupiter": 599, "Saturn": 699, "Uranus": 799, "Neptune": 899, "Pluto": 999}


def format_error(message):
    return ephemeris_error(f"SPK file: {message}")


def debug(s):
    """Rust's `{:?}` of a string, for the characters a kernel's names hold."""
    out = []
    for c in s:
        n = ord(c)
        out.append({'"': '\\"', "\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t", "\0": "\\0"}.get(c) or (f"\\u{{{n:x}}}" if n < 32 or n == 127 else c))
    return '"' + "".join(out) + '"'


def text(b):
    return b.rstrip(b" \x00").decode("utf-8", "replace")


class Summary(NamedTuple):
    name: str
    start_et: float
    end_et: float
    target: int
    center: int
    frame: int
    data_type: int
    start_word: int
    end_word: int


class Layout(NamedTuple):
    components: int                                                       # 3: positions (type 2); 6: positions and velocities (type 3)
    first_word: int
    init: float
    intlen: float
    rsize: int
    n_records: int
    ncoef: int


def fract(x):
    return x - math.trunc(x) if math.isfinite(x) else math.nan


class SpkFile:
    def __init__(self, data):
        self.data = data
        self.read_index()
        self.layouts = [self.read_layout(s, {2: 3, 3: 6}[s.data_type]) if s.data_type in (2, 3) else None for s in self.segments]

    def read_at(self, offset, n):
        b = self.data[offset:offset + n]
        if len(b) < n:
            raise format_error(f"truncated: {n} bytes at offset {offset} lie past the end of the file")
        return b

    def read_index(self):
        data = self.data
        if len(data) < RECORD_BYTES:
            raise format_error("shorter than one 1024-byte record")
        rec = self.read_at(0, RECORD_BYTES)
        if rec[:8] not in (b"DAF/SPK ", b"NAIF/DAF"):
            raise format_error(f"not an SPK kernel (ID word {debug(rec[:8].decode('utf-8', 'replace'))})")
        if rec[FTP_OFFSET:FTP_OFFSET + 7] == b"FTPSTR:" and rec[FTP_OFFSET:FTP_OFFSET + 28] != FTP_VALIDATION:
            raise format_error("FTP validation string damaged (file transferred in ASCII mode?)")
        word = rec[88:96]
        if word in (b"VAX-GFLT", b"VAX-DFLT"):
            raise format_error("VAX floating-point files are not supported")
        guess = [e for e in "<>" if struct.unpack_from(e + "2i", rec, 8) == (2, 6)]
        self.e = "<" if word == b"LTL-IEEE" else ">" if word == b"BIG-IEEE" else guess[0] if guess else None
        if self.e is None:
            raise format_error("unrecognised binary format")
        nd, ni = struct.unpack_from(self.e + "2i", rec, 8)
        if (nd, ni) != (2, 6):
            raise format_error(f"ND = {nd}, NI = {ni}; SPK requires ND = 2, NI = 6")
        self.internal_name = text(rec[16:76])
        n_records, at, seen, self.segments = len(data) // RECORD_BYTES, struct.unpack_from(self.e + "i", rec, 76)[0], set(), []
        while at != 0:
            if at < 1 or at >= n_records or at in seen:
                raise format_error(f"bad or repeated summary record pointer {at} (file has {n_records} records)")
            seen.add(at)
            rec, names = self.read_at((at - 1) * RECORD_BYTES, RECORD_BYTES), self.read_at(at * RECORD_BYTES, RECORD_BYTES)
            after, _, nsum = struct.unpack_from(self.e + "3d", rec, 0)
            if not 0.0 <= nsum <= float(MAX_SUMMARIES) or fract(nsum) != 0.0 or not (0.0 <= after < float(n_records) and fract(after) == 0.0):
                raise format_error(f"corrupt summary record {at} (NEXT = {shown(after)}, NSUM = {shown(nsum)})")
            for k in range(int(nsum)):
                self.segments.append(Summary(text(names[40 * k:40 * k + 40]), *struct.unpack_from(self.e + "2d6i", rec, 24 + 40 * k)))
            at = int(after)

    def read_layout(self, s, components):
        def bad(what):
            return format_error(f"segment {debug(s.name)} (target {s.target}): {what}")
        start, end = s.start_word, s.end_word
        if start < 1 or end < start + 3 or end * 8 > len(self.data):
            raise bad("word addresses outside the file")
        init, intlen, rsize, n = struct.unpack(self.e + "4d", self.read_at((end - 4) * 8, 32))
        if not (math.isfinite(init) and math.isfinite(intlen) and intlen > 0.0):
            raise bad("invalid INIT/INTLEN in directory")
        if not (float(2 + components) <= rsize <= float(MAX_RECORD_WORDS) and fract(rsize) == 0.0 and n >= 1.0 and fract(n) == 0.0):
            raise bad("invalid RSIZE/N in directory")
        rsize, n = int(rsize), min(int(n), 2 ** 64 - 1)
        if (rsize - 2) % components:
            raise bad("RSIZE does not match the segment type")
        if n * rsize + 4 != end - start + 1:
            raise bad("record count disagrees with segment length")
        return Layout(components, start - 1, init, intlen, rsize, n, (rsize - 2) // components)

    def record_index(self, lay, et):
        x = floor((et - lay.init) / lay.intlen)
        return 0 if x <= 0.0 else lay.n_records - 1 if x >= float(lay.n_records) else int(x)

    def evaluate(self, lay, et):
        rec = struct.unpack(f"{self.e}{lay.rsize}d", self.read_at((lay.first_word + self.record_index(lay, et) * lay.rsize) * 8, lay.rsize * 8))
        mid, radius, n = rec[0], rec[1], lay.ncoef
        if not (math.isfinite(radius) and radius > 0.0 and math.isfinite(mid)):
            raise format_error("corrupt Chebyshev record (RADIUS ≤ 0)")
        s = (et - mid) / radius
        got = [chebyshev(rec[2 + i * n:2 + (i + 1) * n], s) for i in range(lay.components)]
        state = [p for p, _ in got] if lay.components == 6 else [p for p, _ in got] + [d / radius for _, d in got]
        if not all(map(math.isfinite, state)):
            raise format_error("corrupt Chebyshev record (no finite state)")
        return state

    def planet_id(self, planet):
        n = NAIF[planet]
        return n // 100 if n > 100 and n % 100 == 99 and all(s.target != n for s in self.segments) else n

    def find_segment(self, body, et):
        cover = None
        for i in reversed(range(len(self.segments))):
            s = self.segments[i]
            if s.target == body:
                if s.start_et <= et <= s.end_et:
                    return i
                a, b = cover or (s.start_et, s.end_et)
                cover = min_(a, s.start_et), max_(b, s.end_et)
        if cover is None:
            return None
        jd = [fixed(J2000_0 + x / SECONDS_PER_DAY, 4) for x in (et, *cover)]
        raise ephemeris_error(f"SPK kernel has no data for body {body} at JD {jd[0]} TDB (segments span JD {jd[1]}–{jd[2]})")

    def chain(self, body, et):
        nodes, segs = [body], []
        while nodes[-1] != SSB:
            i = self.find_segment(nodes[-1], et)
            if i is None:
                break
            s = self.segments[i]
            if self.layouts[i] is None:
                raise ephemeris_error(f"SPK segment {debug(s.name)} for {nodes[-1]} has data type {s.data_type}; only types 2 and 3 are supported")
            if s.frame != 1:
                raise ephemeris_error(f"SPK segment {debug(s.name)} for {nodes[-1]} is in frame {s.frame}; only J2000/ICRF (1) is supported")
            if len(segs) == MAX_CHAIN or s.center in nodes:
                raise ephemeris_error(f"SPK centre chain for {body} is cyclic or longer than {MAX_CHAIN}")
            segs.append(i)
            nodes.append(s.center)
        return nodes, segs

    def state_vector(self, target, center, et):
        check_finite(et)
        (tn, ts), (cn, cs) = self.chain(target, et), self.chain(center, et)
        it = next((i for i, n in enumerate(tn) if n in cn), None)
        if it is None:
            raise ephemeris_error(f"SPK kernel has no common centre for {target} (chain ends at {tn[-1]}) and {center} (chain ends at {cn[-1]})")
        out = [0.0] * 6
        for i in ts[:it]:
            out = [o + v for o, v in zip(out, self.evaluate(self.layouts[i], et))]
        for i in cs[:cn.index(tn[it])]:
            out = [o - v for o, v in zip(out, self.evaluate(self.layouts[i], et))]
        return out

    def state_et(self, target, center, et):
        return self.state_vector(target, center, et)

    def state(self, target, center, jd_tdb):
        check_finite(jd_tdb)
        return self.state_vector(target, center, (jd_tdb - J2000_0) * SECONDS_PER_DAY)

    def apparent_position(self, planet, jd_tt):
        check_finite(jd_tt)
        body, et = self.planet_id(planet), (jd_tt - J2000_0) * SECONDS_PER_DAY + tdb_minus_tt(jd_tt)
        earth, sun = self.state_vector(EARTH, SSB, et), self.state_vector(SUN, SSB, et)
        tau, pos, rho = 0.0, [0.0] * 3, [0.0] * 3
        for _ in range(10):
            pos = self.state_vector(body, SSB, et - tau)[:3]
            rho = sub(pos, earth)
            new = norm(rho) / C_KM_S
            done = abs_(new - tau) < 1e-7
            tau = new
            if done:
                break
        dist = norm(rho)
        p = scale(rho, div(1.0, dist))
        sun_to_earth = sub(earth, sun)
        em_km = norm(sun_to_earth)
        em = em_km / AU_KM
        if body != SUN:
            q = sub(pos, sun)
            p = deflect_by_sun(p, scale(q, 1.0 / norm(q)), scale(sun_to_earth, 1.0 / em_km), em)
        p = aberrate(p, [v / C_KM_S for v in earth[3:]], em)
        lon, lat, _ = to_spherical(mat_vec(icrs_to_mean_ecliptic_matrix(jd_tt), p))
        lon = normalize_degrees(lon + nutation_longitude(jd_tt))
        if not (math.isfinite(lon) and math.isfinite(lat)):
            raise ephemeris_error(f"SPK kernel has no direction from the Earth to {body} at JD {shown(jd_tt)}")
        return finite_at(jd_tt, planet, lon, lat, dist / AU_KM, tt_to_unix(jd_tt))


def start_jd(s):
    return J2000_0 + s.start_et / SECONDS_PER_DAY


def end_jd(s):
    return J2000_0 + s.end_et / SECONDS_PER_DAY


def chebyshev(coeffs, s):
    value, deriv = Kahan(), Kahan()
    t_prev, t, d_prev, d = 1.0, s, 0.0, 1.0
    for k, c in enumerate(coeffs):
        if k == 0:
            value.add(c)
        elif k == 1:
            value.add(c * s)
            deriv.add(c)
        else:
            t_next, d_next = 2.0 * s * t - t_prev, 2.0 * t + 2.0 * s * d - d_prev
            t_prev, t, d_prev, d = t, t_next, d, d_next
            value.add(c * t)
            deriv.add(c * d)
    return value.sum(), deriv.sum()


def check_finite(t):
    if not math.isfinite(t):
        raise invalid(f"epoch must be finite, got {shown(t)}")


def tdb_minus_tt(jd_tt):
    g = to_radians(357.53 + 0.98560028 * (jd_tt - J2000_0))
    return 0.001657 * sin(g) + 0.000014 * sin(2.0 * g)


def aberrate(p, beta, s):
    bm1 = sqrt(1.0 - dot(beta, beta))
    pdv = dot(p, beta)
    w1, w2 = 1.0 + pdv / (1.0 + bm1), SUN_SCHWARZSCHILD_AU / s
    v = [p[i] * bm1 + w1 * beta[i] + w2 * (beta[i] - pdv * p[i]) for i in range(3)]
    return scale(v, 1.0 / norm(v))


def sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def scale(a, k):
    return [a[0] * k, a[1] * k, a[2] * k]


def norm(a):
    return sqrt(dot(a, a))
