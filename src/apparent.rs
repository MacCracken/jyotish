//! Apparent position pipeline.
//!
//! Converts geometric (raw ephemeris) positions into apparent positions
//! by applying corrections:
//!
//! 1. **Light-time** — the planet is taken where it was when the light left
//!    it (up to ~40″ for Mercury)
//! 2. **Annual aberration** — Earth's orbital velocity effect (~20.5")
//! 3. **Nutation** — short-period axis oscillation (~9" max)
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
    let (e_lon, e_lat, e_r) = crate::vsop87::earth_heliocentric(jd);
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

    // Annual aberration (the Sun's geometric longitude is Earth's + 180°)
    let sun_lon = normalize_degrees(e_lon + 180.0);
    let eps = mean_obliquity(julian_centuries(jd));
    let (lon, lat) = apply_aberration(lon, lat, sun_lon, eps);
    Ok((lon, lat, dist))
}

/// The Sun's geocentric `(λ, β, R)` with aberration (−20.4898″/R, Meeus
/// 25.10) but not nutation.
fn sun_aberrated(jd: f64) -> (f64, f64, f64) {
    let (e_lon, e_lat, r) = crate::vsop87::earth_heliocentric(jd);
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

/// Compute the apparent ecliptic position of the Moon.
///
/// Applies nutation in longitude (~9″). Annual aberration is *not* applied:
/// the Moon shares the Earth's orbital motion, so its net aberration is only
/// ~0.7″, and the Meeus/ELP mean longitude already absorbs it (Meeus Ch. 47:
/// apparent λ = λ + Δψ). Applying the solar ~20.5″ term here, as releases
/// before 1.0.1 did, was wrong.
#[must_use]
pub fn apparent_moon(jd: f64) -> TypedPosition {
    let lon = crate::moon::lunar_longitude(jd);
    let lat = crate::moon::lunar_latitude(jd);
    let dist = crate::moon::lunar_distance_au(jd);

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
        // The Moon's ~0.7″ net aberration is already in the Meeus series.
        Planet::Moon => (
            crate::moon::lunar_longitude(jd),
            crate::moon::lunar_latitude(jd),
        ),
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
        // Apparent Moon = geometric + nutation only (Meeus Ex. 47.a:
        // λ = 133.162655° + Δψ 0.004610° = 133.167265°).
        let app = apparent_moon(2_448_724.5).position.longitude_deg;
        assert!((app - 133.167_265).abs() < 2e-5, "{app}");
    }
}
