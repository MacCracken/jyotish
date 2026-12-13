# jyotish

> **Jyotish** (Sanskrit: ज्योतिष -- science of light/celestial bodies)

**Astronomical computation engine** -- planetary positions, calendar systems, celestial event prediction, and astrological calculations. Part of the AGNOS science stack.

[![CI](https://github.com/MacCracken/jyotish/actions/workflows/ci.yml/badge.svg)](https://github.com/MacCracken/jyotish/actions/workflows/ci.yml)
[![License: GPL-3.0-only](https://img.shields.io/badge/license-GPL--3.0--only-blue.svg)](LICENSE)
[![MSRV: 1.100](https://img.shields.io/badge/MSRV-1.100-blue.svg)](https://blog.rust-lang.org/)

## Overview

Jyotish is the astronomical computation layer of the AGNOS science stack. It computes geocentric and topocentric positions for the Sun, Moon, and planets using VSOP87D (generated from the official IMCCE series) and the Meeus abridgement of ELP-2000/82, with sub-arcsecond planetary and solar accuracy verified against JPL DE441. Beyond raw positions, it provides calendar conversions, celestial event prediction (eclipses, conjunctions, equinoxes), zodiac and house system calculations, aspect geometry, transit tracking, and physical ephemerides. Jyotish feeds astronomical context into hoosh, agnosai, and joshua.

## Features

### Positions and Bodies

- **Solar position** -- longitude, distance, equation of time via VSOP87D (Meeus Ch. 25)
- **Lunar position** -- longitude, latitude, distance via ELP/MPP02 (Chapront & Francou 2003, LLR constants; 2928 terms)
- **Planetary positions** -- Mercury through Mars via VSOP87D, Jupiter through Pluto via TOP2013, all on one FK5-tied, IAU 2006 frame
- **JPL ephemerides** (`jpl` feature) -- DE440/DE441 from NAIF SPK kernels, milliarcsecond apparent positions
- **Fixed stars** -- 58 navigational stars with proper motion, J2000.0 catalog
- **Apparent positions** -- full pipeline: light-time, solar light deflection, aberration, nutation

### Calendar and Time

- **Calendar conversions** -- Julian, Gregorian, Julian Day Number, Unix timestamp
- **Sidereal time** -- GMST and local sidereal time (UT1 and TT variants)
- **Delta T** -- TT-UT1 from USNO observations (1955–present), a smooth prediction beyond, Espenak and Meeus polynomials before 1955

### Coordinates and Corrections

- **Coordinate transforms** -- ecliptic/equatorial conversion, degree/radian utilities
- **Reference frames** -- ICRS frame bias, IAU 2006 precession matrices, FK5 ↔ ICRS, VSOP87 → FK5 (verified against ERFA)
- **Nutation** -- IAU 2000B (77 terms, ~1 mas) in the pipeline; full IAU 2000A/2006A (1365 terms, ~0.1 mas) available
- **Precession** -- IAU 2006 precession model
- **Aberration** -- annual aberration and light-time correction (Meeus Ch. 23/36)
- **Parallax** -- topocentric lunar parallax, horizontal parallax, Observer struct
- **Refraction** -- atmospheric refraction (Bennett/Saemundsson) with pressure/temperature correction

### Events and Phenomena

- **Eclipses** -- solar and lunar eclipse prediction, classification, magnitude
- **Lunar phases** -- New Moon, First Quarter, Full Moon, Last Quarter times and lunation numbers
- **Equinoxes and solstices** -- iterative search for exact moments
- **Conjunctions and oppositions** -- detection with angular separation
- **Planetary phenomena** -- greatest elongation, opposition, conjunction, station detection
- **Rise/set/transit** -- times via Meeus Ch. 15 with interpolation

### Physical Ephemerides

- **Apparent diameter** -- angular size of solar system bodies
- **Phase angle and illumination** -- illuminated fraction for planets and Moon
- **Elongation** -- angular separation from the Sun

### Astrological Systems

- **Zodiac** -- tropical and sidereal signs, Lahiri ayanamsa (official 1956 anchor, Swiss Ephemeris convention; mean and true), elements, modalities
- **House systems** -- Placidus, Equal, Whole Sign, Porphyry
- **Aspects** -- conjunction, opposition, trine, square, sextile with configurable orbs
- **Transits** -- daily motion, ingress, retrograde station detection

## Accuracy

Apparent geocentric positions against JPL Horizons (DE441), 40 dates 1968–2024
(`tests/accuracy.rs`; rms / max of Δλ·cosβ and Δβ):

| Body | rms | max | Method | Reference |
|------|-----|-----|--------|-----------|
| Sun | 0.040" | 0.15" | VSOP87D (0.1" truncation) + FK5/IAU 2006 frame | Bretagnon & Francou 1988 |
| Mercury–Mars | ≤0.071" | ≤0.44" | VSOP87D (0.1" truncation) + FK5/IAU 2006 frame | Bretagnon & Francou 1988 |
| Jupiter–Saturn | ≤0.044" | ≤0.09" | TOP2013 (0.05" truncation) | Simon et al. 2013 |
| Uranus–Neptune | ≤0.11" | ≤0.28" | TOP2013 (0.1" / 0.05") | Simon et al. 2013 |
| Pluto | — | <1" (1992–2026) | TOP2013 (0.5") | Simon et al. 2013 |
| Moon | 0.039" | 0.075" | ELP/MPP02, LLR constants (0.1") | Chapront & Francou 2003 |
| Nutation | ~1 mas | | IAU 2000B (pipeline); IAU 2000A/2006A available | McCarthy & Luzum 2003; Mathews et al. 2002 |
| Precession, obliquity | | | IAU 2006 (P03) | Capitaine et al. 2003; Hilton et al. 2006 |

About 0.04" of each residual is a frame convention: Horizons' ecliptic of date
is the IAU 1976/80 one, a fixed ~50 mas rotation from the IAU 2006 frame used
here. With the `jpl` feature and DE440 the Sun, Moon and inner planets agree
with Horizons to < 2 mas once that rotation is removed.

All series tables are generated from the official files by scripts in
`scripts/` (`gen-vsop87.py`, `gen-top2013.py`, `gen-elpmpp02.py`,
`gen-iau2000a.py`, `gen-deltat.py`), each verified against its publisher's
check values and truncated to a measured error bound recorded in the
generated file.

## Architecture

Modules are organized by domain:

### Core

| Module | Description |
|--------|-------------|
| `error` | `JyotishError` enum with `thiserror` |
| `num` | Kahan compensated summation, numerical utilities |
| `planet` | `Planet` enum, `PlanetaryPosition` struct |

### Time and Calendar

| Module | Description |
|--------|-------------|
| `calendar` | Julian/Gregorian/JDN/sidereal time conversions |
| `delta_t` | TT-UT1: USNO observed values 1955–present, prediction, Espenak–Meeus before 1955 |

### Coordinates and Corrections

| Module | Description |
|--------|-------------|
| `coords` | Ecliptic/equatorial transforms, IAU 2006 mean obliquity |
| `frames` | ICRS/FK5/J2000/of-date frame ties and rotation matrices |
| `nutation` | IAU 2000B (pipeline) and 2000A/2006A nutation, IAU 2006 precession, true obliquity |
| `aberration` | Annual aberration, light-time correction |
| `parallax` | Topocentric parallax, Observer struct |
| `refraction` | Atmospheric refraction (Bennett/Saemundsson) |

### Celestial Bodies

| Module | Description |
|--------|-------------|
| `sun` | Solar longitude, distance, equation of time |
| `moon` | Lunar longitude, latitude, distance (ELP/MPP02; Meeus Ch. 47 with `meeus`) |
| `elp2000` | ELP/MPP02 lunar theory; single-pass `(λ, β, Δ)` |
| `planetary` | Mercury-Pluto geocentric positions (VSOP87D + TOP2013) |
| `top2013` | TOP2013 heliocentric coordinates of Jupiter–Pluto |
| `vsop87` | VSOP87D heliocentric ecliptic coordinates (raw theory, ecliptic of date) |
| `jpl` | NAIF SPK reader for JPL DE kernels (`jpl` feature) |
| `star` | 58 navigational stars with proper motion |
| `apparent` | Apparent position pipeline (geometric through apparent) |
| `physical` | Apparent diameter, phase angle, illumination, elongation |

### Events and Motion

| Module | Description |
|--------|-------------|
| `event` | Equinox/solstice search, conjunction/opposition detection |
| `eclipse` | Solar/lunar eclipse prediction and classification |
| `phase` | Lunar phase times and lunation numbers |
| `phenomena` | Greatest elongation, opposition, conjunction, stations |
| `transit` | Daily motion, ingress, retrograde station detection |
| `riseset` | Rise/set/transit times (Meeus Ch. 15) |

### Astrological

| Module | Description |
|--------|-------------|
| `zodiac` | Tropical/sidereal signs, Lahiri ayanamsa |
| `house` | Placidus, Equal, Whole Sign, Porphyry |
| `aspect` | Major aspects with configurable orbs |

## Quick Start

```toml
[dependencies]
jyotish = "1.0"
```

```rust
use jyotish::Planet;
use jyotish::apparent::{apparent_moon, apparent_position, apparent_sun};
use jyotish::calendar::gregorian_to_jd;
use jyotish::eclipse::next_lunar_eclipse;
use jyotish::phase::{LunarPhase, current_phase, next_phase};

fn main() -> jyotish::Result<()> {
    // Julian Date for 2026-03-20 12:00 UT
    let jd = gregorian_to_jd(2026, 3, 20, 12, 0, 0.0)?;

    // Apparent solar position (includes nutation + aberration)
    let sun = apparent_sun(jd);
    println!("Sun:  {:.4} deg", sun.position.longitude_deg);

    // Apparent lunar position
    let moon = apparent_moon(jd);
    println!("Moon: {:.4} deg", moon.position.longitude_deg);

    // Apparent planetary position
    let mars = apparent_position(Planet::Mars, jd)?;
    println!("Mars: {:.4} deg", mars.position.longitude_deg);

    // Next lunar eclipse after this date
    let eclipse = next_lunar_eclipse(jd)?;
    println!("Next lunar eclipse: {:?} at JD {:.2}", eclipse.eclipse_type, eclipse.jd_max);

    // Lunar phase
    println!("Phase now: {:?}", current_phase(jd));
    let full = next_phase(LunarPhase::FullMoon, jd)?;
    println!("Next full moon: JD {:.4}", full.jd);
    Ok(())
}
```

## Feature Flags

| Feature | Default | Description |
|---------|---------|-------------|
| `meeus` | no | Select Meeus-chapter algorithms (lower precision, faster) |
| `orbital` | no | High-fidelity orbital mechanics via [falak](https://github.com/MacCracken/falak) |
| `logging` | no | Structured tracing via `JYOTISH_LOG` env var |
| `jpl` | no | JPL DE440/DE441 ephemerides from NAIF SPK (`.bsp`) kernels — milliarcsecond apparent positions, no extra dependencies |

```toml
[dependencies]
jyotish = { version = "1.0", features = ["orbital"] }
```

## Consumers

| Crate | Role |
|-------|------|
| **hoosh** | Celestial context for environmental awareness |
| **agnosai** | Astronomical reasoning and interpretation |
| **joshua** | Game world astronomy and sky simulation |

## Relationship to AGNOS Science Stack

```text
hisab (math foundation)
  ├── hisab-mimamsa — theoretical physics
  ├── brahmanda — galactic / large-scale structure
  ├── tara — stellar astrophysics
  ├── jyotish (this) — astronomical computation
  ├── falak — orbital mechanics
  ├── kana — quantum mechanics
  └── tanmatra — atomic / subatomic physics
```

## Roadmap

See [docs/roadmap.md](docs/roadmap.md) for the full plan. Key 1.1.0 goals:

- VSOP2013/TOP2013 upgrade path (0.1-0.5" planetary accuracy)
- IAU 2000A full nutation (2052 terms, 0.1 mas)
- FK5/ICRS frame tie
- JPL DE ephemeris file support (optional feature)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

GPL-3.0-only
