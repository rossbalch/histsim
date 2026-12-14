//! A faiths turn from a state captured by legacy/core-tests/creeds.py.
//!     creeds <scenario.toml> <histsim folder> <captured.json>

mod shared;

use std::collections::BTreeMap;

use histsim_core::annals::Annals;
use histsim_core::bundle::Bundle;
use histsim_core::faiths::{Faith, Faiths, Hardship, Turn};
use histsim_core::names::Plain;
use histsim_core::scenario::Scenario;
use histsim_core::settlements::Town;
use histsim_core::trade::Route;
use histsim_core::world::World;
use serde_json::{json, Value};
use shared::{at, floats, int, land, list};

type Done = Result<(), Box<dyn std::error::Error>>;

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("creeds <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let world = land(&bundle, &base, &given["land"]);
    let year = int(&given["year"]);
    let float = |v: &Value| v.as_f64().unwrap_or(0.0);
    let text = |v: &Value| v.as_str().unwrap_or("").to_string();
    let maybe = |v: &Value| v.as_i64().map(|x| x as usize);

    let towns: Vec<Town> = list(&given["towns"])
        .iter()
        .map(|t| Town { row: at(&t[0]), species: int(&t[1]) as _, size: float(&t[2]), abandoned: int(&t[3]) as _,
                        ..Town::default() })
        .collect();
    let routes: Vec<Route> = list(&given["routes"])
        .iter()
        .map(|r| Route { a: at(&r[0]), b: at(&r[1]), flow: float(&r[2]), ..Route::default() })
        .collect();
    let owner: Vec<i64> = list(&given["owner"]).iter().map(int).collect();
    let realms: Vec<(i64, Option<f64>)> = list(&given["realms"]).iter().map(|r| (int(&r[0]), r[1].as_f64())).collect();
    let hard: BTreeMap<usize, Hardship> = list(&given["hard"])
        .iter()
        .map(|h| (at(&h[0]), Hardship { year: int(&h[1]), annal: maybe(&h[2]), event: maybe(&h[5]), kind: text(&h[3]),
                                        share: float(&h[4]) }))
        .collect();
    let magic = given["magic"].as_array().map(|_| floats(&given["magic"]));
    let turn = Turn { every: int(&given["every"]), rate: float(&given["rate"]), towns: &towns, routes: &routes,
                      owner: &owner, realms: &realms, hard: &hard, magic: magic.as_deref() };

    let mut faiths = Faiths::new(scenario.time.seed, true);
    faiths.faiths = list(&given["faith"])
        .iter()
        .map(|f| Faith {
            name: text(&f["name"]),
            worships: text(&f["worships"]),
            founded: int(&f["founded"]),
            origin: at(&f["origin"]),
            row: at(&f["row"]),
            species: at(&f["species"]),
            parent: maybe(&f["parent"]),
            zeal: float(&f["zeal"]),
            ended: f["ended"].as_i64(),
            towns: at(&f["towns"]),
            peak: at(&f["peak"]),
            ..Faith::default()
        })
        .collect();
    faiths.held = list(&given["held"]).iter().map(|v| int(v) as i32).collect();
    faiths.since = list(&given["since"]).iter().map(|v| int(v) as i32).collect();
    let mut annals = Annals::default();
    for _ in 0..int(&given["annals"]) {
        annals.add(Default::default());
    }
    let written = annals.log.len();
    faiths.turn(&world, year, &turn, &Plain, &mut annals);

    let out = json!({
        "held": faiths.held,
        "since": faiths.since,
        "faith": faiths.faiths.iter().map(|f| json!({"worships": f.worships, "founded": f.founded, "origin": f.origin,
            "row": f.row, "species": f.species, "parent": f.parent, "zeal": f.zeal, "ended": f.ended, "towns": f.towns,
            "peak": f.peak})).collect::<Vec<_>>(),
        "annals": annals.log[written..].iter().map(|r| json!({"id": r.id, "kind": r.kind, "realms": r.realms,
            "faiths": r.faiths, "settlements": r.settlements, "causes": r.causes, "events": r.events, "why": r.why}))
            .collect::<Vec<_>>(),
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
