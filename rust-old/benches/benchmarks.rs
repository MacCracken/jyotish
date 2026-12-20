use std::hint::black_box;

use criterion::{Criterion, criterion_group, criterion_main};
use jyotish::{Planet, apparent, calendar, moon, nutation, planetary, sun};

/// J2000.0 — the common benchmark epoch.
const JD: f64 = 2_451_545.0;

// Every input is routed through `black_box` so the optimizer cannot
// constant-fold pure functions (earlier runs reported sub-nanosecond
// timings for `jdn_to_gregorian`, `gmst_degrees` and `unix_to_jd`, which
// were measuring nothing).

fn bench_planet_display(c: &mut Criterion) {
    c.bench_function("planet_display", |b| {
        b.iter(|| black_box(Planet::Jupiter).to_string())
    });
}

fn bench_planet_serde(c: &mut Criterion) {
    let planet = Planet::Mars;
    c.bench_function("planet_serialize", |b| {
        b.iter(|| serde_json::to_string(black_box(&planet)).unwrap())
    });
    let json = serde_json::to_string(&planet).unwrap();
    c.bench_function("planet_deserialize", |b| {
        b.iter(|| serde_json::from_str::<Planet>(black_box(&json)).unwrap())
    });
}

fn bench_calendar(c: &mut Criterion) {
    c.bench_function("gregorian_to_jdn", |b| {
        b.iter(|| calendar::gregorian_to_jdn(black_box(2024), black_box(3), black_box(25)).unwrap())
    });
    c.bench_function("jdn_to_gregorian", |b| {
        b.iter(|| calendar::jdn_to_gregorian(black_box(2_460_394)))
    });
    c.bench_function("gregorian_to_jd", |b| {
        b.iter(|| {
            calendar::gregorian_to_jd(
                black_box(2024),
                black_box(3),
                black_box(25),
                black_box(14),
                black_box(30),
                black_box(0.0),
            )
            .unwrap()
        })
    });
    c.bench_function("gmst_degrees", |b| {
        b.iter(|| calendar::gmst_degrees(black_box(2_460_394.5)))
    });
    c.bench_function("unix_to_jd", |b| {
        b.iter(|| calendar::unix_to_jd(black_box(1_711_324_800)))
    });
    c.bench_function("delta_t", |b| {
        b.iter(|| jyotish::delta_t::delta_t(black_box(2024.5)))
    });
}

fn bench_sun(c: &mut Criterion) {
    c.bench_function("solar_longitude", |b| {
        b.iter(|| sun::solar_longitude(black_box(JD)))
    });
    c.bench_function("solar_position", |b| {
        b.iter(|| sun::solar_position(black_box(JD)))
    });
}

fn bench_moon(c: &mut Criterion) {
    c.bench_function("lunar_longitude", |b| {
        b.iter(|| moon::lunar_longitude(black_box(JD)))
    });
    c.bench_function("lunar_position", |b| {
        b.iter(|| moon::lunar_position(black_box(JD)))
    });
    c.bench_function("elp2000_coordinates", |b| {
        b.iter(|| jyotish::elp2000::lunar_coordinates(black_box(JD)))
    });
}

fn bench_planetary(c: &mut Criterion) {
    c.bench_function("mars_position", |b| {
        b.iter(|| planetary::compute_position(black_box(Planet::Mars), black_box(JD)).unwrap())
    });
    c.bench_function("all_planet_positions", |b| {
        b.iter(|| planetary::compute_all_positions(black_box(JD)).unwrap())
    });
}

fn bench_nutation(c: &mut Criterion) {
    c.bench_function("nutation_components", |b| {
        b.iter(|| nutation::nutation_components(black_box(JD)))
    });
    c.bench_function("true_obliquity", |b| {
        b.iter(|| nutation::true_obliquity(black_box(JD)))
    });
    c.bench_function("nutation_components_2006a", |b| {
        b.iter(|| nutation::nutation_components_2006a(black_box(JD)))
    });
}

fn bench_vsop87(c: &mut Criterion) {
    c.bench_function("vsop87_earth", |b| {
        b.iter(|| jyotish::vsop87::earth_heliocentric(black_box(JD)))
    });
    c.bench_function("top2013_saturn", |b| {
        b.iter(|| {
            jyotish::top2013::planet_heliocentric(black_box(Planet::Saturn), black_box(JD)).unwrap()
        })
    });
    c.bench_function("vsop87_jupiter", |b| {
        b.iter(|| {
            jyotish::vsop87::planet_heliocentric(black_box(Planet::Jupiter), black_box(JD)).unwrap()
        })
    });
}

fn bench_apparent(c: &mut Criterion) {
    c.bench_function("apparent_mars", |b| {
        b.iter(|| apparent::apparent_position(black_box(Planet::Mars), black_box(JD)).unwrap())
    });
    c.bench_function("apparent_sun", |b| {
        b.iter(|| apparent::apparent_sun(black_box(JD)))
    });
    c.bench_function("apparent_moon", |b| {
        b.iter(|| apparent::apparent_moon(black_box(JD)))
    });
}

fn bench_aberration(c: &mut Criterion) {
    c.bench_function("apply_aberration", |b| {
        b.iter(|| {
            jyotish::aberration::apply_aberration(
                black_box(45.0),
                black_box(1.5),
                black_box(280.0),
                black_box(23.44),
            )
        })
    });
    c.bench_function("light_time_correction", |b| {
        b.iter(|| {
            jyotish::aberration::light_time_correction(
                black_box(JD),
                |jd_lt| {
                    let pos = planetary::compute_position(Planet::Mars, jd_lt).unwrap();
                    (pos.longitude_deg, pos.latitude_deg, pos.distance_au)
                },
                jyotish::vsop87::earth_heliocentric,
            )
        })
    });
}

fn bench_houses(c: &mut Criterion) {
    use jyotish::house::{HouseSystem, compute_houses};
    c.bench_function("placidus_houses", |b| {
        b.iter(|| {
            compute_houses(
                black_box(HouseSystem::Placidus),
                black_box(JD),
                black_box(51.5),
                black_box(-0.1),
            )
        })
    });
    c.bench_function("whole_sign_houses", |b| {
        b.iter(|| {
            compute_houses(
                black_box(HouseSystem::WholeSign),
                black_box(JD),
                black_box(51.5),
                black_box(-0.1),
            )
        })
    });
}

fn bench_riseset(c: &mut Criterion) {
    c.bench_function("sun_rise_set", |b| {
        b.iter(|| {
            jyotish::riseset::rise_set_transit(
                black_box(Planet::Sun),
                black_box(2000),
                black_box(1),
                black_box(1),
                black_box(51.5),
                black_box(-0.1),
            )
        })
    });
}

fn bench_events(c: &mut Criterion) {
    use jyotish::event::{Season, next_season};
    c.bench_function("next_vernal_equinox", |b| {
        b.iter(|| next_season(black_box(Season::VernalEquinox), black_box(JD)))
    });
}

fn bench_phase(c: &mut Criterion) {
    use jyotish::phase::{LunarPhase, next_phase, phase_angle};
    c.bench_function("lunar_phase_angle", |b| {
        b.iter(|| phase_angle(black_box(JD)))
    });
    c.bench_function("next_full_moon", |b| {
        b.iter(|| next_phase(black_box(LunarPhase::FullMoon), black_box(JD)).unwrap())
    });
}

fn bench_eclipse(c: &mut Criterion) {
    use jyotish::eclipse::{next_lunar_eclipse, next_solar_eclipse};
    c.bench_function("next_solar_eclipse", |b| {
        b.iter(|| next_solar_eclipse(black_box(JD)).unwrap())
    });
    c.bench_function("next_lunar_eclipse", |b| {
        b.iter(|| next_lunar_eclipse(black_box(JD)).unwrap())
    });
}

fn bench_phenomena(c: &mut Criterion) {
    use jyotish::phenomena::{elongation_from_sun, next_greatest_elongation, next_opposition};
    c.bench_function("elongation_from_sun", |b| {
        b.iter(|| elongation_from_sun(black_box(Planet::Venus), black_box(JD)).unwrap())
    });
    c.bench_function("next_greatest_elongation_mercury", |b| {
        b.iter(|| next_greatest_elongation(black_box(Planet::Mercury), black_box(JD)).unwrap())
    });
    c.bench_function("next_opposition_mars", |b| {
        b.iter(|| next_opposition(black_box(Planet::Mars), black_box(JD)).unwrap())
    });
}

fn bench_refraction(c: &mut Criterion) {
    use jyotish::refraction::{
        refraction_bennett, refraction_saemundsson, refraction_with_conditions,
    };
    c.bench_function("refraction_bennett", |b| {
        b.iter(|| refraction_bennett(black_box(10.0)))
    });
    c.bench_function("refraction_saemundsson", |b| {
        b.iter(|| refraction_saemundsson(black_box(10.0)))
    });
    c.bench_function("refraction_with_conditions", |b| {
        b.iter(|| refraction_with_conditions(black_box(10.0), black_box(990.0), black_box(5.0)))
    });
}

fn bench_star(c: &mut Criterion) {
    use jyotish::star::{brightest_stars, find_star};
    c.bench_function("find_star", |b| b.iter(|| find_star(black_box("Vega"))));
    c.bench_function("brightest_stars_10", |b| {
        b.iter(|| brightest_stars(black_box(10)))
    });
    let sirius = find_star("Sirius").unwrap();
    c.bench_function("star_position_at", |b| {
        b.iter(|| black_box(sirius).position_at(black_box(2_460_000.5)))
    });
}

fn bench_frames(c: &mut Criterion) {
    c.bench_function("icrs_to_mean_ecliptic_matrix", |b| {
        b.iter(|| jyotish::frames::icrs_to_mean_ecliptic_matrix(black_box(JD)))
    });
}

fn bench_astrology(c: &mut Criterion) {
    c.bench_function("sidereal_sign", |b| {
        b.iter(|| jyotish::zodiac::sidereal_sign(black_box(123.456), black_box(JD)))
    });
    c.bench_function("find_all_aspects", |b| {
        b.iter(|| jyotish::aspect::find_all_aspects(black_box(10.0), black_box(129.0)))
    });
}

fn bench_transit(c: &mut Criterion) {
    use jyotish::transit::{daily_motion, next_ingress};
    c.bench_function("daily_motion_mars", |b| {
        b.iter(|| daily_motion(black_box(Planet::Mars), black_box(JD)).unwrap())
    });
    c.bench_function("next_ingress_mars", |b| {
        b.iter(|| next_ingress(black_box(Planet::Mars), black_box(JD)).unwrap())
    });
}

criterion_group!(
    benches,
    bench_planet_display,
    bench_planet_serde,
    bench_calendar,
    bench_sun,
    bench_moon,
    bench_planetary,
    bench_nutation,
    bench_vsop87,
    bench_apparent,
    bench_aberration,
    bench_houses,
    bench_riseset,
    bench_events,
    bench_phase,
    bench_eclipse,
    bench_phenomena,
    bench_refraction,
    bench_star,
    bench_astrology,
    bench_transit,
    bench_frames,
);
criterion_main!(benches);
