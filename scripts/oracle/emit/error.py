"""The golden module `error`: JyotishError's Display text, and a message's placeholders (D10). Class A, bytes.

The Display forms of 1.1.0's five variants are read from the spec's own `#[error("…")]` attributes; the port's own two follow them
(ADR 002 rows 3 and 7). (falak 2.0.1's emit/error.py, for jyotish's errors.)
"""
import math
import random
import re

import golden as G
import mpfr_ref as M
import rustsrc as R

TEXTS = ["", "negative longitude", "month 13 not in 1..=12", "Placidus houses undefined at latitude 67.5° (|φ| must be < 66.56°)", "tab\tand newline\n",
         "{} {i} braces", "a" * 300]
VALUES = [-1.0, 0.0, -0.0, math.nan, math.inf, -math.inf, 1e-7, 1e300, -5e-324, 1.7976931348623157e308, 0.1 + 0.2, 1e21, 2451545.0, 66.5607]
OWN = {"OutOfMemory": "out of memory", "Deserialize": "deserialize error"}     # the port's own codes, after 1.1.0's


def shapes():
    """{variant: its Display form}: 1.1.0's from the spec, then the port's own, whose colon comes only with a message."""
    variants = next(e for e in R.enums("error.rs") if e[0] == "JyotishError")[4]
    forms = {name: next(a for a in attrs if a.startswith("error("))[7:-2] for name, _, attrs in variants}
    return {**forms, **{name: kind + "{colon}{0}" for name, kind in OWN.items()}}


def display(name, message):
    """Rust's `{}` of the variant with its message."""
    form = shapes()[name].replace("{colon}", ": " if message else "")
    return form.replace("{0}", message)


def formatted(text, args):
    """The text of src/error.cyr's placeholders, each taking the next argument: f64s, ints and strs."""
    rest = iter(args)
    how = {"{}": G.rust_display, "{i}": str, "{s}": str, **{f"{{:.{n}}}": (lambda n: lambda x: G.rust_fixed(x, n))(n) for n in range(10)}}
    return re.sub(r"\{\}|\{:\.[0-9]\}|\{i\}|\{s\}", lambda m: how[m[0]](next(rest)), text)


def emit():
    m = G.Module("error")
    forms = shapes()
    assert list(forms) == ["InvalidParameter", "MathError", "DateError", "EphemerisError", "Io", "OutOfMemory", "Deserialize"], forms
    assert forms["Io"] == "I/O error: {0}", forms["Io"]
    for name in forms:
        for t in TEXTS:
            m.row("JyotishError::to_string", "A", [G.e("JyotishError", name), G.s(t)], [G.s(display(name, t))])
    rng = random.Random(4102)
    values = VALUES + [M.from_bits(rng.getrandbits(64)) for _ in range(40)] + [M.from_bits(0xFFF8000000000001), 5e-324]
    # 1.1.0's own messages with the most and the rarest placeholders, and what is none
    for text, kinds in (("day {i} not valid for month {i} (max {i})", "iii"), ("second {} not in 0.0..=60.0", "f"),
                        ("Placidus houses undefined at latitude {}° (|φ| must be < {:.2}°)", "ff"), ("no {s}–{s} {s} within {:.0} days", "sssf"),
                        ("observer position ({}, {}) out of range", "ff"), ("{s} is not supported by VSOP87", "s"),
                        ("{}{}{}{}", "ffff"), ("{i}{s}{i}", "isi"), ("{:.0} {:.9} {:.4}", "fff"), ("", ""), ("no placeholder", ""), ("{", ""), ("}{", ""),
                        ("{x} {i", ""), ("{:.5 {:.10}", ""), ("{{}}", "f"), ("{s}", "s"), ("{i}", "i"), ("a{}b", "f")):
        for _ in range(12 if kinds else 1):
            args = [rng.choice(values) if k == "f" else rng.choice((0, 7, -7, 2 ** 63 - 1, -2 ** 63)) if k == "i" else rng.choice(("Mars", "", "ü{}"))
                    for k in kinds]
            m.row("format!", "A", [G.s(text)] + [{"f": G.f, "i": G.i, "s": G.s}[k](a) for k, a in zip(kinds, args)], [G.s(formatted(text, args))])
    return m
