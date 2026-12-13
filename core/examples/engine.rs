//! A whole history in Rust: totals every so many years.
//!     engine <scenario.toml> <histsim folder> <years> <every>

use histsim_core::bundle::Bundle;
use histsim_core::engine::Engine;
use histsim_core::scenario::Scenario;
use histsim_core::world::World;

fn run(args: &[String]) -> Result<(), Box<dyn std::error::Error>> {
    let [scenario, folder, years, every] = args else { return Err("engine <scenario> <folder> <years> <every>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let (years, every): (i64, i64) = (years.parse()?, every.parse()?);
    let started = std::time::Instant::now();
    let data = std::path::Path::new(folder).join("histsim/sim/foundations.json");
    let library = histsim_core::foundations::Library::new(serde_json::from_str(&std::fs::read_to_string(data)?)?)?;
    let mut engine = Engine::new(&scenario, &bundle, &base, &library)?;
    let mut out = Vec::new();
    for year in 1..=years {
        engine.step();
        if year % every == 0 {
            let (people, towns) = engine.totals();
            let (made, standing, rulers, annals) = engine.realm_counts();
            out.push(serde_json::json!([year, people, towns, made, standing, rulers, annals]));
        }
    }
    if let Ok(path) = std::env::var("HISTSIM_SAVE") {
        // write a save, play it again from it, and say whether the two histories came out the same
        let text = std::fs::read_to_string(&scenario.path)?;
        let saved = histsim_core::save::save(&engine, &text);
        std::fs::write(&path, serde_json::to_string(&saved)?)?;
        let (orders, year, digest) = histsim_core::save::read(&saved, i64::MAX)?;
        let mut again = Engine::new(&scenario, &bundle, &base, &library)?;
        histsim_core::save::replay(&mut again, orders, year, &digest)?;
        eprintln!("saved and replayed to year {year}: the same ({digest})");
    }
    println!("{}", serde_json::json!({"totals": out, "seconds": started.elapsed().as_secs_f64()}));
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Err(e) = run(&args) {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
