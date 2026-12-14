//! Single systems run on inputs legacy/core-tests/systems.py made up, for it to hold against the Python ones.
//!     systems <scenario.toml> <histsim folder> <folder>

use std::fs;
use std::path::Path;

use histsim_core::bundle::Bundle;
use histsim_core::climate::Climate;
use histsim_core::hazards::Hazards;
use histsim_core::landchange::LandChange;
use histsim_core::peoples::Conditions;
use histsim_core::scenario::Scenario;
use histsim_core::woods::Woods;
use histsim_core::world::{Shape, World};

type Done = Result<(), Box<dyn std::error::Error>>;

fn run(args: &[String]) -> Done {
    let [scenario, base, folder] = args else { return Err("systems <scenario> <histsim folder> <folder>".into()) };
    let folder = Path::new(folder);
    let mut scenario = Scenario::load(scenario, base)?;
    scenario.hazards.rate = 10.0; // (so that much happens in the years tried)
    let bundle = Bundle::open(&scenario.bundle)?;
    let world = World::new(&bundle)?;
    let seed = scenario.time.seed;
    let read = |name: &str| -> Result<Vec<u8>, std::io::Error> { fs::read(folder.join(format!("{name}.bin"))) };
    let write = |name: &str, v: &[f64]| {
        fs::write(folder.join(format!("{name}.bin")), v.iter().flat_map(|v| v.to_le_bytes()).collect::<Vec<u8>>())
    };

    let climate = Climate::new(&world, &scenario, seed);
    let anomalies: Vec<f64> = (0..=4000).flat_map(|y| { let (t, r) = climate.anomaly(y); [t, r] }).collect();
    write("o_anomalies", &anomalies)?;
    let spells: Vec<f64> =
        climate.spells(4000).iter().flat_map(|s| [s.start as f64, s.end as f64, s.degrees, s.rain]).collect();
    write("o_spells", &spells)?;
    for year in [1, 137, 450, 999, 1730, 2500, 3999] {
        let mut c = Conditions::usual(scenario.species.len(), world.size);
        climate.apply(&world, year, &mut c);
        write(&format!("o_farm_{year}"), &c.farm_factor)?;
        write(&format!("o_wild_{year}"), &c.wild_factor)?;
    }

    // hazards year by year, on a changing world; each year boiled down to sums that tell rows apart
    let everyone: Vec<f64> = read("pop")?.chunks_exact(8).map(|b| f64::from_le_bytes(b.try_into().unwrap())).collect();
    let people: Vec<f64> = (0..world.size).map(|l| everyone.iter().skip(l).step_by(world.size).sum()).collect();
    let mut hazards = Hazards::new(&bundle, &world, &scenario, seed);
    let (mut now, mut shape) = (world.changed(&bundle, &[], &[], None), Shape::default());
    let (mut years, mut events) = (Vec::new(), Vec::new());
    let mark = |v: &[f64]| v.iter().enumerate().map(|(l, v)| (1.0 - v) * ((l % 97) + 1) as f64).sum::<f64>();
    for year in 0..1500 {
        let mut c = Conditions::usual(scenario.species.len(), world.size);
        hazards.apply(&now, Some(&climate), year, &people, &mut c);
        years.extend([mark(&c.death), mark(&c.farm_factor), mark(&c.wild_factor)]);
        let (happened, changed) = hazards.step(Some(&climate), year, &mut shape);
        for e in &happened {
            events.extend([year as f64, e.kind as u8 as f64, e.row as f64, e.killed, e.rows.len() as f64]);
        }
        if changed {
            now = world.changed(&bundle, &[], &[], Some(&shape));
            hazards.reland(&bundle, &now);
        }
        years.extend([shape.sea_m, now.drowned.iter().filter(|&&d| d).count() as f64]);
    }
    write("o_hazard_years", &years)?;
    write("o_hazard_events", &events)?;

    // slow land change over the whole span, gentle and then with spreading deltas and drowning coasts
    let mut land_years = Vec::new();
    for wild in [false, true] {
        scenario.landchange.spread = wild;
        scenario.landchange.drown = wild;
        scenario.landchange.glaciers = true;
        scenario.landchange.deltas = true;
        scenario.landchange.coasts = true;
        let change = LandChange::new(&bundle, &world, &scenario, seed);
        let (mut now, mut shape) = (world.changed(&bundle, &[], &[], None), Shape::default());
        for year in (1..=4000).filter(|&y| change.due(y)) {
            let next = change.advance(&world, Some(&climate), year, &shape, &now.drowned);
            if next != shape {
                shape = next;
                now = world.changed(&bundle, &[], &[], Some(&shape));
            }
            let row = |l: usize| ((l % 97) + 1) as f64;
            land_years.extend([
                shape.ice.len() as f64,
                shape.ice.iter().map(|&l| row(l)).sum(),
                shape.delta.iter().map(|&(l, x)| x * row(l)).sum(),
                shape.coast.iter().map(|&(l, x)| x * row(l)).sum(),
                shape.built.iter().map(|&(l, c)| c as f64 * row(l)).sum(),
                now.drowned.iter().filter(|&&d| d).count() as f64,
            ]);
        }
    }
    write("o_land_years", &land_years)?;

    let mut woods = Woods::new(&bundle, &world, &scenario);
    let pop: Vec<f64> = read("pop")?.chunks_exact(8).map(|b| f64::from_le_bytes(b.try_into().unwrap())).collect();
    let farming: Vec<f32> = read("farming")?.chunks_exact(4).map(|b| f32::from_le_bytes(b.try_into().unwrap())).collect();
    for step in 0..300 {
        woods.step(&world, &pop, &farming);
        if step % 100 == 99 {
            write(&format!("o_cleared_{step}"), &woods.cleared.iter().map(|&v| v as f64).collect::<Vec<_>>())?;
        }
    }
    let mut c = Conditions::usual(scenario.species.len(), world.size);
    c.standing = Some(vec![1.25; scenario.species.len() * world.size]);
    woods.apply(&mut c);
    write("o_standing", &c.standing.unwrap_or_default())?;
    write("o_standing_forage", &c.standing_forage.unwrap_or_default())?;
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Err(message) = run(&args) {
        eprintln!("{message}");
        std::process::exit(1);
    }
}
