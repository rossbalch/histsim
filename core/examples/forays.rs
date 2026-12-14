//! A year of raiding from a state captured by legacy/core-tests/forays.py: `step`, then `apply` for the next year.
//!     forays <scenario.toml> <histsim folder> <captured.json>

mod shared;

use histsim_core::bundle::Bundle;
use histsim_core::peoples::{Conditions, People, Peoples};
use histsim_core::raids::{Burning, Raids};
use histsim_core::scenario::Scenario;
use histsim_core::settlements::Town;
use histsim_core::woods::Woods;
use histsim_core::world::World;
use serde_json::{json, Map, Value};
use shared::{at, floats, int, land, list};

type Done = Result<(), Box<dyn std::error::Error>>;

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("forays <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let world = land(&bundle, &base, &given["land"]);
    let year = int(&given["year"]);
    let float = |v: &Value| v.as_f64().unwrap_or(0.0);

    let mut peoples = Peoples::new(&world, &scenario, scenario.time.seed);
    peoples.load(People {
        pop: floats(&given["pop"]),
        farming: floats(&given["farming"]).iter().map(|&v| v as f32).collect(),
        tech: floats(&given["tech"]).iter().map(|&v| v as u8).collect(),
        farmed_since: floats(&given["farmed_since"]).iter().map(|&v| v as i32).collect(),
        soil: floats(&given["soil"]),
        hearths: Vec::new(),
        year,
    });
    peoples.last_starved = floats(&given["starved"]);
    let comm: Vec<i32> = floats(&given["comm"]).iter().map(|&v| v as i32).collect();
    let mut woods = Woods::new(&bundle, &world, &scenario);
    woods.cleared = floats(&given["cleared"]).iter().map(|&v| v as f32).collect();
    let towns: Vec<Town> = list(&given["towns"])
        .iter()
        .map(|t| Town { row: at(&t[0]), abandoned: int(&t[1]) as _, ..Town::default() })
        .collect();
    let territory: Option<Vec<Option<usize>>> = given["territory"]
        .as_array()
        .map(|l| l.iter().map(|v| v.as_i64().filter(|&i| i >= 0).map(|i| i as usize)).collect());
    let owner: Option<Vec<i64>> = given["owner"].as_array().map(|l| l.iter().map(int).collect());

    let mut raids = Raids::new(&world, &scenario, scenario.time.seed);
    raids.rate = float(&given["rate"]);
    let s = &given["state"];
    raids.hunger = floats(&s["hunger"]).iter().map(|&v| v as f32).collect();
    raids.raids = list(&s["raids"])
        .iter()
        .map(|r| Burning {
            year: int(&r["year"]),
            rows: list(&r["rows"]).iter().map(at).collect(),
            species: at(&r["species"]),
            dead: float(&r["dead"]),
            camps: list(&r["camps"]).iter().map(at).collect(),
            lost: float(&r["lost"]),
        })
        .collect();
    let years = |v: &Value| v.as_object().into_iter().flatten().map(|(k, v)| (k.parse().unwrap_or(0), int(v))).collect::<Vec<(i64, i64)>>();
    raids.towns = years(&s["towns"]).into_iter().map(|(k, v)| (k as usize, v)).collect();
    raids.bands = years(&s["bands"]).into_iter().map(|(k, v)| (k as i32, v)).collect();
    raids.begun = s["begun"]
        .as_object()
        .into_iter()
        .flatten()
        .filter_map(|(k, _)| k.split_once(':').map(|(a, b)| (a.parse().unwrap_or(0), b.parse().unwrap_or(0))))
        .collect();

    let struck = raids.step(&world, year, &towns, territory.as_deref(), owner.as_deref(), &peoples, &woods, &comm);
    let mut cond = Conditions::usual(scenario.species.len(), world.size);
    raids.apply(year + 1, &mut cond);

    let map = |v: Vec<(String, i64)>| v.into_iter().map(|(k, v)| (k, json!(v))).collect::<Map<String, Value>>();
    let mut begun: Vec<String> = raids.begun.iter().map(|(r, s)| format!("{r}:{s}")).collect();
    begun.sort();
    let out = json!({
        "hunger": raids.hunger,
        "raids": raids.raids.iter().map(|r| json!({"year": r.year, "rows": r.rows, "species": r.species, "dead": r.dead,
            "camps": r.camps, "lost": r.lost})).collect::<Vec<_>>(),
        "towns": map(raids.towns.iter().map(|(k, &v)| (k.to_string(), v)).collect()),
        "bands": map(raids.bands.iter().map(|(k, &v)| (k.to_string(), v)).collect()),
        "begun": begun,
        "struck": struck.iter().map(|x| json!({"species": x.species, "town": x.town, "realm": x.realm,
            "motive": x.motive, "dead": x.dead, "first": x.first})).collect::<Vec<_>>(),
        "farm_factor": cond.farm_factor,
        "species_death": cond.species_death.unwrap_or_default(),
    });
    println!("{out}");
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Err(message) = run(&args) {
        eprintln!("{message}");
        std::process::exit(1);
    }
}
