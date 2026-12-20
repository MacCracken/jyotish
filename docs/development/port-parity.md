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

## P3 — the tables and the constants against their sources (2026-12-20)

76 files are pinned by sha256 in `scripts/oracle/published.py`; `published.txt` holds the numbers read from them.

**The tables** (`scripts/oracle/theories.py --check`)

| Theory | Terms | Against |
|---|---|---|
| VSOP87D | 5,334 of 31,577 | the IMCCE's eight files |
| TOP2013 | 29,282 of 336,423, and five mean motions | the IMCCE's `TOP2013.dat` and `TOP2013.f` |
| ELP/MPP02 | 2,928 of 35,901 | the Paris Observatory's six files and the constants of `ELPMPP02.for` |
| IAU 2000A, 2000B | 678 + 687, and 77 | ERFA 2.0.1 |
| observed TT − UT1 | 681 | the USNO's two files |

- **Every term is its source's, to the last bit of its decimal**, and the terms kept are exactly the largest by the documented ranking.
- **The reading is right**: it gives the authors' own check values, 495 of `TOP2013.ctl` and the five places of the Moon in ELP/MPP02's note.
- ELP's amplitudes are computed from its constants. 1.1.0's are within 2 ulp of the exact ones.
- **VSOP87D's truncation misses its documented 0.1″** (`--measure`). 1.1.0's generator looked at 401 dates, 2.5 years apart. On those dates this
  evaluator gives its figures; on 6,000 that share no period, the worst is 0.10″ to 0.16″. The rms stays 0.03″. TOP2013 and ELP/MPP02 hold.

| | Mercury | Venus | Earth | Mars | Jupiter | Saturn | Uranus | Neptune |
|---|---|---|---|---|---|---|---|---|
| worst of L and B | 0.110″ | 0.126″ | 0.135″ | 0.157″ | 0.127″ | 0.126″ | 0.104″ | 0.100″ |

**The constants** (`scripts/oracle/constants.py --check`): all 1,087 numbers of the library are accounted for, function by function and in order.
498 equal their source's, 26 do not and are listed, 118 are guards that no source has, and 445 are of units or form. The self-test changes the
last digit of 466 of them one at a time, and each is reported.

| # | Where | 1.1.0 | The source | What it moves |
|---|---|---|---|---|
| C1 | `gmst_degrees` | Meeus 12.4's rounded degrees | the IAU 1982 definition, in seconds | 1e-4″ now, 2.5e-3″ at 5 centuries |
| C2 | `precession_equatorial_meeus` | degrees to seven places | Meeus 21.3's arcseconds | 1e-4″ a century, 0.02″ at five |
| C3 | `Observer` | b/a = 0.99664719 | WGS-84's 0.996647189335, as its radius is | nothing to see |
| C4 | `vsop87d_to_iau2006` | stops at t³ | the IAU 2006 precession goes on to t⁵ | 0.015″ at 5 centuries, 0.24″ at 10 |
| C5 | the refraction's lowest altitudes | nine decimals | √7.31 − 4.4 and √10.3 − 5.11 | 1e-9° |
| C6 | the standard altitudes | −0.5667°, −0.8333° | −34′ and −50′ | 0.01 s |
| C7 | `equation_of_time` | e without its T² term | Meeus 25.4 | 0.09 s at 5 centuries |
| F4, F5, F6 | the diameters, the aberration, c | | as in the plan | as in the plan |

**The star catalogue** (`--stars`) against the new Hipparcos reduction (van Leeuwen 2007), carried to J2000.0. 1.1.0's proper motions are mostly that
catalogue's to the digit, so it is the source. These are not:

| Star | 1.1.0 | Hipparcos |
|---|---|---|
| **Diphda** | α = 14.6600° | **10.897°: 3.8° away** |
| Rigil Kentaurus | δ = −60.8354° | 5.1″ north |
| Alpheratz, Rasalhague, Markab | α to four decimals | 1.3″, 1.0″ and 0.8″ away |
| Acamar | μα cos δ = −5.24 mas/yr | −52.89: ten times as fast |
| Avior, Rigil Kentaurus | μδ | 8 mas/yr off |

**ΔT before 1955 (F8).** Espenak and Meeus say on the cited page that their values assume a lunar acceleration of −26″/cy², and that for an ephemeris
with −25.858, which is ELP/MPP02's, −0.000012932 (y − 1955)² must be added: −2 s in 1600, −12 s in 1000, −49 s at year 0. That is inside ΔT's own
uncertainty there.

## P7 — every documented accuracy (2026-12-20)

`scripts/probes/p7_accuracy.py`: 1.1.0's formulas and tables in Python against JPL's DE441 through Horizons, DE440 itself, NASA's eclipses and ERFA.

**Apparent places**, rms / max in arcseconds. 1.1.0 measured 40 dates of 1968–2024. This has 514 in the same span, 2,033 for the Moon. The last column
leaves Horizons' ecliptic out of it: both sides are on 1.1.0's.

| Body | Documented | 1968–2024, against Horizons | 1950–2050, against DE440 on one ecliptic |
|---|---|---|---|
| Sun | 0.040 / 0.15 | 0.038 / 0.145 | 0.038 / 0.115 |
| Moon | 0.039 / 0.075 | 0.038 / **0.095** | 0.018 / 0.103 |
| Mercury | 0.044 / 0.19 | 0.041 / 0.192 | 0.040 / 0.167 |
| Venus | 0.071 / 0.44 | 0.064 / 0.414 | 0.062 / 0.389 |
| Mars | 0.053 / 0.23 | 0.057 / **0.369** | 0.058 / 0.390 |
| Jupiter | 0.042 / 0.09 | 0.042 / **0.120** | 0.014 / 0.040 |
| Saturn | 0.044 / 0.09 | 0.043 / **0.104** | 0.010 / 0.045 |
| Uranus | 0.108 / 0.28 | 0.106 / **0.319** | 0.185 / 0.645 |
| Neptune | 0.048 / 0.10 | 0.048 / 0.099 | 0.064 / 0.125 |
| Pluto, 1992–2026 | < 1 | 0.290 / **1.070** | 0.308 / 1.039 |

**Every documented rms holds; six of the maxima do not** (bold): 40 dates were too few to find them. One place is left out, Venus 0.13° from the Sun's
centre and behind it, where the deflection formula says nothing.

**The kernel reader**: 0.12 mas rms and 0.27 mas max against Horizons with each date's frame fitted out. One rotation for 1968–2024 leaves 0.86 mas rms,
and it comes out as 35.3, 21.1 and 47.6 mas, where 1.1.0 has 35.3, 21.1 and 47.5. Its claim holds.

**Event times**, 2024–2026, against DE441

| Event | 1.1.0 | With the repair |
|---|---|---|
| Stations (S1) | Mercury 17.4 min at worst and 8.9 on average, Venus 3.8, Mars 2.7, Jupiter 2.8, Saturn 0.9 | Mercury 0.1 min, Venus 0.2, Mars 0.4; Jupiter 6.5 and Saturn 3.7, where the series' own 0.04″ decides |
| The Moon's rise and set (S2) at 0°, 45° and 60° N | 13, 16 and 30 s at worst | 0.3, 1.8 and 7.5 s |
| The Sun's rise and set (**S3**, new) at the same | 2.1, 3.4 and 5.3 s | 0.1 s: apparent places, apparent sidereal time and the parallax, where 1.1.0 uses geometric places |
| Seasons, lunar phases, greatest elongations | 2.0 s, 0.2 s, 0.4 min | none needed |

**Eclipses of 1901–2100**, 452 solar and 457 lunar: times within 1.2 min. Solar γ is off by 0.0009 rms, as documented (~0.001); **lunar γ by 0.003 rms and
0.007 at most**. Three grazing ones are missed, of magnitude 0.0013, 0.0014 and 0.0047, and two are named by their neighbour's type: 1948 May 9, annular
with 0.9999, as hybrid, and 2015 April 4, total with 1.0008, as partial.

**Against ERFA**: IAU 2000B is within 0.97 mas of 2000A at the pole over 1995–2050, and 2006A within 0.056 mas of 2000A, as documented. The frames agree to
6e-4 mas over 1900–2100. The two-term TDB − TT is within 37 µs.

**The Meeus forms**: the Sun of chapter 25 is within 33″ (documented ~36″). The Moon of chapter 47 has its ≈2″ rms, but **17″ at worst, not ≈6″**; its longitude
is past 6″ on 3.6 % of dates.

**Planted faults**: 11 in the tables and the records, all caught.
