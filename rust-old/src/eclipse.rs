//! Eclipse prediction — solar and lunar eclipse detection.
//!
//! Implements Meeus, *Astronomical Algorithms* (2nd ed.), Chapter 54: for
//! each lunation the time of maximum eclipse, the shadow-axis distance γ and
//! the umbral-cone radius u are computed from the lunation's mean elements,
//! and the eclipse is classified and its magnitude found from them. Times of
//! maximum are typically good to a few minutes, γ to ~0.001.
//!
//! This is not a full Besselian-element computation: it gives the global
//! character of each eclipse, not local circumstances. Grazing partial
//! eclipses of magnitude below ~0.003 sit inside the method's γ precision
//! and may be missed (e.g. 1935 January 5, magnitude 0.0013).
//!
//! # Examples
//!
//! ```
//! # use jyotish::eclipse::{next_solar_eclipse, next_lunar_eclipse, eclipses_in_year};
//! // Find the next solar eclipse after J2000.0
//! let eclipse = next_solar_eclipse(2_451_545.0).unwrap();
//! assert!(eclipse.magnitude > 0.0);
//!
//! // Find all eclipses in a year
//! let eclipses = eclipses_in_year(2000).unwrap();
//! assert!(!eclipses.is_empty());
//! ```

use crate::coords::deg_to_rad;
use crate::error::{JyotishError, Result};
use serde::{Deserialize, Serialize};
use std::fmt;

/// Maximum number of lunations to search before giving up. Eclipse seasons
/// are ~6 lunations apart, so this is generous.
const MAX_SEARCH_LUNATIONS: u32 = 50;

/// Earth's equatorial radius in km.
const EARTH_RADIUS_KM: f64 = 6378.14;

/// Mean synodic month (days) and the epoch of lunation k = 0 (Meeus 49.1).
const SYNODIC_MONTH: f64 = 29.530_588_861;
const LUNATION_EPOCH: f64 = 2_451_550.097_66;

// ---------------------------------------------------------------------------
// EclipseType
// ---------------------------------------------------------------------------

/// Classification of an eclipse event.
///
/// Solar eclipses occur at new moon when the Moon passes between the Sun and
/// Earth. Lunar eclipses occur at full moon when the Moon passes through
/// Earth's shadow.
///
/// # Examples
///
/// ```
/// # use jyotish::eclipse::EclipseType;
/// let et = EclipseType::SolarTotal;
/// assert_eq!(format!("{et}"), "Total Solar Eclipse");
/// ```
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum EclipseType {
    /// Total solar eclipse — Moon completely covers the Sun.
    SolarTotal,
    /// Annular solar eclipse — Moon is too far to cover the Sun completely.
    SolarAnnular,
    /// Partial solar eclipse — Moon only partially covers the Sun.
    SolarPartial,
    /// Hybrid (annular-total) solar eclipse — transitions between annular and total.
    SolarHybrid,
    /// Total lunar eclipse — Moon is fully immersed in Earth's umbral shadow.
    LunarTotal,
    /// Partial lunar eclipse — Moon partially enters Earth's umbral shadow.
    LunarPartial,
    /// Penumbral lunar eclipse — Moon passes through Earth's penumbral shadow only.
    LunarPenumbral,
}

impl fmt::Display for EclipseType {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::SolarTotal => write!(f, "Total Solar Eclipse"),
            Self::SolarAnnular => write!(f, "Annular Solar Eclipse"),
            Self::SolarPartial => write!(f, "Partial Solar Eclipse"),
            Self::SolarHybrid => write!(f, "Hybrid Solar Eclipse"),
            Self::LunarTotal => write!(f, "Total Lunar Eclipse"),
            Self::LunarPartial => write!(f, "Partial Lunar Eclipse"),
            Self::LunarPenumbral => write!(f, "Penumbral Lunar Eclipse"),
        }
    }
}

// ---------------------------------------------------------------------------
// Eclipse struct
// ---------------------------------------------------------------------------

/// An eclipse event with its type, timing, magnitude, and geometry.
///
/// # Fields
///
/// - `eclipse_type` — classification of the eclipse.
/// - `jd_max` — Julian Date of maximum eclipse.
/// - `magnitude` — eclipse magnitude (fraction of the Sun's or Moon's diameter
///   obscured). Typically 0.0–1.0+; values above 1.0 indicate a total eclipse
///   where the obscuring body appears larger than the obscured body.
/// - `gamma` — distance of the Moon's shadow axis from Earth's center, measured
///   in Earth radii. For lunar eclipses, this represents the Moon's offset from
///   the center of Earth's shadow.
///
/// # Examples
///
/// ```
/// # use jyotish::eclipse::{Eclipse, EclipseType};
/// let e = Eclipse {
///     eclipse_type: EclipseType::SolarTotal,
///     jd_max: 2_451_545.0,
///     magnitude: 1.02,
///     gamma: 0.15,
/// };
/// assert!(e.magnitude > 1.0);
/// ```
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct Eclipse {
    /// The type/classification of this eclipse.
    pub eclipse_type: EclipseType,
    /// Julian Date of maximum eclipse.
    pub jd_max: f64,
    /// Eclipse magnitude (fraction obscured; >1.0 for total solar eclipses).
    pub magnitude: f64,
    /// Distance of shadow axis from Earth's center in Earth radii.
    pub gamma: f64,
}

impl fmt::Display for Eclipse {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{} at JD {:.4} (mag={:.4}, gamma={:.4})",
            self.eclipse_type, self.jd_max, self.magnitude, self.gamma
        )
    }
}

// ---------------------------------------------------------------------------
// Meeus Ch. 54
// ---------------------------------------------------------------------------

/// Circumstances of the syzygy with lunation number `k`.
#[derive(Debug, Clone, Copy)]
struct Syzygy {
    /// Time of maximum eclipse (JDE, TT).
    jde: f64,
    /// Least distance of the shadow axis from Earth's centre (solar) or of
    /// the Moon's centre from the shadow axis (lunar), Earth radii.
    gamma: f64,
    /// Radius of the umbral cone in the fundamental plane, Earth radii.
    u: f64,
    /// Moon's distance (km), for the central-eclipse magnitude.
    moon_km: f64,
}

/// Meeus Ch. 54 for lunation `k` (an integer for a new moon, integer + 0.5
/// for a full moon). Returns `None` when the Moon is too far from a node
/// for any eclipse (|sin F| > 0.36).
fn syzygy(k: f64, solar: bool) -> Option<Syzygy> {
    let t = k / 1236.85;
    let (t2, t3, t4) = (t * t, t * t * t, t * t * t * t);

    let f = deg_to_rad(
        160.7108 + 390.670_502_84 * k - 0.001_611_8 * t2 - 0.000_002_27 * t3 + 0.000_000_011 * t4,
    );
    if f.sin().abs() > 0.36 {
        return None;
    }

    let mean_jde = LUNATION_EPOCH + SYNODIC_MONTH * k + 0.000_154_37 * t2 - 0.000_000_150 * t3
        + 0.000_000_000_73 * t4;
    let m = deg_to_rad(2.5534 + 29.105_356_70 * k - 0.000_001_4 * t2 - 0.000_000_11 * t3);
    let mp = deg_to_rad(
        201.5643 + 385.816_935_28 * k + 0.010_758_2 * t2 + 0.000_012_38 * t3 - 0.000_000_058 * t4,
    );
    let om = deg_to_rad(124.7746 - 1.563_755_88 * k + 0.002_067_2 * t2 + 0.000_002_15 * t3);
    let e = 1.0 - 0.002_516 * t - 0.000_007_4 * t2;
    let f1 = f - deg_to_rad(0.02665) * om.sin();
    let a1 = deg_to_rad(299.77 + 0.107_408 * k - 0.009_173 * t2);

    let (c_mp, c_m) = if solar {
        (-0.4075, 0.1721)
    } else {
        (-0.4065, 0.1727)
    };
    let jde = mean_jde + c_mp * mp.sin() + c_m * e * m.sin() + 0.0161 * (2.0 * mp).sin()
        - 0.0097 * (2.0 * f1).sin()
        + 0.0073 * e * (mp - m).sin()
        - 0.0050 * e * (mp + m).sin()
        - 0.0023 * (mp - 2.0 * f1).sin()
        + 0.0021 * e * (2.0 * m).sin()
        + 0.0012 * (mp + 2.0 * f1).sin()
        + 0.0006 * e * (2.0 * mp + m).sin()
        - 0.0004 * (3.0 * mp).sin()
        - 0.0003 * e * (m + 2.0 * f1).sin()
        + 0.0003 * a1.sin()
        - 0.0002 * e * (m - 2.0 * f1).sin()
        - 0.0002 * e * (2.0 * mp - m).sin()
        - 0.0002 * om.sin();

    let p = 0.2070 * e * m.sin() + 0.0024 * e * (2.0 * m).sin() - 0.0392 * mp.sin()
        + 0.0116 * (2.0 * mp).sin()
        - 0.0073 * e * (mp + m).sin()
        + 0.0067 * e * (mp - m).sin()
        + 0.0118 * (2.0 * f1).sin();
    let q = 5.2207 - 0.0048 * e * m.cos() + 0.0020 * e * (2.0 * m).cos()
        - 0.3299 * mp.cos()
        - 0.0060 * e * (mp + m).cos()
        + 0.0041 * e * (mp - m).cos();
    let w = f1.cos().abs();
    let gamma = (p * f1.cos() + q * f1.sin()) * (1.0 - 0.0048 * w);
    let u = 0.0059 + 0.0046 * e * m.cos() - 0.0182 * mp.cos() + 0.0004 * (2.0 * mp).cos()
        - 0.0005 * (m + mp).cos();

    Some(Syzygy {
        jde,
        gamma,
        u,
        moon_km: crate::moon::lunar_distance_km(jde),
    })
}

/// Lunation number of the first syzygy that can fall after `jd`.
fn first_k(jd: f64, offset: f64) -> f64 {
    ((jd - LUNATION_EPOCH) / SYNODIC_MONTH - offset).floor() - 1.0 + offset
}

/// Classify a solar eclipse (Meeus Ch. 54); `None` if none occurs.
fn classify_solar(sz: &Syzygy) -> Option<(EclipseType, f64)> {
    let (g, u) = (sz.gamma.abs(), sz.u);
    if g > 1.5433 + u {
        return None;
    }
    // Ratio of apparent diameters seen from the point of greatest eclipse,
    // where the Moon is nearer by ~R⊕·√(1 − γ²) than from Earth's centre.
    let central_ratio = |moon_km: f64| {
        let t = sz.jde;
        let sun_sd = 959.63 / crate::sun::solar_distance_au(t);
        let near = moon_km - EARTH_RADIUS_KM * (1.0 - g * g).max(0.0).sqrt();
        (358_473_400.0 / near) / sun_sd
    };
    if g < 0.9972 {
        // Central eclipse
        let ty = if u < 0.0 {
            EclipseType::SolarTotal
        } else if u > 0.0047 {
            EclipseType::SolarAnnular
        } else if u < 0.00464 * (1.0 - g * g).sqrt() {
            EclipseType::SolarHybrid
        } else {
            EclipseType::SolarAnnular
        };
        Some((ty, central_ratio(sz.moon_km)))
    } else {
        // The axis misses the Earth. Meeus's greatest-magnitude formula —
        // linear in the axis's distance beyond the limb — holds for the
        // whole non-central regime (it reproduces NASA's magnitudes for the
        // non-central eclipses of 2014-04-29 and 2043-04-09 to ~0.001).
        let magnitude = (1.5433 + u - g) / (0.5461 + 2.0 * u);
        let ty = if g >= 0.9972 + u.abs() {
            EclipseType::SolarPartial
        } else if u < 0.0 {
            // Non-central total: the umbra grazes the Earth.
            EclipseType::SolarTotal
        } else {
            // Non-central annular.
            EclipseType::SolarAnnular
        };
        Some((ty, magnitude))
    }
}

/// Classify a lunar eclipse (Meeus Ch. 54); `None` if none occurs. The
/// magnitude is the umbral magnitude for partial/total eclipses and the
/// penumbral magnitude for penumbral ones.
fn classify_lunar(sz: &Syzygy) -> Option<(EclipseType, f64)> {
    let (g, u) = (sz.gamma.abs(), sz.u);
    let penumbral = (1.5573 + u - g) / 0.5450;
    let umbral = (1.0128 - u - g) / 0.5450;
    if penumbral <= 0.0 {
        None
    } else if umbral >= 1.0 {
        Some((EclipseType::LunarTotal, umbral))
    } else if umbral > 0.0 {
        Some((EclipseType::LunarPartial, umbral))
    } else {
        Some((EclipseType::LunarPenumbral, penumbral))
    }
}

/// Search successive syzygies after `jd` for the first eclipse.
fn next_eclipse(jd: f64, solar: bool) -> Result<Eclipse> {
    if !jd.is_finite() {
        return Err(JyotishError::InvalidParameter(format!(
            "non-finite Julian Date {jd}"
        )));
    }
    let offset = if solar { 0.0 } else { 0.5 };
    let mut k = first_k(jd, offset);
    for _ in 0..MAX_SEARCH_LUNATIONS + 2 {
        if let Some(sz) = syzygy(k, solar) {
            let class = if solar {
                classify_solar(&sz)
            } else {
                classify_lunar(&sz)
            };
            if let Some((eclipse_type, magnitude)) = class
                && sz.jde > jd
            {
                return Ok(Eclipse {
                    eclipse_type,
                    jd_max: sz.jde,
                    magnitude,
                    gamma: sz.gamma,
                });
            }
        }
        k += 1.0;
    }
    Err(JyotishError::EphemerisError(format!(
        "no {} eclipse found within {MAX_SEARCH_LUNATIONS} lunations",
        if solar { "solar" } else { "lunar" }
    )))
}

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

/// Find the next solar eclipse after the given Julian Date (TT).
///
/// Returns the first lunation after `jd` whose Meeus Ch. 54 circumstances
/// give an eclipse anywhere on Earth. `jd_max` is the time of greatest
/// eclipse (TT); for total/annular/hybrid eclipses `magnitude` is the ratio
/// of apparent diameters at greatest eclipse, for partial ones the greatest
/// magnitude.
///
/// # Errors
///
/// Returns [`JyotishError::EphemerisError`] if no eclipse is found within
/// the search limit (approximately 4 years), or `InvalidParameter` for a
/// non-finite `jd`.
///
/// # Examples
///
/// ```
/// # use jyotish::eclipse::{next_solar_eclipse, EclipseType};
/// // The first solar eclipse after J2000.0 was the partial of 2000-02-05.
/// let eclipse = next_solar_eclipse(2_451_545.0).unwrap();
/// assert!((eclipse.jd_max - 2_451_580.0).abs() < 1.0);
/// assert_eq!(eclipse.eclipse_type, EclipseType::SolarPartial);
/// ```
#[tracing::instrument(level = "debug", skip_all, fields(jd))]
pub fn next_solar_eclipse(jd: f64) -> Result<Eclipse> {
    next_eclipse(jd, true)
}

/// Find the next lunar eclipse after the given Julian Date (TT).
///
/// `magnitude` is the umbral magnitude for total and partial eclipses and
/// the penumbral magnitude for penumbral ones; `gamma` is the least
/// distance of the Moon's centre from the shadow axis in Earth radii.
///
/// # Errors
///
/// Returns [`JyotishError::EphemerisError`] if no eclipse is found within
/// the search limit (approximately 4 years), or `InvalidParameter` for a
/// non-finite `jd`.
///
/// # Examples
///
/// ```
/// # use jyotish::eclipse::{next_lunar_eclipse, EclipseType};
/// // 2000-01-21: total lunar eclipse
/// let eclipse = next_lunar_eclipse(2_451_545.0).unwrap();
/// assert_eq!(eclipse.eclipse_type, EclipseType::LunarTotal);
/// assert!(eclipse.magnitude > 1.0);
/// ```
#[tracing::instrument(level = "debug", skip_all, fields(jd))]
pub fn next_lunar_eclipse(jd: f64) -> Result<Eclipse> {
    next_eclipse(jd, false)
}

/// Find all eclipses (solar and lunar) in a given calendar year.
///
/// Returns a vector of [`Eclipse`] events sorted by Julian Date. Searches
/// the full year from January 1 through December 31.
///
/// # Errors
///
/// Returns an error if the year-to-JD conversion fails.
///
/// # Examples
///
/// ```
/// # use jyotish::eclipse::eclipses_in_year;
/// let eclipses = eclipses_in_year(2000).unwrap();
/// assert!(eclipses.len() >= 2, "expected at least 2 eclipses in 2000");
/// for e in &eclipses {
///     assert!(e.magnitude > 0.0);
/// }
/// ```
#[tracing::instrument(level = "debug", skip_all, fields(year))]
pub fn eclipses_in_year(year: i32) -> Result<Vec<Eclipse>> {
    let jd_start = crate::calendar::gregorian_to_jd(year, 1, 1, 0, 0, 0.0)?;
    let jd_end = crate::calendar::gregorian_to_jd(year + 1, 1, 1, 0, 0, 0.0)?;

    let mut eclipses = Vec::new();
    let mut search_jd = jd_start;

    // Search for solar eclipses
    loop {
        match next_solar_eclipse(search_jd) {
            Ok(e) if e.jd_max < jd_end => {
                search_jd = e.jd_max + 20.0;
                eclipses.push(e);
            }
            _ => break,
        }
    }

    // Search for lunar eclipses
    search_jd = jd_start;
    loop {
        match next_lunar_eclipse(search_jd) {
            Ok(e) if e.jd_max < jd_end => {
                search_jd = e.jd_max + 20.0;
                eclipses.push(e);
            }
            _ => break,
        }
    }

    eclipses.sort_by(|a, b| a.jd_max.total_cmp(&b.jd_max));
    Ok(eclipses)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// J2000.0 epoch.
    const J2000: f64 = 2_451_545.0;

    #[test]
    fn next_solar_eclipse_after_j2000() {
        // 2000-02-05: partial solar eclipse, JD ~2451580
        let eclipse = next_solar_eclipse(J2000).unwrap();
        assert!(
            (eclipse.jd_max - 2_451_580.0).abs() < 5.0,
            "solar eclipse JD = {}, expected ~2451580",
            eclipse.jd_max
        );
        assert!(
            eclipse.magnitude > 0.0,
            "magnitude should be positive: {}",
            eclipse.magnitude
        );
        matches!(
            eclipse.eclipse_type,
            EclipseType::SolarTotal
                | EclipseType::SolarAnnular
                | EclipseType::SolarPartial
                | EclipseType::SolarHybrid
        );
    }

    #[test]
    fn next_lunar_eclipse_after_j2000() {
        // 2000-01-21: total lunar eclipse, JD ~2451564
        // Search from just before J2000 to catch this eclipse
        let eclipse = next_lunar_eclipse(J2000 - 30.0).unwrap();
        assert!(
            (eclipse.jd_max - 2_451_564.0).abs() < 5.0,
            "lunar eclipse JD = {}, expected ~2451564",
            eclipse.jd_max
        );
        assert!(
            eclipse.magnitude > 0.0,
            "magnitude should be positive: {}",
            eclipse.magnitude
        );
    }

    #[test]
    fn eclipses_in_year_2000() {
        let eclipses = eclipses_in_year(2000).unwrap();
        assert!(
            eclipses.len() >= 2,
            "expected at least 2 eclipses in 2000, got {}",
            eclipses.len()
        );

        // Verify they are sorted by date
        for w in eclipses.windows(2) {
            assert!(w[0].jd_max <= w[1].jd_max, "eclipses not sorted by date");
        }

        // All magnitudes should be positive
        for e in &eclipses {
            assert!(e.magnitude > 0.0, "eclipse magnitude <= 0: {e}");
        }
    }

    #[test]
    fn eclipse_magnitude_valid_range() {
        let eclipse = next_solar_eclipse(J2000).unwrap();
        assert!(
            eclipse.magnitude > 0.0 && eclipse.magnitude < 2.0,
            "solar eclipse magnitude out of range: {}",
            eclipse.magnitude
        );

        let eclipse = next_lunar_eclipse(J2000).unwrap();
        assert!(
            eclipse.magnitude > 0.0 && eclipse.magnitude < 5.0,
            "lunar eclipse magnitude out of range: {}",
            eclipse.magnitude
        );
    }

    #[test]
    fn eclipse_type_display() {
        assert_eq!(EclipseType::SolarTotal.to_string(), "Total Solar Eclipse");
        assert_eq!(
            EclipseType::SolarAnnular.to_string(),
            "Annular Solar Eclipse"
        );
        assert_eq!(
            EclipseType::SolarPartial.to_string(),
            "Partial Solar Eclipse"
        );
        assert_eq!(EclipseType::SolarHybrid.to_string(), "Hybrid Solar Eclipse");
        assert_eq!(EclipseType::LunarTotal.to_string(), "Total Lunar Eclipse");
        assert_eq!(
            EclipseType::LunarPartial.to_string(),
            "Partial Lunar Eclipse"
        );
        assert_eq!(
            EclipseType::LunarPenumbral.to_string(),
            "Penumbral Lunar Eclipse"
        );
    }

    #[test]
    fn eclipse_type_serde_roundtrip() {
        let types = [
            EclipseType::SolarTotal,
            EclipseType::SolarAnnular,
            EclipseType::SolarPartial,
            EclipseType::SolarHybrid,
            EclipseType::LunarTotal,
            EclipseType::LunarPartial,
            EclipseType::LunarPenumbral,
        ];
        for et in &types {
            let json = serde_json::to_string(et).unwrap();
            let rt: EclipseType = serde_json::from_str(&json).unwrap();
            assert_eq!(*et, rt, "roundtrip failed for {et}");
        }
    }

    #[test]
    fn eclipse_struct_serde_roundtrip() {
        let e = Eclipse {
            eclipse_type: EclipseType::SolarTotal,
            jd_max: 2_451_580.0,
            magnitude: 1.024,
            gamma: 0.123,
        };
        let json = serde_json::to_string(&e).unwrap();
        let rt: Eclipse = serde_json::from_str(&json).unwrap();
        assert_eq!(rt.eclipse_type, e.eclipse_type);
        assert!((rt.jd_max - e.jd_max).abs() < 1e-10);
        assert!((rt.magnitude - e.magnitude).abs() < 1e-10);
        assert!((rt.gamma - e.gamma).abs() < 1e-10);
    }

    #[test]
    fn eclipse_display() {
        let e = Eclipse {
            eclipse_type: EclipseType::SolarTotal,
            jd_max: 2_451_580.123_4,
            magnitude: 1.024,
            gamma: 0.123,
        };
        let s = e.to_string();
        assert!(s.contains("Total Solar Eclipse"));
        assert!(s.contains("2451580.1234"));
    }

    #[test]
    fn solar_eclipse_gamma_in_range() {
        let eclipse = next_solar_eclipse(J2000).unwrap();
        assert!(
            eclipse.gamma.abs() < 1.6,
            "gamma out of expected range: {}",
            eclipse.gamma
        );
    }

    /// (search start JD, expected type, JD of greatest eclipse (TT), γ, magnitude)
    /// — NASA/Espenak values, Meeus Ex. 54.a/b.
    type Case = (f64, EclipseType, f64, f64, f64);

    fn check(cases: &[Case], solar: bool) {
        for &(start, ty, jd, gamma, mag) in cases {
            let e = if solar {
                next_solar_eclipse(start)
            } else {
                next_lunar_eclipse(start)
            }
            .unwrap();
            assert_eq!(e.eclipse_type, ty, "JD {jd}: {e}");
            assert!((e.jd_max - jd).abs() < 10.0 / 1440.0, "JD {jd}: {e}");
            assert!((e.gamma - gamma).abs() < 0.01, "JD {jd}: {e}");
            assert!((e.magnitude - mag).abs() < 0.015, "JD {jd}: {e}");
        }
    }

    #[test]
    fn meeus_54a_partial_solar_1993() {
        // JDE 2449129.0979, γ = 1.1348, u = 0.0097, magnitude 0.740.
        let e = next_solar_eclipse(2_449_108.5).unwrap();
        assert_eq!(e.eclipse_type, EclipseType::SolarPartial);
        assert!((e.jd_max - 2_449_129.097_9).abs() < 1e-3, "{e}");
        assert!((e.gamma - 1.1348).abs() < 1e-4, "{e}");
        assert!((e.magnitude - 0.740).abs() < 1e-3, "{e}");
    }

    #[test]
    fn meeus_54b_penumbral_lunar_1973() {
        // 1973 June 15: penumbral, γ = −1.3249, penumbral magnitude 0.4625.
        let e = next_lunar_eclipse(2_441_840.5).unwrap();
        assert_eq!(e.eclipse_type, EclipseType::LunarPenumbral);
        assert!((e.jd_max - 2_441_849.368_7).abs() < 1e-3, "{e}");
        assert!((e.gamma + 1.3249).abs() < 1e-3, "{e}");
        assert!((e.magnitude - 0.4625).abs() < 1e-3, "{e}");
    }

    #[test]
    fn solar_eclipses_match_nasa() {
        use EclipseType::*;
        check(
            &[
                (2_460_400.5, SolarTotal, 2_460_409.263, 0.3431, 1.0566), // 2024-04-08
                (2_457_970.5, SolarTotal, 2_457_987.269, 0.4367, 1.0306), // 2017-08-21
                (2_460_220.5, SolarAnnular, 2_460_232.251, 0.3753, 0.9520), // 2023-10-14
                // Hybrids — the old 0.5″ diameter test called these annular.
                (2_460_040.5, SolarHybrid, 2_460_054.679, -0.3952, 1.0132), // 2023-04-20
                (2_453_460.5, SolarHybrid, 2_453_469.359, -0.3473, 1.0074), // 2005-04-08
                (2_463_180.5, SolarHybrid, 2_463_185.380, 0.3080, 1.0106),  // 2031-11-14
                // Non-central — the old code called these partial.
                (2_456_770.5, SolarAnnular, 2_456_776.753, -1.0000, 0.9868), // 2014-04-29
                (2_467_330.5, SolarTotal, 2_467_349.290, 1.0003, 1.0095),    // 2043-04-09
                (2_459_870.5, SolarPartial, 2_459_877.959, 1.0701, 0.8619),  // 2022-10-25
            ],
            true,
        );
    }

    #[test]
    fn lunar_eclipses_match_nasa() {
        use EclipseType::*;
        check(
            &[
                (2_459_880.5, LunarTotal, 2_459_891.959, 0.2570, 1.3589), // 2022-11-08
                (2_460_740.5, LunarTotal, 2_460_748.792, 0.3485, 1.1784), // 2025-03-14
                (2_460_560.5, LunarPartial, 2_460_571.615, -0.9792, 0.0849), // 2024-09-18
                (2_460_060.5, LunarPenumbral, 2_460_070.225, -1.0347, 0.9636), // 2023-05-05
            ],
            false,
        );
    }

    #[test]
    fn low_latitude_cut_no_longer_drops_partials() {
        // Partial eclipses with the Moon 1.5–1.6° from the ecliptic near
        // perigee, which the old fixed 1.5° latitude cut discarded.
        for (y, m, d) in [
            (1917, 7, 19),
            (1928, 6, 17),
            (1942, 8, 12),
            (1971, 7, 22),
            (2083, 7, 15),
        ] {
            let start = crate::calendar::gregorian_to_jd(y, m, d, 0, 0, 0.0).unwrap() - 3.0;
            let e = next_solar_eclipse(start).unwrap();
            assert_eq!(
                e.eclipse_type,
                EclipseType::SolarPartial,
                "{y}-{m}-{d}: {e}"
            );
            assert!((e.jd_max - start - 3.0).abs() < 1.5, "{y}-{m}-{d}: {e}");
        }
    }

    #[test]
    fn eclipses_in_1935() {
        // 1935 had five solar eclipses, but Jan 5 was a grazing partial of
        // magnitude 0.0013 (γ = −1.5381) — below Meeus Ch. 54's ~0.002
        // precision in γ, which places it just outside the limit. The other
        // four, and both total lunar eclipses, are found.
        let es = eclipses_in_year(1935).unwrap();
        let solar = es
            .iter()
            .filter(|e| {
                matches!(
                    e.eclipse_type,
                    EclipseType::SolarPartial | EclipseType::SolarAnnular
                )
            })
            .count();
        assert_eq!(solar, 4, "{es:?}");
        assert_eq!(es.len(), 6, "{es:?}");
    }

    #[test]
    fn non_finite_input_errors() {
        assert!(next_solar_eclipse(f64::NAN).is_err());
        assert!(next_lunar_eclipse(f64::INFINITY).is_err());
    }
}
