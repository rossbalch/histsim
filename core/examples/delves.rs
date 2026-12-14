//! A mining update from a state captured by legacy/core-tests/delves.py. Prints what came of it.
//!     delves <scenario.toml> <histsim folder> <captured.json>

mod shared;

use histsim_core::bundle::Bundle;
use histsim_core::mining::{Entry, Hold, Mining};
use histsim_core::peoples::{Conditions, People, Peoples};
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use serde_json::{json, Value};
use shared::{at, bools, floats, int, land, list};

type Done = Result<(), Box<dyn std::error::Error>>;

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("delves <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let world = land(&bundle, &base, &given["land"]);
    let year = int(&given["year"]);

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
    if !given["under"].is_null() {
        peoples.set_under(Some(floats(&given["under"])));
    }
    let mut mining = Mining::new(&bundle, &world, &scenario, scenario.time.seed);
    mining.magical |= given["magical"] == true;
    let state = &given["state"];
    mining.knows = bools(&state["knows"]);
    mining.under = floats(&state["under"]);
    mining.extra = floats(&state["extra"]);
    mining.left = floats(&state["left"]);
    mining.output = floats(&state["output"]);
    mining.open = bools(&state["open"]);
    mining.shunned = floats(&state["shunned"]).iter().map(|&v| v as i32).collect();
    mining.holds = list(&state["holds"])
        .iter()
        .map(|h| Hold {
            species: at(&h["species"]),
            row: at(&h["row"]),
            name: h["name"].as_str().unwrap_or("").to_string(),
            founded: int(&h["founded"]),
            ended: h["ended"].as_i64(),
            why: h["why"].as_str().map(str::to_string),
            spent: h["spent"] == true,
            most: int(&h["most"]),
        })
        .collect();
    mining.log = list(&state["log"])
        .iter()
        .map(|e| Entry {
            year: int(&e["year"]),
            kind: e["kind"].as_str().unwrap_or("").to_string(),
            species: at(&e["species"]),
            row: at(&e["row"]),
            text: e["text"].as_str().unwrap_or("").to_string(),
            hold: e["hold"].as_u64().map(|v| v as usize),
            dead: int(&e["dead"]),
            first: false,
        })
        .collect();

    // the strength of magic is turned up in the second trial, so that things wake
    let strength = floats(&given["strength"]);
    let strength = (!strength.is_empty()).then_some(strength.as_slice());
    mining.step(&world, year, &mut peoples, strength, &|_, _| None);

    let mut cond = Conditions {
        farm_factor: floats(&given["farm_factor"]),
        wild_factor: floats(&given["wild_factor"]),
        ..Conditions::usual(scenario.species.len(), world.size)
    };
    mining.shelter(&mut cond);
    let defence: Vec<f64> =
        (0..world.size).filter(|l| l % 37 == 0).map(|l| mining.defence(l, &peoples.people.pop)).collect();

    let out = json!({
        "knows": mining.knows, "under": mining.under, "extra": mining.extra, "left": mining.left,
        "output": mining.output, "open": mining.open, "shunned": mining.shunned,
        "holds": mining.holds.iter().enumerate().map(|(i, h)| json!({"id": i, "species": h.species, "row": h.row,
            "name": h.name, "founded": h.founded, "ended": h.ended, "why": h.why, "spent": h.spent, "most": h.most}))
            .collect::<Vec<_>>(),
        "log": mining.log.iter().map(|e| json!({"year": e.year, "kind": e.kind, "species": e.species, "row": e.row,
            "text": e.text, "hold": e.hold, "dead": e.dead})).collect::<Vec<_>>(),
        "pop": peoples.people.pop, "forage_k": peoples.forage_k, "sheltered": cond.species_factor,
        "defence": defence, "tunnels": mining.tunnels(&world),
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
