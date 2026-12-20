//! Atmospheric refraction corrections.
//!
//! Implements Bennett's and Saemundsson's formulae for atmospheric refraction,
//! as described in Meeus, *Astronomical Algorithms*, Chapter 16. These correct
//! for the bending of light by Earth's atmosphere, which causes celestial
//! objects to appear higher than their true geometric position.

use crate::coords::deg_to_rad;

/// Altitude (degrees) at which Bennett's formula peaks: −4.4 + √7.31.
///
/// Below it the empirical formula turns over and *decreases*, which is
/// unphysical, so the peak value (~56.8′) is held. Releases before 1.0.1
/// returned 0 below −0.575° instead, making `apparent_to_true` jump by ~0.6°
/// and non-monotonic — wrong for elevated observers who routinely see
/// objects below the astronomical horizon.
const BENNETT_MIN_ALT: f64 = -1.696_298_834;

/// Altitude (degrees) at which Saemundsson's formula peaks: −5.11 + √10.3.
const SAEMUNDSSON_MIN_ALT: f64 = -1.900_638_693;

/// Standard pressure in millibars for refraction formulae.
const STANDARD_PRESSURE_MBAR: f64 = 1010.0;

/// Bennett's atmospheric refraction from apparent (observed) altitude.
///
/// Given the apparent altitude `h` in degrees (the altitude as measured by an
/// observer), returns the refraction correction in degrees. The true
/// (geometric) altitude is `h - R`.
///
/// Uses Meeus equation 16.4:
///
/// ```text
/// R = 1 / tan(h + 7.31 / (h + 4.4))   [arcminutes]
/// ```
///
/// The formula is continuous through the horizon; below −1.70°, where it
/// would turn over, the peak refraction (~56.8′) is returned. Non-finite
/// input propagates as NaN.
///
/// # Examples
///
/// ```
/// use jyotish::refraction::refraction_bennett;
///
/// // At the horizon, refraction is roughly 0.575° (≈ 34.5 arcminutes)
/// let r = refraction_bennett(0.0);
/// assert!((r - 0.575).abs() < 0.02);
///
/// // At the zenith, refraction is essentially zero
/// let r = refraction_bennett(90.0);
/// assert!(r.abs() < 0.001);
/// ```
#[must_use]
#[inline]
pub fn refraction_bennett(apparent_alt_deg: f64) -> f64 {
    // `max` would turn NaN into the clamp value; keep NaN visible instead.
    let h = if apparent_alt_deg < BENNETT_MIN_ALT {
        BENNETT_MIN_ALT
    } else {
        apparent_alt_deg
    };
    // h + 7.31/(h + 4.4) ≥ 1.008° on this domain, so tan never vanishes.
    let arg = h + 7.31 / (h + 4.4);
    let r_arcmin = 1.0 / deg_to_rad(arg).tan();
    r_arcmin / 60.0
}

/// Saemundsson's atmospheric refraction from true (geometric) altitude.
///
/// Given the true altitude `h` in degrees, returns the refraction correction
/// in degrees. The apparent (observed) altitude is `h + R`.
///
/// Uses Saemundsson's formula:
///
/// ```text
/// R = 1.02 / tan(h + 10.3 / (h + 5.11))   [arcminutes]
/// ```
///
/// Continuous through the horizon; below −1.90°, where the formula would
/// turn over, the peak refraction (~44.9′) is returned.
///
/// # Examples
///
/// ```
/// use jyotish::refraction::refraction_saemundsson;
///
/// // At the horizon (~29 arcminutes ≈ 0.48°)
/// let r = refraction_saemundsson(0.0);
/// assert!((r - 0.483).abs() < 0.03);
///
/// // At the zenith
/// let r = refraction_saemundsson(90.0);
/// assert!(r.abs() < 0.001);
/// ```
#[must_use]
#[inline]
pub fn refraction_saemundsson(true_alt_deg: f64) -> f64 {
    let h = if true_alt_deg < SAEMUNDSSON_MIN_ALT {
        SAEMUNDSSON_MIN_ALT
    } else {
        true_alt_deg
    };
    // h + 10.3/(h + 5.11) ≥ 1.30° on this domain, so tan never vanishes.
    let arg = h + 10.3 / (h + 5.11);
    let r_arcmin = 1.02 / deg_to_rad(arg).tan();
    r_arcmin / 60.0
}

/// Convert apparent (observed) altitude to true (geometric) altitude.
///
/// Subtracts Bennett's refraction from the apparent altitude:
/// `true = apparent - refraction_bennett(apparent)`.
///
/// # Examples
///
/// ```
/// use jyotish::refraction::apparent_to_true;
///
/// let true_alt = apparent_to_true(1.0);
/// assert!(true_alt < 1.0); // true altitude is always lower
/// ```
#[must_use]
pub fn apparent_to_true(apparent_alt_deg: f64) -> f64 {
    apparent_alt_deg - refraction_bennett(apparent_alt_deg)
}

/// Convert true (geometric) altitude to apparent (observed) altitude.
///
/// Adds Saemundsson's refraction to the true altitude:
/// `apparent = true + refraction_saemundsson(true)`.
///
/// # Examples
///
/// ```
/// use jyotish::refraction::true_to_apparent;
///
/// let apparent_alt = true_to_apparent(1.0);
/// assert!(apparent_alt > 1.0); // apparent altitude is always higher
/// ```
#[must_use]
pub fn true_to_apparent(true_alt_deg: f64) -> f64 {
    true_alt_deg + refraction_saemundsson(true_alt_deg)
}

/// Bennett's refraction adjusted for non-standard atmospheric conditions.
///
/// Multiplies the base Bennett refraction by the correction factor:
///
/// ```text
/// (P / 1010) × (283 / (273 + T))
/// ```
///
/// where `P` is pressure in millibars and `T` is temperature in degrees Celsius.
/// Returns 0 for non-positive pressure (no atmosphere) or `T ≤ −273 °C`, where
/// the formula's `273 + T` denominator would vanish.
///
/// # Arguments
///
/// * `alt_deg` — apparent altitude in degrees
/// * `pressure_mbar` — atmospheric pressure in millibars
/// * `temp_celsius` — air temperature in degrees Celsius
///
/// # Examples
///
/// ```
/// use jyotish::refraction::{refraction_bennett, refraction_with_conditions};
///
/// // Standard conditions (1010 mbar, 10 °C) should match base formula
/// let base = refraction_bennett(0.0);
/// let cond = refraction_with_conditions(0.0, 1010.0, 10.0);
/// assert!((base - cond).abs() < 1e-10);
///
/// // Higher pressure increases refraction
/// let high_p = refraction_with_conditions(10.0, 1050.0, 10.0);
/// let std_p = refraction_with_conditions(10.0, 1010.0, 10.0);
/// assert!(high_p > std_p);
/// ```
#[must_use]
#[inline]
pub fn refraction_with_conditions(alt_deg: f64, pressure_mbar: f64, temp_celsius: f64) -> f64 {
    let base = refraction_bennett(alt_deg);
    if pressure_mbar <= 0.0 || temp_celsius <= -273.0 {
        return 0.0;
    }
    let factor = (pressure_mbar / STANDARD_PRESSURE_MBAR) * (283.0 / (273.0 + temp_celsius));
    base * factor
}

#[cfg(test)]
mod tests {
    use super::*;

    const ARCMIN_TO_DEG: f64 = 1.0 / 60.0;

    #[test]
    fn bennett_at_horizon() {
        let r = refraction_bennett(0.0);
        // Expect ≈ 34.5 arcminutes ≈ 0.575°
        assert!(
            (r - 34.5 * ARCMIN_TO_DEG).abs() < 0.02,
            "At horizon: expected ~0.575°, got {r}"
        );
    }

    #[test]
    fn bennett_at_zenith() {
        let r = refraction_bennett(90.0);
        assert!(r.abs() < 0.001, "At zenith: expected ~0°, got {r}");
    }

    #[test]
    fn bennett_at_10_degrees() {
        let r = refraction_bennett(10.0);
        let r_arcmin = r * 60.0;
        // Expect ≈ 5.3 arcminutes
        assert!(
            (r_arcmin - 5.3).abs() < 0.3,
            "At 10°: expected ~5.3', got {r_arcmin}'"
        );
    }

    #[test]
    fn bennett_at_45_degrees() {
        let r = refraction_bennett(45.0);
        let r_arcmin = r * 60.0;
        // Expect ≈ 1 arcminute
        assert!(
            (r_arcmin - 1.0).abs() < 0.1,
            "At 45°: expected ~1.0', got {r_arcmin}'"
        );
    }

    #[test]
    fn bennett_below_horizon() {
        // Continuous through the horizon, held at the formula's peak below
        // −1.70° (it used to drop to 0 at −0.575°).
        let peak = refraction_bennett(BENNETT_MIN_ALT);
        assert!((peak * 60.0 - 56.8).abs() < 0.1, "peak {}′", peak * 60.0);
        assert!(refraction_bennett(-1.0) > refraction_bennett(-0.5));
        assert_eq!(refraction_bennett(-10.0), peak);
        let (a, b) = (refraction_bennett(-0.574), refraction_bennett(-0.576));
        assert!((a - b).abs() < 1e-3, "jump at −0.575°: {a} vs {b}");
    }

    #[test]
    fn saemundsson_at_horizon() {
        let r = refraction_saemundsson(0.0);
        let r_arcmin = r * 60.0;
        // Saemundsson at true alt 0° gives ~28.98 arcmin (~0.483°).
        // This differs from Bennett (which takes apparent alt) — the two
        // formulae are approximate inverses, not identical at 0°.
        assert!(
            (r_arcmin - 29.0).abs() < 1.0,
            "At horizon: expected ~29', got {r_arcmin}'"
        );
    }

    #[test]
    fn saemundsson_at_zenith() {
        let r = refraction_saemundsson(90.0);
        assert!(r.abs() < 0.001, "At zenith: expected ~0°, got {r}");
    }

    #[test]
    fn saemundsson_below_horizon() {
        let peak = refraction_saemundsson(SAEMUNDSSON_MIN_ALT);
        assert!(refraction_saemundsson(-1.0) > refraction_saemundsson(-0.5));
        assert_eq!(refraction_saemundsson(-5.0), peak);
    }

    #[test]
    fn roundtrip_true_to_apparent_to_true() {
        for alt in [0.5, 1.0, 5.0, 10.0, 30.0, 45.0, 60.0, 89.0] {
            let apparent = true_to_apparent(alt);
            let recovered = apparent_to_true(apparent);
            let err = (recovered - alt).abs();
            assert!(
                err < 0.01,
                "Roundtrip failed at {alt}°: recovered {recovered}°, err {err}°"
            );
        }
    }

    #[test]
    fn apparent_to_true_lowers_altitude() {
        for alt in [0.0, 5.0, 30.0, 60.0, 89.0] {
            let true_alt = apparent_to_true(alt);
            assert!(
                true_alt <= alt,
                "apparent_to_true should lower altitude: {alt}° -> {true_alt}°"
            );
        }
    }

    #[test]
    fn true_to_apparent_raises_altitude() {
        for alt in [0.0, 5.0, 30.0, 60.0, 89.0] {
            let app = true_to_apparent(alt);
            assert!(
                app >= alt,
                "true_to_apparent should raise altitude: {alt}° -> {app}°"
            );
        }
    }

    #[test]
    fn conditions_standard_matches_base() {
        for alt in [0.0, 10.0, 45.0, 90.0] {
            let base = refraction_bennett(alt);
            let cond = refraction_with_conditions(alt, 1010.0, 10.0);
            assert!(
                (base - cond).abs() < 1e-12,
                "Standard conditions should match base at {alt}°"
            );
        }
    }

    #[test]
    fn conditions_higher_pressure_increases_refraction() {
        let std = refraction_with_conditions(10.0, 1010.0, 10.0);
        let high = refraction_with_conditions(10.0, 1050.0, 10.0);
        assert!(
            high > std,
            "Higher pressure should increase refraction: {std} vs {high}"
        );
    }

    #[test]
    fn conditions_higher_temperature_decreases_refraction() {
        let cool = refraction_with_conditions(10.0, 1010.0, 0.0);
        let warm = refraction_with_conditions(10.0, 1010.0, 30.0);
        assert!(
            cool > warm,
            "Higher temperature should decrease refraction: cool={cool} vs warm={warm}"
        );
    }

    #[test]
    fn conditions_below_horizon() {
        assert!(refraction_with_conditions(-1.0, 1013.0, 15.0) > 0.0);
        // Absolute zero no longer yields inf / negative refraction.
        assert_eq!(refraction_with_conditions(10.0, 1010.0, -273.0), 0.0);
        assert_eq!(refraction_with_conditions(10.0, 1010.0, -273.1), 0.0);
        assert_eq!(refraction_with_conditions(10.0, 0.0, 10.0), 0.0);
    }

    #[test]
    fn refraction_monotonically_decreasing() {
        // Refraction should decrease as altitude increases
        let mut prev = refraction_bennett(0.0);
        for alt in (1..=90).map(|a| a as f64) {
            let r = refraction_bennett(alt);
            assert!(
                r <= prev + 1e-12,
                "Refraction should decrease: at {alt}° got {r}, prev was {prev}"
            );
            prev = r;
        }
    }

    #[test]
    fn conversions_are_continuous_and_monotonic() {
        let mut prev_true = f64::NEG_INFINITY;
        let mut prev_app = f64::NEG_INFINITY;
        for i in 0..=1200 {
            let h = -3.0 + i as f64 * 0.005;
            let t = apparent_to_true(h);
            let a = true_to_apparent(h);
            assert!(t > prev_true && a > prev_app, "not monotonic at {h}");
            if i > 0 {
                assert!(t - prev_true < 0.01 && a - prev_app < 0.01, "jump at {h}");
            }
            prev_true = t;
            prev_app = a;
        }
    }

    #[test]
    fn nan_propagates() {
        assert!(refraction_bennett(f64::NAN).is_nan());
        assert!(refraction_saemundsson(f64::NAN).is_nan());
    }
}
