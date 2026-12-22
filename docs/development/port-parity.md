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
- **The script checks itself against the record**: it fails if 1.1.0 calls a transcendental that is not in the list. The bridge's one
  `powf`, of 1.1.0's period, is the only one left out: the bridge has falak's period instead (A26). `powi` is x · x: the Moon's `e.powi(n)` is
  reached only past n = 2, and no term has such a multiplier.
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

## P4 — every function against its exact value (2026-12-20)

`scripts/oracle/truth_check.py .`: 278 cases, 133,652 rows, **none past K = 16**. The worst figures are 14.6 (`aspect.find_aspect`), 13.2 (`aspect.find_all_aspects`), 8.9 (`physical.phase_angle(Moon)`). K stands as it
was, for every function. In the first full run two rows were past it, and both were the cases' fault: whole-sign houses at a sidereal time of exactly 270°, where the ascendant is a
sign's edge to the last bit, and Venus in 2000 BC, whose unreduced longitude the gate did not yet count as a rounded number. The two cases were corrected, and the figures here are of a full run after it (part 5; 30 minutes on 14 workers).

- **The models** (`scripts/oracle/model/`) are held to the Rust text by `model_check.py`: 259 functions, 205 with the spec's literals and calls, 54 that differ as
  listed with a reason. 1.1.0's own form of each changed function is in `model/v110.py`.
- **The exact values** (`scripts/oracle/truth/`) come from definitions and the published files. Their 384-bit values are their 256-bit ones to 2e-62.
- **What is measured as a rounded input**: a number the algorithm itself names, such as a mean anomaly at the date, the date light left a planet, or the argument of
  a series' term (`real.held`, falak's rule). It matters only where the result stands still in time.
- **Rise and set**: 394 days asked whether each event happens, 140 of them not; 0 wrong (`truth/presence.py`).

1.1.0's own formulas in the same gate (`--old`), worst figure, where K allows 16: `ecliptic_to_equatorial` 2,490,000, two directions nearly together by `acos`
22,200,000, `topocentric_moon` 24,900, `gmst_degrees` 279.

**New conflicts**, each an accepted row of [ADR 002](../adr/002-port-api-divergences.md):

| Row | What | Measured |
|---|---|---|
| A12 | a planet's place at jd − τ stays on that date's equinox | Mercury 0.001″, Mars 0.002″, Jupiter 0.005″, Saturn 0.009″, Uranus 0.016″, Neptune 0.025″, Pluto 0.030″. Against DE440, 24 dates of 1990–2035, the mean offset goes from −0.028″ to −0.004″ for Neptune and from −0.009″ to −0.001″ for Saturn |
| A13 | the light-time loop stops a step early | Mercury 0.0039″, Venus 0.0014″, Mars 0.0008″ |
| A14 | Placidus's fixed point stops at 1e-12 rad | 4e-7″ |
| A15 | greatest elongations by golden section | Venus 3.4 s, Mercury 1.9 s |
| A16 | `acos`, `asin` and `tan β` where they lose digits (F1, F2, F3, F7) | 4e-3″ at most |

**Planted faults** (`truth_mutants.py`): each float literal of the models made wrong by 1e-6, then by 1e-3. The survivors are search steps, windows, starts,
tolerances, class boundaries, and terms smaller than a date's rounding; each has its reason in the script. An unchanged model is run as a control, and it found two
results that would have been false.

**The full run** (part 5; 27 minutes on 14 workers) writes `scripts/oracle/mutants.txt`: **636 literals made wrong, 461 caught** (64 of them only at 1e-3), and the
175 that survive each have their reason. Its first full run found five reasons stale, all written from part 4's partial runs: the cases now catch four of
`historic_delta_t`'s year boundaries (1860, 1900, 1920, 1941) and Placidus's starting step, so they were taken out of EXPECTED. The truths at 384 bits equal
those at 256 to 1.9e-62 of the value, over 277 cases.

## P5 — 1.x's JSON (2026-12-20)

`scripts/probes/p5_json.py`, on x86_64 ELF, aarch64 (qemu) and PE (wine): 1,085 documents of the 16 types and 40,021 values written back through bayan, **0 differ**.
The model's float text equals serde_json's recorded text on 15,046 values. 1.1.0 can read a `Star` only from text that lives as long as the program (row 18).

## P6 — the cost (2026-12-20)

`scripts/probes/p6_cost.py`, x86_64 ELF. Load average before and after: 1.2, 1.2.
ns an operation (spread of 7 processes): sin 60.8 (2%), cos 63.3 (2%), sin_cos 80.0 (1%), tan 123.2 (1%), asin 100.2 (2%), acos 83.0 (2%), atan 72.1 (2%), atan2 72.5 (1%), hypot 103.9 (1%), Kahan addition 7.8 (3%), complex product 3.5 (5%).

The floor is the operations a bench makes times their cost; other arithmetic and calls come on top. Rust's column is 1.1.0's own record.

| Bench | Rust 1.1.0 | Operations | floor in Cyrius | floor / Rust |
|---|---:|---|---:|---:|
| `planet_display` | 48 ns | none | 0 ns | 0.0× |
| `planet_serialize` | 43 ns | none | 0 ns | 0.0× |
| `planet_deserialize` | 69 ns | none | 0 ns | 0.0× |
| `gregorian_to_jdn` | 18 ns | none | 0 ns | 0.0× |
| `jdn_to_gregorian` | 11 ns | none | 0 ns | 0.0× |
| `gregorian_to_jd` | 20 ns | none | 0 ns | 0.0× |
| `gmst_degrees` | 34 ns | none | 0 ns | 0.0× |
| `unix_to_jd` | 2 ns | none | 0 ns | 0.0× |
| `delta_t` | 61 ns | none | 0 ns | 0.0× |
| `solar_longitude` | 4.6 µs | 217 cos, 222 Kahan addition, 1 tan, 1 sin_cos | 15.7 µs | 3.4× |
| `solar_position` | 8.6 µs | 360 cos, 370 Kahan addition, 1 tan, 1 sin_cos | 25.9 µs | 3.0× |
| `lunar_longitude` | 15.9 µs | 3,482 complex product, 1,531 Kahan addition, 13 sin_cos | 25.2 µs | 1.6× |
| `lunar_position` | 29.6 µs | 6,663 complex product, 2,963 Kahan addition, 13 sin_cos | 47.6 µs | 1.6× |
| `elp2000_coordinates` | 29.7 µs | 6,663 complex product, 2,963 Kahan addition, 13 sin_cos | 47.6 µs | 1.6× |
| `mars_position` | 29.2 µs | 1,344 cos, 1,365 Kahan addition, 6 sin_cos, 2 tan | 96.7 µs | 3.3× |
| `all_planet_positions` | 206.8 µs | 4,705 cos, 34,475 Kahan addition, 12,293 complex product, 106 sin_cos | 625.2 µs | 3.0× |
| `nutation_components` | 2.6 µs | 77 sin_cos, 154 Kahan addition | 7.4 µs | 2.8× |
| `true_obliquity` | 2.6 µs | 77 sin_cos, 154 Kahan addition | 7.4 µs | 2.8× |
| `nutation_components_2006a` | 118.5 µs | 1,365 sin_cos, 2,730 Kahan addition | 130.6 µs | 1.1× |
| `vsop87_earth` | 12.0 µs | 360 cos, 370 Kahan addition | 25.7 µs | 2.1× |
| `top2013_saturn` | 43.7 µs | 7,163 Kahan addition, 3,151 complex product, 13 sin_cos, 5 atan2 | 68.9 µs | 1.6× |
| `vsop87_jupiter` | 27.8 µs | 866 cos, 879 Kahan addition | 61.7 µs | 2.2× |
| `apparent_mars` | 64.0 µs | 3,318 cos, 3,509 Kahan addition, 130 sin_cos, 20 atan2 | 250.5 µs | 3.9× |
| `apparent_sun` | 14.4 µs | 360 cos, 78 sin_cos, 524 Kahan addition, 1 tan | 33.3 µs | 2.3× |
| `apparent_moon` | 42.8 µs | 3,117 Kahan addition, 6,663 complex product, 90 sin_cos | 54.9 µs | 1.3× |
| `apply_aberration` | 192 ns | 3 sin_cos | 240 ns | 1.2× |
| `light_time_correction` | 133.8 µs | 5,746 cos, 5,830 Kahan addition, 44 sin_cos, 8 tan | 414.7 µs | 3.1× |
| `placidus_houses` | 3.8 µs | 16 sin_cos, 9 tan, 9 asin, 6 atan2 | 4.0 µs | 1.1× |
| `whole_sign_houses` | 284 ns | 3 sin_cos, 2 atan2, 1 tan, 1 cos | 572 ns | 2.0× |
| `sun_rise_set` | 20.2 µs | 1,813 cos, 419 sin_cos, 2,620 Kahan addition, 12 asin | 172.0 µs | 8.5× |
| `next_vernal_equinox` | 122.6 µs | 2,880 cos, 624 sin_cos, 4,192 Kahan addition, 8 tan | 266.1 µs | 2.2× |
| `lunar_phase_angle` | 58.5 µs | 3,333 Kahan addition, 6,663 complex product, 360 cos, 14 sin_cos | 73.5 µs | 1.3× |
| `next_full_moon` | 1.2 ms | 43,329 Kahan addition, 86,619 complex product, 4,680 cos, 182 sin_cos | 955.2 µs | 0.8× |
| `next_solar_eclipse` | 26.2 µs | 3,356 complex product, 1,476 Kahan addition, 46 sin_cos, 34 sin | 29.2 µs | 1.1× |
| `next_lunar_eclipse` | 11.2 µs | 1,678 complex product, 738 Kahan addition, 23 sin_cos, 18 sin | 14.7 µs | 1.3× |
| `elongation_from_sun` | 39.9 µs | 1,524 cos, 1,571 Kahan addition, 57 sin_cos, 21 atan2 | 116.2 µs | 2.9× |
| `next_greatest_elongation_mercury` | 5.2 ms | 185,262 cos, 188,881 Kahan addition, 4,389 sin_cos, 1,617 atan2 | 13.8 ms | 2.6× |
| `next_opposition_mars` | 9.1 ms | 415,614 cos, 420,925 Kahan addition, 6,105 sin_cos, 2,261 atan2 | 30.4 ms | 3.3× |
| `refraction_bennett` | 44 ns | 1 tan | 123 ns | 2.8× |
| `refraction_saemundsson` | 48 ns | 1 tan | 123 ns | 2.6× |
| `refraction_with_conditions` | 56 ns | 1 tan | 123 ns | 2.2× |
| `find_star` | 2.4 µs | none | 0 ns | 0.0× |
| `brightest_stars_10` | 2.4 µs | none | 0 ns | 0.0× |
| `star_position_at` | 42 ns | 1 cos | 63 ns | 1.5× |
| `sidereal_sign` | 3.6 µs | 77 sin_cos, 154 Kahan addition | 7.4 µs | 2.1× |
| `find_all_aspects` | 79 ns | none | 0 ns | 0.0× |
| `daily_motion_mars` | 119.4 µs | 6,636 cos, 7,018 Kahan addition, 260 sin_cos, 40 atan2 | 501.0 µs | 4.2× |
| `next_ingress_mars` | 612.9 µs | 29,862 cos, 31,581 Kahan addition, 1,170 sin_cos, 180 atan2 | 2.3 ms | 3.7× |
| `icrs_to_mean_ecliptic_matrix` | 212 ns | 7 sin_cos, 1 sin | 621 ns | 2.9× |

Run again in part 5, alone on the host after a reboot (load 0.2 before and after): every operation within 3 % of these, so every floor within 3 % too. sin 62.2,
cos 64.0, atan2 73.6 and Kahan addition 8.0 ns.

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

## 2.1.0 part 2: the bridge (2026-12-21)

**`src/orbital.cyr`**, `[lib.orbital]`, as `dist/jyotish-orbital.cyr`: 1.1.0's five functions and its record, on falak 2.1.1's
`falak_mean_to_true_anomaly`, `falak_orbital_elements_new`, `falak_elements_to_state`, `falak_orbital_period` and `falak_vis_viva`, and its
constants. `cyrius distlib --all` writes the bundle and exits 1, since it does not compile alone; `--check` passes, and the gate reads that
both bundles are current and that the core's names none that nothing defines.

**The bits**: `tests/orbital.tcyr` takes jyotish's bundle, falak's and the bridge, and replays `orbital.tsv`'s 806 rows through falak's own
code. All of them are at 0 ulp on x86_64 ELF, with `--bounds`, on aarch64 under qemu, on PE under wine and with the spans compiled in, at the
first run. A row that leaves falak's message or jyotish's behind fails.

**1.1.0's 13 tests and 5 examples** are in the same suite, and beside them:

- the bridge and `jyotish_compute_position_meeus`, one model by two solvers, agree to 1e-10° for every planet in 1850, 2000 and 2050;
- A26's 46.2 s at 1 au, and the NaNs of the period and the speed;
- refusals in 1.1.0's words, with the result as it was, and falak's messages freed;
- every body, and two numbers that are none, at `finite.tcyr`'s sixteen dates: 384 calls, each finite or refused with its reason.

**The sky gate** (`sky.py`, `sky_orbital.cyr`) asks the bridge for each planet's place on P7's 920 dates, 1950–2050, and holds it to DE440's
geometric place, the planet's less the Earth's at the same instant, on the mean ecliptic and equinox of date. Δλ cos β and Δβ are taken
together, as for the apparent places. `TWO_BODY` is fixed from these, rounded up in the last place shown:

| Planet | rms | Bound | Worst | Bound |
|---|---:|---:|---:|---:|
| Mercury | 7.27″ | 7.3″ | 37.28″ | 37.3″ |
| Venus | 10.18″ | 10.2″ | 96.27″ | 96.3″ |
| Mars | 23.49″ | 23.5″ | 175.35″ | 175.4″ |
| Jupiter | 145.54″ | 145.6″ | 634.46″ | 634.5″ |
| Saturn | 242.05″ | 242.1″ | 621.43″ | 621.5″ |
| Uranus | 38.37″ | 38.4″ | 118.05″ | 118.1″ |
| Neptune | 19.72″ | 19.8″ | 59.82″ | 59.9″ |
| Pluto | 19.48″ | 19.5″ | 59.53″ | 59.6″ |

The whole sky run, both tables, takes 7 s.

**The ledgers**: `orbital.rs` lands as 2.1.0's.

- Surface parity: 373 of 373 items, 2.1.0's 6 of 6.
- The test ledger: 566 of 567 ported, nothing held, and one not carried (row 14).
- `literals.py`: 1.1.0's 365.256363 and 1.5 of the period go with A26, and the 2.0 of its vis-viva to `falak_vis_viva`. `gen.py`'s
  `REPLACED` has its two constants, μ☉ (A25) and the au in metres, which are falak's.
- With nothing held, the three scripts lose what they had for it.

**The documents' code**: `doc_code.py` builds a block that calls the bridge on falak's bundle, jyotish's and the bridge's, in the order a
consumer's `cyrius.cyml` gives them. The migration guide's block prints what its comments say. `docs/examples/orbital.cyr` prints, on
each target, what the model gives.

## 2.1.0 part 1: the orbital bridge's truth and model (2026-12-21)

[ADR 008](../adr/008-orbital-bridge-on-falak.md): `orbital`, on falak 2.1.1, vendored into `lib/` by `cyrius deps --features orbital` and pinned in `cyrius.lock`.

**The model.** `model/falak.py` is what the bridge calls of falak 2.1.1, written again from falak's own model at the tag: the elliptic Kepler solver to the true
anomaly, the checked elements, the state they give, the period and the speed, and falak's errors as it displays them. Against falak's model itself, on 16,000 calls
(mean anomalies from 1e-26 to 100, eccentricities up to 1 − 1e-13 with 1 and −0.1 to refuse, states of orbits from 0.3 to 40 au, periods and speeds), none differs, a
refusal's kind included. `model/orbital.py` is the bridge, by 1.1.0's text: `model_check.py` finds its literals and calls 1.1.0's, but the period's and the speed's,
whose 1.1.0 forms are in `v110.py` (A25, A26).

**The truth** (`truth/formulas.py`): Kepler's equation by bisection and then Newton's steps, at 256 bits; the state from the elements, with Ė = n/(1 − e cos E); the
period and the speed in closed form; and the geocentric place by `keplerian`, the meeus tier's own truth, since it is the same model. 19 cases, 3,314 rows: the worst is
4.16, `solve_kepler` beside e = 1, and the rest are under 1.5. None is past K = 16. With every other case, in full: 297 cases, 146,866 rows, none past it.

| 1.1.0's own (`--old`) | Worst, of the bound | Where |
|---|---:|---|
| `orbital_period_days` (A26) | 7.5e9 | 0.77 days in 523,700 |
| `orbital_velocity_km_s` (A25) | 6.1e5 | 5.5e-9 km/s in 62.6 |
| `heliocentric_state`'s velocity (A25) | 57 | 1.3e-12 au a day in 0.0147 |

**The golden rows**: `tests/golden/orbital.tsv`, 806. 174 true anomalies, beside e = 1 among them, and 7 refusals of falak's; for each of the eight planets on 26 dates,
its state and its place, 416 rows; 22 refusals, the Sun's and the Moon's, dates that are not finite or too far, and one date where falak refuses the elements, an
inclination past π; 78 periods and 109 speeds, with what is not positive, not finite and past an f64's range. `modules.txt` does not list the module: the core's replay
has no falak, and the bridge's suite reads it.

**Against DE440**: the model's geocentric places, every 20 days, against DE440's geometric places on the IAU 2006 mean ecliptic of date (`de440s.bsp`, the truth's
rotation). The same harness gives VSOP87D's places to 0.0–0.8″, and Pluto's TOP2013 to 9″.

| Planet | 1850–2050, rms | At most | 2050–2150, rms | At most |
|---|---:|---:|---:|---:|
| Mercury | 10.6″ | 0.85′ | 11.0″ | 0.79′ |
| Venus | 14.6″ | 1.49′ | 14.0″ | 1.14′ |
| Mars | 34.0″ | 3.34′ | 36.7″ | 3.47′ |
| Jupiter | 209.6″ | 10.57′ | 282.9″ | 12.50′ |
| Saturn | 353.1″ | 13.83′ | 771.7″ | 30.45′ |
| Uranus | 51.6″ | 2.11′ | 338.6″ | 12.51′ |
| Neptune | 28.1″ | 1.02′ | 75.8″ | 2.48′ |
| Pluto | 23.6″ | 1.00′ | 55.0″ | 2.16′ |

1.1.0 documents "arcminutes; up to ~10′ for Jupiter and Saturn". Saturn reaches 13.8′ in the span the elements were fitted for, 1800–2050, and 30′ after it. The
method is 1.1.0's and ports as it is; part 2 fixes the sky gate's bounds from the port's own places, which are these to the bit.

**Planted faults**: `truth_mutants.py` makes each of the bridge model's four literals wrong, and the truth gate catches all four. `model/falak.py` is left out:
its numbers are falak's, and the golden rows hold them to falak's own code.
In full: 667 literals, 470 caught and 197 not, each for its recorded reason; none unexplained.

**The records** are written again on these files: the truth's and the mutants', and P2's, since `cyrius.lock` is among its inputs and now pins falak. Its run
is the same: 119,357 arguments on each of three targets, no problems.

## M7 (2026-12-21)

| Module | Rows | What |
|---|---:|---|
| `jpl` | 5,189 | 14 kernels made for it and JPL's DE440. 2,572 openings: each number of the format at its limits and past them, every byte of the FTP string changed, files cut at 14 lengths, summary lists that come back on themselves at every place, names of broken UTF-8, and 700 kernels with bytes changed at random. 1,643 states, on records' joints and the numbers beside them, past a segment's ends, along chains of 16 links and of 17, and of damaged records; 410 apparent places; 150 planets' numbers; and the formulas alone: 197 Chebyshev series, 80 aberrations, 66 of TDB − TT |
| `constants` | +14 | NAIF's numbers, the DAF format's, the au, c and the day |

A state is asked twice in each row, from the file and then from the record held, and the two are the same bits.

**Against JPL Horizons** (DE441), through the port, with DE440 (`tests/jpl_de440.tcyr`): 40 dates from 1968 to 2024. The two ecliptics are 35.34, 21.08 and 47.52 mas
apart about x, y and z, where 1.1.0's documentation has 35, 21 and 48. With that off:

| Body | rms | At most |
|---|---:|---:|
| the Sun | 0.660 mas | 1.61 mas |
| the Moon | 0.664 | 1.96 |
| Mercury | 0.635 | 1.54 |
| Venus | 0.609 | 1.48 |
| Mars | 0.637 | 1.59 |
| Jupiter, by his system's barycentre | 17.9 | 53.3 |
| Saturn, likewise | 22.1 | 44.4 |
| Uranus, likewise | 14.3 | 43.0 |
| Neptune, likewise | 2.5 | 6.3 |

**Planted faults**: fourteen in scratch copies of the module, among them a directory past the file's end, a ring of records not seen, a file left open, a name not freed,
a record held after its read failed, and a cap one too high. The replay, the suite or the fuzzer caught thirteen. The one that was not is an interrupted read (`EINTR`)
taken for a failure: a regular file never gives one, so nothing here tests that line.

## M6 part 5 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `eclipse` | 663 | the kinds' texts and an eclipse's; Meeus's sums for 150 lunations over −20 to 4020, most of them too far from a node; the kind and magnitude for 304 shadows, on each of Meeus's limits and the numbers beside it, north and south; the next eclipse of either sort from 78 dates, the moment of one among them, to 1e300; the eclipses of 39 years, −100000 to 100000 |
| `json` | +196 | `EclipseType` and `Eclipse` as serde_json writes and reads them |

**How far the method goes**: from some 180,000 years off its sums find no eclipse in 50 lunations, and the search says so.

## M6 part 4 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `riseset` | 198 | a fraction brought into the day; the altitude at which the Moon, the Sun and planets rise at several distances; 130 days: 1.1.0's tests', the Moon's February 2024 with a day of no rise, the poles, the edges of polar day, −1000 and 5000, longitudes past a turn, and every body at random over 1500–2500 within 72° of the equator; nine days or places refused, with 1.1.0's messages |

**Against the place at the very moment**, over the Moon's February 2024 at Greenwich: her altitude at rise and set is off the horizon's by at most 1.6e-6°, and her
hour angle at transit is at most 2.8e-6°. What the truth gate holds these times to is a root found on the exact places.

## M6 part 3 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `phenomena` | 175 | the phenomena's texts; the elongation of the eight planets at 14 dates over −1000 to 5000, and at a NaN; Mercury's greatest elongations from hours, days and a hair before one, at it and after it; an opposition of each outer planet and a conjunction of each planet, some from a hair and from about a step before; what is refused, with 1.1.0's messages |
| `stations` | 16 | each planet's next station of either kind |
| `json` | +196 | `Phenomenon` and `PhenomenonEvent` as serde_json writes and reads them |

## M6 part 2 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `transit` | 333 | the states' texts; the ten thresholds; the motion over two days, the rate and the state of the ten bodies at eight dates over −1000 to 5000, at a NaN and at an infinity; 66 ingresses, some of them backward, from the Moon's to Pluto's, and what is refused |
| `station` | 139 | each planet's next station from some weeks before, from two days before and, for some, from just after it, when the planet is retrograde, and from other centuries; its state on 14 days about it, 40 before to 75 after; what is refused |
| `json` | +55 | `MotionState` as serde_json writes and reads it |

**1.1.0's `next_ingress` does not end at a JD of 1e16**: a copy of its loop, stopped after 3,000 steps of a window of 40 days, was still where it began (ADR 002 row 20).

## M6 part 1 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `event` | 174 | the seasons' angles, as 1.1.0 documents them, and texts; each season's next from J2000.0, from the moment of one, the numbers beside it and a little to either side, and from 20 dates over −2000 to 6000, at 1e16, and at 1e300, where there is no longitude; the four of the year of 27 dates, 1e12 and −1e12 among them; NaN and the infinities |
| `synodic` | 134 | the search's step and window for the 90 pairs of bodies; 44 searches: the Sun, the Moon and the planets with each other, pairs with no opposition, one body twice, a NaN, and an infinity, which TOP2013 refuses inside the search |
| `phase` | 506 | the phases' angles and texts; the elongation, the phase and the lunation number at 114 dates, some of them beside a phase; each phase's next from 34 dates, the moment of one, a NaN and an infinity among them; the next four from 20 |
| `json` | +110 | `Season` and `LunarPhase` as serde_json writes and reads them |

## M5 part 4 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `house` | 1,146 | the angles and the four systems at 177 places and times: 1.1.0's tests' and bench's, the equator, no obliquity, 140 more within 66°, 24 just inside the polar circles; Placidus on and past them, and at NaN and the infinities, refused with 1.1.0's messages |
| `aspect` | 902 | the five aspects' angles, as 1.1.0 documents them, orbs and names; the separation, the strongest aspect and all of them for 184 pairs of longitudes, at the orbs' limits and just past them among them; 165 lists of orbs: none, zero, negative, NaN, infinite, the same aspect twice, and equal strengths in both orders |
| `json` | +112 | `HouseSystem` and `AspectKind` as serde_json writes and reads them |

## M5 part 3 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `zodiac` | 919 | the twelve signs' places, cusps, elements and modalities, as 1.1.0 documents them, and the names of the three enums; the tropical sign of 278 longitudes, every cusp from −390° to 750° with the numbers beside it among them; the ayanamsa, mean and true, at 68 dates; 142 longitudes to sidereal, to tropical and to their sidereal signs; NaN and the infinities |
| `json` | +179 | `Sign`, `Element` and `Modality` as serde_json writes and reads them |

## M5 part 2 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `parallax` | 617 | the observer at the equator, both poles, the South Pole's height, Everest and 120 places more; the horizontal parallax from the Earth's own radius to 1e10 km, inside it, at no distance and at the infinities; the Moon from 206 places and moments, at the ecliptic's poles and infinitely far too; her corrected place at 44 dates |
| `physical` | 823 | the four numbers of the ten bodies at 16 dates over 1500–2500, and at NaN; an infinite date refused, with 1.1.0's message; the ten globes; the angle between 157 pairs of directions, equal, opposite and 1e-9° from it among them |

**Against 1.1.0's formulas**: the Moon from the ground, over 3,000 places at her own latitudes, is within 3e-6″, all of it the flattening's digits (A8). The Sun's diameter at J2000.0 is 0.0054″ more
and the Moon's 0.0039″ (A8, F4).

## M5 part 1 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `star` | 428 | the 58 stars, texts and numbers, their Display and their places at three dates, −2000 to 6000, NaN and the infinities; stars at the poles; 109 names looked for, in capitals and small letters, 9 of them no star's; the brightest 0, 1, 3, 10, 57, 58 and more |
| `refraction` | 1,004 | both formulas, both conversions and the one with pressure and temperature at 199 altitudes, the turning points with the numbers beside them among them; no air, no heat, NaN and the infinities |
| `json` | +171 | `Star` as serde_json writes it, and as the port reads it, from any text (ADR 002 row 18) |

**The catalogue** is `constants.py`'s, which P3 checked star by star (A3).

## M4 part 4 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `apparent` | 510 | the apparent places of the ten bodies at 18 dates over 1500–2500 and 1e300, where TOP2013 refuses the second pass of light-time; the places without nutation, the longitudes alone and the geometric places; NaN and an infinity; what is refused, with 1.1.0's messages |
| `json` | +53 | `PositionType` as serde_json writes and reads it |

**The sky gate**, `scripts/oracle/sky.py`: rms / max of Δλ cos β and Δβ in arcseconds against DE440, on one ecliptic and without nutation, over 1950–2050 and for Pluto
over 1992–2026. 1.1.0's are P7's figures for its formulas on the same dates.

| Body | Places | 1.1.0 | The port | Bound |
|---|---:|---|---|---|
| Sun | 920 | 0.038 / 0.115 | 0.036 / 0.120 | 0.036 / 0.121 |
| Moon | 3,638 | 0.018 / 0.103 | 0.018 / 0.103 | 0.018 / 0.103 |
| Mercury | 920 | 0.040 / 0.167 | 0.037 / 0.133 | 0.038 / 0.134 |
| Venus | 919 | 0.062 / 0.389 | 0.050 / 0.230 | 0.051 / 0.230 |
| Mars | 920 | 0.058 / 0.390 | 0.045 / 0.266 | 0.046 / 0.266 |
| Jupiter | 920 | 0.014 / 0.040 | 0.012 / 0.037 | 0.013 / 0.037 |
| Saturn | 920 | 0.010 / 0.045 | 0.008 / 0.041 | 0.009 / 0.041 |
| Uranus | 920 | 0.185 / 0.645 | 0.192 / 0.664 | 0.192 / 0.665 |
| Neptune | 919 | 0.064 / 0.125 | 0.062 / 0.125 | 0.062 / 0.126 |
| Pluto | 322 | 0.308 / 1.039 | 0.297 / 1.012 | 0.298 / 1.013 |

**What moved.** VSOP87D's added terms (A10) take the inner planets' worst places down by a fifth to two fifths. The equinox of now (A12) takes a bias of about 0.02″ off
the outer planets' longitudes: Neptune's mean goes from −0.026″ to −0.004″, Saturn's from −0.006″ to 0.001″, Pluto's from −0.268″ to −0.243″. **Uranus's goes from 0.157″
to 0.171″**: TOP2013, fitted to INPOP10a, has it that far ahead of DE440 over the century, and 1.1.0's error hid a little of it. Over 1968–2024, the span 1.1.0
documents, the port's Uranus is 0.084″ rms, within its 0.108″. Pluto's worst place stays a hundredth of an arcsecond past the 1″ that 1.1.0 documents (A11).

**Planted faults**: three in the bundle, all caught: one pass of light-time in place of six, a planet left on the equinox its light left it on, and a constant of
aberration of 20.55″.

## M4 part 3 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `aberration` | 997 | light-time at 66 distances; the Sun's deflection of 203 directions, 80 of them within 0.1 rad of the Sun, one straight behind it and one a NaN; annual aberration and a place with it added at 258, the ecliptic's poles, −2000 to 6000, NaN and an infinity among them; the light-time correction of 152 orbits; the vector from the Earth at 60 places |

## M4 part 2 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `planetary` | 1,147 | the Earth's place, and each planet's heliocentric place, its place on another date's equinox, its geocentric place and its Keplerian one, at 25 dates over −2000 to 6000 and 1e300; all eight at once at 8 of them; the turn from heliocentric to geocentric 150 times; Kepler's equation at 128 anomalies, among them those it cannot solve; the Sun, the Moon and the dates that are refused, with 1.1.0's messages |
| `nutation` | +108 | the ecliptic precession back to J2000.0, the inverse of the one before it, at the same places |

## M4 part 1 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `sun` | 630 | the Sun's longitude, latitude, distance and position, the equation of time and Meeus's chapter 25 at 90 dates: J2000.0, Meeus 25.a and 47.a, 1500 and 2500, 80 more over −2000 to 6000, 1e300, NaN and the infinities |
| `moon` | 420 | Meeus's chapter 47 at the same kinds of date, 90 of them, and the Moon's own functions, which are ELP/MPP02's, at 30 |

**The equation of time** has the eccentricity's term in t² (A8), which 1.1.0 left out. **Meeus's tables 47.A and 47.B** are 1.1.0's, row for row and in its order.

## M3 part 3 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `elp2000` | 380 | the Moon's longitude, latitude and distance, in km and in au, each alone and the three together, at 76 dates: J2000.0, Meeus 47.a, the five of the theory's Table 8, 1500 and 2500, −3000 and 7000, 60 more over −2000 to 6000, ±1e300, NaN and the infinities |

**The distance's scale**, a0(DE405) / a0(ELP), is 0.999999949826519, the exact quotient rounded once; 1.1.0's quotient of two rounded numbers is
0.9999999498265191, one unit in the last place more (A9). **What a program carries**: 120,104 bytes with `jyotish_elp2000_coordinates` on x86_64 ELF, and no
advisory.

## M3 part 2 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `top2013` | 1,093 | the elliptic variables and the three places of Jupiter to Pluto at 29 dates each: J2000.0, the authors' own, 1500 and 2500, four thousand years either side, ±1e300, and 20 more over −2000 to 6000; each on another date's equinox; the table of e^{ikθ} at 200 multiples; the rectangular coordinates of 124 orbits, one no ellipse among them; the five bodies and the dates that are refused, with 1.1.0's messages |

**The authors' check values** (TOP2013.ctl, as 1.1.0's tests have them) hold: the coordinates of the printed variables to their last digit, and the truncated series
within its budget, 0.05″, 0.1″ for Uranus and 0.5″ for Pluto. **What a program carries**: 658,744 bytes with `jyotish_top2013_planet_heliocentric` on x86_64 ELF.

## M3 part 1 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `vsop87` | 486 | the Earth and the seven other planets at 60 dates each: J2000.0, a thousand years either side of it, 1500 and 2500, 34 between those two and 16 over −2000 to 6000, 1e300, NaN and the infinities; the Sun, the Moon and Pluto refused with 1.1.0's message |

**What a program carries** (x86_64 ELF): 55,624 bytes with `jyotish_vsop87_earth_heliocentric` alone, and no advisory; 217,176 with
`jyotish_vsop87_planet_heliocentric`, which reads the other seven tables, and the advisory once.

## M2 part 3 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `frames` | 3,051 | products, matrix by vector and transposes of 173 matrices: rotations, integers, −0, a NaN, an infinity; R1, R2 and R3 at 128 angles and `rotation_from_vector` at 155 vectors, the zero vector among them; spherical and Cartesian both ways at the poles, the origin, −0, NaN and the infinities; the frame bias, the precession, the ICRS to the mean equator and ecliptic at 147 dates over −2000 to 6000; FK5 and the ICRS both ways at 206 places; VSOP87 to FK5 and to IAU 2006 at 256 |

**ERFA's test values** for bp06 and fk52h hold to 1e-12 and 1e-13 rad, as 1.1.0's tests say. **`vsop87d_to_iau2006`** is 1.1.0's with the two terms more of A6,
0.015″ at 5 centuries from J2000.0.

## M2 part 2 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `nutation` | 2,715 | IAU 2000B and its degrees and true obliquity at 213 dates: Meeus 22.a, J2000.0, ERFA's test date, the IERS 2010 tables' five, half the node's period either side, 150 over 1900–2100 and 50 over −3000 to 7000, NaN and the infinities; IAU 2000A, 2006A and its true obliquity at 70 of them; the precessions at 161 spans: ±0, NaN, the infinities and 150 within ±50 centuries; the frame bias; and the place on the ecliptic at 208, the poles among them |
| `floats` | +1,029 | Rust's `%` of f64s, which IAU 2000A reduces each argument with: the same arguments as `rem_euclid`'s |

**The series** are ERFA 2.0.1's, read from nut00b.c and nut00a.c, where P3 found every one of 1.1.0's terms. **ERFA's own test values**
(`t_erfa_c.c`) for nut00a and nut06a hold to 1e-13 rad, and the IERS 2010 tables' Δψ and Δε to 1 µas, as 1.1.0's tests say.

## M2 part 1 (2026-12-20)

| Module | Rows | What |
|---|---:|---|
| `calendar` | 3,867 | dates both ways in both calendars over ±1e6 years and at i32's and i64's ends, the clamp at ±7.8e11 days, Unix time to ±2^63, dates with times, the sidereal times; 74 refusals, each with 1.1.0's message |
| `delta_t` | 1,939 | every piece of ΔT with each of its boundaries and the ulps beside them, the observed span, the prediction, NaN and the infinities; and the conversions on it |

**ΔT before 1955** is 1.1.0's polynomials less 0.000012932 (y − 1955)², Espenak and Meeus's correction for the lunar acceleration of ELP/MPP02 (A4): 2 s in 1600,
12 s in 1000, 49 s at year 0. Every test of 1.1.0's still passes with it.

## M1 part 3 (2026-12-20)

**`JYOTISH_LOG`**: 223 values against a model of tracing-subscriber 0.3's `EnvFilter` (`scripts/oracle/emit/logfilter.py`, falak's), each the level the port sets:
levels, numbers, `jyotish` and `jyotish=<level>` in every order the model reads, and 57 that the port refuses, among them a module's level, another library's,
blanks around an item and a level past trace. A refused value leaves `warn`, 1.1.0's default.

**The records** (`scripts/oracle/records.py`): the truth gate in full and the presence check, probe P7 and probe P2's quick run, each recorded with the sha256 of
the files it reads. A change to any of them, a planted fault among them, makes the gate's `records` step fail until the run is done again.

## M1 part 2 (2026-12-20)

The replay now has the numbers' texts, the errors and JSON: **16,737 rows, 0 differ**, on x86_64 ELF, ELF with `--bounds`, aarch64 and PE.

| Module | Rows | What |
|---|---:|---|
| `text` | 5,365 | Rust's `{}`, `{:.4}`, `{:.2}` and `{:.0}` of an f64, and serde_json's, from the exact value |
| `error` | 211 | `JyotishError`'s Display text for each variant, and the message builder on 1.1.0's own messages and on odd braces |
| `json` | 1,270 | serde_json's text of 324 f64s; 709 documents read as an f64, 23 as an i64, 67 as a `Planet` and 147 as a `PlanetaryPosition`; 273 refused |
| `planet` | 10 | `Planet`'s Display |

**The reader** is held to a model of serde_json 1.0.157 and serde_derive 1.0.230, the versions 1.1.0's lock pins (`scripts/oracle/emit/jsonread.py`, falak's
transcription of their sources). No document that 1.x reads is refused by the port: the model marks such a row, and none is marked.

**Without memory**: a read and a write of a `PlanetaryPosition` with the allocator refusing at each of its allocations in turn return `JYOTISH_ERR_OUT_OF_MEMORY`,
leave the output as it was and every block given back, and give a reason.

## M1 part 1 (2026-12-20)

**The bits gate opens.** `tests/parity.tcyr` replays the golden corpus that `gen.py` writes from the models: 9,881 rows, **0 differ**, on x86_64 ELF, ELF with
`--bounds`, aarch64 (qemu) and PE (wine), whose outputs are the same text.

| Module | Rows | What |
|---|---:|---|
| `constants` | 3 | π and the factors of `to_radians` and `to_degrees`, as the compiler reads them |
| `math` | 3,009 | the nine transcendentals and `sin_cos`, against MPFR |
| `floats` | 5,369 | Rust's float methods that are no transcendental: `rem_euclid`, `clamp`, `max`, `min`, `total_cmp`, `round`, `fract` and the rest |
| `coords` | 1,251 | the six functions, with the edges of each range: −0, tiny negatives, multiples of the turn, the ecliptic's poles, NaN and the infinities |
| `num` | 249 | Kahan sums, and `find_root` over 180 brackets: a smooth function, a step and one that refuses at its n-th call. Each row has the root and the calls it took |

**Measured, not gated** (`cyrius bench`, `tests/primitives.bcyr`, this host): a call through the bench's dispatch, whose floor is 8 ns, costs sin 80, cos 80, sin_cos
99, tan 148, asin 112, acos 104, atan 93, atan2 92, hypot 125, rem_euclid 16 ns; `normalize_degrees` 18, `mean_obliquity` 12, `ecliptic_to_equatorial` 757; a Kahan
addition 9 ns.

## The gates (part 5, 2026-12-20)

`bash scripts/gates.sh` on a quiet host: **41 steps pass in 28 minutes**, 28 of them the truth gate's (`--rows 200`: 278 cases, 24,887 rows, 8 workers). Two steps wait for M1
and are named as skipped: the bundle, and coverage.

**Planted faults**, in scratch copies of the tree, never the tree itself:

- **One at a time, in the quick checks**: 25 faults, all caught. A landed module with nothing in `src/`, a row of ADR 002 gone, a renamed item the spec has not, a span left open,
  the ledger edited by hand, a due test unported, a marker that names nothing, a bench in a test file or missing from the benchmark table, an open upstream row with no
  request, a stand-in for a row that is not open, a broken link, a name the library has not, a literal's digit, a file with no `# spec:`, an undocumented function, an
  unformatted one, counting with the counting off, one golden bit, the digests, a fact changed or dropped, a recorded published number. `model_check.py` leaves a model's
  module constants and its sourced numbers to the truth gate, which caught both kinds: `BENNETT_MIN_ALT` and the 1000 of `geocentric_params`.
- **All at once, through the whole script**: a changed file in `lib/` stops the run before anything else. Fifteen faults planted together, each aimed at a different step,
  fail every step they were aimed at: the models, the truth gate, the mutant record, the published record, surface parity, both ledgers, the links, the digests, the
  four suites, the scaffold's run, hygiene and the probes.
- **Without the published sources**, as on a runner where a site is down: the models, the truth gate, the tables, the accuracies and the JSON probe are skipped by name,
  and everything else runs.

