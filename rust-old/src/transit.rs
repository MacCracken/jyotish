//! Planetary transits — ingress, retrograde, station, direct motion.
//!
//! Provides detection of sign ingresses, retrograde/direct station points,
//! and general motion state for planets. Uses numerical differentiation
//! on the position functions to determine motion direction and velocity.

use crate::error::{JyotishError, Result};
use crate::planet::Planet;
use crate::zodiac::{Sign, tropical_sign};
use serde::{Deserialize, Serialize};
use std::fmt;

// ---------------------------------------------------------------------------
// Motion state
// ---------------------------------------------------------------------------

/// The apparent motion state of a planet.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[non_exhaustive]
pub enum MotionState {
    /// Moving forward through the zodiac (increasing longitude).
    Direct,
    /// Appearing to move backward (decreasing longitude).
    Retrograde,
    /// Momentarily stationary before turning retrograde.
    StationaryRetrograde,
    /// Momentarily stationary before turning direct.
    StationaryDirect,
}

impl fmt::Display for MotionState {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Direct => write!(f, "Direct"),
            Self::Retrograde => write!(f, "Retrograde"),
            Self::StationaryRetrograde => write!(f, "Stationary (Rx)"),
            Self::StationaryDirect => write!(f, "Stationary (D)"),
        }
    }
}

// ---------------------------------------------------------------------------
// Ingress
// ---------------------------------------------------------------------------

/// A sign ingress event.
#[derive(Debug, Clone, Copy)]
pub struct Ingress {
    /// The planet entering a new sign.
    pub planet: Planet,
    /// The sign being entered.
    pub sign: Sign,
    /// Julian Date of the ingress.
    pub jd: f64,
}

// ---------------------------------------------------------------------------
// Longitude function abstraction
// ---------------------------------------------------------------------------

/// Apparent ecliptic longitude of a body (true equinox of date) at a JD (TT).
///
/// Ingresses and stations are conventionally timed on apparent positions —
/// what published ephemerides list. For slow planets the light-time and
/// aberration offset (up to ~30″) shifts an ingress by days, and for the Sun
/// the ~20″ aberration + nutation shifts it by ~10 minutes.
fn longitude_at(planet: Planet, jd: f64) -> Result<f64> {
    crate::apparent::apparent_longitude(planet, jd)
}

/// Speed (°/day) below which a planet counts as stationary: ~5% of its
/// maximum geocentric direct speed. A single fixed threshold cannot work —
/// Neptune and Pluto never move faster than ~0.04°/day, so 0.05°/day made
/// them "stationary" all year.
fn station_threshold(planet: Planet) -> f64 {
    match planet {
        Planet::Mercury => 0.10,
        Planet::Venus => 0.06,
        Planet::Mars => 0.04,
        Planet::Jupiter => 0.012,
        Planet::Saturn => 0.007,
        Planet::Uranus => 0.003,
        Planet::Neptune | Planet::Pluto => 0.002,
        Planet::Sun | Planet::Moon => 0.0,
    }
}

// ---------------------------------------------------------------------------
// Daily motion and motion state
// ---------------------------------------------------------------------------

/// Compute the daily motion of a planet in degrees/day at a given Julian Date.
///
/// Uses central differences with a 1-day step for planets and 0.1-day
/// step for the Moon (which moves ~13°/day).
///
/// Positive values indicate direct motion; negative values indicate retrograde.
///
/// # Errors
///
/// Returns an error if the planet's position cannot be computed.
///
/// # Examples
///
/// ```
/// # use jyotish::transit::daily_motion;
/// # use jyotish::planet::Planet;
/// let motion = daily_motion(Planet::Sun, 2_451_545.0).unwrap();
/// // Sun moves ~1°/day, always direct
/// assert!(motion > 0.9 && motion < 1.1, "got {motion}");
/// ```
pub fn daily_motion(planet: Planet, jd: f64) -> Result<f64> {
    let h = match planet {
        Planet::Moon => 0.1,
        _ => 1.0,
    };

    let lon_before = longitude_at(planet, jd - h)?;
    let lon_after = longitude_at(planet, jd + h)?;

    // Handle wrap-around at 0°/360°
    let mut diff = lon_after - lon_before;
    if diff > 180.0 {
        diff -= 360.0;
    } else if diff < -180.0 {
        diff += 360.0;
    }

    Ok(diff / (2.0 * h))
}

/// Determine the motion state of a planet at a given Julian Date.
///
/// A planet is considered "stationary" if its speed is below ~5% of its
/// maximum direct speed (0.10°/day for Mercury down to 0.002°/day for
/// Neptune and Pluto). The Sun and Moon are always direct.
///
/// # Errors
///
/// Returns an error if the planet's position cannot be computed.
///
/// # Examples
///
/// ```
/// # use jyotish::transit::{motion_state, MotionState};
/// # use jyotish::planet::Planet;
/// let state = motion_state(Planet::Sun, 2_451_545.0).unwrap();
/// assert_eq!(state, MotionState::Direct);
/// ```
pub fn motion_state(planet: Planet, jd: f64) -> Result<MotionState> {
    let motion = daily_motion(planet, jd)?;

    // Sun and Moon are always direct
    if matches!(planet, Planet::Sun | Planet::Moon) {
        return Ok(MotionState::Direct);
    }

    if motion.abs() < station_threshold(planet) {
        // Check which direction it's turning
        let motion_before = daily_motion(planet, jd - 5.0)?;
        if motion_before > 0.0 {
            Ok(MotionState::StationaryRetrograde)
        } else {
            Ok(MotionState::StationaryDirect)
        }
    } else if motion > 0.0 {
        Ok(MotionState::Direct)
    } else {
        Ok(MotionState::Retrograde)
    }
}

// ---------------------------------------------------------------------------
// Ingress search
// ---------------------------------------------------------------------------

/// Find the next sign ingress for a planet after the given Julian Date.
///
/// Steps forward on apparent longitude until the tropical sign changes, then
/// bisects. The step is small enough to catch brief retrograde dips across a
/// cusp, and the search window covers the longest sign transit of each body
/// (Pluto can stay ~31 years in one sign).
///
/// # Errors
///
/// Returns an error if no ingress is found within that window.
///
/// # Examples
///
/// ```
/// # use jyotish::transit::next_ingress;
/// # use jyotish::planet::Planet;
/// let ingress = next_ingress(Planet::Sun, 2_451_545.0).unwrap();
/// assert!(ingress.jd > 2_451_545.0);
/// ```
#[tracing::instrument(level = "debug", skip_all, fields(?planet, jd))]
pub fn next_ingress(planet: Planet, jd: f64) -> Result<Ingress> {
    let start_lon = longitude_at(planet, jd)?;
    let start_sign = tropical_sign(start_lon).sign;

    // (step in days, search window in days)
    let (step, window) = match planet {
        Planet::Moon => (0.25, 5.0),
        Planet::Sun => (1.0, 40.0),
        Planet::Mercury | Planet::Venus | Planet::Mars => (1.0, 800.0),
        Planet::Jupiter => (2.0, 1_200.0),
        Planet::Saturn => (3.0, 3_000.0),
        Planet::Uranus => (5.0, 4_500.0),
        Planet::Neptune => (5.0, 6_500.0),
        Planet::Pluto => (5.0, 12_500.0),
    };

    let mut jd_a = jd;
    let mut jd_b = jd;
    let mut entered = None;
    while jd_b - jd < window {
        jd_b = jd_a + step;
        let sign_b = tropical_sign(longitude_at(planet, jd_b)?).sign;
        if sign_b != start_sign {
            entered = Some(sign_b);
            break;
        }
        jd_a = jd_b;
    }

    // Previously the loop fell through after its last step and reported a
    // bogus "ingress" into the starting sign (seen for Neptune and Pluto).
    let Some(entered) = entered else {
        return Err(JyotishError::InvalidParameter(format!(
            "no {planet} ingress within {window} days"
        )));
    };

    // The cusp crossed: the entered sign's start when moving forward, the
    // starting sign's own start when retrograding back into the previous one.
    let cusp = if entered.index() == (start_sign.index() + 1) % 12 {
        entered.cusp_longitude()
    } else {
        start_sign.cusp_longitude()
    };
    let offset = |t: f64| -> Result<f64> {
        Ok((longitude_at(planet, t)? - cusp + 540.0).rem_euclid(360.0) - 180.0)
    };
    let ingress_jd = crate::num::find_root(offset, jd_a, jd_b, offset(jd_a)?, offset(jd_b)?, 1e-8)?;

    Ok(Ingress {
        planet,
        sign: entered,
        jd: ingress_jd,
    })
}

/// Find the next retrograde station for a planet after the given Julian Date.
///
/// Searches forward for the point where daily motion crosses zero
/// going negative.
///
/// # Errors
///
/// Returns an error for Sun/Moon (always direct) or if the search
/// doesn't converge within the search window.
#[tracing::instrument(level = "debug", skip_all, fields(?planet, jd))]
pub fn next_retrograde_station(planet: Planet, jd: f64) -> Result<f64> {
    if matches!(planet, Planet::Sun | Planet::Moon) {
        return Err(JyotishError::InvalidParameter(
            "Sun and Moon do not go retrograde".into(),
        ));
    }

    let step = 5.0; // days
    let max_steps = 200; // ~2.7 years search window

    let mut jd_a = jd;
    let mut motion_a = daily_motion(planet, jd_a)?;

    // If already retrograde, skip past it first
    if motion_a < 0.0 {
        for _ in 0..max_steps {
            jd_a += step;
            motion_a = daily_motion(planet, jd_a)?;
            if motion_a > 0.0 {
                break;
            }
        }
    }

    // Find where motion goes from positive to negative
    let mut jd_b = jd_a;
    for _ in 0..max_steps {
        jd_b += step;
        let motion_b = daily_motion(planet, jd_b)?;
        if motion_b < 0.0 {
            // Solve for the zero of the (smooth) daily motion.
            return crate::num::find_root(
                |t| daily_motion(planet, t),
                jd_a,
                jd_b,
                motion_a,
                motion_b,
                1e-6,
            );
        }
        jd_a = jd_b;
        motion_a = motion_b;
    }

    Err(JyotishError::InvalidParameter(
        "retrograde station search did not converge".into(),
    ))
}

#[cfg(test)]
mod tests {
    use super::*;

    const JD_J2000: f64 = 2_451_545.0;

    #[test]
    fn sun_daily_motion() {
        let motion = daily_motion(Planet::Sun, JD_J2000).unwrap();
        // Sun moves ~1.0°/day
        assert!(motion > 0.9 && motion < 1.1, "got {motion}");
    }

    #[test]
    fn moon_daily_motion() {
        let motion = daily_motion(Planet::Moon, JD_J2000).unwrap();
        // Moon moves ~12-15°/day
        assert!(motion > 10.0 && motion < 16.0, "got {motion}");
    }

    #[test]
    fn sun_always_direct() {
        let state = motion_state(Planet::Sun, JD_J2000).unwrap();
        assert_eq!(state, MotionState::Direct);
    }

    #[test]
    fn moon_always_direct() {
        let state = motion_state(Planet::Moon, JD_J2000).unwrap();
        assert_eq!(state, MotionState::Direct);
    }

    #[test]
    fn mars_motion_state() {
        let state = motion_state(Planet::Mars, JD_J2000).unwrap();
        // Just verify it returns a valid state
        assert!(matches!(
            state,
            MotionState::Direct
                | MotionState::Retrograde
                | MotionState::StationaryRetrograde
                | MotionState::StationaryDirect
        ));
    }

    #[test]
    fn sun_next_ingress() {
        let ingress = next_ingress(Planet::Sun, JD_J2000).unwrap();
        assert_eq!(ingress.planet, Planet::Sun);
        assert!(ingress.jd > JD_J2000);
        // Sun ingress should be within ~31 days
        assert!(
            ingress.jd - JD_J2000 < 32.0,
            "took too long: {} days",
            ingress.jd - JD_J2000
        );
    }

    #[test]
    fn moon_next_ingress() {
        let ingress = next_ingress(Planet::Moon, JD_J2000).unwrap();
        assert_eq!(ingress.planet, Planet::Moon);
        // Moon changes sign every ~2.5 days
        assert!(
            ingress.jd - JD_J2000 < 4.0,
            "took too long: {} days",
            ingress.jd - JD_J2000
        );
    }

    #[test]
    fn retrograde_station_sun_errors() {
        assert!(next_retrograde_station(Planet::Sun, JD_J2000).is_err());
        assert!(next_retrograde_station(Planet::Moon, JD_J2000).is_err());
    }

    #[test]
    fn mars_retrograde_station() {
        // Mars goes retrograde roughly every 2 years
        let station_jd = next_retrograde_station(Planet::Mars, JD_J2000).unwrap();
        assert!(station_jd > JD_J2000);
        // Should find one within ~2.5 years
        assert!(station_jd - JD_J2000 < 900.0);
    }

    #[test]
    fn motion_state_display() {
        assert_eq!(MotionState::Direct.to_string(), "Direct");
        assert_eq!(MotionState::Retrograde.to_string(), "Retrograde");
    }

    #[test]
    fn motion_state_serde() {
        let state = MotionState::Retrograde;
        let json = serde_json::to_string(&state).unwrap();
        let restored: MotionState = serde_json::from_str(&json).unwrap();
        assert_eq!(restored, state);
    }

    #[test]
    fn slow_planet_ingress_is_a_real_sign_change() {
        // Pluto entered Aquarius for good on 2024-11-19; from 2025-01-01 the
        // next ingress (into Pisces) is decades away, and must not be a fake
        // "ingress" into the starting sign after the old 4000-day cap.
        let jd = 2_460_676.5; // 2025-01-01
        let start = tropical_sign(longitude_at(Planet::Pluto, jd).unwrap()).sign;
        match next_ingress(Planet::Pluto, jd) {
            Ok(ing) => {
                assert_ne!(ing.sign, start);
                assert!(ing.jd - jd > 4_000.0, "{ing:?}");
            }
            Err(e) => panic!("{e}"),
        }
        let jd = 2_461_192.5; // 2026-06-01
        let start = tropical_sign(longitude_at(Planet::Neptune, jd).unwrap()).sign;
        let ing = next_ingress(Planet::Neptune, jd).unwrap();
        assert_ne!(ing.sign, start);
    }

    #[test]
    fn sun_aries_ingress_2024_matches_equinox() {
        // The apparent Sun crosses 0° Aries at the March equinox,
        // 2024-03-20 03:06 UT ≈ 03:07:30 TT (JD 2460389.6302).
        let ing = next_ingress(Planet::Sun, 2_460_380.5).unwrap();
        assert_eq!(ing.sign, Sign::Aries);
        assert!(
            (ing.jd - 2_460_389.630_2).abs() < 2.0 / 1440.0,
            "{}",
            ing.jd
        );
    }

    #[test]
    fn slow_planets_are_not_always_stationary() {
        // Over 2024, Neptune and Pluto each station twice; they must be
        // Direct or Retrograde most of the year (they were "stationary" on
        // 365/365 days with the old fixed 0.05°/day threshold).
        for planet in [Planet::Uranus, Planet::Neptune, Planet::Pluto] {
            let mut stationary = 0;
            for day in (0..365).step_by(5) {
                let state = motion_state(planet, 2_460_310.5 + day as f64).unwrap();
                if matches!(
                    state,
                    MotionState::StationaryDirect | MotionState::StationaryRetrograde
                ) {
                    stationary += 1;
                }
            }
            assert!(
                stationary < 20,
                "{planet}: stationary on {stationary}/73 samples"
            );
        }
    }
}
