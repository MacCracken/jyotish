//! ELP-2000/82 lunar theory, as abridged by Meeus.
//!
//! This module is the lunar series of Meeus, *Astronomical Algorithms*
//! (2nd ed.) Ch. 47 — Chapront-Touzé & Chapront's ELP-2000/82 truncated to
//! the 60 + 60 largest longitude/distance and latitude terms plus the
//! Venus, Jupiter and Earth-flattening additive terms. It is the same
//! computation as [`crate::moon`]; the module is kept as a stable entry
//! point with the `(λ, β, Δ)` tuple API.
//!
//! Accuracy against JPL DE441 (geometric, 1969–2026): ≈3″ rms, <7″ worst
//! case in longitude. A full ELP/MPP02 series is on the roadmap.
//!
//! Releases before 1.0.1 used their own copy of the tables with
//! (a) a wrong additive longitude term (`1962 sin A2 + 318 sin L′` instead
//! of `1962 sin(L′ − F) + 318 sin A2`, a 12.8″ error in Meeus Ex. 47.a),
//! (b) nutation-chapter polynomials for the Delaunay arguments, and
//! (c) a "perturbation" table that only duplicated main-problem arguments
//! and made results worse.
//!
//! ## References
//!
//! - Chapront-Touzé, M. & Chapront, J. (1983, 1988). ELP 2000-82 / ELP 2000-85.
//!   *Astronomy & Astrophysics* 124, 50–62; 190, 342–352.
//! - Meeus, J. (1998). *Astronomical Algorithms*, 2nd ed., Ch. 47.

/// Moon's geocentric ecliptic longitude in degrees (mean equinox of date).
///
/// `jd` is a Julian Ephemeris Date (TT). Nutation is not included; see
/// [`crate::apparent::apparent_moon`].
///
/// # Examples
///
/// ```
/// # use jyotish::elp2000::lunar_longitude;
/// let lon = lunar_longitude(2_448_724.5);
/// // Meeus example 47.a: λ = 133.162655°
/// assert!((lon - 133.162_655).abs() < 1e-5, "lon = {lon}");
/// ```
#[must_use]
pub fn lunar_longitude(jd: f64) -> f64 {
    crate::moon::lunar_longitude(jd)
}

/// Moon's geocentric ecliptic latitude in degrees.
///
/// # Examples
///
/// ```
/// # use jyotish::elp2000::lunar_latitude;
/// let lat = lunar_latitude(2_448_724.5);
/// // Meeus example 47.a: β = −3.229126°
/// assert!((lat - (-3.229_126)).abs() < 1e-5, "lat = {lat}");
/// ```
#[must_use]
pub fn lunar_latitude(jd: f64) -> f64 {
    crate::moon::lunar_latitude(jd)
}

/// Moon's geocentric distance (centre to centre) in kilometres.
///
/// # Examples
///
/// ```
/// # use jyotish::elp2000::lunar_distance_km;
/// let dist = lunar_distance_km(2_448_724.5);
/// // Meeus example 47.a: Δ = 368409.7 km
/// assert!((dist - 368_409.7).abs() < 0.1, "dist = {dist}");
/// ```
#[must_use]
pub fn lunar_distance_km(jd: f64) -> f64 {
    crate::moon::lunar_distance_km(jd)
}

/// Moon's geocentric distance in AU.
#[must_use]
pub fn lunar_distance_au(jd: f64) -> f64 {
    crate::moon::lunar_distance_au(jd)
}

/// Moon's geocentric ecliptic coordinates.
///
/// Returns `(longitude_deg, latitude_deg, distance_km)`.
///
/// # Examples
///
/// ```
/// # use jyotish::elp2000::lunar_coordinates;
/// let (lon, lat, dist) = lunar_coordinates(2_448_724.5);
/// assert!((lon - 133.162_655).abs() < 1e-5, "lon = {lon}");
/// assert!((lat - (-3.229_126)).abs() < 1e-5, "lat = {lat}");
/// assert!((dist - 368_409.7).abs() < 0.1, "dist = {dist}");
/// ```
#[must_use]
pub fn lunar_coordinates(jd: f64) -> (f64, f64, f64) {
    (
        lunar_longitude(jd),
        lunar_latitude(jd),
        lunar_distance_km(jd),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    const JD_MEEUS_47A: f64 = 2_448_724.5; // 1992-04-12 at 0h TD

    #[test]
    fn meeus_47a_exact() {
        let (lon, lat, dist) = lunar_coordinates(JD_MEEUS_47A);
        assert!((lon - 133.162_655).abs() < 1e-5, "λ = {lon}");
        assert!((lat - (-3.229_126)).abs() < 1e-5, "β = {lat}");
        assert!((dist - 368_409.7).abs() < 0.1, "Δ = {dist}");
    }

    #[test]
    fn distance_au_conversion() {
        let km = lunar_distance_km(JD_MEEUS_47A);
        let au = lunar_distance_au(JD_MEEUS_47A);
        assert!((au * 149_597_870.7 - km).abs() < 0.1);
    }
}
