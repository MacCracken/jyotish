//! JPL DE kernel checks against JPL Horizons (DE441).
//!
//! Needs a real SPK kernel, so every test is skipped unless `JYOTISH_SPK`
//! names one, e.g.
//!
//! ```text
//! curl -O https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp
//! JYOTISH_SPK=de440s.bsp cargo test --release --features jpl --test jpl -- --nocapture
//! ```
//!
//! The state-vector check expects a DE440 or DE441 kernel.
//!
//! References:
//! - `tests/data/de441_apparent_geocentric.txt` — Horizons apparent
//!   geocentric ecliptic-of-date positions (see `tests/accuracy.rs`).
//! - State vectors below — Horizons API, `EPHEM_TYPE='VECTORS'`,
//!   `REF_SYSTEM='ICRF'`, `REF_PLANE='FRAME'`, `VEC_CORR='NONE'`,
//!   `OUT_UNITS='KM-S'`, `TIME_TYPE='TDB'`, `TLIST='2460000.5'`
//!   (2023-02-25 00:00 TDB), all `{source: DE441}`.

#![cfg(feature = "jpl")]

use jyotish::Planet;
use jyotish::jpl::{EARTH, EARTH_MOON_BARYCENTER, SOLAR_SYSTEM_BARYCENTER, SpkFile};

const DATA: &str = include_str!("data/de441_apparent_geocentric.txt");

fn kernel() -> Option<SpkFile> {
    match std::env::var_os("JYOTISH_SPK") {
        Some(path) => {
            Some(SpkFile::open(&path).expect("JYOTISH_SPK must name a readable SPK file"))
        }
        None => {
            println!("JYOTISH_SPK not set — skipping JPL kernel test");
            None
        }
    }
}

/// Horizons DE441 geometric states at JD 2460000.5 TDB: target, centre,
/// position (km), velocity (km/s), ICRF.
const HORIZONS_STATES: [(i32, i32, [f64; 3], [f64; 3]); 6] = [
    (
        EARTH,
        SOLAR_SYSTEM_BARYCENTER,
        [
            -1.363_822_333_172_446e8,
            5.563_795_761_699_516e7,
            2.415_399_443_522_515e7,
        ],
        [
            -1.268_994_499_649_647e1,
            -2.505_446_050_905_924e1,
            -1.086_195_937_816_694e1,
        ],
    ),
    (
        301,
        EARTH,
        [
            2.996_603_954_771_215e5,
            2.166_072_841_835_021e5,
            9.569_516_645_455_429e4,
        ],
        [
            -5.758_810_685_692_292e-1,
            7.395_419_176_970_628e-1,
            4.199_150_072_161_02e-1,
        ],
    ),
    (
        301,
        EARTH_MOON_BARYCENTER,
        [
            2.960_193_465_517_891e5,
            2.139_753_790_962_791e5,
            9.453_241_425_827_53e4,
        ],
        [
            -5.688_837_770_436_185e-1,
            7.305_560_512_118_313e-1,
            4.148_127_944_818_475e-1,
        ],
    ),
    (
        10,
        SOLAR_SYSTEM_BARYCENTER,
        [
            -1.344_005_538_384_35e6,
            -6.691_769_214_620_536e4,
            5.637_888_872_488_713e3,
        ],
        [
            2.820_873_859_565_612e-3,
            -1.403_010_263_822_394e-2,
            -6.020_016_318_905_818e-3,
        ],
    ),
    (
        4,
        SOLAR_SYSTEM_BARYCENTER,
        [
            -9.990_779_294_746_39e7,
            2.005_585_545_317_855e8,
            9.468_765_649_945_527e7,
        ],
        [
            -2.122_069_868_319_166e1,
            -7.296_428_850_937_821,
            -2.773_676_177_517_392,
        ],
    ),
    (
        5,
        SOLAR_SYSTEM_BARYCENTER,
        [
            7.059_410_736_366_262e8,
            2.078_670_104_098_884e8,
            7.191_532_532_206_577e7,
        ],
        [
            -4.024_035_016_576_972,
            1.199_666_378_616_508e1,
            5.240_113_568_511_566,
        ],
    ),
];

#[test]
fn lists_segments() {
    let Some(spk) = kernel() else { return };
    println!(
        "kernel {:?}: {} segments",
        spk.internal_name(),
        spk.segments().len()
    );
    for s in spk.segments() {
        println!(
            "  {:>4} wrt {:>2}  frame {} type {}  JD {:.1}–{:.1}  {:?}",
            s.target,
            s.center,
            s.frame,
            s.data_type,
            s.start_jd(),
            s.end_jd(),
            s.name
        );
    }
    assert!(!spk.segments().is_empty());
}

#[test]
fn state_vectors_match_horizons() {
    let Some(spk) = kernel() else { return };
    // 2460000.5 − 2451545.0 = 8455.5 days, exact in binary.
    let et = 8_455.5 * 86_400.0;
    for (target, center, p_ref, v_ref) in HORIZONS_STATES {
        // DE440 and DE441 share the planetary coefficients over 1849–2150
        // bit for bit; their lunar orbits differ by ~2 m, and the Earth's
        // position (EMB − Moon/82.3) by ~2.5 cm.
        let tol_km = match target {
            301 => 5e-3,
            EARTH => 1e-4,
            _ => 1e-6,
        };
        let (p, v) = spk.state_et(target, center, et).unwrap();
        let dp = (0..3)
            .map(|i| (p[i] - p_ref[i]).powi(2))
            .sum::<f64>()
            .sqrt();
        let dv = (0..3)
            .map(|i| (v[i] - v_ref[i]).powi(2))
            .sum::<f64>()
            .sqrt();
        println!(
            "{target:>3} wrt {center:>3}: |Δr| = {:8.3} m  |Δv| = {:8.5} mm/s",
            dp * 1e3,
            dv * 1e6
        );
        assert!(dp < tol_km, "{target} wrt {center}: |Δr| = {dp} km");
        assert!(dv < 1e-7, "{target} wrt {center}: |Δv| = {dv} km/s");
    }
}

fn body(id: u32) -> Planet {
    match id {
        10 => Planet::Sun,
        301 => Planet::Moon,
        199 => Planet::Mercury,
        299 => Planet::Venus,
        499 => Planet::Mars,
        599 => Planet::Jupiter,
        699 => Planet::Saturn,
        799 => Planet::Uranus,
        899 => Planet::Neptune,
        _ => panic!("unknown body {id}"),
    }
}

/// One reference row compared with the kernel.
struct Residual {
    planet: Planet,
    /// Horizons λ, β (radians).
    lon: f64,
    lat: f64,
    /// Δλ cos β and Δβ, ours − Horizons (mas).
    dlon: f64,
    dlat: f64,
    /// Relative distance error.
    ddist: f64,
}

fn residuals(spk: &SpkFile) -> Vec<Residual> {
    DATA.lines()
        .map(|line| {
            let f: Vec<f64> = line
                .split_whitespace()
                .map(|x| x.parse().unwrap())
                .collect();
            let planet = body(f[0] as u32);
            let (jd, dist_ref, lon_ref, lat_ref) = (f[1], f[2], f[3], f[4]);
            let pos = spk.apparent_position(planet, jd).unwrap().position;
            Residual {
                planet,
                lon: lon_ref.to_radians(),
                lat: lat_ref.to_radians(),
                dlon: ((pos.longitude_deg - lon_ref + 540.0) % 360.0 - 180.0)
                    * lat_ref.to_radians().cos()
                    * 3.6e6,
                dlat: (pos.latitude_deg - lat_ref) * 3.6e6,
                ddist: pos.distance_au / dist_ref - 1.0,
            }
        })
        .collect()
}

/// Partials of (Δλ cos β, Δβ) with respect to a small rotation ω of the
/// ecliptic-of-date axes: `Δu = ω × u`.
fn rotation_partials(r: &Residual) -> [[f64; 3]; 2] {
    let (sl, cl) = r.lon.sin_cos();
    let (sb, cb) = r.lat.sin_cos();
    [[-sb * cl, -sb * sl, cb], [sl, -cl, 0.0]]
}

/// Least-squares rotation (mas) explaining `rows`, via the 3×3 normal
/// equations and Cramer's rule.
fn fit_rotation(rows: &[&Residual]) -> [f64; 3] {
    let mut n = [[0.0; 3]; 3];
    let mut b = [0.0; 3];
    for r in rows {
        for (a, y) in rotation_partials(r).iter().zip([r.dlon, r.dlat]) {
            for i in 0..3 {
                b[i] += a[i] * y;
                for j in 0..3 {
                    n[i][j] += a[i] * a[j];
                }
            }
        }
    }
    let det = |m: &[[f64; 3]; 3]| {
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    };
    let d = det(&n);
    [0, 1, 2].map(|k| {
        let mut m = n;
        for i in 0..3 {
            m[i][k] = b[i];
        }
        det(&m) / d
    })
}

/// (rms, max) in mas of the residuals of `planet` after removing rotation
/// `w`, and the largest relative distance error.
fn stats(rows: &[Residual], planet: Planet, w: [f64; 3]) -> (f64, f64, f64, usize) {
    let (mut sq, mut max, mut dmax, mut n) = (0.0, 0.0_f64, 0.0_f64, 0);
    for r in rows.iter().filter(|r| r.planet == planet) {
        let [pl, pb] = rotation_partials(r);
        let model = |p: [f64; 3]| p[0] * w[0] + p[1] * w[1] + p[2] * w[2];
        for d in [r.dlon - model(pl), r.dlat - model(pb)] {
            sq += d * d;
            max = max.max(d.abs());
        }
        dmax = dmax.max(r.ddist.abs());
        n += 1;
    }
    ((sq / (2 * n) as f64).sqrt(), max, dmax, n)
}

/// Horizons gives quantity 31 on its "IAU76/80 ecliptic of date" — J2000
/// obliquity 84381.448″, the ICRF taken as the J2000 equator (no IAU 2000
/// frame bias) and EOP-corrected IAU 1980 nutation (Horizons manual,
/// "Reference Frame") — while jyotish uses the IAU 2006 ecliptic (84381.406″)
/// with the frame bias. The two frames differ by a near-constant rotation of
/// ≈ (35, 21, 48) mas about the x, y, z axes of the ecliptic of date: the
/// 42 mas obliquity difference and the 17/7/15 mas bias tilt the ecliptic,
/// and the −41.8 mas bias in ψ shifts the equinox. The rotation is fitted
/// on the Sun, Moon, Mercury, Venus and Mars; what remains measures the
/// light-time, deflection and aberration pipeline.
const CONVENTION_ROTATION_MAS: [f64; 3] = [35.3, 21.1, 47.5];

#[test]
fn apparent_positions_match_horizons() {
    let Some(spk) = kernel() else { return };
    let rows = residuals(&spk);
    let inner = [
        Planet::Sun,
        Planet::Moon,
        Planet::Mercury,
        Planet::Venus,
        Planet::Mars,
    ];
    let fit_rows: Vec<&Residual> = rows.iter().filter(|r| inner.contains(&r.planet)).collect();
    let w = fit_rotation(&fit_rows);
    println!(
        "frame rotation, jyotish IAU 2006 − Horizons IAU76/80 ecliptic of date: ({:.2}, {:.2}, {:.2}) mas",
        w[0], w[1], w[2]
    );
    for (got, want) in w.iter().zip(CONVENTION_ROTATION_MAS) {
        assert!(
            (got - want).abs() < 3.0,
            "rotation {w:?} vs {CONVENTION_ROTATION_MAS:?}"
        );
    }

    // (body, rms limit, max limit) in mas after removing the rotation, and
    // the relative distance limit.
    // Jupiter, Saturn and Uranus: the kernel's system barycentre against
    // Horizons' planet centre from merged satellite kernels (jup365,
    // sat441, ura184 — the last placing Uranus up to ~1000 km from the
    // DE441 barycentre). Neptune: nep098 differs from DE441 by ~300 km.
    let limits = [
        (Planet::Sun, 1.5, 4.0, 1e-11),
        (Planet::Moon, 1.5, 4.0, 1e-8),
        (Planet::Mercury, 1.5, 4.0, 1e-11),
        (Planet::Venus, 1.5, 4.0, 1e-11),
        (Planet::Mars, 1.5, 4.0, 1e-10),
        (Planet::Jupiter, 30.0, 80.0, 1e-6),
        (Planet::Saturn, 30.0, 80.0, 1e-6),
        (Planet::Uranus, 30.0, 80.0, 1e-6),
        (Planet::Neptune, 5.0, 12.0, 3e-7),
    ];
    for (planet, rms_limit, max_limit, dist_limit) in limits {
        let (raw_rms, raw_max, _, _) = stats(&rows, planet, [0.0; 3]);
        let (rms, max, dmax, n) = stats(&rows, planet, w);
        println!(
            "{planet:8} n={n} raw rms={raw_rms:6.2} max={raw_max:6.2} | frame-aligned rms={rms:6.2} max={max:6.2} mas | max |Δr/r|={dmax:.1e}"
        );
        assert_eq!(n, 40, "{planet}: reference rows missing");
        assert!(rms < rms_limit, "{planet}: rms {rms:.2} mas ≥ {rms_limit}");
        assert!(max < max_limit, "{planet}: max {max:.2} mas ≥ {max_limit}");
        assert!(
            dmax < dist_limit,
            "{planet}: |Δr/r| {dmax:.1e} ≥ {dist_limit:.0e}"
        );
        // Even without the frame alignment, inner bodies are within 60 mas.
        if inner.contains(&planet) {
            assert!(raw_max < 60.0, "{planet}: raw max {raw_max:.2} mas");
        }
    }
}

#[test]
fn apparent_position_timing() {
    let Some(spk) = kernel() else { return };
    let planets = [
        Planet::Sun,
        Planet::Moon,
        Planet::Mercury,
        Planet::Venus,
        Planet::Mars,
        Planet::Jupiter,
        Planet::Saturn,
        Planet::Uranus,
        Planet::Neptune,
    ];
    let n = 2_000_u32;
    let jd = |k: u32| 2_451_545.0 + 0.37 * f64::from(k);
    let mut acc = 0.0;
    let start = std::time::Instant::now();
    for k in 0..n {
        // Step 0.37 d so many calls need a new Chebyshev record.
        for &p in &planets {
            acc += spk
                .apparent_position(p, jd(k))
                .unwrap()
                .position
                .longitude_deg;
        }
    }
    let calls = f64::from(n) * planets.len() as f64;
    let kernel_us = start.elapsed().as_secs_f64() * 1e6 / calls;
    let start = std::time::Instant::now();
    for k in 0..n {
        acc += jyotish::nutation::nutation_longitude(jd(k));
    }
    let nutation_us = start.elapsed().as_secs_f64() * 1e6 / f64::from(n);
    println!(
        "apparent_position from kernel: {kernel_us:.2} µs/call, of which nutation ≈ {nutation_us:.2} µs (checksum {acc:.3})"
    );
    assert!(acc.is_finite());
}
