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

## 1.1.0

- [ ] ΔT from observed IERS values 1955–present (Espenak–Meeus 2006 over-predicts 2024 by ~4.7 s), with a smooth extrapolation
- [ ] Settle the Lahiri ayanamsa anchor (currently 23.85° at J2000; Swiss Ephemeris ≈ 23.857°; IAE 1956 anchor + IAU 2006 precession ≈ 23.862°) and document the convention
- [ ] Full ELP/MPP02 lunar series (Meeus Ch. 47 truncation is ~2″ rms, 6″ max)
- [ ] IAU 2006 mean obliquity in `coords::mean_obliquity` (currently IAU 1980; 0.04″ inconsistency with the precession model)
- [ ] VSOP2013/TOP2013 upgrade path (0.1-0.5" planetary accuracy)
- [ ] IAU 2000A full nutation (2052 terms, 0.1 mas)
- [ ] FK5/ICRS frame tie
- [ ] JPL DE ephemeris file support (optional feature)

## 2.0.0 (breaking)

- [ ] `#[non_exhaustive]` on `EclipseType` (`Sign`, `Element`, `Modality`, `LunarPhase` are closed sets and stay exhaustive)
- [ ] Non-central eclipse variants (`SolarTotalNonCentral`, …) instead of folding them into `SolarTotal`/`SolarAnnular`

## Accuracy Targets

| Body | Achieved | Method |
|------|----------|--------|
| Sun | 0.09″ rms / 0.22″ max vs DE441 | VSOP87D (0.1″ truncation) |
| Planets | ≤0.2″ rms (Uranus/Neptune ≤0.63″) | VSOP87D (0.1″ truncation) |
| Moon | 2.0″ rms / 6.3″ max vs DE441 | ELP-2000/82 (Meeus Ch. 47) |
| Nutation | ~1 mas | IAU 2000B |
