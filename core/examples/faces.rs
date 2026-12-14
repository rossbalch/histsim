//! Looks from a state captured by legacy/core-tests/faces.py: a founding, then a year, then some people.
//!     faces <scenario.toml> <histsim folder> <captured.json>

mod shared;

use histsim_core::bundle::Bundle;
use histsim_core::looks::Looks;
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use serde_json::{json, Value};
use shared::{at, bools, floats, int, land, list};

type Done = Result<(), Box<dyn std::error::Error>>;

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("faces <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let world = land(&bundle, &base, &given["land"]);

    let groups: Vec<(usize, Vec<usize>)> =
        list(&given["groups"]).iter().map(|g| (at(&g[0]), list(&g[1]).iter().map(at).collect())).collect();
    let mut founded = Looks::new(&world, &scenario, scenario.time.seed);
    founded.found(&groups);

    let mut looks = Looks::new(&world, &scenario, scenario.time.seed);
    looks.avg = floats(&given["avg"]).iter().map(|&v| v as f32).collect();
    looks.known = bools(&given["known"]);
    looks.hue = floats(&given["hue"]).iter().map(|&v| v as f32).collect();
    let settled: Vec<Vec<(usize, usize)>> = list(&given["settled"])
        .iter()
        .map(|pair| list(&pair[0]).iter().map(at).zip(list(&pair[1]).iter().map(at)).collect())
        .collect();
    let farming: Vec<f32> = floats(&given["farming"]).iter().map(|&v| v as f32).collect();
    let below = floats(&given["under"]);
    looks.step(int(&given["year"]), &settled, &floats(&given["pop"]), &farming,
               (!below.is_empty()).then_some(&below[..]));

    let people: Vec<Value> = list(&given["asked"])
        .iter()
        .map(|a| {
            let (s, row, key) = (at(&a[0]), at(&a[1]), int(&a[2]));
            let one = looks.person(s, row, key, &[]);
            let child = looks.person(s, row, key + 1, &[one, looks.of(s, row)]);
            let hue = looks.hue_of(s, row, key).map(|(h, v)| json!([histsim_core::looks::HUES[h], v]));
            json!({"one": one, "child": child, "hue": hue})
        })
        .collect();
    for a in list(&given["asked"]) {
        looks.moved(at(&a[0]), at(&a[1]), (at(&a[1]) + 11) % world.size, 0.3);
    }
    let out = json!({
        "founded_avg": founded.avg, "founded_known": founded.known, "founded_hue": founded.hue,
        "avg": looks.avg, "known": looks.known, "hue": looks.hue, "people": people,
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
