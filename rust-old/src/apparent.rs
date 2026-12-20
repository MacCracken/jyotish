//! Apparent position pipeline.
//!
//! Converts geometric (raw ephemeris) positions into apparent positions
//! by applying corrections:
//!
//! 1. **Light-time** — the planet is taken where it was when the light left
//!    it (up to ~40″ for Mercury)
//! 2. **Light deflection** — the Sun's gravity bends the light (1.75″ at the
//!    limb, ~4 mas at quadrature)
//! 3. **Annual aberration** — Earth's orbital velocity effect (~20.5")
//! 4. **Nutation** — short-period axis oscillation (~9" max)
//!
//! The Sun's and Moon's corrections are folded into their dedicated
//! functions (see [`apparent_sun`] and [`apparent_moon`]).
//!
//! The result is the position where the body actually appears on the sky.

use crate::aberration::apply_aberration;
use crate::calendar::julian_centuries;
use crate::coords::{mean_obliquity, normalize_degrees};
use crate::error::{JyotishError, Result};
use crate::nutation::nutation_longitude;
use crate::planet::{Planet, PlanetaryPosition};
use serde::{Deserialize, Serialize};

// ---------------------------------------------------------------------------
// Position type
// ---------------------------------------------------------------------------

/// The type of a computed position, indicating which corrections have been applied.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[non_exhaustive]
pub enum PositionType {
    /// Raw ephemeris output, no corrections applied.
    Geometric,
    /// Geometric + light-time correction.
    Astrometric,
    /// Geometric + light-time + aberration + nutation = observed position.
    Apparent,
}

/// A position with its type explicitly tagged.
#[derive(Debug, Clone)]
pub struct TypedPosition {
    /// The base position data.
    pub position: PlanetaryPosition,
    /// What corrections have been applied.
    pub position_type: PositionType,
}

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

/// Compute the apparent ecliptic position of a planet.
///
/// Applies light-time, annual aberration and nutation in longitude to the
/// geometric position (Meeus Ch. 33). This is the position where the body
/// actually appears on the sky, referred to the true ecliptic and equinox of
/// date. `distance_au` is the light-time-corrected geocentric distance.
///
/// # Errors
///
/// Returns an error for Sun/Moon (use dedicated functions) or if computation fails.
///
/// # Examples
///
/// ```
/// # use jyotish::apparent::{apparent_position, PositionType};
/// # use jyotish::planet::Planet;
/// let pos = apparent_position(Planet::Mars, 2_451_545.0).unwrap();
/// assert_eq!(pos.position_type, PositionType::Apparent);
/// assert!(pos.position.longitude_deg >= 0.0 && pos.position.longitude_deg < 360.0);
/// ```
pub fn apparent_position(planet: Planet, jd: f64) -> Result<TypedPosition> {
    if matches!(planet, Planet::Sun | Planet::Moon) {
        return Err(JyotishError::InvalidParameter(
            "use apparent_sun() or apparent_moon() for Sun/Moon".into(),
        ));
    }

    // Steps 1–2: light-time and annual aberration.
    let (lon, lat, dist) = planet_aberrated(planet, jd)?;

    // Step 3: Nutation in longitude
    let lon = normalize_degrees(lon + nutation_longitude(jd));

    Ok(TypedPosition {
        position: PlanetaryPosition::new(planet, lon, lat, dist, crate::delta_t::tt_to_unix(jd)),
        position_type: PositionType::Apparent,
    })
}

/// A planet's geocentric `(λ, β, Δ)` with light-time and annual aberration
/// applied but not nutation — i.e. apparent position referred to the mean
/// equinox of date.
fn planet_aberrated(planet: Planet, jd: f64) -> Result<(f64, f64, f64)> {
    // Light-time: iterate the planet's heliocentric position back to the
    // instant the light left it, with Earth fixed at `jd`.
    let (e_lon, e_lat, e_r) = crate::planetary::earth_heliocentric(jd);
    let mut tau = 0.0;
    let (mut lon, mut lat, mut dist) = (0.0, 0.0, 0.0);
    for _ in 0..5 {
        let (h_lon, h_lat, h_r) = crate::planetary::heliocentric(planet, jd - tau)?;
        (lon, lat, dist) =
            crate::planetary::heliocentric_to_geocentric(h_lon, h_lat, h_r, e_lon, e_lat, e_r);
        let new_tau = crate::aberration::light_time(dist);
        // 1e-6 day (~0.09 s) moves even Mercury by < 0.01″; reached on
        // the second pass.
        let converged = (new_tau - tau).abs() < 1e-6;
        tau = new_tau;
        if converged {
            break;
        }
    }

    // Gravitational light deflection by the Sun (SOFA order: before
    // aberration). Heliocentric vectors: planet at jd − τ, Earth at jd.
    let (lon, lat) = {
        use crate::frames::{to_cartesian, to_spherical};
        let earth = to_cartesian(e_lon, e_lat, e_r);
        let rho = to_cartesian(lon, lat, dist);
        let planet = [earth[0] + rho[0], earth[1] + rho[1], earth[2] + rho[2]];
        let unit = |v: [f64; 3]| {
            let n = (v[0] * v[0] + v[1] * v[1] + v[2] * v[2]).sqrt();
            [v[0] / n, v[1] / n, v[2] / n]
        };
        let p = crate::aberration::deflect_by_sun(unit(rho), unit(planet), unit(earth), e_r);
        let (lon, lat, _) = to_spherical(p);
        (lon, lat)
    };

    // Annual aberration (the Sun's geometric longitude is Earth's + 180°)
    let sun_lon = normalize_degrees(e_lon + 180.0);
    let eps = mean_obliquity(julian_centuries(jd));
    let (lon, lat) = apply_aberration(lon, lat, sun_lon, eps);
    Ok((lon, lat, dist))
}

/// The Sun's geocentric `(λ, β, R)` with aberration (−20.4898″/R, Meeus
/// 25.10) but not nutation.
fn sun_aberrated(jd: f64) -> (f64, f64, f64) {
    let (e_lon, e_lat, r) = crate::planetary::earth_heliocentric(jd);
    let lon = normalize_degrees(e_lon + 180.0 - 20.4898 / (3600.0 * r));
    (lon, -e_lat, r)
}

/// Compute the apparent ecliptic longitude of the Sun.
///
/// Applies solar aberration (−20.4898″/R) and nutation in longitude to
/// the geometric position from VSOP87.
#[must_use]
pub fn apparent_sun(jd: f64) -> TypedPosition {
    // Geometric position + solar aberration (−20.4898″/R, Meeus eq. 25.10)
    let (lon, lat, dist) = sun_aberrated(jd);
    // Nutation in longitude
    let lon = normalize_degrees(lon + nutation_longitude(jd));

    TypedPosition {
        position: PlanetaryPosition::new(
            Planet::Sun,
            lon,
            lat,
            dist,
            crate::delta_t::tt_to_unix(jd),
        ),
        position_type: PositionType::Apparent,
    }
}

/// The Moon's geometric `(λ°, β°, Δ AU)` at the retarded time `jd − Δ/c`.
///
/// Light-time is ≈ 1.3 s (≈ 0.7″ of lunar motion); the Moon's annual
/// aberration cancels against the Earth's own motion over that interval, so
/// this *is* its full planetary aberration. One ELP/MPP02 evaluation at the
/// mean light-time τ̄ = 384 400 km / c, then a first-order correction with the
/// mean lunar motion for the actual τ − τ̄ (≤ 0.09 s): the residual error is
/// < 0.01″ in λ and < 0.005″ in β.
fn moon_light_time_corrected(jd: f64) -> (f64, f64, f64) {
    /// 384 400 km / c, in days.
    const MEAN_TAU: f64 = 384_400.0 / 299_792.458 / 86_400.0;
    /// Mean geocentric lunar motion, degrees per day.
    const MEAN_MOTION: f64 = 13.176_358;
    let (lon, lat, dist_km) = crate::elp2000::lunar_coordinates(jd - MEAN_TAU);
    let dist = dist_km / 149_597_870.7;
    let tau = crate::aberration::light_time(dist);
    (
        normalize_degrees(lon + MEAN_MOTION * (MEAN_TAU - tau)),
        lat,
        dist,
    )
}

/// Compute the apparent ecliptic position of the Moon.
///
/// The geometric ELP/MPP02 position at the retarded time `jd − Δ/c`, plus
/// nutation in longitude (~9″). The solar ~20.5″ annual aberration is *not*
/// applied: the Moon shares the Earth's orbital motion, so its net effect is
/// the ~0.7″ light-time displacement. (Releases before 1.0.1 applied the
/// solar term; 1.0.1 relied on the Meeus series absorbing the light-time.)
#[must_use]
pub fn apparent_moon(jd: f64) -> TypedPosition {
    let (lon, lat, dist) = moon_light_time_corrected(jd);

    // Apply nutation to lunar longitude
    let apparent_lon = normalize_degrees(lon + nutation_longitude(jd));

    TypedPosition {
        position: PlanetaryPosition::new(
            Planet::Moon,
            apparent_lon,
            lat,
            dist,
            crate::delta_t::tt_to_unix(jd),
        ),
        position_type: PositionType::Apparent,
    }
}

/// Apparent ecliptic longitude and latitude (degrees) of any body — Sun,
/// Moon or planet — on the true ecliptic and equinox of date.
///
/// Event searches (equinoxes, ingresses, conjunctions, phases, …) are timed
/// on apparent positions, as published ephemerides are.
pub(crate) fn apparent_lon_lat(planet: Planet, jd: f64) -> Result<(f64, f64)> {
    let (lon, lat) = aberrated_lon_lat(planet, jd)?;
    Ok((normalize_degrees(lon + nutation_longitude(jd)), lat))
}

/// Apparent `(λ, β)` referred to the *mean* equinox of date: light-time and
/// aberration applied, nutation not. Nutation in longitude shifts every body
/// equally, so differences between bodies (elongations, conjunctions,
/// phases) are identical to the fully apparent ones — and skipping it saves
/// two 77-term series per evaluation in those searches.
pub(crate) fn aberrated_lon_lat(planet: Planet, jd: f64) -> Result<(f64, f64)> {
    Ok(match planet {
        Planet::Sun => {
            let (lon, lat, _) = sun_aberrated(jd);
            (lon, lat)
        }
        // The Moon's net aberration is its ~0.7″ light-time displacement.
        Planet::Moon => {
            let (lon, lat, _) = moon_light_time_corrected(jd);
            (lon, lat)
        }
        _ => {
            let (lon, lat, _) = planet_aberrated(planet, jd)?;
            (lon, lat)
        }
    })
}

/// Apparent ecliptic longitude (degrees) of any body; see [`apparent_lon_lat`].
pub(crate) fn apparent_longitude(planet: Planet, jd: f64) -> Result<f64> {
    Ok(apparent_lon_lat(planet, jd)?.0)
}

/// Compute the geometric (uncorrected) position of a planet.
///
/// This is a convenience wrapper that tags the built-in position
/// with [`PositionType::Geometric`].
pub fn geometric_position(planet: Planet, jd: f64) -> Result<TypedPosition> {
    let pos = match planet {
        Planet::Sun => crate::sun::solar_position(jd),
        Planet::Moon => crate::moon::lunar_position(jd),
        _ => crate::planetary::compute_position(planet, jd)?,
    };

    Ok(TypedPosition {
        position: pos,
        position_type: PositionType::Geometric,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    const JD_J2000: f64 = 2_451_545.0;

    #[test]
    fn apparent_mars() {
        let pos = apparent_position(Planet::Mars, JD_J2000).unwrap();
        assert_eq!(pos.position_type, PositionType::Apparent);
        assert!(pos.position.longitude_deg >= 0.0 && pos.position.longitude_deg < 360.0);
    }

    #[test]
    fn apparent_vs_geometric_differs() {
        let geo = geometric_position(Planet::Jupiter, JD_J2000).unwrap();
        let app = apparent_position(Planet::Jupiter, JD_J2000).unwrap();

        // Apparent and geometric should differ (by aberration + nutation)
        let diff = (geo.position.longitude_deg - app.position.longitude_deg).abs();
        assert!(
            diff > 0.001 && diff < 0.02,
            "diff = {diff}° (should be ~0.006°)"
        );
    }

    #[test]
    fn apparent_sun_tagged() {
        let pos = apparent_sun(JD_J2000);
        assert_eq!(pos.position_type, PositionType::Apparent);
        assert_eq!(pos.position.planet, Planet::Sun);
    }

    #[test]
    fn apparent_moon_tagged() {
        let pos = apparent_moon(JD_J2000);
        assert_eq!(pos.position_type, PositionType::Apparent);
        assert_eq!(pos.position.planet, Planet::Moon);
    }

    #[test]
    fn geometric_all_bodies() {
        for planet in [
            Planet::Sun,
            Planet::Moon,
            Planet::Mars,
            Planet::Jupiter,
            Planet::Saturn,
        ] {
            let pos = geometric_position(planet, JD_J2000).unwrap();
            assert_eq!(pos.position_type, PositionType::Geometric);
        }
    }

    #[test]
    fn sun_moon_rejected_by_apparent() {
        assert!(apparent_position(Planet::Sun, JD_J2000).is_err());
        assert!(apparent_position(Planet::Moon, JD_J2000).is_err());
    }

    #[test]
    fn position_type_serde() {
        let pt = PositionType::Apparent;
        let json = serde_json::to_string(&pt).unwrap();
        let restored: PositionType = serde_json::from_str(&json).unwrap();
        assert_eq!(restored, pt);
    }

    #[test]
    fn timestamps_are_utc_not_tt() {
        // J2000.0 is 12:00 TT = 11:58:56 UTC (ΔT ≈ 63.8 s), Unix 946_727_936.
        for ts in [
            apparent_sun(JD_J2000).position.timestamp,
            apparent_moon(JD_J2000).position.timestamp,
            apparent_position(Planet::Mars, JD_J2000)
                .unwrap()
                .position
                .timestamp,
            crate::planetary::compute_position(Planet::Venus, JD_J2000)
                .unwrap()
                .timestamp,
        ] {
            assert!((ts - 946_727_936).abs() <= 1, "timestamp {ts}");
        }
    }

    #[test]
    fn moon_gets_no_solar_aberration() {
        // Apparent Moon = geometric at jd − Δ/c + nutation, without the 20.5″
        // solar aberration. JPL Horizons (DE441) at 1992-04-12 0h TT (Meeus
        // Ex. 47.a): λ = 133.1667103°, β = −3.2292008°.
        let app = apparent_moon(2_448_724.5).position;
        assert!(
            ((app.longitude_deg - 133.166_710_3) * 3600.0).abs() < 0.1,
            "{app:?}"
        );
        assert!(
            ((app.latitude_deg + 3.229_200_8) * 3600.0).abs() < 0.1,
            "{app:?}"
        );
    }

    #[test]
    fn moon_light_time_shortcut_matches_iteration() {
        // The single-evaluation shortcut must agree with evaluating at the
        // exact retarded time.
        for k in 0..60 {
            let jd = 2_451_545.0 + 61.7 * f64::from(k);
            let (lon, lat, _) = moon_light_time_corrected(jd);
            let tau = crate::aberration::light_time(crate::moon::lunar_distance_au(jd));
            let (lon_ref, lat_ref, _) = crate::elp2000::lunar_coordinates(jd - tau);
            let dlon = ((lon - lon_ref + 540.0) % 360.0 - 180.0) * 3600.0;
            assert!(
                dlon.abs() < 0.01 && ((lat - lat_ref) * 3600.0).abs() < 0.005,
                "k={k}: {dlon}″"
            );
        }
    }
}
