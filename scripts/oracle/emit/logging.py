"""The golden module `logging`: the level jyotish_log_init takes from JYOTISH_LOG (D8, ADR 002 row 19). Class A. Levels are Rust's
numbers: 0 off, 1 error, 2 warn, 3 info, 4 debug, 5 trace. tests/logging.tcyr replays them, since each needs a first call.
(falak 2.0.1's emit/logging.py, for 1.1.0's one entry point.)"""
import itertools

import golden as G
from emit import logfilter as L

WORDS = ["trace", "debug", "info", "warn", "error", "off", "TRACE", "Debug", "iNFO", "0", "1", "2", "3", "4", "5", "05", "0000000000000000000005"]
REFUSED = ["6", "10", "15", "51", "jyotish=12", "-1", "-0", "1.0", "99999999999999999999999", "+3", "+", " ", "\t", " debug", "debug ", "de bug", "debugg",
           "deb", "warning", "none", "all", "fatal", "Jyotish", "jyotis", "jyotishs", "jyotish::eclipse", "jyotish::eclipse=debug", "jyotish::house=off,jyotish=debug",
           "jyotishs=debug", "other=debug", "debug,other=off", "jyotish =debug", "jyotish= debug", "jyotish=debug ", "jyotish==debug", "jyotish=debug=info",
           "jyotish=6", "jyotish=+", "jyotish=-1", "jyotish=verbose", "=debug", "=", "jyotish:debug", "jyotish[span]=debug", "[span]=debug",
           "jyotish{x}=debug", "debug;info", "debug info", "d\u00e9bug", "ज्योतिष=debug", "debug,verbose", "verbose,debug", "\x00",
           "jyotish=debug,jyotish::riseset=off"]


def emit():
    L.self_checks()
    m = G.Module("logging")
    items = WORDS + ["jyotish", "jyotish="] + ["jyotish=" + w for w in WORDS] + ["jyotish=+3", "jyotish=+5"]
    few = ["", "debug", "error", "off", "jyotish", "jyotish=warn", "jyotish=OFF", "jyotish=+3"]
    values = ["", ",", ",,"] + items + [a + "," + b for a, b in itertools.product(few, few)] + [f"info,{a},{b}," for a, b in itertools.product(few, few)]
    for text in dict.fromkeys(values):
        if L.level(text) is None:
            raise ValueError(f"{text!r} should be read")
    for text in REFUSED:
        if L.level(text) is not None:
            raise ValueError(f"{text!r} should be refused")
    m.row("logging::init", "A", ["n:"], [G.i(L.init(None))], "unset: warn")
    for text in dict.fromkeys(values + REFUSED):
        lv = L.level(text)
        m.row("logging::init", "A", [G.s(text)], [G.i(L.init(text))], "refused: warn" if lv is None else "")
    return m
