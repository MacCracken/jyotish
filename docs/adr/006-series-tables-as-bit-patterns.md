# 006 — The series tables: the same terms, written as bit patterns

**Status**: Accepted (D5, D7). P1 repeated the measurements as a gated script, and P3 audited the terms, on 2026-12-20 (below).
**Date**: 2026-12-20

## Context

VSOP87D, TOP2013, ELP/MPP02 and IAU 2000A come to 38,896 terms in 1.1.0's truncation. cyrius 6.7.24 refuses a compile with more than
16,384 distinct float literals, and TOP2013's table alone passes that.

## Decision

- **The terms are 1.1.0's**, with its truncation bounds. They are regenerated from the original publications at pinned hashes and
  compared with 1.1.0's tables, term by term. More terms are 2.x work.
- **Values are written as 64-bit patterns**, `var _JYOTISH_…: u64[N] = { 0x…, … };`, and read through a `*f64`. Multipliers, slots and
  counts are narrow integer arrays.
- **Only the generator writes them.** It computes each pattern from the published decimal, correctly rounded, and the gate regenerates
  and compares.
- **One bundle.** With `dce = true` a table nothing calls is left out of the binary.

Measured 2026-12-20 in scratch, on x86_64 ELF, x86_64 PE and aarch64: every value equals its decimal's binary64; all tables compile in
0.56 s on x86_64; a program that reads every table is 715 KB there, and one that reads only the Earth's is 24 KB.

## Consequences

- **Positive** — exact values, quick compiles, and a consumer pays for what it uses.
- **Negative**
  - A pattern cannot be checked by eye. The generator's check against the source is the review.
  - A build that reads more than 128 KB of tables prints the compiler's `large static data` advisory. The gate allows that one line, in
    the builds it names.
- **Neutral** — if cyrius raises the literal limit (port plan §8, L1), the generator can write decimals again with no change of value.

## Alternatives considered

- **Float literals.** Refused by the compiler.
- **`[embed]` data files.** Rejected: the string pool is 2 MiB and shared, and every compile would carry every table, used or not.
- **Reading the tables from a file at run time.** Rejected: a library would need an installed data path, and could fail where 1.1.0
  cannot.

## Update (P1, 2026-12-20)

`scripts/probes/p1_tables.py` holds every value on the three targets, and TOP2013's sums for five planets at three dates to the bit. The
binaries of its programs are 838 KB with every table and 24 KB with the Earth's on x86_64 ELF. On aarch64 and PE the unused tables go too, but
the compiler keeps unused stdlib code there: 466 KB and 447 KB ([`port-parity.md`](../development/port-parity.md)).

## Update (P3, 2026-12-20)

Every term is its publisher's, and the ones kept are the largest. **VSOP87D's truncation is not within the 0.1″ it documents**: up to 0.157″, since its
generator sampled 401 dates. Row A10 of [ADR 002](002-port-api-divergences.md), accepted the same day, adds terms until the
bound holds. 1.1.0's terms stay among them, so the comparison
term by term still holds.

## Update (M3, 2026-12-20)

The generator writes the tables of `src/` now, VSOP87D's and TOP2013's among them, and the gate regenerates and compares each. **TOP2013 has a file for each
planet**: `cyrius distlib` 6.7.24 reads at most 1,024 KB of a module, and the five planets' terms come to 1.4 MB of text. The one bundle holds: with both
theories in it, it is 2.0 MB.
