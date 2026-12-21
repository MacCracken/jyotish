"""The golden module `jpl`: the reader of NAIF's SPK kernels, by its model, which the truth gate holds to the exact values.

A row `jpl::kernel` gives the replay a kernel's bytes under a name, and the rows after it open that kernel: kernels made here to the DAF
layout (NAIF, DAF and SPK Required Reading) in both byte orders, and JPL's own DE440, which the replay reads where published.py keeps it.
`SpkFile::open` has a length to cut the file to, or −1, and places with the bytes to write there; its outputs are the kernel's internal name
and its segments, or the refusal. What a file says and every refusal are class A; the polynomials and the states, class B; an apparent
place, class C.
"""
import math
import random
import struct

import golden as G
import published as P
from emit.calendar import outcome, ulps
from model import spk as SP
from model.calendar import J2000_0
from model.num import JyotishError

DAY = 86400.0
DE440 = P.DOWNLOADS / "de440s.bsp"
BODIES = tuple(SP.NAIF)


# ── kernels made here ───────────────────────────────────────────────────────────────────────────────────────────────

def records(init, intlen, recs):
    """The words of a segment of type 2 or 3: its records, each MID, RADIUS and coefficients, and its directory."""
    return [w for r in recs for w in r] + [init, intlen, float(len(recs[0])), float(len(recs))]


def seg(name, target, center, words, start=-DAY, end=DAY, kind=2, frame=1):
    return name, target, center, frame, kind, start, end, words


def daf(e, segs, name=b"SYNTHET", per=25, order=None, word=None, ident=b"DAF/SPK ", comments=0, nd_ni=(2, 6)):
    """A kernel's bytes, `e` struct's byte order: the file record, `comments` records of text, the summary records of `per` segments
    each, each with its names, in the file by `order`, and the segments' words."""
    groups = [segs[i:i + per] for i in range(0, len(segs), per)] or [[]]
    order = order or list(range(len(groups)))
    at = [2 + comments + 2 * order[g] for g in range(len(groups))]                       # each group's summary record
    head = bytearray(1024)
    head[0:8], head[8:16], head[16:76] = ident, struct.pack(e + "2i", *nd_ni), name[:60].ljust(60)
    head[76:88] = struct.pack(e + "3i", at[0], at[-1], 0)
    head[88:96] = word or {"<": b"LTL-IEEE", ">": b"BIG-IEEE"}[e]
    head[SP.FTP_OFFSET:SP.FTP_OFFSET + 28] = SP.FTP_VALIDATION
    out = [bytes(head)] + [b"a comment".ljust(1024)] * comments + [b""] * (2 * len(groups))
    data, addr = [], 128 * len(out) + 1
    for g, group in enumerate(groups):
        summary = struct.pack(e + "3d", float(at[g + 1]) if g + 1 < len(groups) else 0.0, float(at[g - 1]) if g else 0.0, float(len(group)))
        names = b""
        for text, target, center, frame, kind, start, end, words in group:
            last = addr + len(words) - 1
            summary += struct.pack(e + "2d6i", start, end, target, center, frame, kind, addr, last)
            names += text[:40].ljust(40)
            data.append(struct.pack(f"{e}{len(words)}d", *words))
            addr = last + 1
        out[at[g] - 1], out[at[g]] = summary.ljust(1024, b"\0"), names.ljust(1024)
    body = b"".join(data)
    return b"".join(out) + body.ljust((len(body) + 1023) // 1024 * 1024, b"\0")


# 1.1.0's own test kernel (src/jpl/tests.rs): the barycentre of the Earth and Moon in two records, the Moon of type 3, the Earth, a type
# and a frame that are not supported, and a later segment of the Earth over half a day.
EMB = [[-DAY / 2.0, DAY / 2.0, 1.0e8, 2.0e3, 30.0, 4.0, -5.0e7, 1.0e3, -20.0, 1.0, 2.0e7, -500.0, 10.0, -2.0],
       [DAY / 2.0, DAY / 2.0, 1.0e8 + 4.0e3, 2.1e3, -25.0, 3.0, -5.0e7 + 2.0e3, 9.0e2, 15.0, -1.5, 2.0e7 - 1.0e3, -450.0, -8.0, 2.5]]
MOON = [0.0, DAY, 3.0e5, 100.0, 5.0, -2.0e5, 80.0, -4.0, 1.0e5, -60.0, 3.0, 0.5, 0.01, 0.001, -0.4, 0.02, -0.002, 0.3, -0.03, 0.003]
EARTH = [0.0, DAY, -4.0e3, 10.0, 3.0e3, -8.0, -1.5e3, 4.0]
SMALL = [seg(b"EMB", 3, 0, records(-DAY, DAY, EMB)), seg(b"MOON", 301, 3, records(-DAY, 2.0 * DAY, [MOON]), kind=3),
         seg(b"EARTH", 399, 3, records(-DAY, 2.0 * DAY, [EARTH])), seg(b"JUPITER-T21", 5, 0, [0.0] * 10, kind=21),
         seg(b"MARS-ECLIP", 4, 0, records(-DAY, 2.0 * DAY, [[0.0, DAY, 1.0, 2.0, 3.0]]), frame=17),
         seg(b"EARTH-OVERRIDE", 399, 3, records(0.0, DAY / 2.0, [[DAY / 4.0, DAY / 4.0, 1.0, 2.0, 3.0]]), start=0.0, end=DAY / 2.0)]


def one(name, target, center, x=1.0, **more):
    """A segment of one constant record over two days."""
    return seg(name, target, center, records(-DAY, 2.0 * DAY, [[0.0, DAY, x, 2.0 * x, 3.0 * x]]), **more)


def orbit(rng, name, target, center, size, speed, degree, n, kind=2):
    """A segment over ten days of `n` records whose first coefficients place the body and whose others fall off."""
    span, recs = 20.0 * DAY / n, []
    for k in range(n):
        rec = [-10.0 * DAY + (k + 0.5) * span, span / 2.0]
        for axis in range(6 if kind == 3 else 3):
            rec += [size[axis % 3], speed * span / 2.0, *(speed * 1000.0 * rng.uniform(-1.0, 1.0) / 8.0 ** j for j in range(degree - 1))]
        recs.append(rec)
    return seg(name, target, center, records(-10.0 * DAY, span, recs), start=-10.0 * DAY, end=10.0 * DAY, kind=kind)


def kernels():
    """{name: its bytes}."""
    rng = random.Random(440)
    au = SP.AU_KM
    solar = [orbit(rng, b"SUN", 10, 0, (-1.1e6, -4.0e5, 1.0e4), 0.01, 10, 2), orbit(rng, b"EMB", 3, 0, (-0.2 * au, 0.89 * au, 0.38 * au), 17.0, 12, 2),
             orbit(rng, b"EARTH", 399, 3, (3000.0, -3000.0, 500.0), 0.01, 8, 5), orbit(rng, b"MOON", 301, 3, (-3.0e5, 2.0e5, 1.0e5), 0.6, 12, 5),
             orbit(rng, b"VENUS-BARY", 2, 0, (-0.7 * au, -0.05 * au, 0.03 * au), 20.0, 9, 2), one(b"VENUS", 299, 2, 0.0, start=-10.0 * DAY, end=10.0 * DAY),
             orbit(rng, b"MARS", 4, 0, (1.4 * au, 0.1 * au, 0.01 * au), 14.0, 10, 1), orbit(rng, b"JUPITER", 5, 0, (4.0 * au, 2.7 * au, 1.0 * au), 6.0, 7, 1, kind=3)]
    lines = [one(f"SEGMENT {k}".encode(), 100 + k, 0 if k == 0 else 99 + k, float(k)) for k in range(30)]
    odd = [one(t, 1000 + k, 0, kind=21 if k % 2 else 2, frame=1 if k % 2 else 9) for k, t in enumerate((
        b'QUOTE " AND \\', b"TAB\tNEWLINE\n\rNUL\0END", b"\x01\x1b\x7f", b"40 characters, all of the name's forty ..", b"", b"   leading", b"NULs after\0\0\0",
        "ε Mercure ☿ 🪐".encode(), b"\xff\xfe", b"\xc3", b"\xe2\x98 cut", b"\xf0\x9f\xaa", b"\xed\xa0\x80 surrogate", b"\xc0\xaf", b"\xf4\x90\x80\x80", b"\xe0\x80\x80a",
        b"\xf0\x80", b"\x80\xbf", b"cut at forty, by a character of three \xe2\x98\xbf", b"\xf1\x80\x80", b"\xf5\x80", b"\xe1\x80\x41"))]
    bad = [(math.nan, DAY), (0.0, 0.0), (0.0, -DAY), (0.0, math.inf), (0.0, math.nan), (math.inf, DAY), (0.0, 5e-324)]
    corrupt = [seg(b"RECORD", 10 + k, 0, records(-DAY, 2.0 * DAY, [[mid, radius, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0]])) for k, (mid, radius) in enumerate(bad)]
    corrupt += [seg(b"COEFFICIENT", 20, 0, records(-DAY, 2.0 * DAY, [[0.0, DAY, math.nan, 2.0, math.inf, 4.0, 1e308, 1e308]])),
                one(b"NAN START", 21, 0, start=math.nan), one(b"NAN START", 21, 0, start=-2.0 * DAY, end=-DAY), one(b"FOR EVER", 22, 0, start=-math.inf, end=math.inf),
                one(b"BACKWARDS", 23, 0, start=DAY, end=-DAY), seg(b"SHORT STEPS", 24, 0, records(0.0, 5e-324, [[0.0, DAY, 1.0, 2.0, 3.0]] * 3)),
                seg(b"LONG STEPS", 25, 0, records(-1.7e308, 1.7e308, [[0.0, DAY, 1.0, 2.0, 3.0]] * 2))]
    chain = [one(b"LINK", 200 + k, 201 + k if k < 17 else 0, float(k)) for k in range(18)]                # 200 is 18 links from 0, 202 sixteen
    chain += [one(b"RING", 300, 301), one(b"RING", 301, 302), one(b"RING", 302, 300), one(b"ITSELF", 310, 310), one(b"ORPHAN", 320, 321), one(b"ORPHAN", 322, 321)]
    ring = [one(b"RING", 400 + k, 0) for k in range(7)]
    return {
        "small": daf("<", SMALL), "small, big-endian": daf(">", SMALL), "no format word": daf("<", SMALL, word=b"\0" * 8, ident=b"NAIF/DAF"),
        "no format word, big-endian": daf(">", SMALL, word=b"        "),
        "ids": daf("<", [one(b"MERCURY-BARY", 1, 0), seg(b"VENUS", 299, 2, records(-DAY, 2.0 * DAY, [[0.0, DAY, 0.0, 0.0, 0.0]]))]),
        "solar": daf("<", solar), "solar, big-endian": daf(">", solar, name=b"  A kernel with a name of its own, sixty characters in all\t.  "),
        "lists": daf("<", lines, per=25, order=[1, 0], comments=3), "lists, big-endian": daf(">", lines, per=7, order=[3, 0, 4, 1, 2]),
        "names": daf("<", odd, name=b'N\xc3\xa4me "\0\x01" \xff'), "corrupt": daf("<", corrupt), "chain": daf("<", chain), "ring": daf("<", ring, per=1),
        "empty": daf("<", [], name=b"")}


# ── rows ────────────────────────────────────────────────────────────────────────────────────────────────────────────

def opened(data):
    """The tokens of a kernel opened: its internal name and segments, or the refusal."""
    try:
        k = SP.SpkFile(data)
    except JyotishError:
        return outcome(SP.SpkFile, data, kinds="")
    out = [G.s(k.internal_name), G.i(len(k.segments))]
    for s in k.segments:
        out += [G.s(s.name), *map(G.i, (s.target, s.center, s.frame, s.data_type)), G.f(s.start_et), G.f(s.end_et)]
    return out


def damages(rng, name, data):
    """[(length to cut to or −1, [(place, bytes)])] to do to a kernel: each number of the format at and past its limits, and bytes changed
    at random where the format's numbers are."""
    e = ">" if "big" in name else "<"
    n = len(data) // 1024
    i32, f64 = (lambda x: struct.pack(e + "i", x)), (lambda x: struct.pack(e + "d", x))
    out = [(-1, [])] + [(c, []) for c in (0, 7, 500, 1023, 1024, 1025, 2047, 2048, 3071, 3072, 3172, len(data) - 1024, len(data) - 8, len(data) - 1)]
    out += [(-1, [(0, w)]) for w in (b"DAF/PCK ", b"DAF/SPK\0", b"NAIF/DAF", b"NAIF/NIP", b"daf/spk ", b'\xff"\\\n\0\x7f\xc3\xa4', b"\0" * 8)]
    out += [(-1, [(SP.FTP_OFFSET + k, bytes([data[SP.FTP_OFFSET + k] ^ 7]))]) for k in range(28)] + [(-1, [(SP.FTP_OFFSET, b"\0" * 28)])]
    out += [(-1, [(88, w)]) for w in (b"LTL-IEEE", b"BIG-IEEE", b"VAX-GFLT", b"VAX-DFLT", b"        ", b"LTL-IEEF")]
    out += [(-1, [(8, i32(a) + i32(b))]) for a, b in ((2, 5), (3, 6), (6, 2), (0, 0), (-2, 6), (2, -6))]
    out += [(-1, [(8, i32(2) + i32(5)), (88, b"        ")])]
    out += [(-1, [(76, i32(x))]) for x in (0, -1, 1, n - 1, n, n + 1, 2 ** 31 - 1, -2 ** 31)]
    first = 1024 * (struct.unpack_from(e + "i", data, 76)[0] - 1)
    wild = (math.nan, math.inf, -math.inf, -1.0, -0.0, 0.5, 5e-324, 1e300)
    out += [(-1, [(first, f64(x))]) for x in (*wild, 1.0, 2.0, first / 1024.0 + 1.0, 3.0, float(n - 1), float(n), 2.0 ** 63)]
    out += [(-1, [(first + 16, f64(x))]) for x in (*wild, 0.0, 1.0, 3.5, 24.0, 25.0, 26.0)]
    count = int(struct.unpack_from(e + "d", data, first + 16)[0])
    for k in range(min(count, 2)):
        at = first + 24 + 40 * k
        kind, start, end = struct.unpack_from(e + "3i", data, at + 28)
        out += [(-1, [(at + 28, i32(x))]) for x in (0, 1, 2, 3, 21, -2)]
        out += [(-1, [(at + 32, i32(x))]) for x in (0, 1, -1, end - 3, end - 2, end, end + 1, 2 ** 31 - 1)]
        out += [(-1, [(at + 36, i32(x))]) for x in (0, -1, start, start + 2, start + 3, end - 1, end + 1, len(data) // 8, len(data) // 8 + 1, 2 ** 31 - 1)]
        if kind in (2, 3):
            back = 8 * (end - 4)
            size, many = struct.unpack_from(e + "2d", data, back + 16)
            out += [(-1, [(back + 8 * j, f64(x))]) for j in range(4) for x in (*wild, 0.0)]
            out += [(-1, [(back + 16, f64(x))]) for x in (4.0, 5.0, 7.0, 8.0, size + 1.0, size + 6.0, 9998.0, 10000.0, 10001.0, 2.0 ** 63)]
            out += [(-1, [(back + 24, f64(x))]) for x in (1.0, many + 1.0, many + 0.5, 2.0 ** 31, 2.0 ** 63, 2.0 ** 64, 1.8e19)]
            out += [(-1, [(back + 16, f64(size * many) + f64(1.0))]), (-1, [(back + 16, f64(2.0 + 3.0) + f64((size * many) / 5.0))])]
    spots = [*range(0, 16), *range(76, 96), *range(first, first + 24 + 40 * count), *(8 * (s - 1) + k for s in _directories(e, data, first, count) for k in range(32))]
    for _ in range(100):
        out.append((-1, [(rng.choice(spots), bytes([rng.randrange(256)])) for _ in range(rng.randrange(1, 4))]))
    return out


def _directories(e, data, first, count):
    """The first word of the directory of each segment of the first summary record, of type 2 or 3."""
    for k in range(count):
        kind, _, end = struct.unpack_from(e + "3i", data, first + 52 + 40 * k)
        if kind in (2, 3):
            yield end - 3


def patched(data, cut, places):
    b = bytearray(data)
    for at, w in places:
        b[at:at + len(w)] = w
    return bytes(b if cut < 0 else b[:cut])


def states(m, rng, name, k, pairs, epochs):
    """The states of the pairs of bodies at the epochs, by TDB seconds and by Julian date."""
    for target, center in pairs:
        for et in epochs:
            got = outcome(lambda *a: tuple(k.state_et(*a)), target, center, et, kinds="ffffff")
            m.row("SpkFile::state_et", "A" if got[0][0] == "E" else "B", [G.s(name), G.i(target), G.i(center), G.f(et)], got)
        for et in rng.sample(epochs, min(2, len(epochs))):
            jd = J2000_0 + et / DAY
            got = outcome(lambda *a: tuple(k.state(*a)), target, center, jd, kinds="ffffff")
            m.row("SpkFile::state", "A" if got[0][0] == "E" else "B", [G.s(name), G.i(target), G.i(center), G.f(jd)], got)


def apparent(m, name, k, planets, dates):
    for planet in planets:
        for jd in dates:
            got = outcome(lambda *a: k.apparent_position(*a)[1:], planet, jd, kinds="fffi")
            m.row("SpkFile::apparent_position", "A" if got[0][0] == "E" else "C", [G.s(name), G.e("Planet", planet), G.f(jd)], got)


def parts(m, rng):
    """The formulas: a Chebyshev series, TDB − TT and the relativistic aberration."""
    ends = [-1.0, 1.0, 0.0, -0.0, 0.5, math.nextafter(1.0, 0.0), math.nextafter(-1.0, 0.0), 1.5, -2.0, math.nan, math.inf]
    series = [[0.7, -1.3, 2.1, 0.4, -0.9, 0.05, 1.7], [1.0], [-0.0], [2.0, 3.0], [0.0, -0.0, 0.0], [1e308, 1e308, 1e308], [math.nan, 1.0]]
    series += [[math.copysign(10.0 ** (8 - k + rng.uniform(-1.0, 1.0)), rng.random() - 0.5) for k in range(rng.randrange(1, 16))] for _ in range(40)]
    for c in series:
        for s in (ends if c in series[:7] else [rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0), rng.choice(ends[:7])]):
            m.row("daf::chebyshev", "B", [G.f(s), *map(G.f, c)], [G.f(x) for x in SP.chebyshev(c, s)])
    for jd in [J2000_0, 0.0, -1e6, 1e16, math.nan, math.inf, *(rng.uniform(2.2e6, 2.7e6) for _ in range(60))]:
        m.row("jpl::tdb_minus_tt", "C", [G.f(jd)], [G.f(SP.tdb_minus_tt(jd))])
    for _ in range(80):
        v = [rng.gauss(0.0, 1.0) for _ in range(3)]
        p = [x / math.sqrt(sum(y * y for y in v)) for x in v]
        beta, s = [rng.uniform(-1.5e-4, 1.5e-4) for _ in range(3)], rng.choice((rng.uniform(0.98, 1.02), 1.0, 0.01))
        m.row("jpl::aberrate", "B", [*map(G.f, p), *map(G.f, beta), G.f(s)], [G.f(x) for x in SP.aberrate(p, beta, s)])
    for et in [0.0, -0.0, DAY, math.nan, math.inf, -math.inf, 5e-324, *(rng.uniform(-3e9, 3e9) for _ in range(40))]:
        s = SP.Summary("", et, -et, 0, 0, 0, 0, 0, 0)
        m.row("SpkSegment::start_jd", "B", [G.f(et)], [G.f(SP.start_jd(s)), G.f(SP.end_jd(s))])
    for planet in BODIES:
        m.row("jpl::naif_id", "A", [G.e("Planet", planet)], [G.i(SP.NAIF[planet])])


def emit():
    m = G.Module("jpl")
    rng = random.Random(2026)
    parts(m, rng)
    made = kernels()
    for name, data in made.items():
        m.row("jpl::kernel", "A", [G.s(name), G.s(data)], [G.i(len(data))])
        some = [(-1, [])] if name in ("ids", "names", "corrupt", "chain", "solar", "empty") else damages(rng, name, data)
        if name == "ring":                                                              # lists that come back on themselves, at each place
            back = [(-1, [(1024 * (2 * a + 1), struct.pack("<d", 2.0 * b + 2.0))]) for a in range(7) for b in range(7)]
            some = [(-1, []), *back, (-1, [(1024, struct.pack("<d", 3.0))]), (-1, [(76, struct.pack("<i", 14))])]
        for cut, places in some:
            m.row("SpkFile::open", "A", [G.s(name), G.i(cut), *(t for at, w in places for t in (G.i(at), G.s(w)))], opened(patched(data, cut, places)))
        k = SP.SpkFile(data)
        for planet in BODIES:
            m.row("SpkFile::planet_id", "A", [G.s(name), G.e("Planet", planet)], [G.i(k.planet_id(planet))])
        if name.startswith("small") or name.startswith("no format"):
            edge = [-DAY, ulps(-DAY, -1), ulps(-DAY, 1), DAY, ulps(DAY, 1), 0.0, -0.0, -5e-324, 5e-324, DAY / 2.0, ulps(DAY / 2.0, 1), 0.3 * DAY, -0.4 * DAY, 1.5 * DAY, math.nan, math.inf]
            pairs = [(3, 0), (301, 3), (301, 0), (0, 301), (301, 399), (3, 399), (399, 399), (399, 3), (5, 0), (4, 0), (0, 4), (301, 1234), (1234, 1234), (1234, 1235), (0, 0)]
            states(m, rng, name, k, pairs if name == "small" else pairs[:5], edge + [rng.uniform(-DAY, DAY) for _ in range(4)])
        if name.startswith("solar"):
            half = [-10.0 * DAY + 2.0 * DAY * j for j in range(11)]
            states(m, rng, name, k, [(10, 0), (3, 0), (399, 0), (301, 399), (299, 399), (4, 10), (5, 301)], half + [rng.uniform(-10.0 * DAY, 10.0 * DAY) for _ in range(6)])
            dates = [J2000_0, J2000_0 - 9.99, J2000_0 + 10.0, J2000_0 + 10.1, J2000_0 - 10.0, math.nan, math.inf, *(J2000_0 + rng.uniform(-9.9, 9.9) for _ in range(4))]
            apparent(m, name, k, BODIES, dates)
        if name.startswith("lists"):
            states(m, rng, name, k, [(100, 0), (115, 0), (116, 0), (129, 0), (129, 120), (105, 125)], [0.0, DAY, 0.25 * DAY])
        if name == "names":
            states(m, rng, name, k, [(s.target, 0) for s in k.segments], [0.0])
        if name == "corrupt":
            states(m, rng, name, k, [(t, 0) for t in range(10, 26)], [0.0, 1.0, -DAY, 1.5 * DAY, 1e300, -1e308, math.nan])
        if name == "chain":
            states(m, rng, name, k, [(200, 0), (201, 0), (202, 0), (203, 0), (200, 217), (200, 210), (217, 200), (300, 0), (0, 301), (300, 301), (302, 0), (310, 0), (310, 310), (320, 322),
                                     (320, 0), (320, 321), (321, 322), (322, 200)], [0.0, 0.5 * DAY])
        if name == "empty":
            states(m, rng, name, k, [(10, 0), (399, 399), (0, 0)], [0.0])
    # JPL's own
    name, k = "de440s", SP.SpkFile(DE440.read_bytes())
    m.row("SpkFile::open", "A", [G.s(name), G.i(-1)], opened(k.data))
    for planet in BODIES:
        m.row("SpkFile::planet_id", "A", [G.s(name), G.e("Planet", planet)], [G.i(k.planet_id(planet))])
    first, last = k.segments[0].start_et, k.segments[0].end_et
    pairs = [(10, 0), (199, 0), (299, 0), (399, 0), (301, 0), (301, 399), (3, 0), (4, 399), (5, 399), (6, 10), (7, 10), (8, 10), (9, 399), (0, 399), (299, 199), (499, 0), (1, 199)]
    for target, center in pairs:
        i = next((i for i, s in enumerate(k.segments) if s.target == target), 0)
        lay = k.layouts[i]
        joint = lay.init + rng.randrange(lay.n_records) * lay.intlen
        epochs = [0.0, 8455.5 * DAY, first, last, ulps(first, -1), ulps(last, 1), joint, ulps(joint, -1), ulps(joint, 1), *(rng.uniform(first, last) for _ in range(12))]
        states(m, rng, name, k, [(target, center)], epochs)
    dates = [J2000_0, 2460000.5, J2000_0 + first / DAY, J2000_0 + first / DAY + 1.0, J2000_0 + last / DAY, J2000_0 + last / DAY + 1.0, math.nan]
    apparent(m, name, k, BODIES, dates + [rng.uniform(2396759.5, 2506351.5) for _ in range(12)])
    return m
