# Changelog

All notable changes to jyotish are documented in this file.

## [2.1.0] — 2026-12-21

The bridge to falak, `orbital` ([ADR 008](docs/adr/008-orbital-bridge-on-falak.md)): 1.1.0's `orbital` feature, on falak 2.1.1, as a bundle of its own. With it the
port has all of 1.1.0.

### Added

- **The bridge, `dist/jyotish-orbital.cyr`** (`src/orbital.cyr`, `[lib.orbital]`): `jyotish_orbital_solve_kepler`, `jyotish_orbital_heliocentric_state`,
  `jyotish_orbital_compute_position`, `jyotish_orbital_period_days`, `jyotish_orbital_velocity_km_s` and `JyotishHeliocentricState`, by falak's Kepler solver and
  conversions. A program lists it after jyotish's bundle and falak's; the [migration guide](docs/guides/migration-2.0.md#the-orbital-bridge-rows-12-a25-a26) has how.
  The core bundle is as it was, and a program that has no bridge pays nothing for it.
- **falak 2.1.1, an optional dependency**: `[deps.falak]` and `[features] orbital` in `cyrius.cyml`, and falak's bundle in `lib/`, so the suites need no flag.
- **The bridge's truth, its model and 806 golden rows**, replayed bit for bit through falak's own code on x86_64, aarch64 and Windows (`tests/orbital.tcyr`), with 1.1.0's
  13 tests and 5 documentation examples, and every body at sixteen dates that a success holds finite numbers.
- **The sky gate holds the bridge too**: 7,360 two-body places of the eight planets against DE440's geometric ones, within bounds fixed from what it gives, from 37″ at
  worst for Mercury to 634″ for Jupiter.
- Benches of the bridge's own, since 1.1.0 has none: 973 ns for `jyotish_orbital_solve_kepler` and 3.13 µs for a place. An example,
  [`docs/examples/orbital.cyr`](docs/examples/orbital.cyr).

### Changed

- **Two of the bridge's values move from 1.1.0's** (A25, A26). The Sun's gravitational parameter is falak's, DE440's, which moves a speed by 8.8e-11 of itself.
  `jyotish_orbital_period_days` is 2π √(a³/μ☉), where 1.1.0's sidereal years made every period 1.47e-6 short: 46 s at 1 au.
- **Nothing is held**: the test ledger counts the bridge's tests and examples as ported, and ADR 002's row 12 says what the bridge became.

## [2.0.1] — 2026-12-21

The audit of 2.0.0 ([2026-12-21](docs/audit/2026-12-21-audit.md)) and its repairs: all sixteen of its findings.

### Fixed

- **A heap overflow.** A `JyotishBuf` that had held a text, or a list of a shorter element, and was then given to `jyotish_eclipses_in_year`, `jyotish_brightest_stars` or
  `jyotish_find_all_aspects` was written past its end: its capacity counted elements, and it counts bytes now. On 2.0.0, use a new buffer for each kind of thing.
- **A success holds finite numbers** (ADR 002 row 22). 26 functions returned `JYOTISH_ERR_NONE` with a NaN or an infinity for a date that is none, that passes an f64's
  range, or that is past what TOP2013 has an orbit for, such as Pluto's after the year 16,000. They refuse now, say why, and leave the result as it was. A JPL kernel's
  record without a state, and a body at the Earth's place, are `JYOTISH_ERR_EPHEMERIS`.
- **`jyotish_correct_lunar_position`** is all on the true equinox (A17), which moves the Moon from a place on the Earth by up to 0.12″.
- **`jyotish_angular_separation`** is the same to the bit whichever longitude comes first (A18), and the aspects with it.
- **A search asked again from its answer gives the next event** (A19). It gave the same one about half the time, and `jyotish_next_ingress` of the Sun gave it for ever.
  An event within 2 ms of the date asked from counts as that date's own; for stations, greatest elongations, and conjunctions and oppositions with the Sun, 0.2 s.
- **No event is passed over**: two within one step of a search, as when Mercury turns back past Venus or over a sign's edge (A21); and conjunctions and oppositions of Mars with
  Mercury, Venus and Jupiter after the longest waits, up to 985 days, which were refused (A20). From 2026-12-21, Mars and Jupiter meet on 2029-07-19.
- **`jyotish_ascendant`** past the polar circles is the point that rises at every sidereal time (A22). It was the one that sets for 17 % of the day at Tromsø, and Equal,
  Whole Sign and Porphyry houses went by it.
- **`jyotish_rise_set_transit`** finds stays above or below the horizon of under ten minutes, by the first and last days of a polar night or day (A23).
- **Eclipses far off** (A24): none is skipped from the year −55,502 to 25,501, and outside of that, where Meeus's formulas mean nothing, the searches and
  `jyotish_eclipses_in_year` are `JYOTISH_ERR_EPHEMERIS`. The last gave an empty list for the year 100,000, with success.
- Every search but the eclipses' refuses a date too far for an f64 to tell its minutes, some 24 billion years (row 20). Some gave the date itself for the event.
- `jyotish_topocentric_moon` refuses a distance that is not positive, where it gave a place. `jyotish_delta_t` is no NaN some 10¹⁵⁴ years ago.
- Fourteen comments, and the migration guide on what a function does with a buffer that is not empty.

### Added

- `tests/buffers.tcyr`, one buffer for everything in every order, and `tests/finite.tcyr`, 20 functions at sixteen hard dates. The kernels' fuzzer holds every success to be
  finite, and the truth gate draws small separations.
- `tests/searches.tcyr`: twenty searches asked again from their answers, close pairs, longest waits, the Ascendant from pole to pole and short stays. The truth gate holds that
  each search gives the first event after its date, and looks at the days when a body only just clears the horizon.

## [2.0.0] — 2026-12-21

The port of the Rust crate 1.1.0 to Cyrius ([port plan](docs/development/jyotish-port-plan.md)): every module but the falak bridge, held by three accuracy gates, and the
same to the bit on x86_64, aarch64 and Windows.

### Breaking

- **jyotish is a Cyrius library.** The Rust crate ends at 1.1.0, on crates.io. Names, results, errors, callbacks and memory are written another way, and 16 corrections
  move values: the [migration guide](docs/guides/migration-2.0.md) takes them one by one, and [ADR 002](docs/adr/002-port-api-divergences.md) has what each moves.
- **The `orbital` feature is not in 2.0.0.** It comes back as a bridge to falak, on its own.

### Added

- **M0 part 1, the scaffold** (`cyrius port`, toolchain 6.7.24): `cyrius.cyml` and its lock, the vendored stdlib leaves in `lib/`, the
  scaffold binary and its test, bench and fuzz stubs, and Cyrius CI and release workflows.
- ADRs 001–007: the port and its decisions, the divergence register, the three accuracy gates, correct rounding, JSON compatibility, the
  series tables, and the light-time callbacks' shape.
- `docs/benchmarks-rust-v-cyrius.md`, holding 1.1.0's recorded 49 benchmarks as the Rust column.
- **M0 part 2, the reference core** (`scripts/oracle/`, Python and MPFR, no Rust): correctly rounded primitives, the golden row format, the
  generator, the literal checker, and 511 recorded facts of 1.1.0's text.
- **Probes P1 and P2**: the language forms and all 38,896 series terms hold on three targets, and ganita's nine functions match MPFR on
  2,268,736 arguments a target. `math` and `ganita` join the manifest with them.
- **Probes P3 and P7**: every series term and every constant of 1.1.0 against its published source, and every accuracy it documents against JPL's DE440 and
  DE441, NASA's eclipse catalogue and ERFA. The conflicts found are rows A1–A11 of ADR 002.

- **Probes P4, P5 and P6**: every function as a binary64 model and at 256 bits, 133,652 rows within K = 16; 1.x's JSON for 16 types, byte for byte on three targets;
  the cost of the 49 benches. The conflicts found are rows A12–A16 of ADR 002, and API rows 17 and 18.
- **M0 part 5, the gates** (`scripts/gates.sh`, which CI runs whole): the lock, the reference, the truth gate, the suites on three targets, the probes, hygiene
  and the audit. With it come surface parity (373 items of 1.1.0, each with its Cyrius name or an ADR 002 row), the ledger of 1.1.0's 404 tests, 114
  documentation examples and 49 benches, the upstream ledger, and a check of every link.
- `scripts/oracle/mutants.txt`, the record of the full mutant run: 636 literals of the models made wrong, 461 caught, every survivor explained.
- **M1 part 1, the foundation's numbers**: `dist/jyotish.cyr`, the one bundle, with `src/mathx.cyr` (the 26 float methods 1.1.0 calls: ganita's correctly
  rounded transcendentals and Rust's float rules), `src/num.cyr` (Kahan's sum and the root finder every search uses), `src/coords.cyr` and the generated
  `src/constants.cyr`. 9,881 golden rows replay bit for bit on x86_64 ELF, aarch64 and PE, and 1.1.0's 9 tests of `num` and `coords` are ported.
- **M1 part 2, errors and JSON**: `src/error.cyr` (D10's codes, `JyotishError`'s text byte for byte, and the message builder), `src/owned.cyr`,
  `src/numtext.cyr`, `src/json.cyr` (the parts of serde_json's form, both ways) and `src/planet.cyr` (`Planet` and `PlanetaryPosition`, with their JSON). 16,737
  golden rows replay bit for bit on three targets, JSON both ways among them; 1.1.0's 8 tests of `error` and `planet` and its 3 benches of a body are ported.
- **M1 part 3, logging**: `src/logging.cyr` under `-D JYOTISH_LOGGING`, with sakshi: `jyotish_log_init` reads `JYOTISH_LOG`, `warn` by default, and the span
  helper the instrumented functions will use. M1's public surface is whole.
- `scripts/oracle/records.py`: the oracle's long runs (the truth gate in full, the presence check, probes P2 and P7) are recorded with the sha256 of their
  inputs and checked by the gate, as the mutants are, so `gates.sh` and CI take minutes instead of the half hour a full truth run takes.
- **M2 part 1, dates and ΔT**: `src/calendar.cyr` and `src/delta_t.cyr`, with the USNO's observations as a generated table and each module's constants
  generated from their sources. GMST takes the IAU 1982 definition's numbers in full (ADR 002 A8), and ΔT before 1955 carries Espenak and Meeus's correction
  for ELP/MPP02's lunar acceleration (A4). 1.1.0's 38 tests of the two modules and its six benches of them are ported.
- **M2 part 2, nutation and precession**: `src/nutation.cyr`, with IAU 2000B, 2000A and 2006A, the IAU 2006 precession, the frame bias and Meeus's forms,
  and `src/nutation_tables.cyr`, ERFA 2.0.1's three series generated with ERFA's notice. The ecliptic place's latitude is taken by atan2 (ADR 002 A16), and
  Meeus 21.3 keeps its arcseconds (A8). 2,715 golden rows replay bit for bit; 1.1.0's 25 tests of the two modules and its three benches are ported. IAU 2000B
  takes 9.0 µs here (1.1.0's record: 2.6 µs) and 2006A 186 µs (118 µs).
- **M2 part 3, the reference frames**: `src/frames.cyr`, with the frame bias, the IAU 2006 precession matrix and the ties of the ICRS, FK5 and VSOP87.
  `vsop87d_to_iau2006` takes the whole difference of the two precessions, to t⁵ (ADR 002 A6), and a matrix is `JyotishMatrix3`. 3,051 golden rows replay bit for
  bit; 1.1.0's 5 tests of the module and its bench are ported (943 ns, where 1.1.0's record is 212 ns). M2 is whole.
- **M3 part 1, VSOP87D**: `src/vsop87.cyr` and its generated `src/vsop87_tables.cyr`, 5,880 terms from the IMCCE's files: 1.1.0's, and the 546 that hold the 0.1″
  it documents (ADR 002 A10). 486 golden rows replay bit for bit; 1.1.0's 6 tests of the module and its two benches are ported. The Earth takes 26.0 µs (1.1.0's
  record: 12.0 µs) and Jupiter 62.7 µs (27.8 µs). A program that reads the Earth's place alone carries no other planet's terms.
- **M3 part 2, TOP2013**: `src/top2013.cyr`, Jupiter to Pluto, with its 29,282 terms generated from the IMCCE's file, one table file for each planet. 1,093 golden
  rows replay bit for bit; 1.1.0's 10 tests of the module, the authors' check values and DE441's vectors among them, and its bench are ported. Saturn takes
  71.4 µs (1.1.0's record: 43.7 µs).
- **M3 part 3, ELP/MPP02**: `src/elp2000.cyr`, the Moon's place, with its 2,915 terms generated from the Paris Observatory's files, computed exactly and rounded
  once (ADR 002 A9). 380 golden rows replay bit for bit; 1.1.0's 6 tests of the module, the theory's own check values and DE441's among them, and its bench are
  ported (68.3 µs, where 1.1.0's record is 29.7 µs). M3 is whole.
- **M4 part 1, the Sun and the Moon**: `src/sun.cyr` and `src/moon.cyr`, with Meeus's chapters 25 and 47 and his tables 47.A and 47.B generated. The equation of
  time takes the whole of Meeus's eccentricity (ADR 002 A8). 1,050 golden rows replay bit for bit; 1.1.0's 15 tests of the two modules and their four benches are
  ported.
- **M4 part 2, the planets**: `src/planetary.cyr`, the geocentric places of Mercury to Pluto, one or all eight, and those of the Keplerian orbits with JPL's mean
  elements, generated. The Earth is evaluated once for all eight. 1.1.0's event of a Kepler solver that does not converge is in, under `-D JYOTISH_LOGGING`. 1,255
  golden rows replay bit for bit; 1.1.0's 12 tests of the module and its two benches are ported.
- **M4 part 3, light-time and aberration**: `src/aberration.cyr`. `jyotish_annual_aberration` and `jyotish_apply_aberration` take the date, for the Earth's orbit of
  the date (ADR 002 A7, row 17), and `jyotish_light_time_correction` takes two callbacks with a context each (ADR 007). 997 golden rows replay bit for bit;
  1.1.0's 6 tests of the module and its two benches are ported.
- **M4 part 4, apparent places**: `src/apparent.cyr`, with a planet's place on the equinox of now (ADR 002 A12) and its light-time to 1e-9 day (A13). 510 golden rows
  replay bit for bit; 1.1.0's 10 tests of the module, its 5 against JPL Horizons and its three benches are ported. M4 is whole.
- **The sky gate** (`scripts/oracle/sky.py`, ADR 003): 11,318 apparent places of ten bodies against JPL's DE440, within bounds fixed from what the port gives. Over
  1950–2050 it is 0.036″ rms for the Sun, 0.018″ for the Moon, 0.037″ to 0.051″ for Mercury to Mars, 0.008″ to 0.012″ for Saturn and Jupiter, 0.192″ for Uranus and
  0.062″ for Neptune, and 0.297″ for Pluto over 1992–2026.
- **M5 part 1, the stars and refraction**: `src/star.cyr`, with the 58 navigational stars from the new Hipparcos reduction (ADR 002 A3), and `src/refraction.cyr`
  (A8). `jyotish_find_star` gives a star's number in the catalogue and `jyotish_navigational_star` the star, which borrows its names. 1,603 golden rows replay bit for
  bit; 1.1.0's 29 tests of the two modules and their six benches are ported.
- **M5 part 2, parallax and the bodies' looks**: `src/parallax.cyr`, with the observer on WGS-84 in full (ADR 002 A8) and the Moon from the ground by vectors (A16),
  and `src/physical.cyr`: apparent diameters (A8), elongations, phase angles (A16) and the lit part of a disk. 1,440 golden rows replay bit for bit; 1.1.0's 32 tests
  of the two modules are ported.
- **M5 part 3, the zodiac**: `src/zodiac.cyr`, with the twelve signs, their elements, modalities, names and JSON, and the Lahiri ayanamsa, mean and true. 1,098 golden
  rows replay bit for bit; 1.1.0's 14 tests of the module and its bench are ported.
- **M5 part 4, houses and aspects**: `src/house.cyr`, with the Ascendant, the Midheaven and the houses of Placidus, by Newton's method (ADR 002 A14), Equal, Whole Sign
  and Porphyry, and `src/aspect.cyr`, with the five aspects, their orbs and strengths. 2,160 golden rows replay bit for bit; 1.1.0's 27 tests of the two modules and
  their three benches are ported. M5 is whole.
- **M6 part 1, the seasons, meetings and phases**: `src/event.cyr`, with the equinoxes, solstices, conjunctions and oppositions, and `src/phase.cyr`, with the Moon's
  phases and Brown's lunation number. 924 golden rows replay bit for bit; 1.1.0's 29 tests of the two modules and their three benches are ported.
- **M6 part 2, motion, stations and ingresses**: `src/transit.cyr`, with a planet's station at the zero of its rate (ADR 002 A1). `next_ingress` refuses a JD so large
  that 1.1.0's never returns (row 20). 527 golden rows replay bit for bit; 1.1.0's 14 tests of the module and its two benches are ported.
- **M6 part 3, the planets beside the Sun**: `src/phenomena.cyr`, with elongations (ADR 002 A16), greatest elongations at the zero of their rate (A15), stations (A1),
  oppositions and conjunctions. 387 golden rows replay bit for bit; 1.1.0's 22 tests of the module and its three benches are ported.
- **M6 part 4, rise, transit and set**: `src/riseset.cyr`, on apparent places through the day and each body's own parallax (ADR 002 A2 and A5): times move by up to 30 s
  for the Moon and 5 s for the Sun at 60° N. 198 golden rows replay bit for bit; 1.1.0's 11 tests of the module and its bench are ported.
- **M6 part 5, eclipses**: `src/eclipse.cyr`, solar and lunar, by Meeus's chapter 54. The next solar eclipse takes 3.2 µs, where 1.1.0's takes 26, and the next lunar
  one 1.7 µs, where it takes 11. 859 golden rows replay bit for bit; 1.1.0's 16 tests of the module and its two benches are ported. M6 is whole.
- **M7, JPL's kernels**: `src/jpl.cyr`, the reader of NAIF's SPK kernels: DE440, DE441 and their like, in either byte order, a record at a time, with the states of any
  two bodies in them and apparent places at Horizons' 0.7 mas for the Sun, the Moon and the inner planets. Every place a file names is checked against its length
  before it is read. An open kernel belongs to one thread, without 1.1.0's lock (ADR 002 row 14), and holds a file, which `jyotish_spk_file_drop` closes. 5,203 golden
  rows replay bit for bit, 2,572 of them kernels opened whole or damaged; 20,000 damaged kernels are fuzzed; 17 of 1.1.0's 18 tests are ported, the other being that
  its type is `Send` and `Sync`. Every module of 1.1.0 but the falak bridge is ported now.
- **M8 part 1, the last tests**: 1.1.0's 24 integration tests and 109 of its 114 documentation examples, on the bundle and by public names alone; the other five are the
  falak bridge's. The gate now fails on any item, test, example, bench or literal of 1.1.0 that is neither ported nor dropped by a row of ADR 002.
- **M8 part 2, the release's documents**: the [migration guide](docs/guides/migration-2.0.md), the [starting guide](docs/guides/getting-started.md), a README for 2.0.0 with
  what the sky gate measures, and two runnable [examples](docs/examples/), 1.1.0's own two programs, whose output the gates compare with the accurate model's on three
  targets. `scripts/doc_code.py` builds and runs every piece of Cyrius in the README and the guides.

### Changed

- `scripts/gates.sh` runs the suites and benches with `-v` and allows the compiler's `large static data` advisory once in each build it names, as ADR 006 says:
  the golden replay, which is to read every table, and the test and bench of each large series. Any other build that prints it fails the gate.
- The Rust 1.1.0 crate moved to `rust-old/`, unchanged. It is the port's functional spec, read as text and never built.
- `CLAUDE.md`, `CONTRIBUTING.md`, the README, the roadmap and the module map describe the port. The last two moved to
  `docs/development/roadmap.md` and `docs/architecture/overview.md`.

- **The release workflow** publishes the source tarball, the bundle with its dependency sidecar, and their checksums, in place of the scaffold binary. It builds from the
  committed `lib/`, refuses a bundle that is not `src/`'s, and refuses a tag with no section in this file.

### Removed

- `.claude/worktrees/falak`, a tracked link to an absolute path on one machine. It made takumi refuse the source archive.

## [1.1.0] — 2026-12-12

The final Rust release of jyotish: the 1.1.0 roadmap (higher-accuracy
theories, observed ΔT, frame ties, JPL ephemeris support).

### Added

- **frames** — new module: ICRS frame-bias matrix, IAU 2006 precession matrix,
  ICRS → mean equator / ecliptic of date, FK5 ↔ ICRS (SOFA `fk5hip`
  orientation), and the VSOP87 → FK5 correction (Meeus 32.3). Verified against
  ERFA `bp06` (bias, precession and combined matrices to 0.2 mas) and `fk52h`.
- **zodiac** — `lahiri_ayanamsa_true` (mean ayanamsa + nutation in longitude).
- **jpl** (new `jpl` feature, no dependencies) — reads JPL DE ephemerides
  (DE440/DE441…) from NAIF SPK kernels in safe Rust: DAF parsing in both byte
  orders, segment types 2 and 3, record-at-a-time I/O with a per-segment cache
  (32 MB–1.6 GB kernels are never read whole), automatic chaining through
  barycentres, `state`/`state_et`, and `SpkFile::apparent_position` (light-time,
  solar light deflection, relativistic aberration, ICRS → ecliptic of date,
  nutation). With `de440s.bsp`, barycentric states are bit-identical to JPL
  Horizons and apparent positions of the Sun, Moon and inner planets agree to
  0.66 mas rms once Horizons' IAU 1976/80 ecliptic-of-date convention is
  accounted for (a fixed ~50 mas rotation from the IAU 2006 frame used here).
  `tests/jpl.rs` runs against a real kernel when `JYOTISH_SPK` is set.
- **nutation** — full IAU 2000A (MHB2000: 678 luni-solar + 687 planetary
  terms) as `nutation_components_2000a`, its IAU 2006 adjustment
  `nutation_components_2006a`, and `true_obliquity_2006a`. Tables generated by
  `scripts/gen-iau2000a.py` from ERFA `nut00a.c` (BSD-3 notice retained);
  matches the ERFA test vectors to 1e-18 rad and the IERS 2010 tables to
  < 1 µas. IAU 2000B stays the default in the apparent-position pipeline
  (2000A − 2000B ≤ 1 mas at the pole over 1995–2050, at ~25× the cost).

### Changed

- **Outer planets: TOP2013.** Jupiter, Saturn, Uranus, Neptune and Pluto now
  come from IMCCE's TOP2013 (Simon et al. 2013, fitted to INPOP10a), generated
  by `scripts/gen-top2013.py` (which reproduces all 990 check values of
  `TOP2013.ctl`) and truncated to 0.05″ (0.1″ Uranus, 0.5″ Pluto) over
  1500–2500 CE; new public module `top2013`. Apparent positions vs DE441:
  Jupiter 0.19″ → 0.042″ rms, Saturn 0.19″ → 0.044″, Uranus 0.31″ → 0.11″,
  Neptune 0.63″ → 0.048″, **Pluto ~40″ → < 1″** (Keplerian elements are no
  longer used for it). `vsop87::planet_heliocentric` is unchanged.
- **One frame for everything.** VSOP87D positions (the Earth/Sun and
  Mercury–Mars) are now brought onto the crate's common frame by
  `frames::vsop87d_to_iau2006`: the VSOP87 → FK5 correction (Meeus 32.3) and
  the 0.30″/century difference between VSOP87D's IAU 1976 precession and the
  IAU 2006 precession used by TOP2013, ELP/MPP02 and the JPL reader. Sun vs
  DE441: 0.093″ → 0.040″ rms; Mercury 0.095″ → 0.044″, Venus 0.110″ → 0.071″,
  Mars 0.106″ → 0.053″. `sun::*` return the corrected values; the raw theory
  stays available from `vsop87`.
- **apparent** — planetary apparent positions now include gravitational light
  deflection by the Sun (SOFA `iauLd`; shared with the JPL reader), which
  matters near conjunction (Neptune's worst DE441 residual 1.04″ → 0.10″).
- **moon / elp2000** — the Moon is now **ELP/MPP02** (Chapront & Francou 2003,
  LLR-fitted constants), generated by `scripts/gen-elpmpp02.py` from the
  official SYRTE/Paris Observatory files (the generator refuses to run unless
  it reproduces the ten check values of the explanatory note) and truncated to
  ≤0.1″ / 0.2 km over 1500–2500 CE (2928 of 35 901 terms). Apparent Moon vs
  DE441: **0.039″ rms / 0.075″ max** (was 2.0″ / 6.3″ with the Meeus Ch. 47
  series, which stays available as `moon::lunar_*_meeus` under the `meeus`
  feature). `apparent_moon` now applies the Moon's ~1.3 s light-time
  explicitly (ELP/MPP02 is geometric). A Moon position costs a few
  microseconds; `elp2000::lunar_coordinates` evaluates all three coordinates
  in one pass, and rise/set, parallax and physical ephemerides now use it.
- **delta_t** — ΔT from the U.S. Naval Observatory's observed values for 1955.0
  to the latest observation (2026-10; half-yearly to 1973, monthly after),
  generated by the new `scripts/gen-deltat.py`; after it, a smooth cubic
  prediction that keeps the observed value and trend and joins the long-term
  parabola at 2150 (≈ 69.9 s in 2030). Espenak–Meeus 2006 remains before 1955.
  The old 2005–2050 polynomial over-predicted 2024 by 4.7 s.
- **zodiac** — the Lahiri ayanamsa now follows its official definition:
  23°15′00.658″ (true) on 1956 March 21 less nutation, carried to J2000.0 with
  IAU 1976 precession and on with IAU 2006 — the Swiss Ephemeris
  `SE_SIDM_LAHIRI` convention. 23.857 09° at J2000.0 (was a rounded 23.85°,
  25″ low). `tropical_to_sidereal`, `sidereal_to_tropical` and `sidereal_sign`
  now subtract the *true* ayanamsa, matching the crate's apparent
  (true-equinox) longitudes.
- **coords** — `mean_obliquity` is IAU 2006 (84381.406″ at J2000.0), consistent
  with the IAU 2006 precession; it was IAU 1980 (0.042″ larger).
- **tests/accuracy.rs** — regression bounds tightened to the new accuracy
  (≈1.5× measured); documents that Horizons' "ecliptic of date" is the
  IAU 1976/80 one, a fixed ~50 mas rotation from the IAU 2006 frame used here.

### Performance

Interleaved A/B against 1.0.1 on a heavily loaded machine (relative figures):

- **The Moon costs more**: a full ELP/MPP02 position is ~5× the Meeus series
  (≈8 µs idle), so `apparent_moon` (×3.5), `phase_angle` (×3.5), lunar-phase
  searches (×1.7) and eclipse searches (×3, still a few µs) are slower. Use
  `elp2000::lunar_coordinates` when you need all three coordinates.
- `sidereal_sign`/`tropical_to_sidereal` now evaluate the nutation for the
  true ayanamsa (7.8 ns → 1.6 µs).
- Planets are unchanged overall: TOP2013 is about as fast as the VSOP87D
  series it replaces (`apparent_mars`, conjunction/opposition/ingress
  searches within ±10%); `compute_all_positions` ×1.3.
- `nutation_components_2006a` (full 2000A) is ~25× the 2000B pipeline model,
  which is why the pipeline keeps 2000B.

### Assessed and not adopted

- **VSOP2013 for Mercury–Mars.** A prototype reproduced its check values, but
  at the same 0.05″ truncation it needs 2.5–4× VSOP87D's terms for a ~2× gain
  near the present (the frame correction above already halved the Sun's
  error); it only wins clearly for Mars centuries away. VSOP87D stays.

## [1.0.1] — 2026-12-12

P(-1) scaffold-hardening audit: toolchain/dependency refresh, a full bug sweep
(three independent module reviews, every finding reproduced before fixing), and
the outstanding pre-1.0 review repairs. No public API was removed or changed in
signature, but many results change because they were wrong — see
**Behaviour changes** below before upgrading.

### Behaviour changes callers will notice

- **`riseset::rise_set_transit` longitude is now east-positive, as documented.**
  The code used Meeus's west-positive convention, so every non-Greenwich result
  was wrong (Boston was off by ~9.5 h). Events outside the requested UT day are
  now `None` instead of a neighbouring day's time.
- **`house::ascendant` (and every house system) returned the descendant** —
  180° off. Placidus intermediate cusps were also wrong (ignored LST). Placidus
  now works up to |φ| < 90° − ε (was a fixed 66°).
- **Event searches now use apparent positions** (light-time, aberration,
  nutation): equinoxes/solstices, ingresses, stations, conjunctions,
  oppositions, elongations and lunar phases move by seconds to minutes (hours to
  days for slow-planet ingresses) — towards the published values.
- `phenomena::elongation_from_sun` returns the signed *true* elongation
  (includes latitude), not the longitude difference.
- `physical::elongation` likewise; the Moon's phase angle uses Meeus 48.3.
- `phase::lunation_number` returns the Brown Lunation Number (was one low, with
  an epoch 5 h early); it now increments at the true new moon.
- `nutation::precession_longitude` returns general precession p_A (it returned
  luni-solar ψ_A, ~9.7″/century too fast); `annual_precession_rate` likewise.
- `refraction::*` no longer drops to zero below −0.575°: the formulas continue
  through the horizon and hold their peak below ~−1.7°.
- `PlanetaryPosition::timestamp` is now UTC; it was the TT instant read as UTC
  (~64–69 s late).
- `orbital::compute_position` and `planetary::compute_position_meeus` now return
  the ecliptic of date, like `planetary::compute_position` (they were J2000).
- `physical::apparent_diameter` uses IAU 2015 equatorial radii (giant planets
  were volumetric means, 2–3% small).
- Eclipse magnitudes, γ and times of maximum now follow Meeus Ch. 54 (see Fixed).

### Changed

- **MSRV raised to Rust 1.100** (from 1.89); edition 2024 remains the latest edition.
- Lockfile refreshed to latest compatible versions (serde 1.0.230, thiserror 2.0.21,
  tracing-core 0.1.37, serde_json 1.0.157, …). Clears RUSTSEC-2026-0204
  (crossbeam-epoch), RUSTSEC-2026-0649/0650/0659 (serde_json) and the yanked
  pin-project-lite 0.2.17 — all were dev/transitive-only.
- CI/release actions bumped to current majors: `actions/checkout@v7`,
  `codecov/codecov-action@v7`, `actions/upload-artifact@v7`,
  `actions/download-artifact@v8`, `softprops/action-gh-release@v3`; MSRV job now 1.100.
- `#[must_use]` on 110 pure public functions; `#[inline]` on small cross-crate
  hot-path helpers (calendar, coords, zodiac, aspect, parallax, refraction, delta_t).
- Remaining `partial_cmp().unwrap_or()` sorts (phase, star) replaced with `total_cmp()`.
- Benchmarks: all inputs routed through `black_box` (the previous sub-nanosecond
  `jdn_to_gregorian`/`gmst_degrees`/`unix_to_jd` timings were constant-folded and
  measured nothing); added benches for eclipse, phase, phenomena, refraction, star,
  ELP2000, Delta T, zodiac, aspect and transit.
- `scripts/version-bump.sh` now runs `cargo update --workspace` instead of
  `cargo generate-lockfile`, so a version bump no longer silently upgrades every dependency.
- Published package now excludes dev-only files (`CLAUDE.md`, `supply-chain/`,
  `codecov.yml`, `bench-history.csv`).

### Performance

Measured as an interleaved A/B (old and new benchmark binaries alternated per
benchmark, best of two) because the build machine was heavily loaded; numbers
are 1.0.0 → 1.0.1.

- Faster: eclipse search 133 µs → 1.8 µs (Meeus Ch. 54 closed form); Placidus
  6.8 → 1.4 µs; `solar_position` 4.4 → 2.6 µs and `apparent_sun` 5.8 → 3.9 µs
  (the Sun accessors each evaluated all three Earth series); `apparent_moon`
  5.1 → 3.6 µs; `next_season` 50 → 32 µs and `next_phase` 147 → 110 µs despite
  now using apparent positions.
- New shared bracketed root finder (Illinois regula falsi, `num::find_root`)
  replaces ~32-step bisections in the season, phase, ingress, station,
  synodic and phenomena searches; the golden-section refinement no longer
  evaluates both interior points every iteration; difference-based searches
  skip nutation (it cancels); calendar conversions use non-negative shifted
  arithmetic instead of `div_euclid`; `normalize_degrees` has an in-range
  fast path.
- Slower (the cost of correct results): a planet position 2–2.7× (the
  regenerated VSOP87D tables carry 3.4× the terms to reach 0.1″);
  `apparent_position` 2.9× (it now applies light-time); elongation/opposition
  searches 2–3.5×, ingress 1.7×, `daily_motion` 5× (apparent positions with
  light-time at every step).

### Removed

- Unused dependencies `chrono` (also flagged unmaintained, RUSTSEC-2026-0543) and
  `hisab` — neither was referenced by any code. Default build drops `glam` and
  friends from the dependency graph.
- Redundant `package.homepage` (same as `repository`).

### Fixed

- Added the missing `LICENSE` file (GPL-3.0 text); the README badge and crate
  metadata referenced it but it was never committed.
- README Quick Start did not compile (ignored `Result`s, called a nonexistent
  `phase_info`, wrong field names). Rewritten, and the README is now compiled
  and run as a doctest so it cannot drift again.
- `gregorian_to_jd` seconds-range error message said `0.0..60.0` but the check
  (correctly) accepts a leap second `60.0`.

#### Positions and theories

- **vsop87** — the coefficient tables were corrupted (shifted frequency columns,
  swapped amplitude/phase pairs, garbled rows): up to 0.83° error for Jupiter,
  0.42° for Uranus, 0.14° for Mercury. Regenerated from the official IMCCE
  VSOP87D files by the new `scripts/gen-vsop87.py`, truncated to ≤0.1″ of the
  full theory over 1500–2500 CE. Docs corrected: VSOP87D is the ecliptic of
  *date*, not J2000.
- **moon / elp2000** — wrong additive longitude terms (`1962 sin A2 + 318 sin L′`
  instead of `1962 sin(L′ − F) + 318 sin A2`): 12.8″ error in Meeus Ex. 47.a,
  now exact. `elp2000` was a second copy of the Meeus Ch. 47 tables with
  nutation-chapter Delaunay polynomials and a fake "perturbation" table that made
  it worse; it now delegates to `moon` (same public API).
- **planetary** — Pluto's J2000 elements were combined with the of-date Earth
  (−0.36° in 2026, +1.4° in 1900); now precessed to date (<40″ vs DE441).
  Keplerian element tables (Pluto, `meeus` feature, `orbital`) mixed J2000 mean
  longitudes with of-date node/perihelion rates (Mercury drifted 1.4°/cy);
  replaced by one validated JPL (Standish) J2000 set.
- **apparent** — `apparent_moon` applied the solar ~20.5″ annual aberration to
  the Moon; `apparent_position` never applied light-time (up to 40″ for Mercury)
  although tagged `Apparent`.
- **aberration** — `light_time_correction` dropped Earth's heliocentric latitude
  (up to 3″ in a nearby planet's latitude).
- **nutation** — `precession_equatorial` ζ_A carried z_A's higher-order
  coefficients (0.8″ at T = ±1, 77″ at T = −10); z_A's T² term; π_A/Π_A and the
  frame-bias ξ0/η0 updated to IAU 2006 / IERS 2010 values. Added a rigorous
  J2000 → of-date ecliptic precession (Meeus 21.7, IAU 2006 angles).
- **physical** — phase angle and illuminated fraction failed for Pluto.

#### Time and coordinates

- **calendar** — Julian-calendar dates validated with the Gregorian leap rule
  (rejected Julian 1900-02-29); truncating division broke dates before March
  −4800 (round trips returned day 0 or 4294967268); `jd_to_unix` truncated so
  round trips lost a second ~50% of the time and rounded pre-1970 instants
  toward the epoch; non-finite/huge JDs panicked in debug builds.
- **coords** — `normalize_degrees`/`normalize_radians` could return exactly
  360°/2π (e.g. `tropical_sign(-1e-15)` gave Pisces 30°); `ecliptic_to_equatorial`
  could return NaN at the celestial pole.
- **refraction** — 0.58° discontinuity and non-monotonic `apparent_to_true` at
  −0.575°; `refraction_with_conditions` returned ∞ / negative values at −273 °C.

#### Events

- **riseset** — transit was never refined (Moon off by up to 46 min); ΔT was
  ignored in interpolation; refinement could leave the day or not converge near
  the polar day/night boundary (now Newton with a scan-and-bisect fallback).
  Invalid latitude/longitude is rejected.
- **event** — equinoxes/solstices used the geometric Sun (~14 min early;
  Meeus Ex. 27.a now within a minute); `seasons_of_year` returned a window
  around the date that mixed two years; the synodic search capped at 1000 days
  (documented 2 years) so Jupiter–Saturn conjunctions were unreachable — the
  window now spans a full synodic cycle of the pair; same-body pairs rejected.
- **transit** — `next_ingress` returned a bogus "ingress" into the starting sign
  for Neptune/Pluto (loop fell through after 4000 days); the fixed 0.05°/day
  station threshold made Neptune and Pluto "stationary" all year (now ~5% of each
  planet's maximum speed).
- **eclipse** — reimplemented Meeus Ch. 54 (the module claimed it but used a
  1.5° latitude cut and diameter heuristics): partial eclipses with the Moon
  1.5–1.6° from the ecliptic were dropped, hybrids (2005, 2023, 2031) came out
  annular, non-central eclipses (2014-04-29, 2043-04-09) came out partial, and
  partial magnitudes were wrong. Meeus Ex. 54.a/54.b reproduce exactly and 13
  NASA eclipses match to ~0.005 in γ.
- **phenomena** — `next_greatest_elongation` skipped a peak less than ~½ day
  after the start date.
- **phase** — phases were ~1 min late (geometric Sun); Meeus Ex. 49.a/49.b now
  within 30 s.
- **aspect** — a zero orb produced NaN strength for an exact aspect.

### Added

- `tests/accuracy.rs`: apparent positions of the Sun, Moon and planets against 40
  JPL Horizons (DE441) dates 1968–2024, plus Pluto 1900–2026, with regression bounds.
- `scripts/gen-vsop87.py`: reproducible VSOP87D table generator with measured
  truncation error.
- `tracing` instrumentation as described in CONTRIBUTING.md: `debug` spans on the
  top-level searches, `error!` when a solver fails, `debug!` on ΔT
  extrapolation (the `logging` feature previously had nothing to show).
- Regression tests for every fix above (Meeus Ex. 15.a, 27.a, 41.a, 47.a, 48.a,
  49.a, 49.b, 54.a, 54.b; Raphael's table of houses; NASA eclipse values; an
  independent equatorial-route check of the ecliptic precession).
- `scripts/bench-history.sh` labels results from a dirty working tree
  `<commit>-dirty`.
- `scripts/bench-history.sh` converted units with `bc` and, where `bc` is missing,
  silently wrote µs/ms values into the `time_ns` column; it now uses `awk`.

## [1.0.0] — 2026-03-31

### Added

#### Core Modules

- **calendar** — JDN/JD conversions, Gregorian/Julian calendar, sidereal time (GMST/LST), leap year, day of week, proper day-of-month validation
- **coords** — degree/radian conversion, ecliptic↔equatorial, mean obliquity, angle normalization
- **sun** — solar longitude/distance/position (Meeus Ch. 25), equation of time
- **moon** — lunar longitude/latitude/distance (Meeus Ch. 47, 60+60 periodic terms with eccentricity correction)
- **planetary** — Mercury–Pluto geocentric ecliptic positions via Keplerian elements + Kepler solver
- **nutation** — IAU 2000B (McCarthy & Luzum 2003); 77 lunisolar terms with planetary offset corrections, ~1 mas accuracy; IAU 2006 precession (Capitaine et al. 2003); ICRS frame bias; true obliquity
- **event** — equinox/solstice search, planetary conjunction/opposition detection with bisection refinement
- **zodiac** — tropical/sidereal zodiac signs, Lahiri ayanamsa, elements, modalities, sign position lookup
- **house** — Placidus, Equal, Whole Sign, Porphyry house systems; ascendant and midheaven computation
- **aspect** — conjunction, opposition, trine, square, sextile with configurable orbs and aspect strength
- **transit** — daily motion computation, sign ingress search, retrograde station detection, motion state
- **error** — `JyotishError` enum with 5 variants (InvalidParameter, MathError, DateError, EphemerisError, Io)
- **planet** — `Planet` enum (Sun through Pluto), `PlanetaryPosition` struct with ecliptic coordinates

#### Accuracy Pipeline

- **aberration** — annual aberration correction (Meeus Ch. 23, ~20.5" solar correction), light-time correction
- **apparent** — apparent position pipeline: geometric → aberration → nutation → apparent; `PositionType`/`TypedPosition` API for geometric vs apparent coordinates
- **vsop87** — VSOP87D heliocentric ecliptic coordinates (J2000.0) for Mercury–Neptune, per-planet data files

#### Lunar Theory

- **elp2000** — ELP2000-82 lunar theory with 4th-order Delaunay arguments (Chapront et al. 2002), main problem terms (60 lon + 60 lat + 46 distance), planetary perturbation corrections, additive corrections; <2" longitude accuracy; `lunar_longitude`, `lunar_latitude`, `lunar_distance_km`, `lunar_coordinates` API

#### Celestial Events and Phenomena

- **eclipse** — solar/lunar eclipse prediction with classification (total, annular, partial, hybrid, penumbral), magnitude, gamma parameter
- **phase** — lunar phase computation (New/Full/Quarter moon times), lunation numbers, phase angle, next-phase search
- **phenomena** — planetary phenomena detection: greatest elongation, opposition, conjunction, station (retrograde/direct)
- **star** — fixed star catalog (58 navigational stars) with J2000.0 coordinates, proper motion, magnitude; position-at-epoch, search, brightness ranking

#### Observation Corrections

- **refraction** — atmospheric refraction (Bennett/Saemundsson), apparent↔true altitude conversion, pressure/temperature correction
- **physical** — physical ephemerides: apparent angular diameter, phase angle, illuminated fraction, elongation from Sun
- **riseset** — rise/set/transit times using Meeus Ch. 15 with iterative interpolation refinement
- **parallax** — topocentric lunar parallax correction, `Observer` struct, horizontal parallax computation

#### Numerical Foundation

- **num** — Kahan compensated summation (`KahanSum`) for all periodic term series
- **delta_t** — Delta T (TT−UT1) via Espenak & Meeus (2006) polynomials, 14 segments from −500 CE to 2150+; `ut1_to_tt()`, `tt_to_ut1()` time scale conversions
- Converted all polynomials to Horner's method (~15 sites across coords, calendar, sun, moon, nutation)
- Applied Kahan summation to moon (3 loops, ~180 terms) and nutation (63 terms)
- Range reduction for secondary moon arguments before trig calls

#### Optional Features

- **`orbital`** (falak) — orbital mechanics integration: enhanced Kepler solver (Danby+NR), heliocentric state vectors, geocentric positions via falak's orbital mechanics
- **`logging`** — tracing-subscriber initialization via `JYOTISH_LOG` env var

#### Infrastructure

- `.gitignore` — created; removed `target/` from git tracking
- `deny.toml` — cargo-deny license/advisory configuration
- Release workflow tag pattern tightened to semver-only
- Benchmark history output path aligned with `.gitignore`
- Cargo.toml with hisab, chrono, serde, thiserror, tracing
- CI workflow (fmt, clippy, audit, deny, test, MSRV, coverage, doc)
- Release workflow (GitHub Release only, no cargo publish)
- Criterion benchmark harness
- Integration test scaffold
- GPL-3.0-only license
- Rust 2024 edition, MSRV 1.89

### Fixed

- **coords** — rewrote `ecliptic_to_equatorial` to avoid `tan(lat)` singularity at ecliptic poles
- **event** — fixed `partial_cmp().unwrap()` panic risk in sort; documented recursion bound
- **riseset** — added division-by-zero guard in altitude refinement loop
- **calendar** — allow leap seconds (second=60.0) in time validation
- **planetary** — added convergence guard in Kepler solver for near-zero denominator
- **apparent** — apply aberration to Moon (previously incorrectly omitted)
- **nutation** — use `rem_euclid()` for proper modulo in Delaunay argument reduction
- **house** — clamp `asin` argument in Placidus to prevent NaN at circumpolar declinations
- **sun** — gate unused `equation_of_center_meeus` behind `meeus` feature to eliminate dead code warning
- Removed orphan `src/elp2000/` directory (incomplete, never wired into crate)
