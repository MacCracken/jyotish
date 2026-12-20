# Jyotish Roadmap

## Pre-1.0 Review Repairs (closed in 1.0.1)

- [x] `#[non_exhaustive]` on `AspectKind`, `MotionState`, `Season`, `HouseSystem`, `PositionType` (already present in 1.0.0)
- [x] `#[must_use]` on pure computational functions (110 functions, via `clippy::must_use_candidate`)
- [x] `#[inline]` on small cross-crate hot-path helpers (calendar, coords, zodiac, aspect, parallax, refraction, delta_t)
- [x] Seconds validation is `0.0..=60.0` (leap second allowed); error message corrected
- [x] `PartialEq` on `PhaseInfo` and `PhenomenonEvent` (already present)
- [x] Benchmarks for eclipse, phase, phenomena, refraction, star (plus ELP, ΔT, zodiac, aspect, transit)
- [x] `total_cmp()` for every float sort
- [x] `delta_t()` documents extrapolation outside −500…2150 (and emits a `debug` trace event)

## 1.1.0 (final Rust release)

- [x] ΔT from observed values — USNO table 1955–2026.8, Hermite prediction to 2150
- [x] Lahiri ayanamsa — official 1956 anchor, Swiss Ephemeris `SE_SIDM_LAHIRI` convention; mean and true
- [x] ELP/MPP02 lunar theory (LLR constants; 0.04″ rms vs DE441)
- [x] IAU 2006 mean obliquity
- [x] VSOP2013/TOP2013 upgrade path — TOP2013 for Jupiter–Pluto; VSOP2013 for the inner planets assessed and not adopted (see CHANGELOG)
- [x] IAU 2000A (and 2006A) full nutation — 1365 terms, ERFA-exact
- [x] FK5/ICRS frame tie — `frames` module; VSOP87 → FK5 → IAU 2006 correction applied in the pipeline
- [x] JPL DE ephemeris file support — `jpl` feature (NAIF SPK reader, apparent positions)

## Not planned (jyotish 1.1.0 is the final Rust release)

Breaking changes that would have gone into a 2.0.0:

- [ ] `#[non_exhaustive]` on `EclipseType` (`Sign`, `Element`, `Modality`, `LunarPhase` are closed sets and stay exhaustive)
- [ ] Non-central eclipse variants (`SolarTotalNonCentral`, …) instead of folding them into `SolarTotal`/`SolarAnnular`

## Accuracy Targets

| Body | Achieved | Method |
|------|----------|--------|
| Sun | 0.040″ rms / 0.15″ max vs DE441 | VSOP87D (0.1″) + FK5/IAU 2006 frame |
| Mercury–Mars | ≤0.071″ rms / ≤0.44″ max | VSOP87D (0.1″) + FK5/IAU 2006 frame |
| Jupiter–Neptune | ≤0.11″ rms / ≤0.28″ max | TOP2013 |
| Pluto | < 1″ (1992–2026) | TOP2013 |
| Moon | 0.039″ rms / 0.075″ max | ELP/MPP02 (LLR) |
| Nutation | ~1 mas (2000B, pipeline) / ~0.1 mas (2000A) | IAU 2000B / 2000A |
| With `jpl` + DE440 | < 2 mas (inner bodies, after the Horizons frame convention) | JPL DE |
