//! Single systems run on inputs core/tests/systems.py made up, for it to hold against the Python ones.
//!     systems <scenario.toml> <histsim folder> <folder>

use std::fs;
use std::path::Path;

use histsim_core::bundle::Bundle;
use histsim_core::climate::Climate;
use histsim_core::peoples::Conditions;
use histsim_core::scenario::Scenario;
use histsim_core::woods::Woods;
use histsim_core::world::World;

type Done = Result<(), Box<dyn std::error::Error>>;

fn run(args: &[String]) -> Done {
    let [scenario, base, folder] = args else { return Err("systems <scenario> <histsim folder> <folder>".into()) };
    let folder = Path::new(folder);
    let scenario = Scenario::load(scenario, base)?;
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
