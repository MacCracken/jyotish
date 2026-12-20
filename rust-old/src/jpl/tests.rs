//! Unit tests against synthetic SPK kernels written byte-for-byte to the
//! DAF layout (NAIF DAF/SPK Required Reading), in both byte orders.

use super::daf::{Endian, RECORD_BYTES, chebyshev};
use super::*;
use std::path::PathBuf;

// ---------------------------------------------------------------------------
// Synthetic kernel writer
// ---------------------------------------------------------------------------

struct Seg {
    name: &'static str,
    target: i32,
    center: i32,
    frame: i32,
    data_type: i32,
    start_et: f64,
    end_et: f64,
    /// Segment words: records followed by the directory.
    words: Vec<f64>,
}

/// Words of a type 2/3 segment: each record is `[MID, RADIUS, coeffs…]`.
fn cheb_words(init: f64, intlen: f64, records: &[Vec<f64>]) -> Vec<f64> {
    let rsize = records[0].len();
    let mut w: Vec<f64> = records.iter().flatten().copied().collect();
    w.extend([init, intlen, rsize as f64, records.len() as f64]);
    w
}

fn put_f64(buf: &mut Vec<u8>, e: Endian, x: f64) {
    buf.extend(match e {
        Endian::Little => x.to_le_bytes(),
        Endian::Big => x.to_be_bytes(),
    });
}

fn put_i32(buf: &mut [u8], at: usize, e: Endian, x: i32) {
    buf[at..at + 4].copy_from_slice(&match e {
        Endian::Little => x.to_le_bytes(),
        Endian::Big => x.to_be_bytes(),
    });
}

/// Bytes of a DAF/SPK file: file record, one summary record, one name
/// record, then the segment data from record 4.
fn spk_bytes(e: Endian, segs: &[Seg]) -> Vec<u8> {
    let mut file = vec![0_u8; RECORD_BYTES];
    file[..8].copy_from_slice(b"DAF/SPK ");
    put_i32(&mut file, 8, e, 2);
    put_i32(&mut file, 12, e, 6);
    file[16..76].copy_from_slice(&[b' '; 60]);
    file[16..23].copy_from_slice(b"SYNTHET");
    put_i32(&mut file, 76, e, 2); // FWARD
    put_i32(&mut file, 80, e, 2); // BWARD
    file[88..96].copy_from_slice(match e {
        Endian::Little => b"LTL-IEEE",
        Endian::Big => b"BIG-IEEE",
    });
    file[699..727].copy_from_slice(b"FTPSTR:\r:\n:\r\n:\r\x00:\x81:\x10\xce:ENDFTP");

    let mut summary = Vec::new();
    put_f64(&mut summary, e, 0.0); // NEXT
    put_f64(&mut summary, e, 0.0); // PREV
    put_f64(&mut summary, e, segs.len() as f64);
    let mut names = Vec::new();
    let mut data = Vec::new();
    let mut addr = 3 * 128 + 1; // first word of record 4
    for s in segs {
        put_f64(&mut summary, e, s.start_et);
        put_f64(&mut summary, e, s.end_et);
        let mut ints = [0_u8; 24];
        let end = addr + s.words.len() as i32 - 1;
        for (j, v) in [s.target, s.center, s.frame, s.data_type, addr, end]
            .into_iter()
            .enumerate()
        {
            put_i32(&mut ints, 4 * j, e, v);
        }
        summary.extend(ints);
        let mut name = [b' '; 40];
        name[..s.name.len()].copy_from_slice(s.name.as_bytes());
        names.extend(name);
        for &w in &s.words {
            put_f64(&mut data, e, w);
        }
        addr = end + 1;
    }
    summary.resize(RECORD_BYTES, 0);
    names.resize(RECORD_BYTES, b' ');
    data.resize(data.len().div_ceil(RECORD_BYTES) * RECORD_BYTES, 0);
    file.extend(summary);
    file.extend(names);
    file.extend(data);
    file
}

/// A temp file removed on drop.
struct TempSpk(PathBuf);

impl TempSpk {
    fn new(tag: &str, bytes: &[u8]) -> Self {
        let path =
            std::env::temp_dir().join(format!("jyotish-jpl-{}-{tag}.bsp", std::process::id()));
        std::fs::write(&path, bytes).unwrap();
        Self(path)
    }
}

impl Drop for TempSpk {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.0);
    }
}

const DAY: f64 = 86_400.0;

/// EMB (type 2, two records, degree 3).
const EMB_RECORDS: [[f64; 14]; 2] = [
    [
        -DAY / 2.0,
        DAY / 2.0,
        1.0e8,
        2.0e3,
        30.0,
        4.0,
        -5.0e7,
        1.0e3,
        -20.0,
        1.0,
        2.0e7,
        -500.0,
        10.0,
        -2.0,
    ],
    [
        DAY / 2.0,
        DAY / 2.0,
        1.0e8 + 4.0e3,
        2.1e3,
        -25.0,
        3.0,
        -5.0e7 + 2.0e3,
        9.0e2,
        15.0,
        -1.5,
        2.0e7 - 1.0e3,
        -450.0,
        -8.0,
        2.5,
    ],
];

/// Moon wrt EMB (type 3, one record, degree 2): x, y, z, vx, vy, vz.
const MOON_RECORD: [f64; 20] = [
    0.0, DAY, 3.0e5, 100.0, 5.0, -2.0e5, 80.0, -4.0, 1.0e5, -60.0, 3.0, 0.5, 0.01, 0.001, -0.4,
    0.02, -0.002, 0.3, -0.03, 0.003,
];

/// Earth wrt EMB (type 2, one record, degree 1).
const EARTH_RECORD: [f64; 8] = [0.0, DAY, -4.0e3, 10.0, 3.0e3, -8.0, -1.5e3, 4.0];

fn kernel_segments() -> Vec<Seg> {
    vec![
        Seg {
            name: "EMB",
            target: 3,
            center: 0,
            frame: 1,
            data_type: 2,
            start_et: -DAY,
            end_et: DAY,
            words: cheb_words(-DAY, DAY, &EMB_RECORDS.map(|r| r.to_vec())),
        },
        Seg {
            name: "MOON",
            target: 301,
            center: 3,
            frame: 1,
            data_type: 3,
            start_et: -DAY,
            end_et: DAY,
            words: cheb_words(-DAY, 2.0 * DAY, &[MOON_RECORD.to_vec()]),
        },
        Seg {
            name: "EARTH",
            target: 399,
            center: 3,
            frame: 1,
            data_type: 2,
            start_et: -DAY,
            end_et: DAY,
            words: cheb_words(-DAY, 2.0 * DAY, &[EARTH_RECORD.to_vec()]),
        },
        // Unsupported type (21) and frame (17): listed, not evaluable.
        Seg {
            name: "JUPITER-T21",
            target: 5,
            center: 0,
            frame: 1,
            data_type: 21,
            start_et: -DAY,
            end_et: DAY,
            words: vec![0.0; 10],
        },
        Seg {
            name: "MARS-ECLIP",
            target: 4,
            center: 0,
            frame: 17,
            data_type: 2,
            start_et: -DAY,
            end_et: DAY,
            words: cheb_words(-DAY, 2.0 * DAY, &[vec![0.0, DAY, 1.0, 2.0, 3.0]]),
        },
        // A later Earth segment over [0, DAY/2] overrides the first there.
        Seg {
            name: "EARTH-OVERRIDE",
            target: 399,
            center: 3,
            frame: 1,
            data_type: 2,
            start_et: 0.0,
            end_et: DAY / 2.0,
            words: cheb_words(0.0, DAY / 2.0, &[vec![DAY / 4.0, DAY / 4.0, 1.0, 2.0, 3.0]]),
        },
    ]
}

fn open_kernel(tag: &str, e: Endian) -> (TempSpk, SpkFile) {
    let tmp = TempSpk::new(tag, &spk_bytes(e, &kernel_segments()));
    let spk = SpkFile::open(&tmp.0).unwrap();
    (tmp, spk)
}

// ---------------------------------------------------------------------------
// Reference evaluation
// ---------------------------------------------------------------------------

/// Tₖ(s) = cos(k arccos s) and T′ₖ(s) = k sin(kθ)/sin θ, with the limit
/// T′ₖ(±1) = (±1)ᵏ⁺¹ k² at the ends.
fn cheb_ref(coeffs: &[f64], s: f64) -> (f64, f64) {
    let th = s.acos();
    coeffs
        .iter()
        .enumerate()
        .fold((0.0, 0.0), |(v, d), (k, &c)| {
            let kf = k as f64;
            let dk = if s.abs() == 1.0 {
                s.powi(k as i32 + 1) * kf * kf
            } else {
                kf * (kf * th).sin() / th.sin()
            };
            (v + c * (kf * th).cos(), d + c * dk)
        })
}

/// Expected type 2 state from a record `[MID, RADIUS, x…, y…, z…]`.
fn type2_ref(rec: &[f64], et: f64) -> [f64; 6] {
    let n = (rec.len() - 2) / 3;
    let s = (et - rec[0]) / rec[1];
    let mut out = [0.0; 6];
    for i in 0..3 {
        let (p, dp) = cheb_ref(&rec[2 + i * n..2 + (i + 1) * n], s);
        out[i] = p;
        out[i + 3] = dp / rec[1];
    }
    out
}

/// Expected type 3 state.
fn type3_ref(rec: &[f64], et: f64) -> [f64; 6] {
    let n = (rec.len() - 2) / 6;
    let s = (et - rec[0]) / rec[1];
    [0, 1, 2, 3, 4, 5].map(|i| cheb_ref(&rec[2 + i * n..2 + (i + 1) * n], s).0)
}

fn assert_close(got: ([f64; 3], [f64; 3]), want: [f64; 6], tol: f64) {
    let got = [got.0[0], got.0[1], got.0[2], got.1[0], got.1[1], got.1[2]];
    for (g, w) in got.iter().zip(want) {
        assert!(
            (g - w).abs() <= tol * w.abs().max(1.0),
            "got {got:?}, want {want:?}"
        );
    }
}

fn add(a: [f64; 6], b: [f64; 6]) -> [f64; 6] {
    [0, 1, 2, 3, 4, 5].map(|i| a[i] + b[i])
}

fn neg(a: [f64; 6]) -> [f64; 6] {
    a.map(|x| -x)
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

#[test]
fn chebyshev_matches_trigonometric_definition() {
    let c = [0.7, -1.3, 2.1, 0.4, -0.9, 0.05, 1.7];
    for s in [-0.999, -0.5, -0.1, 0.0, 0.3, 0.77, 0.999] {
        let (v, d) = chebyshev(&c, s);
        let (vr, dr) = cheb_ref(&c, s);
        assert!((v - vr).abs() < 1e-13 && (d - dr).abs() < 1e-11, "s = {s}");
    }
    // Endpoints: Tₖ(±1) = (±1)ᵏ, T′ₖ(±1) = (±1)ᵏ⁺¹ k².
    let (v, d) = chebyshev(&c, 1.0);
    assert!((v - c.iter().sum::<f64>()).abs() < 1e-13);
    let dk: f64 = c.iter().enumerate().map(|(k, x)| x * (k * k) as f64).sum();
    assert!((d - dk).abs() < 1e-12);
}

#[test]
fn parses_both_byte_orders() {
    let (_a, le) = open_kernel("parse-le", Endian::Little);
    let (_b, be) = open_kernel("parse-be", Endian::Big);
    assert_eq!(le.segments(), be.segments());
    assert_eq!(le.internal_name(), "SYNTHET");
    let segs = le.segments();
    assert_eq!(segs.len(), 6);
    assert_eq!(segs[0].name, "EMB");
    assert_eq!(
        (segs[1].target, segs[1].center, segs[1].data_type),
        (301, 3, 3)
    );
    assert_eq!((segs[4].frame, segs[3].data_type), (17, 21));
    assert!((segs[0].start_jd() - (J2000_0 - 1.0)).abs() < 1e-12);
    assert!((segs[0].end_jd() - (J2000_0 + 1.0)).abs() < 1e-12);
    for et in [-DAY, -0.3 * DAY, 0.2 * DAY, 0.9 * DAY] {
        for (t, c) in [(3, 0), (301, 399), (399, 0)] {
            assert_eq!(
                le.state_et(t, c, et).unwrap(),
                be.state_et(t, c, et).unwrap()
            );
        }
    }
}

#[test]
fn type2_position_and_velocity() {
    let (_t, spk) = open_kernel("type2", Endian::Little);
    for et in [-DAY, -0.75 * DAY, -1.0, 0.0, 1.0, 0.4 * DAY, DAY] {
        let rec = if et < 0.0 {
            &EMB_RECORDS[0]
        } else {
            &EMB_RECORDS[1]
        };
        assert_close(spk.state_et(3, 0, et).unwrap(), type2_ref(rec, et), 1e-14);
    }
    // Velocity is the derivative of position (central difference over
    // ±10 s; rounding of the 1e8 km positions limits it to ~1e-9 km/s).
    let et = 0.3 * DAY;
    let (p1, _) = spk.state_et(3, 0, et - 10.0).unwrap();
    let (p2, _) = spk.state_et(3, 0, et + 10.0).unwrap();
    let (_, v) = spk.state_et(3, 0, et).unwrap();
    for i in 0..3 {
        assert!((v[i] - (p2[i] - p1[i]) / 20.0).abs() < 1e-8, "{v:?}");
    }
}

#[test]
fn type3_position_and_velocity() {
    let (_t, spk) = open_kernel("type3", Endian::Big);
    for et in [-DAY, -0.2 * DAY, 0.0, 0.6 * DAY, DAY] {
        assert_close(
            spk.state_et(301, 3, et).unwrap(),
            type3_ref(&MOON_RECORD, et),
            1e-14,
        );
    }
}

#[test]
fn chains_through_common_centres() {
    let (_t, spk) = open_kernel("chain", Endian::Little);
    let et = -0.4 * DAY;
    let emb = type2_ref(&EMB_RECORDS[0], et);
    let moon = type3_ref(&MOON_RECORD, et);
    let earth = type2_ref(&EARTH_RECORD, et);
    // Moon → EMB → SSB.
    assert_close(spk.state_et(301, 0, et).unwrap(), add(moon, emb), 1e-14);
    // Reverse direction.
    assert_close(
        spk.state_et(0, 301, et).unwrap(),
        neg(add(moon, emb)),
        1e-14,
    );
    // Geocentric Moon: common centre is the EMB.
    assert_close(
        spk.state_et(301, 399, et).unwrap(),
        add(moon, neg(earth)),
        1e-14,
    );
    // EMB relative to the Earth.
    assert_close(spk.state_et(3, 399, et).unwrap(), neg(earth), 1e-14);
    // A body relative to itself.
    assert_eq!(spk.state_et(399, 399, et).unwrap(), ([0.0; 3], [0.0; 3]));
    // JD and ET entry points agree.
    let jd = J2000_0 - 0.4;
    let a = spk.state(301, 399, jd).unwrap();
    let b = spk.state_et(301, 399, (jd - J2000_0) * DAY).unwrap();
    assert_close(a, [b.0[0], b.0[1], b.0[2], b.1[0], b.1[1], b.1[2]], 1e-12);
}

#[test]
fn later_segment_takes_precedence() {
    let (_t, spk) = open_kernel("precedence", Endian::Little);
    let (p, v) = spk.state_et(399, 3, 0.1 * DAY).unwrap();
    assert_eq!(p, [1.0, 2.0, 3.0]);
    assert_eq!(v, [0.0; 3]);
    // Outside the override the first Earth segment applies.
    let et = 0.7 * DAY;
    assert_close(
        spk.state_et(399, 3, et).unwrap(),
        type2_ref(&EARTH_RECORD, et),
        1e-14,
    );
}

#[test]
fn coverage_and_lookup_errors() {
    let (_t, spk) = open_kernel("errors", Endian::Little);
    let msg = |r: Result<([f64; 3], [f64; 3])>| match r {
        Err(JyotishError::EphemerisError(m)) => m,
        other => panic!("expected an ephemeris error, got {other:?}"),
    };
    let m = msg(spk.state_et(301, 0, 1.5 * DAY));
    assert!(m.contains("no data for body 301"), "{m}");
    assert!(msg(spk.state_et(301, 0, -1.000_001 * DAY)).contains("no data"));
    // No segment links 1234 to anything.
    assert!(msg(spk.state_et(301, 1234, 0.0)).contains("no common centre"));
    assert!(msg(spk.state_et(5, 0, 0.0)).contains("data type 21"));
    assert!(msg(spk.state_et(4, 0, 0.0)).contains("frame 17"));
    assert!(matches!(
        spk.state_et(301, 0, f64::NAN),
        Err(JyotishError::InvalidParameter(_))
    ));
    assert!(matches!(
        spk.state(301, 0, f64::INFINITY),
        Err(JyotishError::InvalidParameter(_))
    ));
}

#[test]
fn rejects_malformed_files() {
    let good = spk_bytes(Endian::Little, &kernel_segments());
    let open_err = |tag: &str, bytes: &[u8]| {
        let tmp = TempSpk::new(tag, bytes);
        SpkFile::open(&tmp.0).unwrap_err().to_string()
    };

    let mut b = good.clone();
    b[..8].copy_from_slice(b"DAF/PCK ");
    assert!(open_err("bad-id", &b).contains("not an SPK"));

    let mut b = good.clone();
    b[699 + 7] = b'\n'; // an ASCII-mode transfer rewrote the bare "\r"
    assert!(open_err("bad-ftp", &b).contains("FTP"));

    let mut b = good.clone();
    put_i32(&mut b, 12, Endian::Little, 5);
    assert!(open_err("bad-ni", &b).contains("NI = 5"));

    assert!(open_err("truncated", &good[..3 * RECORD_BYTES + 100]).contains("outside the file"));
    assert!(open_err("tiny", &good[..500]).contains("shorter"));

    // Directory N disagrees with the segment length.
    let mut segs = kernel_segments();
    let n = segs[0].words.len();
    segs[0].words[n - 1] = 3.0;
    let b = spk_bytes(Endian::Big, &segs);
    assert!(open_err("bad-dir", &b).contains("record count"));

    // RSIZE too small for type 3, and RSIZE − 2 not a multiple of 6.
    let mut segs = kernel_segments();
    segs[4].data_type = 3;
    assert!(open_err("small-rsize", &spk_bytes(Endian::Little, &segs)).contains("RSIZE/N"));
    segs[4].words = cheb_words(
        -DAY,
        2.0 * DAY,
        &[vec![0.0, DAY, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]],
    );
    assert!(open_err("odd-rsize", &spk_bytes(Endian::Little, &segs)).contains("RSIZE does not"));

    // Summary list pointing at itself through NEXT.
    let mut b = good;
    b[RECORD_BYTES..RECORD_BYTES + 8].copy_from_slice(&2.0_f64.to_le_bytes());
    assert!(open_err("cycle", &b).contains("summary record"));

    // Missing file → I/O error.
    assert!(matches!(
        SpkFile::open("/nonexistent/dir/none.bsp"),
        Err(JyotishError::Io(_))
    ));
}

#[test]
fn record_cache_survives_alternating_segments() {
    let (_t, spk) = open_kernel("cache", Endian::Little);
    // Alternate records of one segment and across segments; every answer
    // must match a fresh evaluation.
    for k in 0..20 {
        let et = if k % 2 == 0 { -0.5 * DAY } else { 0.5 * DAY };
        let rec = if k % 2 == 0 {
            &EMB_RECORDS[0]
        } else {
            &EMB_RECORDS[1]
        };
        assert_close(spk.state_et(3, 0, et).unwrap(), type2_ref(rec, et), 1e-14);
        assert_close(
            spk.state_et(301, 3, et).unwrap(),
            type3_ref(&MOON_RECORD, et),
            1e-14,
        );
    }
}

#[test]
fn spk_file_is_send_and_sync() {
    fn check<T: Send + Sync>() {}
    check::<SpkFile>();
}

#[test]
fn naif_ids_and_barycentre_fallback() {
    assert_eq!(naif_id(Planet::Sun), 10);
    assert_eq!(naif_id(Planet::Mercury), 199);
    assert_eq!(naif_id(Planet::Pluto), 999);
    let segs = vec![
        Seg {
            name: "MERCURY-BARY",
            target: 1,
            center: 0,
            frame: 1,
            data_type: 2,
            start_et: -DAY,
            end_et: DAY,
            words: cheb_words(-DAY, 2.0 * DAY, &[vec![0.0, DAY, 1.0, 2.0, 3.0]]),
        },
        Seg {
            name: "VENUS",
            target: 299,
            center: 2,
            frame: 1,
            data_type: 2,
            start_et: -DAY,
            end_et: DAY,
            words: cheb_words(-DAY, 2.0 * DAY, &[vec![0.0, DAY, 0.0, 0.0, 0.0]]),
        },
    ];
    let tmp = TempSpk::new("ids", &spk_bytes(Endian::Little, &segs));
    let spk = SpkFile::open(&tmp.0).unwrap();
    assert_eq!(spk.planet_id(Planet::Mercury), 1);
    assert_eq!(spk.planet_id(Planet::Venus), 299);
    assert_eq!(spk.planet_id(Planet::Jupiter), 5);
    assert_eq!(spk.planet_id(Planet::Moon), 301);
    assert_eq!(spk.planet_id(Planet::Sun), 10);
}

/// Constant-velocity type 2 record: `p + v (et − mid)` over `[mid ± r]`.
fn linear_record(mid: f64, r: f64, p: [f64; 3], v: [f64; 3]) -> Vec<f64> {
    let mut rec = vec![mid, r];
    for i in 0..3 {
        rec.extend([p[i], v[i] * r]);
    }
    rec
}

#[test]
fn apparent_sun_shows_aberration_only() {
    // Sun fixed at the SSB; Earth at 1 AU on +x moving at 30 km/s along +y.
    // The apparent Sun is the geometric direction (−x, light-time has no
    // effect on a fixed Sun) displaced towards +y by v/c ≈ 20.64″.
    let v = 30.0;
    let span = 10.0 * DAY;
    let segs = vec![
        Seg {
            name: "SUN",
            target: 10,
            center: 0,
            frame: 1,
            data_type: 2,
            start_et: -span,
            end_et: span,
            words: cheb_words(
                -span,
                2.0 * span,
                &[linear_record(0.0, span, [0.0; 3], [0.0; 3])],
            ),
        },
        Seg {
            name: "EMB",
            target: 3,
            center: 0,
            frame: 1,
            data_type: 2,
            start_et: -span,
            end_et: span,
            words: cheb_words(
                -span,
                2.0 * span,
                &[linear_record(0.0, span, [AU_KM, 0.0, 0.0], [0.0, v, 0.0])],
            ),
        },
        Seg {
            name: "EARTH",
            target: 399,
            center: 3,
            frame: 1,
            data_type: 2,
            start_et: -span,
            end_et: span,
            words: cheb_words(
                -span,
                2.0 * span,
                &[linear_record(0.0, span, [0.0; 3], [0.0; 3])],
            ),
        },
    ];
    let tmp = TempSpk::new("apparent", &spk_bytes(Endian::Little, &segs));
    let spk = SpkFile::open(&tmp.0).unwrap();

    let jd = J2000_0;
    let pos = spk.apparent_position(Planet::Sun, jd).unwrap();
    assert_eq!(pos.position_type, PositionType::Apparent);
    assert_eq!(pos.position.planet, Planet::Sun);
    let et = tdb_minus_tt(jd);
    let earth_x = AU_KM;
    let earth_y = v * et;
    let dist = (earth_x * earth_x + earth_y * earth_y).sqrt() / AU_KM;
    assert!((pos.position.distance_au - dist).abs() < 1e-15);

    // Geometric direction in the ecliptic of date (+ nutation, as apparent).
    let (lon0, lat0, _) = to_spherical(mat_vec(
        &icrs_to_mean_ecliptic_matrix(jd),
        [-earth_x, -earth_y, 0.0],
    ));
    let lon0 = normalize_degrees(lon0 + nutation_longitude(jd));
    let a = crate::frames::to_cartesian(pos.position.longitude_deg, pos.position.latitude_deg, 1.0);
    let b = crate::frames::to_cartesian(lon0, lat0, 1.0);
    let sep_arcsec = norm(cross(a, b)).asin().to_degrees() * 3600.0;
    // Lorentz aberration for p ⟂ β: sin θ = β exactly; plus a ~1e-12 rad
    // potential term.
    let expected = (v / C_KM_S).asin().to_degrees() * 3600.0;
    assert!(
        (sep_arcsec - expected).abs() < 1e-6,
        "{sep_arcsec}″ vs {expected}″"
    );
    // Timestamp is civil time of the TT instant.
    assert!((pos.position.timestamp - 946_727_936).abs() <= 1);
}

#[test]
fn sun_deflection_matches_closed_form() {
    // At elongation E, deflection = (2GM/c²/R)·cot(E/2) radians (body far
    // behind the Sun), ≈ 4.07 mas at E = 90°.
    let e = [1.0, 0.0, 0.0]; // Sun → observer
    let p = [0.0, 1.0, 0.0]; // observer → source, 90° from the Sun direction
    let q = p; // source effectively at infinity
    let d = deflect_by_sun(p, q, e, 1.0);
    let defl_mas = norm(sub(d, p)).to_degrees() * 3.6e6;
    let expected = SUN_SCHWARZSCHILD_AU.to_degrees() * 3.6e6; // cot 45° = 1
    assert!(
        (defl_mas - expected).abs() < 1e-9,
        "{defl_mas} vs {expected}"
    );
    assert!((defl_mas - 4.07).abs() < 0.01);
    // Deflection is away from the Sun.
    assert!(d[0] > 0.0);
}

#[test]
fn tdb_minus_tt_amplitude() {
    let max = (0..366)
        .map(|d| tdb_minus_tt(J2000_0 + f64::from(d)).abs())
        .fold(0.0, f64::max);
    assert!((max - 0.001_657).abs() < 2e-5, "{max}");
}
