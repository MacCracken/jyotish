# 003 — Three gates: the truth, the bits and the sky

**Status**: Accepted (D3, D4). P7 measured the sky on 2026-12-20 and P4 confirmed K the same day (below).
**Date**: 2026-12-20

## Context

falak holds every function to two gates: the exact mathematics, and the bits of a binary64 model. jyotish needs both, and they are not
enough. Most of its values come from a truncated series or from a search over one, so a function can compute its own formula exactly
and still be wrong about the sky. 1.1.0 has such a case: its planet stations solve for the zero of a two-day difference, and Mercury's
come out up to 17.5 minutes from the zero of its rate (port plan §3.2, S1).

## Decision

1. **Truth**, on the model. The exact mathematics that the function's documentation states, on the same binary64 inputs, in 256-bit
   MPFR. It is written from definitions and cited sources, never from Rust's formula. The model's error must be at most

   `K · (1 ulp of the exact result + the input spread)`

   where the input spread is how far the exact result moves when an input moves by half an ulp. The measuring rules are falak's
   (its ADR 008), and **K starts at its 16**. P4 confirms it over the whole library; it is never raised for one function.

   The truth of a **series** is the same terms summed exactly. The truth of a **search** is the event its documentation names, solved
   on the exact series: a station is where the rate is zero.
2. **Bits**, on the port. The model is the binary64 formula the port uses, every `+ − × ÷ √` IEEE-rounded and every transcendental
   correctly rounded. The port equals it at 0 ulp on x86_64 ELF, x86_64 PE and aarch64.
3. **Sky**, on the port. Apparent places against JPL DE441, from Horizons, within the accuracy 1.1.0 documents:

   | Body | Documented, rms |
   |---|---|
   | Sun | 0.040″ |
   | Moon | 0.039″ |
   | Mercury, Venus, Mars | 0.071″ or better |
   | Jupiter to Neptune | 0.11″ or better |
   | Pluto, 1992–2026 | under 1″ |

   Event times are held to Horizons and to published almanacs, within the accuracy each function documents. **P7 sets those bounds**
   before any module is written.

Who wins, in order: a published definition or constant that 1.1.0 cites; the exact mathematics; then Rust 1.1.0, for everything else:
signatures, guards, check order, defaults, messages and the choice of theory.

**ERFA** is a third reference for precession, nutation and frames: measured, never a golden value's source.

## Consequences

- **Positive** — the port is right about the sky as well as reproducible, and each claim is checked rather than argued.
- **Negative** — every function is written three times: truth, model and port. DE441's ecliptic of date is the IAU 1976/80 one, so some
  0.04″ of every residual is a convention and not an error; the bounds have to carry it.

## Alternatives considered

- **falak's two gates alone.** Rejected for the station error above.
- **1.1.0's test bounds as they are.** Rejected: they sit at 1.5 times what Rust measured, which makes Rust the oracle.

## Update (P7, 2026-12-20)

- **The sky gate compares with DE440 itself, on jyotish's own ecliptic**, by the kernel reader's formulas, which agree with Horizons to 0.12 mas. That takes
  the 0.04″ of Horizons' other ecliptic out of every bound. The figures are in [`port-parity.md`](../development/port-parity.md): 0.010″ rms for Saturn, 0.018″
  for the Moon, 0.038″ for the Sun.
- **The dates are many**: 920 over 1950–2050, and 3,638 for the Moon. 1.1.0's 40 missed the maxima of six bodies.
- The bounds are fixed at M4, from the probe's figures for the tables the port then has, and are not raised afterwards.

## Update (P4, 2026-12-20)

- **K is 16 for every function**: 278 cases, 133,652 rows, none past it.
- A **direction** is measured on the sphere, as a vector is measured as a vector: the pole of a longitude is a convention.
- A number the algorithm itself names and binary64 has to round moves by half an ulp as an input does (falak's `held`): a mean argument at the date, the date light left,
  the argument of each term of a series.
- A **search** may be off by the tolerance it documents, beside K: 1e-8 day for phases, seasons, ingresses and conjunctions of two bodies, 1e-6 day for stations,
  elongations and the Sun's conjunctions and oppositions, 2e-8 day for rising and setting.

## Update (M4, 2026-12-20)

**The sky gate is `scripts/oracle/sky.py`**, a step of `gates.sh`. It builds a program on the bundle, asks it for P7's 11,318 places and compares each with DE440 by
P7's formulas, with nutation taken off. It runs on x86_64 ELF alone, since the bits gate holds the other targets to the same bits. **The bounds are fixed**, each body's
rms and maximum as the port gave them, rounded up in the third decimal of an arcsecond, and are not raised. They are in the script and in
[`port-parity.md`](../development/port-parity.md), beside 1.1.0's figures.
