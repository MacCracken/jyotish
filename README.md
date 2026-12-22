# jyotish

> **Jyotish** (Sanskrit: ज्योतिष -- science of light/celestial bodies)

**Astronomical computation engine** -- planetary positions, calendar systems, celestial event prediction, and astrological calculations. Part of the AGNOS science stack.

[![CI](https://github.com/MacCracken/jyotish/actions/workflows/ci.yml/badge.svg)](https://github.com/MacCracken/jyotish/actions/workflows/ci.yml)
[![License: GPL-3.0-only](https://img.shields.io/badge/license-GPL--3.0--only-blue.svg)](LICENSE)

## Status

**2.0.0 is the port of the Rust crate 1.1.0 to Cyrius.** It has all of 1.1.0 but the bridge to falak, which 2.1.0 brings back as a bundle of
its own. Where 1.1.0 was not accurate, 2.0.0 is: [ADR 002](docs/adr/002-port-api-divergences.md) lists every difference. Every transcendental
function is correctly rounded, so results are the same to the bit on x86_64, aarch64 and Windows.

1.1.0 is the final Rust release. It stays on crates.io and receives no new features.

## Use it

```toml
[deps.jyotish]
git = "https://github.com/MacCracken/jyotish.git"
tag = "2.0.1"
modules = ["dist/jyotish.cyr"]
```

- [Getting started](docs/guides/getting-started.md), and two runnable [examples](docs/examples/)
- [Migrating from 1.x](docs/guides/migration-2.0.md), with what each part of the Rust crate became

Angles are in degrees, distances in au, and dates are Julian dates of TT. A function that can fail returns a code, `JYOTISH_ERR_NONE` (0) when it
did not, and puts its result at its first argument.

### Where Mars is

```cyrius
var jd: f64[1];
if (jyotish_gregorian_to_jd(&jd, 2026, 3, 20, 12, 0, 0.0, 0) != JYOTISH_ERR_NONE) { return 1; }

# The apparent place: light-time, the Sun's deflection of light, aberration and nutation.
var mars: JyotishTypedPosition;
if (jyotish_apparent_position(&mars, JYOTISH_PLANET_MARS, jd[0], 0) != JYOTISH_ERR_NONE) { return 1; }
var p: JyotishPlanetaryPosition = mars.position;
fmt_float(p.longitude_deg, 2);                  # 344.10
println(" degrees");
```

### When the Moon is next eclipsed

```cyrius
var eclipse: JyotishEclipse;
if (jyotish_next_lunar_eclipse(&eclipse, 2461120.0, 0) != JYOTISH_ERR_NONE) { return 1; }
var at: JyotishDateTime;
jyotish_jd_to_gregorian(&at, eclipse.jd_max);   # 2026 August 28, a partial one
if (at.month != 8 || at.day != 28) { return 1; }
if (eclipse.eclipse_type != JYOTISH_ECLIPSE_TYPE_LUNAR_PARTIAL) { return 1; }
```

### When the Sun rises

```cyrius
var day: JyotishRiseSetTransit;
var code = jyotish_rise_set_transit(&day, JYOTISH_PLANET_SUN, 2026, 6, 21, 51.5, -0.1, 0);
if (code != JYOTISH_ERR_NONE || day.has_rise == 0) { return 1; }
var up: JyotishDateTime;
jyotish_jd_to_gregorian(&up, day.rise);         # over London at 3:43 UT
```

## Overview

Jyotish is the astronomical computation layer of the AGNOS science stack. It computes geocentric and topocentric positions for the Sun, Moon, and planets using VSOP87D, TOP2013 and ELP/MPP02, generated from the official series, with sub-arcsecond accuracy verified against JPL DE441. Beyond raw positions, it provides calendar conversions, celestial event prediction (eclipses, conjunctions, equinoxes), zodiac and house system calculations, aspect geometry, transit tracking, and physical ephemerides. Jyotish feeds astronomical context into hoosh, agnosai, and joshua.

## Features

### Positions and Bodies

- **Solar position** -- longitude, distance, equation of time via VSOP87D (Meeus Ch. 25)
- **Lunar position** -- longitude, latitude, distance via ELP/MPP02 (Chapront & Francou 2003, LLR constants; 2928 terms)
- **Planetary positions** -- Mercury through Mars via VSOP87D, Jupiter through Pluto via TOP2013, all on one FK5-tied, IAU 2006 frame
- **JPL ephemerides** -- DE440/DE441 from NAIF SPK kernels, milliarcsecond apparent positions
- **Fixed stars** -- 58 navigational stars with proper motion, J2000.0 catalog
- **Apparent positions** -- full pipeline: light-time, solar light deflection, aberration, nutation
- **Orbital state vectors** -- a planet's position and velocity about the Sun as a two-body orbit, by falak's Kepler solver: the bridge to falak,
  `dist/jyotish-orbital.cyr`, a bundle of its own ([how to take it](docs/guides/migration-2.0.md#the-orbital-bridge-rows-12-a25-a26))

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
- **Equinoxes and solstices** -- the moments the Sun reaches them
- **Conjunctions and oppositions** -- detection with angular separation
- **Planetary phenomena** -- greatest elongation, opposition, conjunction, station detection
- **Rise/set/transit** -- times from apparent places, with refraction and parallax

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

Apparent geocentric places against JPL's DE440, rms and worst of Δλ·cosβ and Δβ in arcseconds, on 920 dates over 1950–2050 for each body, 3,638 for
the Moon, and 322 over 1992–2026 for Pluto. The gate measures them again on every run ([`sky.py`](scripts/oracle/sky.py)).

| Body | rms | worst | Method | Reference |
|------|----:|----:|--------|-----------|
| Sun | 0.036 | 0.120 | VSOP87D, to 0.1″ | Bretagnon & Francou 1988 |
| Moon | 0.018 | 0.103 | ELP/MPP02 with lunar laser ranging's constants, to 0.1″ | Chapront & Francou 2003 |
| Mercury | 0.037 | 0.133 | VSOP87D, to 0.1″ | Bretagnon & Francou 1988 |
| Venus | 0.050 | 0.230 | the same | the same |
| Mars | 0.045 | 0.266 | the same | the same |
| Jupiter | 0.012 | 0.037 | TOP2013, to 0.05″ | Simon et al. 2013 |
| Saturn | 0.008 | 0.041 | the same | the same |
| Uranus | 0.192 | 0.664 | TOP2013, to 0.1″ | the same |
| Neptune | 0.062 | 0.125 | TOP2013, to 0.05″ | the same |
| Pluto | 0.297 | 1.012 | TOP2013, to 0.5″ | the same |

- **With a JPL kernel** the Sun, the Moon, Mercury, Venus and Mars are where JPL Horizons has them to 0.7 mas rms and 2 mas at worst.
- **JPL Horizons' own longitudes** differ from these by some 0.04″ more. Its ecliptic of date is IAU 1976/80's, and jyotish's IAU 2006's.
- **Nutation** is IAU 2000B's, within 1 mas; IAU 2000A and 2006A are there too. **Precession and obliquity** are IAU 2006's.
- **The arithmetic** is held to exact values at 256 bits: every function to within 16 units in the last place,
  beside what the rounding of its arguments already costs.
- **The bridge's two-body places** are within 0.85′ of DE440 for Mercury and 14′ for Saturn over 1850–2050, as 1.1.0 documents its method.
  The gate holds them on the same dates.

Every table is generated from its publisher's files.

## Architecture

Modules are organized by domain:

### Core

| Module | Description |
|--------|-------------|
| `error` | The error codes and `JyotishError`, the message of one |
| `num` | Kahan compensated summation |
| `logging` | Spans by way of the stdlib's sakshi, at the level `JYOTISH_LOG` asks for |
| `planet` | `JyotishPlanet`, the ten bodies, and `JyotishPlanetaryPosition` |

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
| `parallax` | Topocentric parallax, from an observer on WGS-84 |
| `refraction` | Atmospheric refraction (Bennett/Saemundsson) |

### Celestial Bodies

| Module | Description |
|--------|-------------|
| `sun` | Solar longitude, distance, equation of time |
| `moon` | Lunar longitude, latitude, distance (ELP/MPP02; Meeus Ch. 47) |
| `elp2000` | ELP/MPP02 lunar theory; single-pass `(λ, β, Δ)` |
| `planetary` | Mercury-Pluto geocentric positions (VSOP87D + TOP2013) |
| `top2013` | TOP2013 heliocentric coordinates of Jupiter–Pluto |
| `vsop87` | VSOP87D heliocentric ecliptic coordinates (raw theory, ecliptic of date) |
| `jpl` | NAIF SPK reader for JPL DE kernels |
| `star` | 58 navigational stars with proper motion |
| `apparent` | Apparent position pipeline (geometric through apparent) |
| `physical` | Apparent diameter, phase angle, illumination, elongation |
| `orbital` | The bridge to falak, a bundle of its own: a planet's two-body state about the Sun, its place, an orbit's period and speed |

### Events and Motion

| Module | Description |
|--------|-------------|
| `event` | Equinox/solstice search, conjunction/opposition detection |
| `eclipse` | Solar/lunar eclipse prediction and classification |
| `phase` | Lunar phase times and lunation numbers |
| `phenomena` | Greatest elongation, opposition, conjunction, stations |
| `transit` | Daily motion, ingress, retrograde station detection |
| `riseset` | Rise/set/transit times |

### Astrological

| Module | Description |
|--------|-------------|
| `zodiac` | Tropical/sidereal signs, Lahiri ayanamsa |
| `house` | Placidus, Equal, Whole Sign, Porphyry |
| `aspect` | Major aspects with configurable orbs |

All of it is in one bundle, and a program built with `dce = true` carries only what it calls: the series tables it does not read are left out.
The spans are compiled in with `-D JYOTISH_LOGGING`.

## Development

```sh
cyrius deps                                            # vendors the pinned stdlib into lib/
python3 -I -B scripts/oracle/published.py --fetch .    # the publishers' own files, once (73 MB)
python3 -I -B scripts/oracle/gen.py --write .          # writes the golden corpus the tests replay
cyrius test                                            # runs the suites
bash scripts/gates.sh                                  # every gate, on three targets: what CI runs
```

## Consumers

| Library | Role |
|-------|------|
| **hoosh** | Celestial context for environmental awareness |
| **agnosai** | Astronomical reasoning and interpretation |
| **joshua** | Game world astronomy and sky simulation |
| **kiran** | Game engine; on the Rust 1.x crate |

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

## Documentation

- [Architecture overview](docs/architecture/overview.md) — module map and data flow
- [Benchmarks](docs/benchmarks-rust-v-cyrius.md), beside 1.1.0's
- [Port plan](docs/development/jyotish-port-plan.md), [state](docs/development/state.md) and [roadmap](docs/development/roadmap.md)
- [Decision records](docs/adr/README.md)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

GPL-3.0-only
