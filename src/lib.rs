//! # Jyotish
//!
//! **Jyotish** (ज्योतिष — Sanskrit for "science of light", the traditional term
//! for Vedic astrology and astronomical computation) — astronomical computation
//! engine for the AGNOS ecosystem.
//!
//! Provides planetary position computation, calendar system conversions, celestial
//! event prediction, zodiac/constellation mapping, house systems, aspect
//! computation, and transit tracking.
//!
//! ## Optional features
//!
//! - **`orbital`** — high-fidelity orbital mechanics integration via
//!   [falak](https://crates.io/crates/falak).
//! - **`logging`** — tracing-subscriber initialization via `JYOTISH_LOG` env var.
//! - **`jpl`** — JPL DE ephemerides (DE440/DE441) read from NAIF SPK kernels
//!   (`.bsp`), for milliarcsecond apparent positions; no extra dependencies.

#![warn(missing_docs)]
#![forbid(unsafe_code)]

/// Error types for jyotish computations.
pub mod error;

/// Numerical utilities (compensated summation, etc.).
pub mod num;

/// Delta T (TT − UT1) computation and time scale conversions.
pub mod delta_t;

/// Planetary bodies and position data.
pub mod planet;

/// Calendar systems — Julian, Gregorian, sidereal time, Julian Day Number conversions.
pub mod calendar;

/// Coordinate systems and transformations.
pub mod coords;

/// Solar position computation.
pub mod sun;

/// Lunar position computation.
pub mod moon;

/// Planetary position computation (Mercury through Pluto).
pub mod planetary;

/// Nutation and precession corrections.
pub mod nutation;

/// Reference-frame ties: ICRS, FK5, mean J2000.0, and the mean equator/ecliptic of date.
pub mod frames;

/// ELP/MPP02 lunar theory (Chapront & Francou 2003) — high-precision geocentric lunar coordinates.
pub mod elp2000;

/// VSOP87D planetary theory — heliocentric ecliptic coordinates (J2000.0).
pub mod vsop87;

/// TOP2013 theory of the outer planets — heliocentric coordinates of Jupiter–Pluto.
pub mod top2013;

/// Annual aberration and light-time correction.
pub mod aberration;

/// Apparent position pipeline (geometric → aberration → nutation → apparent).
pub mod apparent;

/// Lunar phase computation — New Moon, First Quarter, Full Moon, Last Quarter.
pub mod phase;

/// Eclipse prediction — solar and lunar eclipse detection and classification.
pub mod eclipse;

/// Celestial events — eclipses, conjunctions, oppositions, transits, equinoxes, solstices.
pub mod event;

/// Zodiac signs and constellations — tropical, sidereal, bounds, cusps.
pub mod zodiac;

/// House systems — Placidus, Koch, Equal, Whole Sign, Porphyry.
pub mod house;

/// Planetary aspects — conjunction, opposition, trine, square, sextile, orbs.
pub mod aspect;

/// Planetary transits — ingress, retrograde, station, direct motion.
pub mod transit;

/// Rise, set, and meridian transit times.
pub mod riseset;

/// Parallax correction for topocentric positions.
pub mod parallax;

/// Physical ephemerides — apparent diameter, phase angle, illumination, elongation.
pub mod physical;

/// Fixed star catalog — navigational stars with proper motion.
pub mod star;

/// Atmospheric refraction corrections.
pub mod refraction;

/// Planetary phenomena — elongation, opposition, conjunction, station detection.
pub mod phenomena;

#[cfg(feature = "orbital")]
/// High-fidelity orbital mechanics via falak.
pub mod orbital;

#[cfg(feature = "logging")]
/// Logging initialization for the jyotish crate.
pub mod logging;

#[cfg(feature = "jpl")]
/// JPL DE ephemerides from NAIF SPK (`.bsp`) kernels — state vectors and
/// apparent positions.
pub mod jpl;

// --- Core re-exports ---
pub use apparent::{
    PositionType, TypedPosition, apparent_moon, apparent_position, apparent_sun, geometric_position,
};
pub use calendar::{
    DAYS_PER_JULIAN_CENTURY, J2000_0, JD_UNIX_EPOCH, day_of_week, gmst_degrees, gmst_degrees_tt,
    gmst_hours, gregorian_to_jd, gregorian_to_jdn, is_gregorian_leap_year, is_julian_leap_year,
    jd_to_gregorian, jd_to_unix, jdn_to_gregorian, jdn_to_julian, julian_centuries, julian_to_jdn,
    local_sidereal_time, local_sidereal_time_tt, unix_to_jd,
};
pub use error::{JyotishError, Result};
pub use planet::{Planet, PlanetaryPosition};

// Compile and run the README's Rust examples as doctests so they cannot
// drift from the real API.
#[cfg(doctest)]
#[doc = include_str!("../README.md")]
struct ReadmeDoctests;
