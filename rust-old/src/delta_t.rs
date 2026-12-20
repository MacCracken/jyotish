//! Delta T (TT − UT1) computation.
//!
//! Delta T is the difference between Terrestrial Time (TT, the uniform time
//! scale used in ephemeris computation) and Universal Time (UT1, tied to
//! Earth's rotation). This difference is critical for converting between
//! the time scale used by planetary theories (TDB ≈ TT) and the time scale
//! tied to Earth's rotation (UT1, used for sidereal time and rise/set).
//!
//! Uses the polynomial expressions from Espenak & Meeus (2006) for historical
//! periods, and Morrison & Stephenson (2004) for the long-term parabolic model.
//!
//! # Time Scale Summary
//!
//! - **TDB** (Barycentric Dynamical Time): independent variable for planetary ephemerides.
//!   Differs from TT by at most ~1.7 ms (periodic). For our purposes, TDB ≈ TT.
//! - **TT** (Terrestrial Time): uniform time on Earth's geoid. TT = TAI + 32.184s.
//! - **UT1**: Earth rotation angle. UT1 = TT − ΔT.
//! - **UTC**: civil time. |UTC − UT1| < 0.9s by definition.

mod observed;

use observed::OBSERVED;

/// Year at which the post-observation prediction joins the long-term
/// Morrison & Stephenson parabola.
const LONG_TERM_JOIN: f64 = 2150.0;

/// Morrison & Stephenson (2004) long-term parabola, as used by Espenak &
/// Meeus outside −500…2150.
#[inline]
fn long_term_parabola(year: f64) -> f64 {
    let u = (year - 1820.0) / 100.0;
    -20.0 + 32.0 * u * u
}

/// Linear interpolation in the observed table (`year` must be in range).
fn observed_delta_t(year: f64) -> f64 {
    let i = OBSERVED
        .partition_point(|&(y, _)| y <= year)
        .clamp(1, OBSERVED.len() - 1);
    let (y0, d0) = OBSERVED[i - 1];
    let (y1, d1) = OBSERVED[i];
    d0 + (d1 - d0) * (year - y0) / (y1 - y0)
}

/// Prediction after the last observation: a cubic Hermite curve from the
/// last observed value and its two-year trend to the long-term parabola's
/// value and slope at 2150, so ΔT and its rate stay continuous.
fn predicted_delta_t(year: f64) -> f64 {
    let (y0, p0) = OBSERVED[OBSERVED.len() - 1];
    let m0 = (p0 - observed_delta_t(y0 - 2.0)) / 2.0;
    let y1 = LONG_TERM_JOIN;
    let p1 = long_term_parabola(y1);
    let m1 = 0.64 * (y1 - 1820.0) / 100.0; // d/dy of the parabola
    let h = y1 - y0;
    let s = (year - y0) / h;
    let (s2, s3) = (s * s, s * s * s);
    (2.0 * s3 - 3.0 * s2 + 1.0) * p0
        + (s3 - 2.0 * s2 + s) * h * m0
        + (-2.0 * s3 + 3.0 * s2) * p1
        + (s3 - s2) * h * m1
}

/// Compute Delta T (TT − UT1) in seconds for a given decimal year.
///
/// - **1955.0 → last observation** (currently 2026-10): the U.S. Naval
///   Observatory's observed values (half-yearly to 1973, then monthly),
///   linearly interpolated — accurate to a few milliseconds.
/// - **After the last observation**: a cubic Hermite prediction joining the
///   observed value and trend to the long-term parabola at 2150 (≈ 69.9 s in
///   2030, ≈ 87 s in 2050). Any ΔT prediction is uncertain by seconds within
///   decades.
/// - **Before 1955**: Espenak & Meeus (2006) polynomials back to −500, and
///   the Morrison & Stephenson parabola before that (and after 2150).
///
/// Releases before 1.1.0 used Espenak & Meeus's 2005–2050 extrapolation,
/// which over-predicted 2024 by ~4.7 s.
///
/// # Examples
///
/// ```
/// # use jyotish::delta_t::delta_t;
/// // Observed: 2000.0 → 63.83 s, 2024.5 → 69.19 s
/// assert!((delta_t(2000.0) - 63.83).abs() < 0.01);
/// assert!((delta_t(2024.5) - 69.19).abs() < 0.02);
///
/// // Historical: year 1000 CE ≈ 1574 seconds
/// let dt = delta_t(1000.0);
/// assert!((dt - 1574.0).abs() < 50.0, "got {dt}");
/// ```
#[must_use]
pub fn delta_t(year: f64) -> f64 {
    let first = OBSERVED[0].0;
    let last = OBSERVED[OBSERVED.len() - 1].0;
    if (first..=last).contains(&year) {
        return observed_delta_t(year);
    }
    if year > last && year < LONG_TERM_JOIN {
        return predicted_delta_t(year);
    }
    if !(-500.0..LONG_TERM_JOIN).contains(&year) {
        // Hot path (every position's timestamp): debug, not warn.
        tracing::debug!(
            year,
            "ΔT extrapolated outside −500…2150 (uncertainty grows ~quadratically)"
        );
    }
    // Espenak & Meeus (2006), "Five Millennium Canon of Solar Eclipses",
    // NASA/TP-2006-214141. Horner form: c0 + t*(c1 + t*(c2 + ...))
    if year < -500.0 {
        long_term_parabola(year)
    } else if year < 500.0 {
        let u = year / 100.0;
        10583.6
            + u * (-1014.41
                + u * (33.78311
                    + u * (-5.952053 + u * (-0.1798452 + u * (0.022174192 + u * 0.0090316521)))))
    } else if year < 1600.0 {
        let u = (year - 1000.0) / 100.0;
        1574.2
            + u * (-556.01
                + u * (71.23472
                    + u * (0.319781 + u * (-0.8503463 + u * (-0.005050998 + u * 0.0083572073)))))
    } else if year < 1700.0 {
        let t = year - 1600.0;
        120.0 + t * (-0.9808 + t * (-0.01532 + t / 7129.0))
    } else if year < 1800.0 {
        let t = year - 1700.0;
        8.83 + t * (0.1603 + t * (-0.0059285 + t * (0.00013336 - t / 1_174_000.0)))
    } else if year < 1860.0 {
        let t = year - 1800.0;
        13.72
            + t * (-0.332447
                + t * (0.0068612
                    + t * (0.0041116
                        + t * (-0.00037436
                            + t * (0.0000121272 + t * (-0.0000001699 + t * 0.000000000875))))))
    } else if year < 1900.0 {
        let t = year - 1860.0;
        7.62 + t
            * (0.5737 + t * (-0.251754 + t * (0.01680668 + t * (-0.0004473624 + t / 233_174.0))))
    } else if year < 1920.0 {
        let t = year - 1900.0;
        -2.79 + t * (1.494119 + t * (-0.0598939 + t * (0.0061966 - t * 0.000197)))
    } else if year < 1941.0 {
        let t = year - 1920.0;
        21.20 + t * (0.84493 + t * (-0.076100 + t * 0.0020936))
    } else if year < first {
        // 1941–1955 (the observed table takes over from 1955.0)
        let t = year - 1950.0;
        29.07 + t * (0.407 + t * (-1.0 / 233.0 + t / 2547.0))
    } else {
        // year ≥ 2150 (or NaN)
        long_term_parabola(year)
    }
}

/// Compute Delta T for a given Julian Date.
///
/// Converts JD to decimal year first, then calls [`delta_t`].
///
/// # Examples
///
/// ```
/// # use jyotish::delta_t::delta_t_jd;
/// let dt = delta_t_jd(2_451_545.0); // J2000.0 = 2000-01-01
/// assert!((dt - 63.8).abs() < 1.0, "got {dt}");
/// ```
#[must_use]
#[inline]
pub fn delta_t_jd(jd: f64) -> f64 {
    let year = jd_to_decimal_year(jd);
    delta_t(year)
}

/// Convert a UT1 Julian Date to TT using Delta T.
///
/// Returns TT = UT1 + ΔT. Note: roundtrip conversion (UT1→TT→UT1) has
/// sub-microsecond error due to the polynomial fit evaluating at slightly
/// different JD values.
#[must_use]
#[inline]
pub fn ut1_to_tt(jd_ut1: f64) -> f64 {
    jd_ut1 + delta_t_jd(jd_ut1) / 86_400.0
}

/// Convert a TT Julian Date to UT1 using Delta T.
///
/// Returns UT1 = TT − ΔT. See [`ut1_to_tt`] for roundtrip accuracy note.
#[must_use]
#[inline]
pub fn tt_to_ut1(jd_tt: f64) -> f64 {
    jd_tt - delta_t_jd(jd_tt) / 86_400.0
}

/// Unix timestamp of the instant given as a TT Julian Date.
///
/// Positions are computed from TT, but [`crate::planet::PlanetaryPosition`]
/// records civil (UTC ≈ UT1) Unix time, so the ΔT offset (~69 s today)
/// must be removed first.
#[must_use]
#[inline]
pub(crate) fn tt_to_unix(jd_tt: f64) -> i64 {
    crate::calendar::jd_to_unix(tt_to_ut1(jd_tt))
}

/// Convert a Julian Date to a decimal year (e.g., 2000.0 for J2000.0).
fn jd_to_decimal_year(jd: f64) -> f64 {
    2000.0 + (jd - 2_451_545.0) / 365.25
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn delta_t_j2000() {
        let dt = delta_t(2000.0);
        // ~63.8 seconds in 2000
        assert!((dt - 63.8).abs() < 1.0, "got {dt}");
    }

    #[test]
    fn delta_t_1900() {
        let dt = delta_t(1900.0);
        // ~−2.8 seconds in 1900
        assert!((dt - (-2.8)).abs() < 2.0, "got {dt}");
    }

    #[test]
    fn delta_t_historical() {
        let dt = delta_t(1000.0);
        // ~1574 seconds in 1000 CE
        assert!((dt - 1574.0).abs() < 50.0, "got {dt}");
    }

    #[test]
    fn delta_t_ancient() {
        let dt = delta_t(-500.0);
        // ~17190 seconds in 500 BCE
        assert!(dt > 15_000.0 && dt < 20_000.0, "got {dt}");
    }

    #[test]
    fn delta_t_matches_usno_observations() {
        // USNO deltat.data / historic_deltat.data values.
        for (year, expected) in [
            (1956.0, 31.349),
            (1970.0, 40.182),
            (1990.0, 56.86),
            (2000.0, 63.83),
            (2024.5, 69.19),
        ] {
            let dt = delta_t(year);
            assert!((dt - expected).abs() < 0.02, "{year}: {dt} vs {expected}");
        }
        // Espenak–Meeus's 2005–2050 polynomial gave ~74 s for 2024.
        assert!((delta_t(2024.0) - 69.175).abs() < 0.01);
    }

    #[test]
    fn prediction_is_continuous_and_smooth() {
        let (last, value) = OBSERVED[OBSERVED.len() - 1];
        // Value continuous at the end of the observations…
        assert!((delta_t(last + 1e-6) - value).abs() < 1e-4);
        // …and the rate continuous (two-year trend, a fraction of a s/yr).
        let rate_obs = (value - delta_t(last - 2.0)) / 2.0;
        let rate_pred = (delta_t(last + 0.01) - value) / 0.01;
        assert!(
            (rate_obs - rate_pred).abs() < 0.05,
            "{rate_obs} vs {rate_pred}"
        );
        // Joins the long-term parabola at 2150 in value.
        assert!((delta_t(2149.999) - delta_t(2150.001)).abs() < 0.01);
        // Plausible decades ahead (Espenak–Meeus: 93 s in 2050).
        let dt_2050 = delta_t(2050.0);
        assert!((80.0..95.0).contains(&dt_2050), "{dt_2050}");
    }

    #[test]
    fn delta_t_future() {
        let dt = delta_t(2100.0);
        // Extrapolated, should be positive and growing
        assert!(dt > 100.0, "got {dt}");
    }

    #[test]
    fn delta_t_jd_consistency() {
        let dt_year = delta_t(2000.0);
        let dt_jd = delta_t_jd(2_451_545.0);
        assert!((dt_year - dt_jd).abs() < 0.1, "year={dt_year}, jd={dt_jd}");
    }

    #[test]
    fn ut1_tt_roundtrip() {
        let jd_ut1 = 2_451_545.0;
        let jd_tt = ut1_to_tt(jd_ut1);
        let restored = tt_to_ut1(jd_tt);
        // Should be very close (not exact due to ΔT depending on JD)
        assert!((restored - jd_ut1).abs() < 1e-6, "restored = {restored}");
    }

    #[test]
    fn delta_t_monotonic_recent() {
        // ΔT should be generally increasing in the 1970-2024 range
        let dt_1970 = delta_t(1970.0);
        let dt_2000 = delta_t(2000.0);
        let dt_2024 = delta_t(2024.0);
        assert!(
            dt_2000 > dt_1970,
            "ΔT should increase: 1970={dt_1970}, 2000={dt_2000}"
        );
        assert!(
            dt_2024 > dt_2000,
            "ΔT should increase: 2000={dt_2000}, 2024={dt_2024}"
        );
    }

    #[test]
    fn delta_t_continuity_at_boundaries() {
        // Espenak polynomials have small discontinuities at segment boundaries
        // (inherent in piecewise fitting). Verify they're not catastrophic.
        let boundaries = [
            -500.0, 500.0, 1600.0, 1700.0, 1800.0, 1860.0, 1900.0, 1920.0, 1941.0, 1955.0, 2150.0,
        ];
        for &b in &boundaries {
            let dt_before = delta_t(b - 0.001);
            let dt_after = delta_t(b + 0.001);
            let jump = (dt_after - dt_before).abs();
            assert!(
                jump < 10.0,
                "discontinuity at {b}: before={dt_before}, after={dt_after}, jump={jump}"
            );
        }
    }
}
