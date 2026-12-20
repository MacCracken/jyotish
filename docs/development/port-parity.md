# Port parity: the probes' records

What was measured, how, and what it decided. The plan's probe list is [§6](jyotish-port-plan.md). The worst truth rows and the class F
reports join as modules land.

## P1 — the language forms and the tables (2026-12-20, cyrius 6.7.24)

`bash scripts/probes/run.sh`, on x86_64 ELF, aarch64 (qemu) and PE (wine), one target at a time.

**Forms** (`scripts/probes/p1_lang.cyr`): 72 checks on raw bits, 0 failed, with the same output on the three targets.

| What | Decides |
|---|---|
| a 3 × 3 matrix as a record with one `f64[9]` field, row i and column j at `m[3i + j]`; twelve cusps beside scalars; copies, out-pointers over an input, three returned values | D13 stands. A field has one dimension only |
| tables of `u64` patterns read through a `*f64`, −0 and a subnormal among them; `i8`, `u8`, `u16` and `u32` tables | ADR 006 stands |
| a callback as none, a plain function, one with a context it writes to, and a closure that captures an f64 and an address | ADR 007 stands |
| a search over a callback that can refuse, its code handed back | `num::find_root`'s `f(c)?` has the same shape |
| integer division and remainder of negatives, the calendar's largest intermediate, saturating casts; `fmod`, `rem_euclid`, `round`, `fract`, `floor`, `ceil`, `copysign`, `min`, `max`, `clamp`, `total_cmp`; NaN comparisons; positional literals | Rust's rules hold on the stdlib's helpers. Rust's `round` is `f64_round_ties_away`, and its `fract` is `f64_fract_trunc` |
| a binary file written, opened, measured from its end, read at offsets, across its end and past it; big-endian f64s; a missing file | M7 can read a kernel on all three targets |

**One fact that shapes the modules: `p + n` on a `*f64` steps n elements, and `&a + n` steps n bytes.** The first scratch probe mixed them
and overran its stack.

**Tables** (`scripts/probes/p1_tables.py`): 34 tables, 38,896 terms and 157,315 values, each equal to the binary64 of 1.1.0's decimal on
the three targets. TOP2013's 78 sums for each of five planets at three dates, 1520, 2025 and 2500, equal a binary64 model to the bit: 1,170
sums. The self-test flips one bit of one Pluto term, and the probe reports it on every target.

| Target | Every table | The Earth's alone |
|---|---:|---:|
| x86_64 ELF | 838,376 bytes | 23,704 bytes |
| aarch64 | 1,260,176 bytes | 466,056 bytes |
| x86_64 PE | 1,248,768 bytes | 447,488 bytes |

The unused tables are left out on all three. What remains on aarch64 and PE is stdlib code, which the compiler does not remove there. A
program that reads every table prints the `large static data` advisory once; the Earth's prints nothing.

## P2 — the correctly rounded functions (2026-12-20, ganita in cyrius 6.7.24, MPFR 4.2.2)

`scripts/oracle/cr_verify.py`, the full run: **2,268,736 arguments on each of the three targets, 0 mismatches**, and the same bits on every
target.

| Function | Arguments a target |
|---|---:|
| `sin`, `cos`, `sincos` | 250,622 each |
| `tan` | 263,521 |
| `asin`, `acos` | 251,223 each |
| `atan` | 250,021 |
| `atan2`, `hypot` | 250,441 each |

- The arguments are what jyotish passes: b + c·τ of VSOP87D past 10⁵ rad, the Moon's and the nutation's polynomials over ±50 centuries,
  TOP2013's multiples of μT, degrees in radians, the eclipse argument before any reduction, latitudes to the poles, sines beside ±1, places
  in au and eccentricities; and the doubles next to multiples of π/2, every binade and the specials.
- **The script checks itself against the record**: it fails if 1.1.0 calls a transcendental that is not in the list. The held bridge's one
  `powf` is the only one left out. `powi` is x · x: the Moon's `e.powi(n)` is reached only past n = 2, and no term has such a multiplier.
- The self-test (`--tamper`) reports the planted bit and exits 1.

## The reference tools (2026-12-20)

Eleven faults planted in a scratch copy, all caught: a digit of a table term, a digit in a function, a renamed test, a changed message, a
dropped and an altered fact, one bit of a golden result, a dropped row, two errors inside the references' own arithmetic, and a digit
dropped in a ported literal.
