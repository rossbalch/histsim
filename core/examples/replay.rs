//! Runs single years of the population system from what legacy/core-tests/replay.py captured out of a Python history, and
//! writes what Rust makes of them.
//!     replay <scenario.toml> <histsim folder> <capture folder> <threads>
//! The capture folder holds one folder per year, named by the year. Arrays are raw little-endian numbers.

use std::fs;
use std::path::Path;
use std::time::Instant;

use histsim_core::bundle::Bundle;
use histsim_core::peoples::{Conditions, Hearth, People, Peoples};
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use serde_json::{json, Value};

type Done = Result<(), Box<dyn std::error::Error>>;

macro_rules! numbers {
    ($read:ident, $write:ident, $t:ty) => {
        fn $read(folder: &Path, name: &str) -> Option<Vec<$t>> {
            let bytes = fs::read(folder.join(format!("{name}.bin"))).ok()?;
            Some(bytes.chunks_exact(size_of::<$t>()).map(|c| <$t>::from_le_bytes(c.try_into().unwrap())).collect())
        }
        #[allow(dead_code)]
        fn $write(folder: &Path, name: &str, values: &[$t]) -> std::io::Result<()> {
            let bytes: Vec<u8> = values.iter().flat_map(|v| v.to_le_bytes()).collect();
            fs::write(folder.join(format!("{name}.bin")), bytes)
        }
    };
}
numbers!(read_f64, write_f64, f64);
numbers!(read_f32, write_f32, f32);
numbers!(read_i32, write_i32, i32);
numbers!(read_u8, write_u8, u8);
numbers!(read_i8, write_i8, i8);

/// What the land fixes, and how the founding goes.
fn land(world: &World, peoples: &mut Peoples, out: &Path) -> Done {
    fs::create_dir_all(out)?;
    let l = &peoples.land;
    for (name, values) in [("hab", &l.hab), ("forage", &l.forage_land), ("best", &l.best), ("hearth_land", &l.hearth_land),
                           ("move_e", &l.move_e), ("contact_e", &l.contact_e), ("z", &l.z), ("fragile", &l.fragile)] {
        write_f64(out, name, values)?;
    }
    write_f64(out, "hearth", &[l.hearth_area, l.hearth_scarce])?;
    let groups: Vec<Value> = peoples
        .found(world)
        .into_iter()
        .map(|(s, rows)| {
            let people: f64 = rows.iter().map(|&r| peoples.people.pop[s * world.size + r]).sum();
            json!([s, rows.len(), people])
        })
        .collect();
    fs::write(out.join("founded.json"), json!(groups).to_string())?;
    Ok(())
}

fn year(world: &World, peoples: &mut Peoples, folder: &Path) -> Done {
    let meta: Value = serde_json::from_str(&fs::read_to_string(folder.join("meta.json"))?)?;
    let year = meta["year"].as_i64().ok_or("no year")?;
    let hearths = meta["hearths"].as_array().ok_or("no hearths")?;
    let hearths = hearths
        .iter()
        .map(|h| Hearth {
            year: h[0].as_i64().unwrap_or(0),
            row: h[1].as_u64().unwrap_or(0) as usize,
            species: h[2].as_u64().unwrap_or(0) as usize,
        })
        .collect();
    let need = |v: Option<Vec<f64>>, name: &str| v.ok_or(format!("{name} is missing"));
    peoples.load(People {
        pop: need(read_f64(folder, "pop"), "pop")?,
        farming: read_f32(folder, "farming").ok_or("farming is missing")?,
        tech: read_u8(folder, "tech").ok_or("tech is missing")?,
        farmed_since: read_i32(folder, "farmed_since").ok_or("farmed_since is missing")?,
        soil: need(read_f64(folder, "soil"), "soil")?,
        hearths,
        year: year - 1,
    });
    peoples.set_under(read_f64(folder, "under"));
    let mut comm = read_i32(folder, "comm").ok_or("comm is missing")?;
    let level = read_i8(folder, "level");
    let conditions = match read_f64(folder, "c_farm_factor") {
        None => None,
        Some(farm_factor) => Some(Conditions {
            farm_factor,
            wild_factor: need(read_f64(folder, "c_wild_factor"), "wild_factor")?,
            species_factor: need(read_f64(folder, "c_species_factor"), "species_factor")?,
            death: need(read_f64(folder, "c_death"), "death")?,
            standing: read_f64(folder, "c_standing"),
            species_death: read_f64(folder, "c_species_death"),
            standing_forage: read_f64(folder, "c_standing_forage"),
        }),
    };
    if year % 5 != 0 {
        peoples.prepare(year); // (a running history has it from the last year of five, as Python's has here)
    }
    let began = Instant::now();
    peoples.step(world, year, &mut comm, conditions.as_ref(), level.as_deref());
    let seconds = began.elapsed().as_secs_f64();

    let p = &peoples.people;
    write_f64(folder, "o_pop", &p.pop)?;
    write_f32(folder, "o_farming", &p.farming)?;
    write_u8(folder, "o_tech", &p.tech)?;
    write_i32(folder, "o_farmed_since", &p.farmed_since)?;
    write_f64(folder, "o_soil", &p.soil)?;
    write_i32(folder, "o_comm", &comm)?;
    write_f64(folder, "o_killed", &peoples.last_killed)?;
    write_f64(folder, "o_starved", &peoples.last_starved)?;
    write_f64(folder, "o_unborn", &peoples.last_unborn)?;
    write_f64(folder, "o_capacity", &peoples.capacity(None))?;
    let settled: Vec<i32> = peoples
        .last_settled
        .iter()
        .enumerate()
        .flat_map(|(s, rows)| rows.iter().flat_map(move |&(row, from)| [s as i32, row as i32, from as i32]))
        .collect();
    write_i32(folder, "o_settled", &settled)?;
    let found = p.hearths.iter().map(|h| json!([h.year, h.row, h.species]));
    let hearths: Vec<Value> = found.collect();
    for party in meta["parties"].as_array().ok_or("no parties")? {
        let at = |k: usize| party[k].as_u64().unwrap_or(0) as usize;
        peoples.move_party(at(0), at(1), at(2), party[3].as_f64().unwrap_or(0.0));
    }
    write_f64(folder, "o_party_pop", &peoples.people.pop)?;
    write_f32(folder, "o_party_farming", &peoples.people.farming)?;
    write_u8(folder, "o_party_tech", &peoples.people.tech)?;
    fs::write(folder.join("o_meta.json"), json!({"hearths": hearths, "seconds": seconds}).to_string())?;
    Ok(())
}

fn run(args: &[String]) -> Done {
    let [scenario, base, capture, threads] = args else {
        return Err("replay <scenario> <histsim folder> <capture folder> <threads>".into());
    };
    let scenario = Scenario::load(scenario, base)?;
    let world = World::new(&Bundle::open(&scenario.bundle)?)?;
    let mut peoples = Peoples::new(&world, &scenario, scenario.time.seed);
    peoples.set_threads(threads.parse()?);
    let capture = Path::new(capture);
    land(&world, &mut peoples, &capture.join("land"))?;
    let mut years: Vec<i64> =
        fs::read_dir(capture)?.filter_map(|d| d.ok()?.file_name().to_str()?.parse().ok()).collect();
    years.sort_unstable();
    for y in years {
        year(&world, &mut peoples, &capture.join(y.to_string()))?;
    }
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Err(message) = run(&args) {
        eprintln!("{message}");
        std::process::exit(1);
    }
}
