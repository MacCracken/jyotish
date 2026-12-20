# 004 — Correct rounding, and Rust's float semantics

**Status**: Accepted (D12). P2 verified the functions on 2026-12-20 (below)
**Date**: 2026-12-20

## Context

1.1.0 calls glibc's transcendentals, some of which misround a small fraction of arguments. Cyrius's builtin `sin` and `cos` are within
1 ulp, and their bits differ between x86_64 and aarch64. jyotish adds up thousands of them for one position.

## Decision

- **Every transcendental is correctly rounded in binary64**, through thin private wrappers (`_jyotish_sin`, `_jyotish_atan2`, …) over
  ganita's `_cr` tier. 1.1.0 calls `sin`, `cos`, `sin_cos`, `tan`, `asin`, `acos`, `atan`, `atan2` and `hypot`, and ganita has them
  all, so jyotish needs none of its own.
- `sqrt` is the hardware's, already correctly rounded. `powi(x, 2)` is `x * x`, and no other power is reached.
- **Rust's float rules hold**: `min` and `max` ignore a NaN on either side, `clamp` passes a NaN through, `%` keeps the dividend's
  sign, `rem_euclid` can return the divisor itself for a tiny negative argument, and `as` casts to integers saturate.
- **Operation order is the spec's**, the Kahan sums included, except where ADR 003's truth gate changes a formula.

## Consequences

- **Positive** — the same bits on the three targets.
- **Negative** — a correctly rounded cosine takes about 62 ns (falak's P6), and one evaluation of the Mars series needs 840. P6
  measures what that means for the searches.
- **Neutral** — values differ from 1.1.0's in the last place on some rows. ADR 002 row 10.

## Alternatives considered

- **The builtins.** Rejected: the targets would disagree, and the bits gate could not hold.
- **A faster cosine for the series alone.** Not chosen now: it would be a second standard inside one library. P6's figures can reopen
  it, as a question for the maintainer.

## Update (P2, 2026-12-20)

`scripts/oracle/cr_verify.py` compared 2,268,736 arguments with MPFR on each of the three targets: 0 mismatches, and the same bits everywhere
([`port-parity.md`](../development/port-parity.md)).

## Update (P6, 2026-12-20)

jyotish's own figures, in ns: sin 60.8 (2%), cos 63.3 (2%), sin_cos 80.0 (1%), tan 123.2 (1%), asin 100.2 (2%), acos 83.0 (2%), atan 72.1 (2%), atan2 72.5 (1%), hypot 103.9 (1%), Kahan addition 7.8 (3%), complex product 3.5 (5%). Load average: 1.2, 1.2. The VSOP87D benches carry the cost, as their cosines are one a term; TOP2013 and ELP/MPP02 need a dozen.
The table is in [`port-parity.md`](../development/port-parity.md).
