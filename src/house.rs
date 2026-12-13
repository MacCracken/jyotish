//! House systems — Placidus, Koch, Equal, Whole Sign, Porphyry.
//!
//! Computes the twelve astrological house cusps for a given local sidereal
//! time and geographic latitude. Each house system uses a different method
//! to divide the ecliptic or celestial sphere.
//!
//! The Ascendant (ASC) and Midheaven (MC) are the same in all systems.

use crate::coords::{deg_to_rad, normalize_degrees, rad_to_deg};
use crate::error::{JyotishError, Result};
use serde::{Deserialize, Serialize};
use std::f64::consts::PI;

// ---------------------------------------------------------------------------
// House system enum
// ---------------------------------------------------------------------------

/// Supported house systems.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[non_exhaustive]
pub enum HouseSystem {
    /// Placidus (time-based division of semi-arcs)
    Placidus,
    /// Equal houses (30° from Ascendant)
    Equal,
    /// Whole Sign (sign-based, Ascendant's sign = 1st house)
    WholeSign,
    /// Porphyry (trisection of quadrants)
    Porphyry,
}

// ---------------------------------------------------------------------------
// House cusps result
// ---------------------------------------------------------------------------

/// The twelve house cusps plus the Ascendant and Midheaven.
#[derive(Debug, Clone)]
pub struct HouseCusps {
    /// The house system used.
    pub system: HouseSystem,
    /// Ecliptic longitudes of the twelve house cusps (index 0 = 1st house).
    pub cusps: [f64; 12],
    /// Ascendant (rising degree) — same as `cusps[0]` for most systems.
    pub ascendant: f64,
    /// Midheaven (MC) — upper meridian ecliptic longitude.
    pub midheaven: f64,
}

// ---------------------------------------------------------------------------
// Ascendant and Midheaven
// ---------------------------------------------------------------------------

/// Compute the Ascendant (rising degree) for a given local sidereal time
/// and geographic latitude.
///
/// `lst_deg` is the local sidereal time in degrees.
/// `lat_deg` is the observer's geographic latitude in degrees (positive north).
/// `obliquity_deg` is the obliquity of the ecliptic in degrees.
///
/// The ascendant is the ecliptic point rising on the *eastern* horizon:
/// `λ = atan2(cos θ, −(sin θ cos ε + tan φ sin ε))` with θ the local
/// sidereal time (RAMC). Releases before 1.0.1 had the signs swapped and
/// returned the descendant (180° off) for every house system.
///
/// # Examples
///
/// ```
/// # use jyotish::house::ascendant;
/// // London (51°32′ N) at sidereal time 0h: Raphael's tables give
/// // Cancer 26°36′ = 116.6°.
/// let asc = ascendant(0.0, 51.533, 23.44);
/// assert!((asc - 116.6).abs() < 0.1, "ASC = {asc}");
/// ```
#[must_use]
pub fn ascendant(lst_deg: f64, lat_deg: f64, obliquity_deg: f64) -> f64 {
    let lst = deg_to_rad(lst_deg);
    let lat = deg_to_rad(lat_deg);
    let eps = deg_to_rad(obliquity_deg);

    let asc = lst
        .cos()
        .atan2(-(lst.sin() * eps.cos() + lat.tan() * eps.sin()));

    normalize_degrees(rad_to_deg(asc))
}

/// Compute the Midheaven (MC) for a given local sidereal time.
///
/// `lst_deg` is the local sidereal time in degrees.
/// `obliquity_deg` is the obliquity of the ecliptic in degrees.
///
/// # Examples
///
/// ```
/// # use jyotish::house::midheaven;
/// let mc = midheaven(0.0, 23.44);
/// assert!((0.0..360.0).contains(&mc));
/// ```
#[must_use]
pub fn midheaven(lst_deg: f64, obliquity_deg: f64) -> f64 {
    let lst = deg_to_rad(lst_deg);
    let eps = deg_to_rad(obliquity_deg);
    // λ = atan2(sin θ, cos θ cos ε) lands in the same quadrant as θ directly.
    normalize_degrees(rad_to_deg(lst.sin().atan2(lst.cos() * eps.cos())))
}

// ---------------------------------------------------------------------------
// House system computations
// ---------------------------------------------------------------------------

/// Compute house cusps for the given parameters.
///
/// `lst_deg` is the local sidereal time in degrees (compute from UT1 via
/// [`crate::calendar::local_sidereal_time`] or from TT via
/// [`crate::calendar::local_sidereal_time_tt`]).
/// `lat_deg` is the observer's geographic latitude in degrees (positive north).
/// `obliquity_deg` is the obliquity of the ecliptic in degrees.
///
/// # Errors
///
/// Returns [`JyotishError::InvalidParameter`] if an unsupported configuration
/// is requested (e.g., Placidus at extreme polar latitudes).
///
/// # Examples
///
/// ```
/// # use jyotish::house::{compute_houses, HouseSystem};
/// let houses = compute_houses(HouseSystem::Equal, 0.0, 51.5, 23.44).unwrap();
/// assert_eq!(houses.cusps.len(), 12);
/// ```
#[tracing::instrument(level = "debug", skip_all, fields(?system, lst_deg, lat_deg))]
pub fn compute_houses(
    system: HouseSystem,
    lst_deg: f64,
    lat_deg: f64,
    obliquity_deg: f64,
) -> Result<HouseCusps> {
    let asc = ascendant(lst_deg, lat_deg, obliquity_deg);
    let mc = midheaven(lst_deg, obliquity_deg);

    let cusps = match system {
        HouseSystem::Equal => equal_houses(asc),
        HouseSystem::WholeSign => whole_sign_houses(asc),
        HouseSystem::Porphyry => porphyry_houses(asc, mc),
        HouseSystem::Placidus => placidus_houses(asc, mc, lst_deg, lat_deg, obliquity_deg)?,
    };

    Ok(HouseCusps {
        system,
        cusps,
        ascendant: asc,
        midheaven: mc,
    })
}

/// Equal houses: each house is exactly 30° from the Ascendant.
fn equal_houses(asc: f64) -> [f64; 12] {
    let mut cusps = [0.0; 12];
    for (i, cusp) in cusps.iter_mut().enumerate() {
        *cusp = normalize_degrees(asc + i as f64 * 30.0);
    }
    cusps
}

/// Whole Sign houses: the sign containing the Ascendant is the 1st house.
fn whole_sign_houses(asc: f64) -> [f64; 12] {
    let first_sign_start = (asc / 30.0).floor() * 30.0;
    let mut cusps = [0.0; 12];
    for (i, cusp) in cusps.iter_mut().enumerate() {
        *cusp = normalize_degrees(first_sign_start + i as f64 * 30.0);
    }
    cusps
}

/// Porphyry houses: trisect each quadrant between ASC, MC, DSC, IC.
fn porphyry_houses(asc: f64, mc: f64) -> [f64; 12] {
    let dsc = normalize_degrees(asc + 180.0);
    let ic = normalize_degrees(mc + 180.0);

    // Quadrant arcs (signed, going counter-clockwise through the ecliptic)
    let q1 = arc_between(asc, ic); // ASC → IC (houses 1-3)
    let q2 = arc_between(ic, dsc); // IC → DSC (houses 4-6)
    let q3 = arc_between(dsc, mc); // DSC → MC (houses 7-9)
    let q4 = arc_between(mc, asc); // MC → ASC (houses 10-12)

    let mut cusps = [0.0; 12];
    cusps[0] = asc;
    cusps[1] = normalize_degrees(asc + q1 / 3.0);
    cusps[2] = normalize_degrees(asc + 2.0 * q1 / 3.0);
    cusps[3] = ic;
    cusps[4] = normalize_degrees(ic + q2 / 3.0);
    cusps[5] = normalize_degrees(ic + 2.0 * q2 / 3.0);
    cusps[6] = dsc;
    cusps[7] = normalize_degrees(dsc + q3 / 3.0);
    cusps[8] = normalize_degrees(dsc + 2.0 * q3 / 3.0);
    cusps[9] = mc;
    cusps[10] = normalize_degrees(mc + q4 / 3.0);
    cusps[11] = normalize_degrees(mc + 2.0 * q4 / 3.0);

    cusps
}

/// Placidus houses: trisection of each point's own semi-arc.
///
/// Cusps 11 and 12 are the ecliptic points whose right ascension exceeds the
/// RAMC by ⅓ and ⅔ of their own diurnal semi-arc; cusps 3 and 2 lie ⅓ and
/// ⅔ of their nocturnal semi-arc before the IC. Opposite cusps differ by
/// 180°. Each cusp is found by fixed-point iteration on right ascension.
fn placidus_houses(
    asc: f64,
    mc: f64,
    lst_deg: f64,
    lat_deg: f64,
    obliquity_deg: f64,
) -> Result<[f64; 12]> {
    // Undefined once some ecliptic points never rise or set: |φ| ≥ 90° − ε.
    if lat_deg.abs() >= 90.0 - obliquity_deg.abs() {
        return Err(JyotishError::InvalidParameter(format!(
            "Placidus houses undefined at latitude {lat_deg}° (|φ| must be < {:.2}°)",
            90.0 - obliquity_deg.abs()
        )));
    }

    let ramc = deg_to_rad(lst_deg);
    let lat = deg_to_rad(lat_deg);
    let eps = deg_to_rad(obliquity_deg);

    let mut cusps = [0.0; 12];
    cusps[0] = asc;
    cusps[3] = normalize_degrees(mc + 180.0);
    cusps[6] = normalize_degrees(asc + 180.0);
    cusps[9] = mc;

    for (idx, fraction, above) in [
        (10, 1.0 / 3.0, true), // 11th
        (11, 2.0 / 3.0, true), // 12th
        (1, 2.0 / 3.0, false), // 2nd
        (2, 1.0 / 3.0, false), // 3rd
    ] {
        let cusp = placidus_cusp(ramc, fraction, above, lat, eps).ok_or_else(|| {
            tracing::error!(
                cusp = idx + 1,
                lst_deg,
                lat_deg,
                "Placidus iteration did not converge"
            );
            JyotishError::MathError(format!(
                "Placidus cusp {} did not converge (latitude {lat_deg}°)",
                idx + 1
            ))
        })?;
        cusps[idx] = cusp;
        cusps[(idx + 6) % 12] = normalize_degrees(cusp + 180.0);
    }

    Ok(cusps)
}

/// One Placidus cusp (ecliptic longitude, degrees) by iterating
/// `RA = RAMC + f·DSA` (above the horizon) or `RA = RAMC + 180° − f·NSA`
/// (below), where the semi-arcs belong to the cusp point itself.
fn placidus_cusp(ramc: f64, fraction: f64, above: bool, lat: f64, eps: f64) -> Option<f64> {
    let (sin_eps, cos_eps) = eps.sin_cos();
    let lon_from_ra = |ra: f64| ra.sin().atan2(ra.cos() * cos_eps);
    let target = |ra: f64| {
        let dec = (sin_eps * lon_from_ra(ra).sin()).asin();
        // |tan φ tan δ| < 1 is guaranteed by the latitude check; the clamp
        // only guards rounding at the boundary.
        let dsa = PI / 2.0 + (lat.tan() * dec.tan()).clamp(-1.0, 1.0).asin();
        if above {
            ramc + fraction * dsa
        } else {
            ramc + PI - fraction * (PI - dsa)
        }
    };

    // Start from the equal-semi-arc guess (DSA = NSA = 90°).
    let mut ra = if above {
        ramc + fraction * PI / 2.0
    } else {
        ramc + PI - fraction * PI / 2.0
    };
    for _ in 0..200 {
        let next = target(ra);
        if (next - ra).abs() < 1e-12 {
            return Some(normalize_degrees(rad_to_deg(lon_from_ra(next))));
        }
        ra = next;
    }
    None
}

/// Arc between two ecliptic longitudes going counter-clockwise.
fn arc_between(from: f64, to: f64) -> f64 {
    let arc = to - from;
    if arc < 0.0 { arc + 360.0 } else { arc }
}

#[cfg(test)]
mod tests {
    use super::*;

    const LST: f64 = 197.693; // London-ish LST
    const LAT: f64 = 51.5; // London latitude
    const EPS: f64 = 23.44; // obliquity

    #[test]
    fn ascendant_in_range() {
        let asc = ascendant(LST, LAT, EPS);
        assert!((0.0..360.0).contains(&asc), "ASC = {asc}");
    }

    #[test]
    fn midheaven_in_range() {
        let mc = midheaven(LST, EPS);
        assert!((0.0..360.0).contains(&mc), "MC = {mc}");
    }

    #[test]
    fn equal_houses_30_degree_spacing() {
        let houses = compute_houses(HouseSystem::Equal, LST, LAT, EPS).unwrap();
        for i in 0..11 {
            let diff = arc_between(houses.cusps[i], houses.cusps[i + 1]);
            assert!(
                (diff - 30.0).abs() < 1e-10,
                "house {i} to {} gap = {diff}",
                i + 1
            );
        }
    }

    #[test]
    fn whole_sign_houses_aligned_to_signs() {
        let houses = compute_houses(HouseSystem::WholeSign, LST, LAT, EPS).unwrap();
        for cusp in &houses.cusps {
            // Each cusp should be at a sign boundary (multiple of 30)
            assert!(
                (cusp % 30.0).abs() < 1e-10 || (cusp % 30.0 - 30.0).abs() < 1e-10,
                "cusp {cusp} not on sign boundary"
            );
        }
    }

    #[test]
    fn porphyry_houses_quadrant_trisection() {
        let houses = compute_houses(HouseSystem::Porphyry, LST, LAT, EPS).unwrap();
        // First house cusp should be the ASC
        assert!(
            (houses.cusps[0] - houses.ascendant).abs() < 1e-10,
            "cusp[0] = {}, ASC = {}",
            houses.cusps[0],
            houses.ascendant
        );
        // 4th cusp should be the IC
        let ic = normalize_degrees(houses.midheaven + 180.0);
        assert!(
            (houses.cusps[3] - ic).abs() < 1e-10,
            "cusp[3] = {}, IC = {ic}",
            houses.cusps[3]
        );
    }

    #[test]
    fn placidus_houses_basic() {
        let houses = compute_houses(HouseSystem::Placidus, LST, LAT, EPS).unwrap();
        assert!(
            (houses.cusps[0] - houses.ascendant).abs() < 1e-10,
            "cusp[0] should be ASC"
        );
        assert!(
            (houses.cusps[9] - houses.midheaven).abs() < 1e-10,
            "cusp[9] should be MC"
        );
    }

    #[test]
    fn placidus_fails_at_poles() {
        // Undefined at |φ| ≥ 90° − ε = 66.56°.
        assert!(compute_houses(HouseSystem::Placidus, LST, 80.0, EPS).is_err());
        assert!(compute_houses(HouseSystem::Placidus, LST, 66.6, EPS).is_err());
        assert!(compute_houses(HouseSystem::Placidus, LST, -66.6, EPS).is_err());
        // Just under the limit it must still converge, at every RAMC.
        for ramc in (0..360).step_by(5) {
            for lat in [66.5, -66.5, 66.1, -66.1] {
                assert!(
                    compute_houses(HouseSystem::Placidus, ramc as f64, lat, EPS).is_ok(),
                    "RAMC {ramc} lat {lat}"
                );
            }
        }
    }

    #[test]
    fn raphael_london_ramc_zero() {
        // Raphael's Tables of Houses for London (51°32′ N), sidereal time
        // 0h 0m 0s: 10 ♈0, 11 ♉9, 12 ♊22, Asc ♋26°36′, 2 ♌12, 3 ♍3.
        // The tables print intermediate cusps to whole degrees; the semi-arc
        // test below checks the definition exactly.
        let h = compute_houses(HouseSystem::Placidus, 0.0, 51.533, 23.45).unwrap();
        let expect = [
            (0, 116.6, 0.1),
            (9, 0.0, 0.01),
            (10, 39.0, 0.7),
            (11, 82.0, 0.7),
            (1, 132.0, 0.7),
            (2, 153.0, 0.7),
        ];
        for (i, lon, tol) in expect {
            let d = crate::aspect::angular_separation(h.cusps[i], lon);
            assert!(d < tol, "cusp {}: {} vs {lon}", i + 1, h.cusps[i]);
        }
    }

    #[test]
    fn ascendant_rises_in_the_east() {
        // The ascendant's hour angle must be negative (east of the meridian)
        // and its altitude zero, for every RAMC and latitude.
        let eps = deg_to_rad(EPS);
        for ramc in (0..360).step_by(15) {
            for lat_deg in [-60.0, -33.9, 0.0, 20.0, 51.5, 60.0] {
                let asc = deg_to_rad(ascendant(ramc as f64, lat_deg, EPS));
                let ra = (asc.sin() * eps.cos()).atan2(asc.cos());
                let dec = (eps.sin() * asc.sin()).asin();
                let ha = normalize_degrees(ramc as f64 - rad_to_deg(ra));
                let lat = deg_to_rad(lat_deg);
                let alt =
                    (lat.sin() * dec.sin() + lat.cos() * dec.cos() * deg_to_rad(ha).cos()).asin();
                assert!(rad_to_deg(alt).abs() < 1e-9, "alt {ramc} {lat_deg}");
                assert!(ha > 180.0, "ASC west of meridian: RAMC {ramc} φ {lat_deg}");
            }
        }
    }

    #[test]
    fn placidus_cusps_trisect_semi_arcs() {
        // Check the defining property directly on the output: for cusp 11/12
        // the meridian distance RA − RAMC equals ⅓/⅔ of the point's DSA.
        let eps = deg_to_rad(EPS);
        for (ramc, lat_deg) in [(197.693, 51.5), (100.0, 40.0), (10.0, -33.9), (300.0, 20.0)] {
            let h = compute_houses(HouseSystem::Placidus, ramc, lat_deg, EPS).unwrap();
            let lat = deg_to_rad(lat_deg);
            for (idx, f, above) in [
                (10, 1.0 / 3.0, true),
                (11, 2.0 / 3.0, true),
                (2, 1.0 / 3.0, false),
                (1, 2.0 / 3.0, false),
            ] {
                let lam = deg_to_rad(h.cusps[idx]);
                let ra = rad_to_deg((lam.sin() * eps.cos()).atan2(lam.cos()));
                let dec = (eps.sin() * lam.sin()).asin();
                let dsa = 90.0 + rad_to_deg((lat.tan() * dec.tan()).asin());
                let md = normalize_degrees(ra - ramc);
                let want = if above {
                    f * dsa
                } else {
                    180.0 - f * (180.0 - dsa)
                };
                assert!(
                    (md - want).abs() < 1e-6,
                    "cusp {} at RAMC {ramc}: {md} vs {want}",
                    idx + 1
                );
            }
        }
    }

    #[test]
    fn all_systems_produce_12_cusps() {
        for system in [
            HouseSystem::Equal,
            HouseSystem::WholeSign,
            HouseSystem::Porphyry,
            HouseSystem::Placidus,
        ] {
            let houses = compute_houses(system, LST, LAT, EPS).unwrap();
            assert_eq!(houses.cusps.len(), 12, "{system:?} produced wrong count");
            for (i, &cusp) in houses.cusps.iter().enumerate() {
                assert!(
                    (0.0..360.0).contains(&cusp),
                    "{system:?} cusp {i} = {cusp} out of range"
                );
            }
        }
    }

    #[test]
    fn house_system_serde() {
        let sys = HouseSystem::Porphyry;
        let json = serde_json::to_string(&sys).unwrap();
        let restored: HouseSystem = serde_json::from_str(&json).unwrap();
        assert_eq!(restored, sys);
    }

    #[test]
    fn ascendant_varies_with_latitude() {
        let asc_london = ascendant(LST, 51.5, EPS);
        let asc_equator = ascendant(LST, 0.0, EPS);
        // Different latitudes should give different ascendants
        assert!(
            (asc_london - asc_equator).abs() > 1.0,
            "ASC should vary with latitude"
        );
    }
}
