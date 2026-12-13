//! Rise, set, and meridian transit times for celestial bodies.
//!
//! Computes the times at which a body rises above, sets below, or crosses
//! the observer's meridian. Uses the algorithm from Meeus (*Astronomical
//! Algorithms*, Chapter 15) with iterative refinement.
//!
//! All times are returned as Julian Dates in UT.
//!
//! Positions used internally are geometric (not apparent). The atmospheric
//! refraction correction at the horizon (~34') dominates over aberration
//! (~20") and nutation (~9"), so this is standard practice for rise/set
//! computation.

use crate::calendar::{gmst_degrees, gregorian_to_jd};
use crate::coords::{deg_to_rad, mean_obliquity, normalize_degrees, rad_to_deg};
use crate::error::{JyotishError, Result};
use crate::planet::Planet;

// ---------------------------------------------------------------------------
// Standard altitude corrections
// ---------------------------------------------------------------------------

/// Standard altitude for rise/set of a point source (stars, planets).
/// Accounts for atmospheric refraction at the horizon (~34 arcminutes).
const REFRACTION_CORRECTION: f64 = -0.5667;

/// Standard altitude for the Sun's upper limb at rise/set.
/// Refraction (34') + solar semi-diameter (16') = 50 arcminutes.
const SUN_RISE_SET_ALTITUDE: f64 = -0.8333;

/// Standard altitude for the Moon's upper limb at rise/set.
/// Approximate; a more precise value depends on the Moon's horizontal parallax.
const MOON_RISE_SET_ALTITUDE: f64 = 0.125;

/// Get the standard horizon altitude for a body in degrees.
fn standard_altitude(planet: Planet) -> f64 {
    match planet {
        Planet::Sun => SUN_RISE_SET_ALTITUDE,
        Planet::Moon => MOON_RISE_SET_ALTITUDE,
        _ => REFRACTION_CORRECTION,
    }
}

// ---------------------------------------------------------------------------
// Position at a given JD
// ---------------------------------------------------------------------------

/// Get the equatorial coordinates (RA in degrees, Dec in degrees) of a body.
fn equatorial_position(planet: Planet, jd: f64) -> Result<(f64, f64)> {
    let (lon, lat) = match planet {
        Planet::Sun => (crate::sun::solar_longitude(jd), 0.0),
        Planet::Moon => {
            let (lon, lat, _) = crate::elp2000::lunar_coordinates(jd);
            (lon, lat)
        }
        _ => {
            let pos = crate::planetary::compute_position(planet, jd)?;
            (pos.longitude_deg, pos.latitude_deg)
        }
    };

    let t = crate::calendar::julian_centuries(jd);
    let eps = mean_obliquity(t);
    let (ra, dec) = crate::coords::ecliptic_to_equatorial(lon, lat, eps);
    Ok((ra, dec))
}

// ---------------------------------------------------------------------------
// Rise/set/transit result
// ---------------------------------------------------------------------------

/// Rise, set, and transit times for a body on a given date.
#[derive(Debug, Clone, Copy)]
pub struct RiseSetTransit {
    /// Julian Date of the body's rise (upper limb above horizon), or `None`
    /// if the body is circumpolar or never rises.
    pub rise: Option<f64>,
    /// Julian Date of the body's meridian transit (culmination).
    pub transit: Option<f64>,
    /// Julian Date of the body's set (upper limb below horizon), or `None`
    /// if the body is circumpolar or never sets.
    pub set: Option<f64>,
}

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

/// Compute rise, set, and meridian transit times for a body on a given date.
///
/// `year`, `month`, `day` specify the date (UT); every returned time falls
/// within that UT day, `[0h, 24h)`. `lat_deg` and `lon_deg` are the
/// observer's geographic coordinates (latitude positive north, longitude
/// positive **east**, e.g. −71.08 for Boston).
///
/// Follows Meeus Ch. 15: positions at 0h TT on the day before, of, and after
/// the date are interpolated (with ΔT applied), and each event is refined by
/// Newton iteration. If that does not converge inside the day — near the
/// polar day/night boundary, or for the Moon, whose events drift ~50 min per
/// day — the day is scanned in 10-minute steps and the crossing bisected.
/// An event that does not happen on the date (no moonrise, polar day, …)
/// is `None`.
///
/// # Errors
///
/// Returns an error for an invalid date, a latitude outside ±90°, a
/// non-finite longitude, or if position computation fails.
///
/// # Examples
///
/// ```
/// # use jyotish::riseset::rise_set_transit;
/// # use jyotish::planet::Planet;
/// let rst = rise_set_transit(Planet::Sun, 2000, 1, 1, 51.5, -0.1).unwrap();
/// assert!(rst.rise.is_some());
/// assert!(rst.transit.is_some());
/// assert!(rst.set.is_some());
/// ```
#[tracing::instrument(level = "debug", skip_all, fields(?planet, year, month, day, lat_deg, lon_deg))]
pub fn rise_set_transit(
    planet: Planet,
    year: i32,
    month: u32,
    day: u32,
    lat_deg: f64,
    lon_deg: f64,
) -> Result<RiseSetTransit> {
    if !(-90.0..=90.0).contains(&lat_deg) || !lon_deg.is_finite() {
        return Err(JyotishError::InvalidParameter(format!(
            "observer position ({lat_deg}, {lon_deg}) out of range"
        )));
    }

    // JD at 0h UT on the given date
    let jd0 = gregorian_to_jd(year, month, day, 0, 0, 0.0)?;

    // Positions at 0h TT on days −1, 0, +1 for interpolation
    let (ra1, dec1) = equatorial_position(planet, jd0 - 1.0)?;
    let (ra2, dec2) = equatorial_position(planet, jd0)?;
    let (ra3, dec3) = equatorial_position(planet, jd0 + 1.0)?;

    let ctx = DayContext {
        interp: InterpData {
            ra: [ra1, ra2, ra3],
            dec: [dec1, dec2, dec3],
        },
        // Mean sidereal time at Greenwich, 0h UT (positions are mean-equinox
        // too, so the equation of the equinoxes cancels).
        theta0: gmst_degrees(jd0),
        // ΔT in days: interpolation runs in TT, event times in UT.
        delta_t: crate::delta_t::delta_t_jd(jd0) / 86_400.0,
        lat: deg_to_rad(lat_deg),
        lon_deg,
        h0: standard_altitude(planet),
    };

    // Meeus 15.2: approximate transit, then ± the hour angle at the horizon.
    let m0 = normalize_m((ra2 - lon_deg - ctx.theta0) / 360.0);
    let dec2_rad = deg_to_rad(dec2);
    let cos_h0 = (deg_to_rad(ctx.h0).sin() - ctx.lat.sin() * dec2_rad.sin())
        / (ctx.lat.cos() * dec2_rad.cos());
    let h0_frac = (cos_h0.abs() <= 1.0).then(|| rad_to_deg(cos_h0.acos()) / 360.0);

    let transit = ctx.transit(m0);
    let rise = ctx.crossing(h0_frac.map(|h| normalize_m(m0 - h)), true);
    let set = ctx.crossing(h0_frac.map(|h| normalize_m(m0 + h)), false);

    Ok(RiseSetTransit {
        rise: rise.map(|m| jd0 + m),
        transit: transit.map(|m| jd0 + m),
        set: set.map(|m| jd0 + m),
    })
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/// Normalize a fractional day to [0, 1).
fn normalize_m(m: f64) -> f64 {
    let r = m % 1.0;
    if r < 0.0 { r + 1.0 } else { r }
}

/// Interpolation data for three consecutive days.
struct InterpData {
    ra: [f64; 3],
    dec: [f64; 3],
}

/// Everything needed to evaluate the body's hour angle and altitude at a
/// fraction `m` of the UT day.
struct DayContext {
    interp: InterpData,
    theta0: f64,
    delta_t: f64,
    lat: f64,
    lon_deg: f64,
    h0: f64,
}

/// Newton steps before falling back to scanning.
const NEWTON_ITERS: usize = 20;
/// Convergence threshold in days (~1 ms).
const M_TOL: f64 = 1e-8;
/// Scan step for the fallback search (10 minutes).
const SCAN_STEPS: usize = 144;

impl DayContext {
    /// Local hour angle in (−180°, 180°] (positive west) and declination
    /// (radians) at day fraction `m`.
    fn hour_angle_dec(&self, m: f64) -> (f64, f64) {
        let n = m + self.delta_t;
        let ra = interpolate_angle(self.interp.ra[0], self.interp.ra[1], self.interp.ra[2], n);
        let dec = interpolate(
            self.interp.dec[0],
            self.interp.dec[1],
            self.interp.dec[2],
            n,
        );
        let theta = self.theta0 + 360.985_647 * m;
        let h = normalize_degrees(theta + self.lon_deg - ra);
        (if h > 180.0 { h - 360.0 } else { h }, deg_to_rad(dec))
    }

    /// Altitude minus the standard altitude h0 (degrees), and hour angle.
    fn excess(&self, m: f64) -> (f64, f64, f64) {
        let (h, dec) = self.hour_angle_dec(m);
        let alt = (self.lat.sin() * dec.sin() + self.lat.cos() * dec.cos() * deg_to_rad(h).cos())
            .clamp(-1.0, 1.0)
            .asin();
        (rad_to_deg(alt) - self.h0, h, dec)
    }

    /// Upper meridian transit within [0, 1), refined with Δm = −H/360.
    fn transit(&self, m0: f64) -> Option<f64> {
        // The guess may converge onto the neighbouring day's transit (the
        // Moon's are ~24h50m apart), so also try one cycle either side.
        for start in [m0, m0 + 1.0, m0 - 1.0] {
            let mut m = start;
            for _ in 0..NEWTON_ITERS {
                let dm = -self.hour_angle_dec(m).0 / 360.0;
                m += dm;
                if dm.abs() < M_TOL {
                    if (0.0..1.0).contains(&m) {
                        return Some(m);
                    }
                    break;
                }
            }
        }
        None
    }

    /// Rising (`rising = true`) or setting crossing of h0 within [0, 1).
    fn crossing(&self, guess: Option<f64>, rising: bool) -> Option<f64> {
        // Correct direction: east of the meridian (H < 0) while rising.
        let right_side = |h: f64| if rising { h < 0.0 } else { h > 0.0 };

        if let Some(mut m) = guess {
            for _ in 0..NEWTON_ITERS {
                let (f, h, dec) = self.excess(m);
                let denom = 360.0 * dec.cos() * self.lat.cos() * deg_to_rad(h).sin();
                if denom.abs() < 1e-12 {
                    break;
                }
                let dm = f / denom;
                m += dm;
                if dm.abs() < M_TOL {
                    let (f, h, _) = self.excess(m);
                    if (0.0..1.0).contains(&m) && f.abs() < 1e-6 && right_side(h) {
                        return Some(m);
                    }
                    break;
                }
            }
        }

        // Fallback: scan the day for a sign change in the right direction,
        // then bisect it to M_TOL.
        tracing::trace!(
            rising,
            ?guess,
            "rise/set Newton refinement fell back to scanning"
        );
        let mut prev_m = 0.0;
        let mut prev_f = self.excess(0.0).0;
        for i in 1..=SCAN_STEPS {
            let m = i as f64 / SCAN_STEPS as f64;
            let f = self.excess(m).0;
            let crosses = if rising {
                prev_f < 0.0 && f >= 0.0
            } else {
                prev_f >= 0.0 && f < 0.0
            };
            if crosses {
                let (mut lo, mut hi) = (prev_m, m);
                while hi - lo > M_TOL {
                    let mid = 0.5 * (lo + hi);
                    let below = self.excess(mid).0 < 0.0;
                    // Rising: below → root is later. Setting: below → earlier.
                    if below == rising {
                        lo = mid;
                    } else {
                        hi = mid;
                    }
                }
                let root = 0.5 * (lo + hi);
                if root < 1.0 {
                    return Some(root);
                }
            }
            prev_m = m;
            prev_f = f;
        }
        None
    }
}

/// Quadratic interpolation for a value.
fn interpolate(y1: f64, y2: f64, y3: f64, n: f64) -> f64 {
    let a = y2 - y1;
    let b = y3 - y2;
    let c = b - a;
    y2 + n * (a + b + n * c) / 2.0
}

/// Quadratic interpolation for an angle in degrees, handling wrap-around.
fn interpolate_angle(y1: f64, y2: f64, y3: f64, n: f64) -> f64 {
    // Normalize differences to avoid 360° jumps
    let mut a = y2 - y1;
    let mut b = y3 - y2;
    if a > 180.0 {
        a -= 360.0;
    } else if a < -180.0 {
        a += 360.0;
    }
    if b > 180.0 {
        b -= 360.0;
    } else if b < -180.0 {
        b += 360.0;
    }
    let c = b - a;
    normalize_degrees(y2 + n * (a + b + n * c) / 2.0)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::calendar::jd_to_gregorian;

    #[test]
    fn sun_rise_set_london_j2000() {
        let rst = rise_set_transit(Planet::Sun, 2000, 1, 1, 51.5, -0.1).unwrap();
        assert!(rst.rise.is_some());
        assert!(rst.transit.is_some());
        assert!(rst.set.is_some());

        let rise = rst.rise.unwrap();
        let transit = rst.transit.unwrap();
        let set = rst.set.unwrap();

        // Rise should be before transit, transit before set
        assert!(
            rise < transit,
            "rise {rise} should be before transit {transit}"
        );
        assert!(
            transit < set,
            "transit {transit} should be before set {set}"
        );

        // Sun rises around 8:06 UT in London on Jan 1, 2000
        let (_, _, _, h, m, _) = jd_to_gregorian(rise);
        assert!(h == 8 || h == 7, "rise hour = {h}:{m}");
    }

    #[test]
    fn sun_rise_set_equator() {
        let rst = rise_set_transit(Planet::Sun, 2000, 3, 20, 0.0, 0.0).unwrap();
        assert!(rst.rise.is_some());
        assert!(rst.set.is_some());

        let rise = rst.rise.unwrap();
        let set = rst.set.unwrap();
        // Near equinox at equator, day length ≈ 12h
        let day_length = (set - rise) * 24.0;
        assert!(
            (day_length - 12.0).abs() < 1.0,
            "day length = {day_length}h"
        );
    }

    #[test]
    fn moon_rise_set() {
        let rst = rise_set_transit(Planet::Moon, 2000, 1, 1, 51.5, -0.1).unwrap();
        // Moon should have a transit at minimum
        assert!(rst.transit.is_some());
    }

    #[test]
    fn mars_rise_set() {
        let rst = rise_set_transit(Planet::Mars, 2000, 1, 1, 51.5, -0.1).unwrap();
        assert!(rst.transit.is_some());
    }

    #[test]
    fn normalize_m_range() {
        assert!((normalize_m(0.5) - 0.5).abs() < 1e-10);
        assert!((normalize_m(-0.3) - 0.7).abs() < 1e-10);
        assert!((normalize_m(1.3) - 0.3).abs() < 1e-10);
    }

    /// UT hours of a JD.
    fn ut_hours(jd: f64) -> f64 {
        ((jd + 0.5).rem_euclid(1.0)) * 24.0
    }

    /// Altitude of `planet` at `jd_ut` from the ephemeris directly (no
    /// interpolation), for checking the solver's output.
    fn direct_altitude(planet: Planet, jd_ut: f64, lat: f64, lon: f64) -> f64 {
        let jd_tt = crate::delta_t::ut1_to_tt(jd_ut);
        let (ra, dec) = equatorial_position(planet, jd_tt).unwrap();
        let h = deg_to_rad(gmst_degrees(jd_ut) + lon - ra);
        let (lat, dec) = (deg_to_rad(lat), deg_to_rad(dec));
        rad_to_deg((lat.sin() * dec.sin() + lat.cos() * dec.cos() * h.cos()).asin())
    }

    #[test]
    fn meeus_15a_venus_boston_east_positive() {
        // Meeus Ex. 15.a: Venus, Boston (42°20′ N, 71°05′ W), 1988 March 20:
        // rising 12h25m, transit 19h41m, setting 2h55m UT. Longitude is
        // east-positive here, so Boston is −71.0833. (Before 1.0.1 the sign
        // was inverted and this returned 02:57 / 10:12 / 17:27.)
        let rst = rise_set_transit(Planet::Venus, 1988, 3, 20, 42.3333, -71.0833).unwrap();
        let (r, t, s) = (
            ut_hours(rst.rise.unwrap()),
            ut_hours(rst.transit.unwrap()),
            ut_hours(rst.set.unwrap()),
        );
        assert!((r - (12.0 + 25.0 / 60.0)).abs() < 2.0 / 60.0, "rise {r}");
        assert!((t - (19.0 + 41.0 / 60.0)).abs() < 2.0 / 60.0, "transit {t}");
        assert!((s - (2.0 + 55.0 / 60.0)).abs() < 2.0 / 60.0, "set {s}");
    }

    #[test]
    fn moon_transit_is_refined() {
        // Compare against a direct root of hour angle = 0 from the ephemeris.
        // The unrefined 0h-RA estimate was off by up to 46 minutes.
        for day in 1..=29 {
            let rst = rise_set_transit(Planet::Moon, 2024, 2, day, 51.48, 0.0).unwrap();
            let Some(t) = rst.transit else { continue };
            let jd_tt = crate::delta_t::ut1_to_tt(t);
            let (ra, _) = equatorial_position(Planet::Moon, jd_tt).unwrap();
            let h = normalize_degrees(gmst_degrees(t) - ra);
            let h = if h > 180.0 { h - 360.0 } else { h };
            // 1° of hour angle ≈ 4 minutes; allow ~0.5 minute.
            assert!(h.abs() < 0.13, "Feb {day}: H = {h}° at transit");
        }
    }

    #[test]
    fn events_fall_inside_the_requested_day_and_on_the_horizon() {
        let cases = [
            (Planet::Moon, 2024, 2, 1, 51.48, 0.0),
            (Planet::Moon, 2024, 2, 2, 51.48, 0.0),
            (Planet::Sun, 2024, 5, 17, 69.65, 18.96),
            (Planet::Sun, 2024, 5, 18, 69.65, 18.96),
            (Planet::Sun, 2024, 7, 25, 69.65, 18.96),
            (Planet::Moon, 2024, 6, 10, -45.0, 170.0),
            (Planet::Venus, 1988, 3, 20, 42.3333, -71.0833),
        ];
        for (planet, y, m, d, lat, lon) in cases {
            let jd0 = gregorian_to_jd(y, m, d, 0, 0, 0.0).unwrap();
            let rst = rise_set_transit(planet, y, m, d, lat, lon).unwrap();
            for (name, ev) in [("rise", rst.rise), ("set", rst.set)] {
                let Some(jd) = ev else { continue };
                assert!(
                    (jd0..jd0 + 1.0).contains(&jd),
                    "{planet} {y}-{m}-{d} {name} {jd}"
                );
                let alt = direct_altitude(planet, jd, lat, lon);
                let h0 = standard_altitude(planet);
                // Three-point interpolation of the Moon's fast motion costs
                // ~1′ (a few seconds of time); Meeus accepts this.
                let tol = if planet == Planet::Moon { 0.03 } else { 0.01 };
                assert!(
                    (alt - h0).abs() < tol,
                    "{planet} {y}-{m}-{d} {name}: alt {alt} vs {h0}"
                );
            }
            if let Some(jd) = rst.transit {
                assert!((jd0..jd0 + 1.0).contains(&jd), "{planet} transit {jd}");
            }
        }
    }

    #[test]
    fn no_moonrise_day_returns_none() {
        // Moonrise drifts ~50 min/day, so about once a month a day has none.
        // In February 2024 at Greenwich it skips one day; every other day has
        // exactly one rise inside the day.
        let mut missing = 0;
        for day in 1..=29 {
            if rise_set_transit(Planet::Moon, 2024, 2, day, 51.48, 0.0)
                .unwrap()
                .rise
                .is_none()
            {
                missing += 1;
            }
        }
        assert_eq!(missing, 1);
    }

    #[test]
    fn polar_day_and_night() {
        let summer = rise_set_transit(Planet::Sun, 2024, 6, 21, 78.2, 15.6).unwrap();
        assert!(summer.rise.is_none() && summer.set.is_none());
        assert!(summer.transit.is_some());
        let winter = rise_set_transit(Planet::Sun, 2024, 12, 21, 78.2, 15.6).unwrap();
        assert!(winter.rise.is_none() && winter.set.is_none());
    }

    #[test]
    fn invalid_observer_rejected() {
        assert!(rise_set_transit(Planet::Sun, 2024, 1, 1, 91.0, 0.0).is_err());
        assert!(rise_set_transit(Planet::Sun, 2024, 1, 1, 0.0, f64::NAN).is_err());
    }
}
