"""P1, the tables (port plan §4, ADR 006): every series table as bit patterns, on x86_64 ELF, aarch64 (qemu) and PE (wine).

    python3 -I -B scripts/probes/p1_tables.py               # three targets, one at a time
    python3 -I -B scripts/probes/p1_tables.py --tamper      # self-test: one bit of one pattern flipped; must report it, exit 1

Checks, on each target:
- every value of every table equals the binary64 of 1.1.0's decimal, by a digest a table over the words the program reads;
- TOP2013's 78 sums of each planet at three dates equal a binary64 model with correctly rounded primitives, to the bit;
- a program that reads every table prints the compiler's `large static data` advisory once and no other warning; one that reads the
  Earth's alone prints none, and its binary is under 64 KB: dead-code elimination left the other tables out.
The tables come from rust-old/, read as text. Once the generator writes them from their publishers' files (after P3), src/ has its own gate.
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "oracle"))

import mpfr_ref as M  # noqa: E402
import rustsrc as R  # noqa: E402

ROOT = HERE.parents[1]
WORK = ROOT / "build" / "probes" / "tables"
TARGETS = {"elf": ([], "", []), "aarch64": (["--aarch64"], "-aarch64", ["qemu-aarch64"]), "pe": (["--win"], ".exe", ["wine"])}
OUTER = ("jupiter", "saturn", "uranus", "neptune", "pluto")
DATES = (0.0249897330595482546, -0.48, 0.5)                       # thousands of years from J2000.0: 2025, 1520 and 2500
SLOTS = 78
MU = (529.6909622785881 - 213.2990811942489) / 880.0
WIDTH = {"u64": 64, "u32": 32, "u16": 16, "u8": 8, "i8": 8}
EARTH = "VSOP_EARTH"


def fnv(words):
    h = 0xCBF29CE484222325
    for w in words:
        h = ((h ^ w & (1 << 64) - 1) * 0x100000001B3) & (1 << 64) - 1
    return h


def signed(w):
    return w if w < 1 << 63 else w - (1 << 64)


def arrays():
    """{name: (element type, values)}, each table of 1.1.0 laid out as the port will have it."""
    out = {}
    for p in OUTER:
        args, terms = R.table(f"top2013/{p}.rs", "ARGS"), R.table(f"top2013/{p}.rs", "TERMS")
        assert sum(n for _, n in args) == len(terms)
        P = p.upper()
        out[f"TOP_{P}_CS"] = ("u64", [M.bits(v) for c, s, _ in terms for v in (c, s)])
        out[f"TOP_{P}_SLOT"] = ("u8", [t[2] for t in terms])
        out[f"TOP_{P}_K"] = ("u32", [k for k, _ in args])
        out[f"TOP_{P}_N"] = ("u16", [n for _, n in args])
    for b in R._BODY:
        names = [t[0] for t in R.tables(f"vsop87/{b}") if not t[0].endswith("_SERIES")]
        out[f"VSOP_{b[:-3].upper()}"] = ("u64", [M.bits(v) for n in names for row in R.table(f"vsop87/{b}", n) for v in row])
    elp = [row for c in "VUR" for k in range(4) for row in R.table("elp2000/data.rs", f"{c}{k}")]
    out["ELP_SC"] = ("u64", [M.bits(v) for _, s, c in elp for v in (s, c)])
    out["ELP_FACTORS"] = ("i8", [v for k, _, _ in elp for pair in k for v in pair])
    for name in ("LUNISOLAR", "PLANETARY"):
        rows = R.table("nutation/iau2000a/tables.rs", name)
        out[f"IAU_{name}_N"] = ("i8", [v for n, _ in rows for v in n])
        out[f"IAU_{name}_A"] = ("u64", [M.bits(v) for _, a in rows for v in a])
    return out


def top2013_sums(p, t):
    """1.1.0's `evaluate`, up to its 78 sums, in binary64 with correctly rounded sines and cosines."""
    def mul(a, b):
        return a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]

    def powers(phi):
        out = [(1.0, 0.0)] * 256
        z = M.cos(phi), M.sin(phi)
        for j in range(1, 16):
            out[j] = mul(out[j - 1], z)
        z = M.cos(16.0 * phi), M.sin(16.0 * phi)
        for j in range(16, 256):
            out[j] = mul(out[j - 16], z)
        return out
    theta = MU * t
    d0, d1, d2 = powers(theta), powers(256.0 * theta), [(1.0, 0.0)] * 8
    z = M.cos(65536.0 * theta), M.sin(65536.0 * theta)
    for j in range(1, 8):
        d2[j] = mul(d2[j - 1], z)
    total, comp, terms = [0.0] * SLOTS, [0.0] * SLOTS, iter(R.table(f"top2013/{p}.rs", "TERMS"))
    for k, n in R.table(f"top2013/{p}.rs", "ARGS"):
        c, s = mul(mul(d0[k & 255], d1[k >> 8 & 255]), d2[k >> 16 & 7])
        for _ in range(n):
            tc, ts, slot = next(terms)
            y = tc * c + ts * s - comp[slot]
            u = total[slot] + y
            comp[slot] = u - total[slot] - y
            total[slot] = u
    return total


DRIVER = """
fn p1t_f64s(p): *f64 { return p; }
fn p1t_u32s(p): *u32 { return p; }
fn p1t_u16s(p): *u16 { return p; }
fn p1t_u8s(p): *u8 { return p; }

fn p1t_mix(h, w): i64 { return (h ^ w) * 0x100000001B3; }

fn p1t_mul(a: *f64, b: *f64, out: *f64): i64 {
    var re: f64 = a[0] * b[0] - a[1] * b[1];
    var im: f64 = a[0] * b[1] + a[1] * b[0];
    out[0] = re;
    out[1] = im;
    return 0;
}

# (cos phi, sin phi)
fn p1t_unit(phi: f64, z: *f64): i64 {
    var s, c = ganita_f64_sincos_cr(phi);
    z[0] = c;
    z[1] = s;
    return 0;
}

# The powers 0 to n - 1 of e^(i phi), in steps of `lane`: 1.1.0's ExpTable.
fn p1t_powers(phi: f64, t: *f64, n): i64 {
    var z: f64[2];
    t[0] = 1.0;
    t[1] = 0.0;
    p1t_unit(phi, &z);
    var j = 1;
    while (j < 16 && j < n) {
        p1t_mul(t + 2 * (j - 1), &z, t + 2 * j);
        j = j + 1;
    }
    if (n <= 16) { return 0; }
    p1t_unit(16.0 * phi, &z);
    while (j < n) {
        p1t_mul(t + 2 * (j - 16), &z, t + 2 * j);
        j = j + 1;
    }
    return 0;
}

# Prints the 78 sums' bits.
fn p1t_top2013(cs: *f64, slot: *u8, k: *u32, n: *u16, count, t: f64): i64 {
    var mu: f64 = (529.6909622785881 - 213.2990811942489) / 880.0;
    var theta: f64 = mu * t;
    var d0: f64[512];
    var d1: f64[512];
    var d2: f64[16];
    p1t_powers(theta, &d0, 256);
    p1t_powers(256.0 * theta, &d1, 256);
    p1t_powers(65536.0 * theta, &d2, 8);
    var sum: f64[78];
    var comp: f64[78];
    for (var i = 0; i < 78; i += 1) {
        sum[i] = 0.0;
        comp[i] = 0.0;
    }
    var q = 0;
    for (var a = 0; a < count; a += 1) {
        var e: f64[2];
        var m = k[a];
        p1t_mul(&d0 + (m & 255) * 16, &d1 + ((m >> 8) & 255) * 16, &e);
        p1t_mul(&e, &d2 + ((m >> 16) & 7) * 16, &e);
        for (var r = n[a]; r > 0; r -= 1) {
            var s = slot[q];
            var y: f64 = cs[2 * q] * e[0] + cs[2 * q + 1] * e[1] - comp[s];
            var u: f64 = sum[s] + y;
            comp[s] = u - sum[s] - y;
            sum[s] = u;
            q = q + 1;
        }
    }
    for (var i = 0; i < 78; i += 1) { println_int(load64(&sum + i * 8)); }
    return 0;
}
"""


def declare(name, ty, values):
    cell = (lambda v: f"0x{v:016X}") if ty == "u64" else str
    lines = [", ".join(map(cell, values[i:i + (6 if ty == "u64" else 24)])) + "," for i in range(0, len(values), 6 if ty == "u64" else 24)]
    return f"var _P1T_{name}: {ty}[{len(values)}] = {{\n    " + "\n    ".join(lines) + "\n};\n"


def digest_lines(tables, names):
    out = []
    for n in names:
        ty, values = tables[n]
        out.append(f"    h = 0xCBF29CE484222325;\n    for (var i = 0; i < {len(values)}; i += 1) {{ h = p1t_mix(h, _P1T_{n}[i]); }}\n    println_int(h);")
    return out


def write(tables):
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "data.cyr").write_text("".join(declare(n, *tables[n]) for n in tables), encoding="utf-8")
    body = digest_lines(tables, tables)
    for p in OUTER:
        P = f"_P1T_TOP_{p.upper()}"
        n = len(tables[f"TOP_{p.upper()}_K"][1])
        body += [f"    p1t_top2013(p1t_f64s(&{P}_CS), p1t_u8s(&{P}_SLOT), p1t_u32s(&{P}_K), p1t_u16s(&{P}_N), {n}, {M_literal(t)});" for t in DATES]
    tail = "    return 0;\n}\n\nvar p1t_status = main();\nsys_exit_group(p1t_status);\n"
    head = f'include "{(WORK / "data.cyr").relative_to(ROOT)}"\n'
    start = "\nfn main(): i64 {\n    alloc_init();\n    var h = 0;\n"
    (WORK / "all.cyr").write_text(head + DRIVER + start + "\n".join(body) + "\n" + tail, encoding="utf-8")
    (WORK / "earth.cyr").write_text(head + DRIVER + start + "\n".join(digest_lines(tables, [EARTH])) + "\n" + tail, encoding="utf-8")


def M_literal(x):
    """x positionally, as a Cyrius literal or its negation."""
    t = format(__import__("decimal").Decimal(repr(abs(x))), "f")
    assert float(t) == abs(x)
    return ("-" if x < 0 else "") + t


def build(target, which, advisories):
    flags, ext, _ = TARGETS[target]
    r = subprocess.run(["cyrius", "build", *flags, str(WORK / f"{which}.cyr"), str(WORK / (which + ext))], cwd=ROOT, capture_output=True, text=True)
    log = r.stdout + r.stderr
    warned = [line for line in log.splitlines() if "warning" in line.lower()]
    big = [line for line in warned if "large static data" in line]
    if r.returncode or len(warned) != advisories or len(big) != advisories:
        print(log[-2000:])
        return f"{which}.cyr on {target}: exit {r.returncode}, {len(warned)} warnings where {advisories} advisory is allowed"
    return None


def run(target, which):
    _, ext, runner = TARGETS[target]
    r = subprocess.run([*runner, str(WORK / (which + ext))], cwd=WORK, capture_output=True, text=True, env=dict(os.environ, WINEDEBUG="-all"))
    return r.returncode, [int(x) & (1 << 64) - 1 for x in r.stdout.split()]


def main(argv):
    if not R.RUST.is_dir():
        print("p1_tables: SKIP rust-old/ is gone, and with it the tables this probe reads")
        return 0
    tables = arrays()
    want = [fnv(v) for _, v in tables.values()]
    names = list(tables)
    sums = [M.bits(x) for p in OUTER for t in DATES for x in top2013_sums(p, t)]
    terms = sum(t[1] for f in R.DATA for t in R.tables(f) if t[0] in ("TERMS", "LUNISOLAR", "PLANETARY") or
                len(t[0]) == 2 and t[0][0] in "LBRVU" and t[0][1].isdigit())
    if "--tamper" in argv:
        ty, v = tables["TOP_PLUTO_CS"]
        tables["TOP_PLUTO_CS"] = (ty, [*v[:9000], v[9000] ^ 1, *v[9001:]])
    write(tables)
    bad = 0
    for target in TARGETS:
        problems = [p for p in (build(target, "all", 1), build(target, "earth", 0)) if p]
        if not problems:
            code, got = run(target, "all")
            if code or len(got) != len(want) + len(sums):
                problems.append(f"exit {code}, {len(got)} numbers of {len(want) + len(sums)}")
            else:
                problems += [f"table {n} differs" for n, g, w in zip(names, got, want) if g != w]
                wrong = sum(g != w for g, w in zip(got[len(want):], sums))
                if wrong:
                    problems.append(f"{wrong} of {len(sums)} TOP2013 sums differ")
            code, got = run(target, "earth")
            if code or got != [want[names.index(EARTH)]]:
                problems.append(f"the Earth's program: exit {code}, {got}")
        size = {w: (WORK / (w + TARGETS[target][1])).stat().st_size for w in ("all", "earth")} if not problems else {}
        if target == "elf" and size and size["earth"] >= 65536:
            problems.append(f"the Earth's program has {size['earth']:,} bytes: the other tables are in it")
        bad += len(problems)
        for p in problems:
            print(f"  {target}: {p}")
        if size:
            print(f"  {target}: {len(want)} tables and {len(sums)} sums to the bit; {size['all']:,} bytes with every table, {size['earth']:,} with the Earth's")
    print(f"p1_tables: {terms:,} terms, {sum(len(v) for _, v in tables.values()):,} values, {len(TARGETS)} targets, {bad} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
