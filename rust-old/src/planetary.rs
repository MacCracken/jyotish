//! Planetary position computation for Mercury through Pluto.
//!
//! Heliocentric positions come from two IMCCE theories, both referred to the
//! mean ecliptic and equinox of date:
//!
//! - **Mercury–Mars** (and the Earth): VSOP87D (Bretagnon & Francou 1988),
//!   truncated at 0.1″ ([`crate::vsop87`]).
//! - **Jupiter–Pluto**: TOP2013 (Simon, Francou, Fienga & Manche 2013),
//!   truncated at 0.05″ (Uranus 0.1″, Pluto 0.5″) and rotated from its
//!   ICRF-tied J2000.0 frame with the IAU 2006 precession
//!   ([`crate::top2013`]). Against DE441 (heliocentric, 1960–2030) the
//!   theory is ≈ 0.01″ for Jupiter and Saturn, ≈ 0.1″ for Uranus and
//!   Neptune and ≈ 0.4″ for Pluto (VSOP87: 0.1–0.8″; the Keplerian elements
//!   used for Pluto before 1.1.0: ≈ 30″).
//!
//! All positions are **geometric** (no aberration or nutation corrections).
//! For apparent positions, use [`crate::apparent::apparent_position`].

#[cfg(feature = "meeus")]
use crate::calendar::julian_centuries;
use crate::coords::{deg_to_rad, normalize_degrees, rad_to_deg};
use crate::error::{JyotishError, Result};
use crate::planet::{Planet, PlanetaryPosition};

// ---------------------------------------------------------------------------
// Geocentric conversion (shared by the series and Keplerian paths)
// ---------------------------------------------------------------------------

/// Convert heliocentric positions of a planet and Earth to geocentric ecliptic
/// coordinates for the planet.
///
/// Returns `(geo_lon_deg, geo_lat_deg, geo_dist_au)`.
pub(crate) fn heliocentric_to_geocentric(
    h_lon: f64,
    h_lat: f64,
    h_r: f64,
    e_lon: f64,
    e_lat: f64,
    e_r: f64,
) -> (f64, f64, f64) {
    let h_lon_rad = deg_to_rad(h_lon);
    let h_lat_rad = deg_to_rad(h_lat);
    let e_lon_rad = deg_to_rad(e_lon);
    let e_lat_rad = deg_to_rad(e_lat);

    let x_p = h_r * h_lat_rad.cos() * h_lon_rad.cos() - e_r * e_lat_rad.cos() * e_lon_rad.cos();
    let y_p = h_r * h_lat_rad.cos() * h_lon_rad.sin() - e_r * e_lat_rad.cos() * e_lon_rad.sin();
    let z_p = h_r * h_lat_rad.sin() - e_r * e_lat_rad.sin();

    let geo_lon = normalize_degrees(rad_to_deg(y_p.atan2(x_p)));
    let geo_lat = rad_to_deg(z_p.atan2((x_p * x_p + y_p * y_p).sqrt()));
    let geo_dist = (x_p * x_p + y_p * y_p + z_p * z_p).sqrt();

    (geo_lon, geo_lat, geo_dist)
}

// ---------------------------------------------------------------------------
// Keplerian mean elements (J2000.0 ecliptic) — `meeus` / `orbital` features
// ---------------------------------------------------------------------------

/// Keplerian mean elements referred to the mean ecliptic and equinox of
/// J2000.0, each as `(value at J2000.0, rate per Julian century)`.
///
/// Source: E. M. Standish, JPL "Keplerian Elements for Approximate Positions
/// of the Major Planets", Table 1 (fit to DE405 over 1800–2050). All rates
/// are in the fixed J2000.0 frame — mixing them with of-date rates (as Meeus
/// Table 31.A uses) makes the mean anomaly drift by ~1.4°/century.
///
/// Used only by the two-body paths ([`compute_position_meeus`] and the
/// `orbital` feature); [`compute_position`] uses VSOP87D/TOP2013 for every
/// planet, Pluto included (before 1.1.0 Pluto came from these elements).
#[cfg(any(feature = "meeus", feature = "orbital"))]
#[derive(Debug, Clone, Copy)]
pub(crate) struct MeanElements {
    /// Semi-major axis (AU).
    pub a: (f64, f64),
    /// Eccentricity.
    pub e: (f64, f64),
    /// Inclination (degrees).
    pub i: (f64, f64),
    /// Mean longitude L (degrees).
    pub l: (f64, f64),
    /// Longitude of perihelion ϖ (degrees).
    pub peri: (f64, f64),
    /// Longitude of the ascending node Ω (degrees).
    pub node: (f64, f64),
}

/// Earth–Moon barycentre elements (Standish Table 1).
#[cfg(any(feature = "meeus", feature = "orbital"))]
pub(crate) const EARTH_ELEMENTS: MeanElements = MeanElements {
    a: (1.000_002_61, 0.000_005_62),
    e: (0.016_711_23, -0.000_043_92),
    i: (-0.000_015_31, -0.012_946_68),
    l: (100.464_571_66, 35_999.372_449_81),
    peri: (102.937_681_93, 0.323_273_64),
    node: (0.0, 0.0),
};

/// J2000.0 mean elements for a planet, or `None` for the Sun and Moon.
#[cfg(any(feature = "meeus", feature = "orbital"))]
pub(crate) fn mean_elements_j2000(planet: Planet) -> Option<MeanElements> {
    let el = |a, e, i, l, peri, node| MeanElements {
        a,
        e,
        i,
        l,
        peri,
        node,
    };
    Some(match planet {
        Planet::Mercury => el(
            (0.387_099_27, 0.000_000_37),
            (0.205_635_93, 0.000_019_06),
            (7.004_979_02, -0.005_947_49),
            (252.250_323_50, 149_472.674_111_75),
            (77.457_796_28, 0.160_476_89),
            (48.330_765_93, -0.125_340_81),
        ),
        Planet::Venus => el(
            (0.723_335_66, 0.000_003_90),
            (0.006_776_72, -0.000_041_07),
            (3.394_676_05, -0.000_788_90),
            (181.979_099_50, 58_517.815_387_29),
            (131.602_467_18, 0.002_683_29),
            (76.679_842_55, -0.277_694_18),
        ),
        Planet::Mars => el(
            (1.523_710_34, 0.000_018_47),
            (0.093_394_10, 0.000_078_82),
            (1.849_691_42, -0.008_131_31),
            (-4.553_432_05, 19_140.302_684_99),
            (-23.943_629_59, 0.444_410_88),
            (49.559_538_91, -0.292_573_43),
        ),
        Planet::Jupiter => el(
            (5.202_887_00, -0.000_116_07),
            (0.048_386_24, -0.000_132_53),
            (1.304_396_95, -0.001_837_14),
            (34.396_440_51, 3_034.746_127_75),
            (14.728_479_83, 0.212_526_68),
            (100.473_909_09, 0.204_691_06),
        ),
        Planet::Saturn => el(
            (9.536_675_94, -0.001_250_60),
            (0.053_861_79, -0.000_509_91),
            (2.485_991_87, 0.001_936_09),
            (49.954_244_23, 1_222.493_622_01),
            (92.598_878_31, -0.418_972_16),
            (113.662_424_48, -0.288_677_94),
        ),
        Planet::Uranus => el(
            (19.189_164_64, -0.001_961_76),
            (0.047_257_44, -0.000_043_97),
            (0.772_637_83, -0.002_429_39),
            (313.238_104_51, 428.482_027_85),
            (170.954_276_30, 0.408_052_81),
            (74.016_925_03, 0.042_405_89),
        ),
        Planet::Neptune => el(
            (30.069_922_76, 0.000_262_91),
            (0.008_590_48, 0.000_051_05),
            (1.770_043_47, 0.000_353_72),
            (-55.120_029_69, 218.459_453_25),
            (44.964_762_27, -0.322_414_64),
            (131.784_225_74, -0.005_086_64),
        ),
        Planet::Pluto => el(
            (39.482_116_75, -0.000_315_96),
            (0.248_827_30, 0.000_051_70),
            (17.140_012_06, 0.000_048_18),
            (238.929_038_33, 145.207_805_15),
            (224.068_916_29, -0.040_629_42),
            (110.303_936_84, -0.011_834_82),
        ),
        Planet::Sun | Planet::Moon => return None,
    })
}

/// Heliocentric ecliptic `(lon_deg, lat_deg, r_au)` in the J2000.0 frame from
/// mean elements, `t` Julian centuries after J2000.0.
#[cfg(feature = "meeus")]
pub(crate) fn kepler_heliocentric_j2000(el: &MeanElements, t: f64) -> (f64, f64, f64) {
    let at = |(x0, x1): (f64, f64)| x0 + x1 * t;
    let (a, e) = (at(el.a), at(el.e));
    let (i, node, peri) = (
        deg_to_rad(at(el.i)),
        deg_to_rad(at(el.node)),
        deg_to_rad(at(el.peri)),
    );

    let m = deg_to_rad(normalize_degrees(at(el.l) - rad_to_deg(peri)));
    let ea = solve_kepler(m, e);
    let v = 2.0 * ((1.0 + e).sqrt() * (ea / 2.0).sin()).atan2((1.0 - e).sqrt() * (ea / 2.0).cos());
    let r = a * (1.0 - e * ea.cos());

    let arg = v + peri - node;
    let lon = (arg.sin() * i.cos()).atan2(arg.cos()) + node;
    let lat = (arg.sin() * i.sin()).asin();

    (normalize_degrees(rad_to_deg(lon)), rad_to_deg(lat), r)
}

/// Heliocentric ecliptic `(lon_deg, lat_deg, r_au)` of a planet on the mean
/// ecliptic and equinox of date: VSOP87D for Mercury–Mars, TOP2013 for
/// Jupiter–Pluto.
///
/// # Errors
///
/// Returns [`JyotishError::InvalidParameter`] for the Sun and Moon (and, from
/// TOP2013, for a non-finite `jd`).
pub(crate) fn heliocentric(planet: Planet, jd: f64) -> Result<(f64, f64, f64)> {
    match planet {
        Planet::Jupiter | Planet::Saturn | Planet::Uranus | Planet::Neptune | Planet::Pluto => {
            crate::top2013::planet_heliocentric(planet, jd)
        }
        Planet::Sun | Planet::Moon => Err(JyotishError::InvalidParameter(
            "use sun/moon module for Sun/Moon positions".into(),
        )),
        Planet::Mercury | Planet::Venus | Planet::Mars => {
            let (lon, lat, r) = crate::vsop87::planet_heliocentric(planet, jd)?;
            let (lon, lat) = crate::frames::vsop87d_to_iau2006(lon, lat, jd);
            Ok((lon, lat, r))
        }
    }
}

/// The Earth's heliocentric `(λ°, β°, r AU)` from VSOP87D, brought onto the
/// crate's frame (FK5-tied, IAU 2006 ecliptic of date) by
/// [`crate::frames::vsop87d_to_iau2006`], so it can be combined with the
/// TOP2013 planets and compared with ELP/MPP02 and JPL positions.
pub(crate) fn earth_heliocentric(jd: f64) -> (f64, f64, f64) {
    let (lon, lat, r) = crate::vsop87::earth_heliocentric(jd);
    let (lon, lat) = crate::frames::vsop87d_to_iau2006(lon, lat, jd);
    (lon, lat, r)
}

/// Solve Kepler's equation M = E - e*sin(E) for eccentric anomaly E.
///
/// Uses Newton-Raphson iteration with convergence guard.
#[cfg(feature = "meeus")]
fn solve_kepler(m_rad: f64, e: f64) -> f64 {
    let mut ea = m_rad + e * m_rad.sin();
    for _ in 0..50 {
        let denom = 1.0 - e * ea.cos();
        if denom.abs() < 1e-15 {
            break;
        }
        let delta = (ea - e * ea.sin() - m_rad) / denom;
        ea -= delta;
        if delta.abs() < 1e-12 {
            return ea;
        }
    }
    // Unreachable for the planets (e ≤ 0.25); flag it if it ever happens.
    tracing::error!(m_rad, e, ea, "Kepler solver did not converge");
    ea
}

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

/// Compute the geocentric ecliptic position of a planet.
///
/// The planet's heliocentric position (VSOP87D for Mercury–Mars, TOP2013 for
/// Jupiter–Pluto) minus the Earth's (VSOP87D); coordinates are referred to
/// the mean ecliptic and equinox of date.
///
/// `jd` should be in TT/TDB. Returns a geometric (uncorrected) position.
/// For apparent positions with aberration and nutation, use
/// [`crate::apparent::apparent_position`].
///
/// # Errors
///
/// Returns [`JyotishError::InvalidParameter`] if called with `Planet::Sun`
/// or `Planet::Moon` (use the dedicated `sun` and `moon` modules instead).
///
/// # Examples
///
/// ```
/// # use jyotish::planetary::compute_position;
/// # use jyotish::planet::Planet;
/// let pos = compute_position(Planet::Venus, 2_451_545.0).unwrap();
/// assert!(pos.longitude_deg >= 0.0 && pos.longitude_deg < 360.0);
/// ```
pub fn compute_position(planet: Planet, jd: f64) -> Result<PlanetaryPosition> {
    if matches!(planet, Planet::Sun | Planet::Moon) {
        return Err(JyotishError::InvalidParameter(
            "use sun/moon module for Sun/Moon positions".into(),
        ));
    }

    // Earth's and the planet's heliocentric positions (ecliptic of date)
    let (e_lon, e_lat, e_r) = earth_heliocentric(jd);
    let (h_lon, h_lat, h_r) = heliocentric(planet, jd)?;

    let (geo_lon, geo_lat, geo_dist) =
        heliocentric_to_geocentric(h_lon, h_lat, h_r, e_lon, e_lat, e_r);

    Ok(PlanetaryPosition::new(
        planet,
        geo_lon,
        geo_lat,
        geo_dist,
        crate::delta_t::tt_to_unix(jd),
    ))
}

/// Compute geocentric positions of all planets (Mercury through Pluto).
///
/// Convenience function that returns positions for all eight planets.
/// Sun and Moon are excluded — use their dedicated modules.
///
/// # Errors
///
/// Returns an error if any planet's position cannot be computed.
pub fn compute_all_positions(jd: f64) -> Result<Vec<PlanetaryPosition>> {
    let planets = [
        Planet::Mercury,
        Planet::Venus,
        Planet::Mars,
        Planet::Jupiter,
        Planet::Saturn,
        Planet::Uranus,
        Planet::Neptune,
        Planet::Pluto,
    ];

    planets.iter().map(|&p| compute_position(p, jd)).collect()
}

// ---------------------------------------------------------------------------
// Keplerian positions (behind feature flag)
// ---------------------------------------------------------------------------

/// Compute a geocentric position from Keplerian mean elements.
///
/// Uses the J2000.0 elements of Standish (JPL, 1800–2050) for both the planet
/// and the Earth–Moon barycentre, then precesses the geocentric result to the
/// mean ecliptic and equinox of date, so the output frame matches
/// [`compute_position`]. Accuracy is arcminute-level for the inner planets and
/// Pluto, and up to ~10′ for Jupiter and Saturn (no mutual perturbations);
/// prefer [`compute_position`] (VSOP87D) for anything but rough work.
///
/// # Errors
///
/// Returns [`JyotishError::InvalidParameter`] for the Sun and Moon.
#[cfg(feature = "meeus")]
pub fn compute_position_meeus(planet: Planet, jd: f64) -> Result<PlanetaryPosition> {
    let el = mean_elements_j2000(planet).ok_or_else(|| {
        JyotishError::InvalidParameter("use sun/moon module for Sun/Moon positions".into())
    })?;
    let t = julian_centuries(jd);
    let (h_lon, h_lat, h_r) = kepler_heliocentric_j2000(&el, t);
    let (e_lon, e_lat, e_r) = kepler_heliocentric_j2000(&EARTH_ELEMENTS, t);
    let (geo_lon, geo_lat, geo_dist) =
        heliocentric_to_geocentric(h_lon, h_lat, h_r, e_lon, e_lat, e_r);
    let (geo_lon, geo_lat) = crate::nutation::precess_ecliptic_from_j2000(geo_lon, geo_lat, t);
    Ok(PlanetaryPosition::new(
        planet,
        geo_lon,
        geo_lat,
        geo_dist,
        crate::delta_t::tt_to_unix(jd),
    ))
}

#[cfg(test)]
mod tests {
    use super::*;

    const JD_J2000: f64 = 2_451_545.0;

    #[cfg(feature = "meeus")]
    #[test]
    fn kepler_circular_orbit() {
        let m = 1.5;
        let e = solve_kepler(m, 0.0);
        assert!((e - m).abs() < 1e-12);
    }

    #[cfg(feature = "meeus")]
    #[test]
    fn kepler_small_eccentricity() {
        let m = 1.0;
        let ea = solve_kepler(m, 0.01);
        let residual = ea - 0.01 * ea.sin() - m;
        assert!(residual.abs() < 1e-12, "residual {residual}");
    }

    #[cfg(feature = "meeus")]
    #[test]
    fn kepler_high_eccentricity() {
        let m = 0.5;
        let ea = solve_kepler(m, 0.9);
        let residual = ea - 0.9 * ea.sin() - m;
        assert!(residual.abs() < 1e-12, "residual {residual}");
    }

    #[test]
    fn compute_venus_j2000() {
        let pos = compute_position(Planet::Venus, JD_J2000).unwrap();
        assert!(pos.longitude_deg >= 0.0 && pos.longitude_deg < 360.0);
        assert!(pos.latitude_deg.abs() < 5.0);
        assert!(pos.distance_au > 0.2 && pos.distance_au < 1.8);
    }

    #[test]
    fn compute_mars_j2000() {
        let pos = compute_position(Planet::Mars, JD_J2000).unwrap();
        assert!(pos.longitude_deg >= 0.0 && pos.longitude_deg < 360.0);
        assert!(pos.distance_au > 0.3 && pos.distance_au < 2.7);
    }

    #[test]
    fn compute_jupiter_j2000() {
        let pos = compute_position(Planet::Jupiter, JD_J2000).unwrap();
        assert!(pos.longitude_deg >= 0.0 && pos.longitude_deg < 360.0);
        assert!(pos.distance_au > 3.9 && pos.distance_au < 6.5);
    }

    #[test]
    fn compute_all_planets() {
        let positions = compute_all_positions(JD_J2000).unwrap();
        assert_eq!(positions.len(), 8);
        for pos in &positions {
            assert!(pos.longitude_deg >= 0.0 && pos.longitude_deg < 360.0);
            assert!(pos.distance_au > 0.0);
        }
    }

    #[test]
    fn compute_pluto_high_eccentricity() {
        let pos = compute_position(Planet::Pluto, JD_J2000).unwrap();
        assert!(pos.longitude_deg >= 0.0 && pos.longitude_deg < 360.0);
        assert!(
            pos.distance_au > 25.0 && pos.distance_au < 55.0,
            "Pluto distance = {} AU",
            pos.distance_au
        );
    }

    #[test]
    fn heliocentric_dispatch() {
        // VSOP87D (frame-corrected) for Mercury–Mars, TOP2013 for Jupiter–Pluto.
        for planet in [Planet::Mercury, Planet::Venus, Planet::Mars] {
            let a = heliocentric(planet, JD_J2000).unwrap();
            let (lon, lat, r) = crate::vsop87::planet_heliocentric(planet, JD_J2000).unwrap();
            let (lon, lat) = crate::frames::vsop87d_to_iau2006(lon, lat, JD_J2000);
            assert_eq!(a, (lon, lat, r), "{planet}");
            // The correction is about a tenth of an arcsecond at J2000.0.
            let raw = crate::vsop87::planet_heliocentric(planet, JD_J2000).unwrap();
            assert!(((a.0 - raw.0) * 3600.0).abs() < 0.2, "{planet}");
        }
        for planet in [
            Planet::Jupiter,
            Planet::Saturn,
            Planet::Uranus,
            Planet::Neptune,
            Planet::Pluto,
        ] {
            let a = heliocentric(planet, JD_J2000).unwrap();
            let b = crate::top2013::planet_heliocentric(planet, JD_J2000).unwrap();
            assert_eq!(a, b, "{planet}");
        }
        assert!(heliocentric(Planet::Pluto, f64::NAN).is_err());
    }

    #[test]
    fn sun_moon_rejected() {
        assert!(compute_position(Planet::Sun, JD_J2000).is_err());
        assert!(compute_position(Planet::Moon, JD_J2000).is_err());
    }

    #[test]
    fn positions_vary_over_time() {
        let pos1 = compute_position(Planet::Mars, JD_J2000).unwrap();
        let pos2 = compute_position(Planet::Mars, JD_J2000 + 30.0).unwrap();
        assert!((pos1.longitude_deg - pos2.longitude_deg).abs() > 0.1);
    }

    #[test]
    fn outer_planets_reasonable_distances() {
        let saturn = compute_position(Planet::Saturn, JD_J2000).unwrap();
        assert!(saturn.distance_au > 7.0 && saturn.distance_au < 12.0);

        let uranus = compute_position(Planet::Uranus, JD_J2000).unwrap();
        assert!(uranus.distance_au > 17.0 && uranus.distance_au < 22.0);

        let neptune = compute_position(Planet::Neptune, JD_J2000).unwrap();
        assert!(neptune.distance_au > 28.0 && neptune.distance_au < 32.0);
    }
}
