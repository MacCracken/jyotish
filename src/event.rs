//! Celestial events — eclipses, conjunctions, oppositions, equinoxes, solstices.
//!
//! Provides search functions for major astronomical events. Uses bisection
//! on the position functions to locate event times to high precision.
//!
//! Searches run on apparent longitudes (light-time, aberration and nutation
//! applied), as published ephemerides do; equinoxes and solstices agree with
//! Meeus Ch. 27 to well under a minute. (Before 1.0.1 they used the geometric
//! Sun and were ~14 minutes early.)

use crate::coords::normalize_degrees;
use crate::error::{JyotishError, Result};
use crate::planet::Planet;
use serde::{Deserialize, Serialize};
use std::fmt;

// ---------------------------------------------------------------------------
// Event types
// ---------------------------------------------------------------------------

/// A seasonal event (equinox or solstice).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[non_exhaustive]
pub enum Season {
    /// March equinox (Sun at 0° longitude).
    VernalEquinox,
    /// June solstice (Sun at 90° longitude).
    SummerSolstice,
    /// September equinox (Sun at 180° longitude).
    AutumnalEquinox,
    /// December solstice (Sun at 270° longitude).
    WinterSolstice,
}

impl Season {
    /// The target solar longitude for this seasonal event.
    #[must_use]
    pub fn target_longitude(self) -> f64 {
        match self {
            Self::VernalEquinox => 0.0,
            Self::SummerSolstice => 90.0,
            Self::AutumnalEquinox => 180.0,
            Self::WinterSolstice => 270.0,
        }
    }
}

impl fmt::Display for Season {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::VernalEquinox => write!(f, "Vernal Equinox"),
            Self::SummerSolstice => write!(f, "Summer Solstice"),
            Self::AutumnalEquinox => write!(f, "Autumnal Equinox"),
            Self::WinterSolstice => write!(f, "Winter Solstice"),
        }
    }
}

/// A conjunction or opposition between two bodies.
#[derive(Debug, Clone, Copy)]
pub struct SynodicEvent {
    /// The two bodies involved.
    pub body1: Planet,
    /// The second body.
    pub body2: Planet,
    /// Julian Date of the event.
    pub jd: f64,
    /// Angular separation at the event (0° for conjunction, ~180° for opposition).
    pub separation: f64,
    /// Whether this is an opposition (true) or conjunction (false).
    pub is_opposition: bool,
}

// ---------------------------------------------------------------------------
// Equinox and solstice search
// ---------------------------------------------------------------------------

/// Find the next occurrence of a seasonal event after the given Julian Date.
///
/// Solves for the instant the Sun's apparent longitude reaches the target.
///
/// # Errors
///
/// Returns [`JyotishError::EphemerisError`] if no crossing after `jd` is
/// found (only possible for non-finite input).
///
/// # Examples
///
/// ```
/// # use jyotish::event::{next_season, Season};
/// let jd = next_season(Season::VernalEquinox, 2_451_545.0).unwrap();
/// assert!(jd > 2_451_545.0);
/// // Vernal equinox 2000 was around March 20 → JD ~2451623
/// assert!((jd - 2_451_623.0).abs() < 2.0, "got {jd}");
/// ```
#[tracing::instrument(level = "debug", skip_all, fields(?season, jd))]
pub fn next_season(season: Season, jd: f64) -> Result<f64> {
    if !jd.is_finite() {
        return Err(JyotishError::InvalidParameter(format!(
            "non-finite Julian Date {jd}"
        )));
    }
    let target = season.target_longitude();
    let sun = |t: f64| crate::apparent::apparent_sun(t).position.longitude_deg;
    let f = |t: f64| Ok(signed_angle_diff(sun(t), target));

    // Try the estimate from `jd`; if the crossing it finds lies before `jd`
    // (the Sun is just past the target), the next one is a year later.
    let mut from = jd;
    for _ in 0..2 {
        // Estimate: the Sun moves ~1°/day
        let mut angle_ahead = target - sun(from);
        if angle_ahead <= 0.0 {
            angle_ahead += 360.0;
        }
        let estimate = from + angle_ahead;

        // Root-find in a ±20-day window around the estimate (the Sun moves
        // ~20° either way, so the bracket holds and never wraps).
        let (lo, hi) = (estimate - 20.0, estimate + 20.0);
        let result = crate::num::find_root(f, lo, hi, f(lo)?, f(hi)?, 1e-8)?;
        if result >= jd {
            return Ok(result);
        }
        from = jd + 300.0;
    }

    Err(JyotishError::EphemerisError(format!(
        "no {season} found after JD {jd}"
    )))
}

/// Find all four seasonal events (equinoxes and solstices) of the Gregorian
/// calendar year containing the given Julian Date.
///
/// Returns events in chronological order (March equinox first).
///
/// # Errors
///
/// Returns an error if `jd` is not finite.
///
/// # Examples
///
/// ```
/// # use jyotish::event::{seasons_of_year, Season};
/// // Any date in 2000 gives the 2000 equinoxes and solstices.
/// let s = seasons_of_year(2_451_545.0).unwrap(); // 2000-01-01
/// assert_eq!(s[0].0, Season::VernalEquinox);
/// assert!((s[0].1 - 2_451_623.8).abs() < 0.1); // 2000-03-20 07:35 UT
/// ```
#[tracing::instrument(level = "debug", skip_all, fields(jd))]
pub fn seasons_of_year(jd: f64) -> Result<Vec<(Season, f64)>> {
    if !jd.is_finite() {
        return Err(JyotishError::InvalidParameter(format!(
            "non-finite Julian Date {jd}"
        )));
    }
    // Previously this searched a window jd − 180 … jd + 186, which mixed two
    // years. All four events of a year fall between Jan 1 and Dec 31.
    let (year, ..) = crate::calendar::jd_to_gregorian(jd);
    let jan1 = crate::calendar::gregorian_to_jd(year, 1, 1, 0, 0, 0.0)?;

    [
        Season::VernalEquinox,
        Season::SummerSolstice,
        Season::AutumnalEquinox,
        Season::WinterSolstice,
    ]
    .into_iter()
    .map(|season| Ok((season, next_season(season, jan1)?)))
    .collect()
}

// ---------------------------------------------------------------------------
// Conjunction / opposition search
// ---------------------------------------------------------------------------

/// Find the next conjunction between two planets after the given Julian Date.
///
/// A conjunction occurs when two bodies have the same ecliptic longitude
/// (angular separation ≈ 0°).
///
/// The search window covers at least one full synodic cycle of the pair
/// (≈20 years for Jupiter–Saturn, ≈170 for Uranus–Neptune), so a slow pair
/// can take noticeably longer to search than a fast one.
///
/// # Errors
///
/// Returns an error if `body1 == body2` or no event is found in the window.
#[tracing::instrument(level = "debug", skip_all, fields(?body1, ?body2, jd))]
pub fn next_conjunction(body1: Planet, body2: Planet, jd: f64) -> Result<SynodicEvent> {
    find_synodic_event(body1, body2, jd, false)
}

/// Find the next opposition between two planets after the given Julian Date.
///
/// An opposition occurs when two bodies are ~180° apart in ecliptic longitude.
/// Only meaningful for superior planets (Mars+) relative to the Sun.
///
/// # Errors
///
/// Returns an error if `body1 == body2` or no event is found in the window.
#[tracing::instrument(level = "debug", skip_all, fields(?body1, ?body2, jd))]
pub fn next_opposition(body1: Planet, body2: Planet, jd: f64) -> Result<SynodicEvent> {
    find_synodic_event(body1, body2, jd, true)
}

/// Apparent longitude referred to the mean equinox: synodic events depend
/// only on differences, in which nutation cancels.
fn longitude_of(planet: Planet, jd: f64) -> Result<f64> {
    Ok(crate::apparent::aberrated_lon_lat(planet, jd)?.0)
}

/// Long-run mean geocentric motion in longitude used to size the search:
/// heliocentric sidereal motion (°/day), with the Sun standing in for the
/// Earth and the Moon's geocentric motion.
fn mean_motion(planet: Planet) -> f64 {
    match planet {
        Planet::Moon => 13.176_358,
        Planet::Mercury => 4.092_339,
        Planet::Venus => 1.602_131,
        Planet::Sun => 0.985_609,
        Planet::Mars => 0.524_033,
        Planet::Jupiter => 0.083_091,
        Planet::Saturn => 0.033_460,
        Planet::Uranus => 0.011_733,
        Planet::Neptune => 0.005_981,
        Planet::Pluto => 0.003_972,
    }
}

/// (step, window) in days for a synodic search between two bodies.
fn synodic_search_span(body1: Planet, body2: Planet) -> (f64, f64) {
    // The Moon laps everything in ~a month; a half-day step keeps both the
    // conjunction and the 180° wrap in separate steps.
    if body1 == Planet::Moon || body2 == Planet::Moon {
        return (0.5, 40.0);
    }
    // One synodic period from the mean motions, padded for retrograde loops,
    // never less than ~2.2 years (inner-planet pairs are irregular).
    let synodic = 360.0 / (mean_motion(body1) - mean_motion(body2)).abs();
    let window = (1.15 * synodic).max(800.0);
    let step = if window > 20_000.0 { 10.0 } else { 5.0 };
    (step, window)
}

fn find_synodic_event(
    body1: Planet,
    body2: Planet,
    jd: f64,
    opposition: bool,
) -> Result<SynodicEvent> {
    if body1 == body2 {
        return Err(JyotishError::InvalidParameter(format!(
            "conjunction/opposition needs two different bodies, got {body1} twice"
        )));
    }
    let target_sep = if opposition { 180.0 } else { 0.0 };
    let (step, window) = synodic_search_span(body1, body2);
    let max_steps = (window / step).ceil() as usize;

    let mut jd_prev = jd;
    let mut diff_prev = synodic_diff(body1, body2, jd_prev, target_sep)?;

    for _ in 0..max_steps {
        let jd_curr = jd_prev + step;
        let diff_curr = synodic_diff(body1, body2, jd_curr, target_sep)?;

        // Look for sign change (crossing through zero)
        if diff_prev * diff_curr < 0.0 && diff_prev.abs() < 90.0 && diff_curr.abs() < 90.0 {
            // A genuine crossing (not the ±180° wrap): solve for it.
            let event_jd = crate::num::find_root(
                |t| synodic_diff(body1, body2, t, target_sep),
                jd_prev,
                jd_curr,
                diff_prev,
                diff_curr,
                1e-8,
            )?;
            let lon1 = longitude_of(body1, event_jd)?;
            let lon2 = longitude_of(body2, event_jd)?;
            let sep = crate::aspect::angular_separation(lon1, lon2);

            // Verify this is actually the correct type of event
            // (wrapping at 0°/360° can cause false positives)
            if (sep - target_sep).abs() < 10.0 {
                return Ok(SynodicEvent {
                    body1,
                    body2,
                    jd: event_jd,
                    separation: sep,
                    is_opposition: opposition,
                });
            }
        }

        diff_prev = diff_curr;
        jd_prev = jd_curr;
    }

    Err(JyotishError::InvalidParameter(format!(
        "no {body1}–{body2} {} within {window:.0} days",
        if opposition {
            "opposition"
        } else {
            "conjunction"
        }
    )))
}

/// Compute the signed angular difference for synodic event detection.
///
/// For conjunction (target=0): tracks when lon1-lon2 crosses 0°.
/// For opposition (target=180): tracks when lon1-lon2 crosses 180°.
fn synodic_diff(body1: Planet, body2: Planet, jd: f64, target_sep: f64) -> Result<f64> {
    let lon1 = longitude_of(body1, jd)?;
    let lon2 = longitude_of(body2, jd)?;
    // Elongation of body1 from body2 in [0, 360)
    let elongation = normalize_degrees(lon1 - lon2);
    // Signed difference from target, in [-180, 180)
    let mut diff = elongation - target_sep;
    if diff > 180.0 {
        diff -= 360.0;
    } else if diff < -180.0 {
        diff += 360.0;
    }
    Ok(diff)
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/// Signed angular difference: positive if `lon` is ahead of `target` (CCW).
fn signed_angle_diff(lon: f64, target: f64) -> f64 {
    let mut diff = lon - target;
    if diff > 180.0 {
        diff -= 360.0;
    } else if diff < -180.0 {
        diff += 360.0;
    }
    diff
}

#[cfg(test)]
mod tests {
    use super::*;

    const JD_J2000: f64 = 2_451_545.0;

    #[test]
    fn vernal_equinox_2000() {
        let jd = next_season(Season::VernalEquinox, JD_J2000).unwrap();
        // Vernal equinox 2000: March 20, ~JD 2451623.8
        assert!((jd - 2_451_623.8).abs() < 1.5, "got {jd}");
    }

    #[test]
    fn summer_solstice_2000() {
        let jd = next_season(Season::SummerSolstice, JD_J2000).unwrap();
        // Summer solstice 2000: June 21, ~JD 2451716
        assert!((jd - 2_451_716.0).abs() < 2.0, "got {jd}");
    }

    #[test]
    fn all_four_seasons() {
        let seasons = seasons_of_year(JD_J2000).unwrap();
        assert_eq!(seasons.len(), 4);
        // Should be in chronological order
        for i in 0..3 {
            assert!(seasons[i].1 < seasons[i + 1].1);
        }
    }

    #[test]
    fn season_display() {
        assert_eq!(Season::VernalEquinox.to_string(), "Vernal Equinox");
        assert_eq!(Season::WinterSolstice.to_string(), "Winter Solstice");
    }

    #[test]
    fn season_serde() {
        let season = Season::AutumnalEquinox;
        let json = serde_json::to_string(&season).unwrap();
        let restored: Season = serde_json::from_str(&json).unwrap();
        assert_eq!(restored, season);
    }

    #[test]
    fn conjunction_venus_jupiter() {
        // Find the next Venus-Jupiter conjunction after J2000.0
        let event = next_conjunction(Planet::Venus, Planet::Jupiter, JD_J2000).unwrap();
        assert!(event.jd > JD_J2000);
        assert!(!event.is_opposition);
        // At conjunction, separation should be small
        assert!(event.separation < 5.0, "separation = {}", event.separation);
    }

    #[test]
    fn opposition_jupiter_sun() {
        // Find the next Jupiter-Sun opposition after J2000.0
        let event = next_opposition(Planet::Jupiter, Planet::Sun, JD_J2000).unwrap();
        assert!(event.jd > JD_J2000);
        assert!(event.is_opposition);
        // At opposition, separation should be near 180°
        assert!(
            (event.separation - 180.0).abs() < 10.0,
            "separation = {}",
            event.separation
        );
    }

    #[test]
    fn june_solstice_1962_meeus_27a() {
        // Meeus Ex. 27.a: June solstice 1962 at JDE 2437837.39245
        // (21h25m TD). Was ~14 minutes early with the geometric Sun.
        let jd = next_season(Season::SummerSolstice, 2_437_800.5).unwrap();
        assert!(
            (jd - 2_437_837.392_45).abs() < 1.0 / 1440.0,
            "off by {} min",
            (jd - 2_437_837.392_45) * 1440.0
        );
    }

    #[test]
    fn march_equinox_2024() {
        // 2024-03-20 03:06 UTC ≈ 03:07:30 TT (USNO).
        let jd = next_season(Season::VernalEquinox, 2_460_310.5).unwrap();
        assert!((jd - 2_460_389.630_2).abs() < 2.0 / 1440.0, "{jd}");
    }

    #[test]
    fn seasons_of_year_stays_in_the_calendar_year() {
        for jd in [2_451_545.0, 2_451_700.0, 2_451_900.0] {
            // Every date in 2000 must give the 2000 events.
            let s = seasons_of_year(jd).unwrap();
            let years: Vec<i32> = s
                .iter()
                .map(|(_, t)| crate::calendar::jd_to_gregorian(*t).0)
                .collect();
            assert_eq!(years, vec![2000; 4], "jd {jd}: {s:?}");
            assert_eq!(s[0].0, Season::VernalEquinox);
            assert_eq!(s[3].0, Season::WinterSolstice);
        }
        assert!(seasons_of_year(f64::NAN).is_err());
    }

    #[test]
    fn great_conjunction_2020() {
        // Jupiter–Saturn conjunction 2020-12-21 ~18:20 UT. From 2017 it is
        // ~4 years away — beyond the old 1000-day cap.
        let ev = next_conjunction(Planet::Jupiter, Planet::Saturn, 2_457_754.5).unwrap();
        assert!((ev.jd - 2_459_205.26).abs() < 0.1, "{}", ev.jd);
        assert!(ev.separation < 0.01);
    }

    #[test]
    fn same_body_rejected() {
        assert!(next_conjunction(Planet::Mars, Planet::Mars, JD_J2000).is_err());
    }
}
