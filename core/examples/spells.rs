//! Magic from a state captured by legacy/core-tests/spells.py: a step, then a surge. Prints what came of it.
//!     spells <scenario.toml> <histsim folder> <captured.json>

mod shared;

use histsim_core::bundle::Bundle;
use histsim_core::magic::{Magic, Scar};
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use serde_json::{json, Value};
use shared::{at, floats, int, land, list};

type Done = Result<(), Box<dyn std::error::Error>>;

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("spells <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let world = land(&bundle, &base, &given["land"]);
    let mut magic = Magic::new(&bundle, &base, &scenario);
    let float = |v: &Value| v.as_f64().unwrap_or(0.0);
    let scars: Vec<Scar> = list(&given["scars"])
        .iter()
        .map(|s| Scar { row: at(&s["row"]), radius_km: float(&s["radius_km"]), delta: float(&s["delta"]) })
        .collect();
    magic.restore(&base, &scars);
    magic.strain = floats(&given["strain"]).iter().map(|&v| v as f32).collect();
    let field = magic.base.clone();
    magic.step(&world, int(&given["year"]), &floats(&given["pop"]));
    let (factor, risk) = (magic.species_factor(), magic.risk(&world));
    let after: Vec<f32> = magic.strain.clone();
    let released = magic.surge(&world, at(&given["surge"]), 300.0, -0.2);
    let out = json!({
        "base": field, "strain": after, "factor": factor, "risk": risk, "released": released,
        "strength": magic.strength, "after_surge": magic.strain,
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
