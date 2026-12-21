"""What level a `JYOTISH_LOG` value gives jyotish (D8, ADR 002 row 19).

`rust_level` transcribes tracing-subscriber 0.3's EnvFilter (src/filter/env/directive.rs: `Directive::parse` and its order;
builder.rs: `parse`) for directives without spans. 1.1.0's `try_init` reads the variable strictly, `EnvFilter::try_from_env`, and takes
`EnvFilter::new("warn")` when it is unset or does not parse. `level` is the port's: Rust's answer for the lists whose items are level
words and `jyotish` directives, which is one level for the whole library, and a refusal of every other item, so that the default holds.
(falak 2.0.1's emit/logfilter.py; 1.1.0 has no default to pass to it, so the lossy reading is not needed.)
"""
import re

LEVELS = ("off", "error", "warn", "info", "debug", "trace")          # Rust's numbers, which are sakshi's SK_*
ERROR, TRACE = 1, 5
# The modules whose functions have a span or an event: each must be at the same level.
TARGETS = [f"jyotish::{m}" for m in ("delta_t", "eclipse", "event", "house", "jpl", "phase", "phenomena", "planetary", "riseset", "transit")]
WARN = 2                                                             # 1.1.0's default


def level_word(text):
    """LevelFilter::from_str: a number (usize's parse takes a leading `+`), or a name in any ASCII case; None if neither."""
    if re.fullmatch(r"\+?[0-9]+", text, re.ASCII):
        return int(text) if int(text) <= TRACE else None
    name = "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in text)
    return LEVELS.index(name) if name in LEVELS else None


def directive(item):
    """(target or None, level) of one item, or None where Rust refuses it. Spans and fields are not modelled."""
    if item != item.strip() or "[" in item:
        raise ValueError(f"not modelled: {item!r}")
    if item[0] not in "-:_" and not item[0].isalnum():
        return None
    target, eq, word = item.partition("=")
    if eq:
        lv = TRACE if word == "" else level_word(word)
        return None if lv is None else (target, lv)
    lv = level_word(item)
    return (item, TRACE) if lv is None else (None, lv)


def rust_level(text, target, lossy=False):
    """The level EnvFilter gives `target`: 0 (off) when no directive matches. None: the list is refused. With `lossy`, which is
    `EnvFilter::new`, a refused item is passed over, and a list with no directive left is ERROR."""
    found = {}
    for item in filter(None, text.split(",")):
        d = directive(item)
        if d is None and not lossy:
            return None
        if d is not None:
            found[d[0]] = d[1]                                       # an equal directive replaces the earlier one
    if lossy and not found:
        return ERROR
    best = max((t for t in found if t is not None and target.startswith(t)), key=len, default=None)
    return found.get(best, 0)


def understood(item):
    """Whether the port reads the item: a level word, or jyotish and perhaps a level."""
    target, eq, word = item.partition("=")
    if target == "jyotish" and (word == "" or level_word(word) is not None):
        return True
    return not eq and item[0] != "+" and level_word(item) is not None


def one(levels, text):
    assert len(levels) == 1, (text, levels)
    return levels.pop()


def level(text):
    """The port's level for a `JYOTISH_LOG` value, or None: refused, so the default applies."""
    if not all(map(understood, filter(None, text.split(",")))):
        return None
    return one({rust_level(text, t) for t in TARGETS}, text)


def init(text):
    """The level jyotish_log_init sets: JYOTISH_LOG's, or warn when it is unset (None) or refused."""
    lv = None if text is None else level(text)
    return WARN if lv is None else lv


def self_checks():
    for text, want in (("", 0), (",", 0), ("debug", 4), ("DEBUG,info", 3), ("jyotish", 5), ("jyotish=", 5), ("jyotish=off,debug", 0),
                       ("jyotish=debug,jyotish=warn", 2), ("warn,jyotish=+3", 3), ("05", 5), ("6", None), ("+3", None), (" debug", None),
                       ("jyotish::eclipse=debug", None), ("other=debug", None), ("jyo=debug", None), ("debugg", None)):
        assert level(text) == want, (text, level(text))
    assert (init(None), init("6"), init("off"), init("")) == (WARN, WARN, 0, 0)
    # Rust's own answers where the port refuses: a module's level, another library's, and a prefix of the name.
    assert rust_level("jyotish::eclipse=debug", "jyotish::eclipse") == 4 and rust_level("jyotish::eclipse=debug", "jyotish::house") == 0
    assert rust_level("other=debug", "jyotish::house") == 0 and rust_level("jyo=debug", "jyotish::house") == 4
