# Changelog

All notable changes to jyotish are documented in this file.

## [Unreleased]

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
