//! Numerical utilities for high-precision astronomical computation.
//!
//! Provides compensated summation (Kahan) and other numerical primitives
//! used throughout the library to minimize floating-point error accumulation.

/// Kahan compensated summation accumulator.
///
/// Tracks a running compensation term to reduce summation error from
/// O(n·ε) to O(ε) where ε is machine epsilon.
#[derive(Debug, Clone, Copy)]
pub struct KahanSum {
    sum: f64,
    compensation: f64,
}

impl KahanSum {
    /// Create a new accumulator initialized to zero.
    #[must_use]
    pub fn new() -> Self {
        Self {
            sum: 0.0,
            compensation: 0.0,
        }
    }

    /// Add a value to the running sum with compensation.
    #[inline]
    pub fn add(&mut self, value: f64) {
        let y = value - self.compensation;
        let t = self.sum + y;
        self.compensation = (t - self.sum) - y;
        self.sum = t;
    }

    /// Return the accumulated sum.
    #[inline]
    #[must_use]
    pub fn sum(self) -> f64 {
        self.sum
    }
}

impl Default for KahanSum {
    fn default() -> Self {
        Self::new()
    }
}

/// Root of `f` inside the bracket `[a, b]`, where `fa = f(a)` and `fb = f(b)`
/// have opposite signs, to within `tol` in x.
///
/// Uses the Illinois variant of regula falsi: it never leaves the bracket
/// (so it is as safe as bisection) but converges superlinearly on smooth
/// functions — the event searches need ~6–10 evaluations where bisection
/// needed ~32 to reach 1e-8 day. Falls back to a bisection step whenever
/// the secant point is not strictly inside the bracket.
pub(crate) fn find_root(
    mut f: impl FnMut(f64) -> crate::error::Result<f64>,
    mut a: f64,
    mut b: f64,
    mut fa: f64,
    mut fb: f64,
    tol: f64,
) -> crate::error::Result<f64> {
    if fa == 0.0 {
        return Ok(a);
    }
    if fb == 0.0 {
        return Ok(b);
    }
    // Which end was retained on the previous step (−1: a, +1: b).
    let mut retained = 0;
    let mut prev = f64::NAN;
    for _ in 0..200 {
        let secant = (a * fb - b * fa) / (fb - fa);
        let (lo, hi) = (a.min(b), a.max(b));
        let c = if secant > lo && secant < hi {
            secant
        } else {
            0.5 * (a + b)
        };
        let fc = f(c)?;
        if fc == 0.0 || (b - a).abs() < tol || (c - prev).abs() < 0.5 * tol {
            return Ok(c);
        }
        prev = c;
        if (fc < 0.0) == (fb < 0.0) {
            // Root lies in [a, c]; a is retained.
            b = c;
            fb = fc;
            if retained == -1 {
                fa *= 0.5;
            }
            retained = -1;
        } else {
            a = c;
            fa = fc;
            if retained == 1 {
                fb *= 0.5;
            }
            retained = 1;
        }
    }
    Ok(0.5 * (a + b))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn kahan_sum_basic() {
        let mut k = KahanSum::new();
        k.add(1.0);
        k.add(2.0);
        k.add(3.0);
        assert!((k.sum() - 6.0).abs() < 1e-15);
    }

    #[test]
    fn kahan_vs_naive_precision() {
        // Sum many small values where naive summation loses precision
        let n = 1_000_000;
        let value = 0.1;

        let mut naive = 0.0_f64;
        let mut kahan = KahanSum::new();

        for _ in 0..n {
            naive += value;
            kahan.add(value);
        }

        let expected = n as f64 * value;
        let naive_err = (naive - expected).abs();
        let kahan_err = (kahan.sum() - expected).abs();

        // Kahan should be significantly more accurate
        assert!(
            kahan_err < naive_err,
            "kahan_err={kahan_err}, naive_err={naive_err}"
        );
    }

    #[test]
    fn find_root_converges_fast_and_stays_bracketed() {
        let mut calls = 0;
        let root = find_root(
            |x| {
                calls += 1;
                Ok((x - 1.234_567).sin() + 0.1 * (x - 1.234_567))
            },
            0.0,
            3.0,
            (-1.234_567_f64).sin() - 0.123_456_7,
            (3.0_f64 - 1.234_567).sin() + 0.1 * (3.0 - 1.234_567),
            1e-10,
        )
        .unwrap();
        assert!((root - 1.234_567).abs() < 1e-9, "{root}");
        assert!(calls < 15, "{calls} evaluations");

        // A step function still terminates (bisection fallback).
        let r = find_root(
            |x| Ok(if x < 0.3 { -1.0 } else { 1.0 }),
            0.0,
            1.0,
            -1.0,
            1.0,
            1e-9,
        )
        .unwrap();
        assert!((r - 0.3).abs() < 1e-6, "{r}");
    }
}
