//! A year of culture from a state captured by legacy/core-tests/culture.py. Prints the state after it.
//!     culture <scenario.toml> <histsim folder> <captured.json>

mod shared;

use histsim_core::bundle::Bundle;
use histsim_core::culture::{Context, Culture, Place, Speech};
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use serde_json::Value;
use shared::{floats, int, land, list};

type Done = Result<(), Box<dyn std::error::Error>>;

fn whole(v: &Value) -> Vec<i64> {
    list(v).iter().map(|x| x.as_i64().unwrap_or(-1)).collect()
}

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("culture <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let world = land(&bundle, &base, &given["land"]);
    let mut culture = Culture::new(&world, &bundle, scenario.time.seed, given["kingdoms"].as_bool().unwrap_or(false));
    culture.load(&given["state"]);
    let year = int(&given["year"]);
    let speech = &given["speech"];
    let (lang_of, parent, died) = (whole(&speech["lang_of"]), whole(&speech["parent"]), whole(&speech["died"]));
    let family: Vec<usize> = whole(&speech["family"]).iter().map(|&x| x as usize).collect();
    let pop = floats(&given["pop"]);
    let farming = floats(&given["farming"]);
    let tech: Vec<u8> = floats(&given["tech"]).iter().map(|&v| v as u8).collect();
    let comm: Vec<i32> = whole(&given["comm"]).iter().map(|&x| x as i32).collect();
    let places: Vec<Place> = list(&given["places"])
        .iter()
        .map(|p| Place { id: int(&p[0]) as usize, row: int(&p[1]) as usize, species: int(&p[2]) as usize,
            size: p[3].as_f64().unwrap_or(0.0), trade: p[4].as_f64().unwrap_or(0.0) })
        .collect();
    let town_rows: Vec<usize> = whole(&given["town_rows"]).iter().map(|&x| x as usize).collect();
    let town_species: Vec<usize> = whole(&given["town_species"]).iter().map(|&x| x as usize).collect();
    let owner = whole(&given["owner"]);
    let trade: Option<Vec<(i32, i32, f64)>> = (!given["trade"].is_null()).then(|| {
        list(&given["trade"]).iter().map(|c| (int(&c[0]) as i32, int(&c[1]) as i32, c[2].as_f64().unwrap_or(0.0))).collect()
    });
    let cx = Context {
        year,
        speech: Speech { lang_of: &lang_of, parent: &parent, died: &died, family: &family },
        rows: world.size,
        pop: &pop,
        farming: &farming,
        tech: &tech,
        comm: &comm,
        places: &places,
        town_rows: &town_rows,
        town_species: &town_species,
        styles: &[],
        owner: &owner,
        realms: list(&given["realms"]),
        rulers: list(&given["rulers"]),
        faiths: list(&given["faiths"]),
        log: list(&given["log"]),
        trade: trade.as_deref(),
    };
    culture.step(&cx);
    println!("{}", serde_json::json!({"state": culture.state()}));
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Err(e) = run(&args) {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
