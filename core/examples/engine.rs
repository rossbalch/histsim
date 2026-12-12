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
    let mut engine = Engine::new(&scenario, &bundle, &base);
    let mut out = Vec::new();
    for year in 1..=years {
        engine.step();
        if year % every == 0 {
            let (people, towns) = engine.totals();
            out.push(serde_json::json!([year, people, towns]));
        }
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
