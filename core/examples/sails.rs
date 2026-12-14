//! A year of seafaring from a state captured by legacy/core-tests/sails.py. Prints what came of it.
//!     sails <scenario.toml> <histsim folder> <captured.json>

mod shared;

use histsim_core::bundle::Bundle;
use histsim_core::lanes::Lanes;
use histsim_core::peoples::{People, Peoples};
use histsim_core::scenario::Scenario;
use histsim_core::seafaring::{Landfall, Learned, Seafaring, Shore};
use histsim_core::world::World;
use serde_json::{json, Value};
use shared::{at, floats, int, land, list};

type Done = Result<(), Box<dyn std::error::Error>>;

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("sails <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let world = land(&bundle, &base, &given["land"]);
    let year = int(&given["year"]);
    let base_lanes = Lanes::build(&bundle, &base);
    let changed = !given["land"]["drowned"].as_array().is_none_or(Vec::is_empty)
        || !given["land"]["raised"].as_array().is_none_or(Vec::is_empty)
        || !given["land"]["shape"].is_null();
    let lanes = if changed { base_lanes.changed(&world) } else { base_lanes };

    let mut peoples = Peoples::new(&world, &scenario, scenario.time.seed);
    let pop = floats(&given["pop"]);
    peoples.load(People {
        pop: pop.clone(),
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
    peoples.last_settled = list(&given["settled"])
        .iter()
        .map(|pair| list(&pair[0]).iter().map(at).zip(list(&pair[1]).iter().map(at)).collect())
        .collect();
    let mut comm: Vec<i32> = floats(&given["comm"]).iter().map(|&v| v as i32).collect();

    let mut sea = Seafaring::new(&world, lanes, &scenario, scenario.time.seed);
    let state = &given["state"];
    sea.level = floats(&state["level"]).iter().map(|&v| v as i8).collect();
    sea.since = floats(&state["since"]).iter().map(|&v| v as i32).collect();
    sea.lane_used = floats(&state["lane_used"]).iter().map(|&v| v as i32).collect();
    sea.voyages = int(&state["voyages"]) as u64;
    sea.voyagers = state["voyagers"].as_f64().unwrap_or(0.0);
    sea.log = list(&state["log"])
        .iter()
        .map(|e| Learned {
            year: int(&e["year"]),
            species: at(&e["species"]),
            stage: int(&e["stage"]) as i8,
            row: at(&e["row"]),
            invented: e["how"] == "invented",
            first: e["first"] == true,
        })
        .collect();
    sea.landfalls = list(&state["landfalls"])
        .iter()
        .map(|e| Landfall {
            year: int(&e["year"]),
            species: at(&e["species"]),
            shore: at(&e["shore"]),
            row: at(&e["row"]),
            from_row: at(&e["from_row"]),
            stage: int(&e["stage"]) as i8,
            people: e["people"].as_f64().unwrap_or(0.0),
            first: e["first"] == true,
        })
        .collect();

    let places: Vec<(usize, f64, f64)> =
        list(&given["places"]).iter().map(|p| (at(&p[0]), p[1].as_f64().unwrap_or(0.0), p[2].as_f64().unwrap_or(0.0))).collect();
    let routes: Vec<(usize, usize, f64)> =
        list(&given["routes"]).iter().map(|p| (at(&p[0]), at(&p[1]), p[2].as_f64().unwrap_or(0.0))).collect();
    let cleared: Vec<f32> = floats(&given["cleared"]).iter().map(|&v| v as f32).collect();
    let shore = Shore { places: &places, routes: &routes, cleared: (!cleared.is_empty()).then_some(cleared.as_slice()) };
    sea.step(&world, year, &mut peoples, &mut comm, &shore);

    let l = &sea.lanes;
    let out = json!({
        "harbour": l.harbour, "catch": l.catch.iter().map(|c| c.map_or(-1, |h| h as i64)).collect::<Vec<_>>(),
        "a": l.lanes.iter().map(|x| x.a).collect::<Vec<_>>(), "b": l.lanes.iter().map(|x| x.b).collect::<Vec<_>>(),
        "km": l.lanes.iter().map(|x| x.km).collect::<Vec<_>>(),
        "stage": l.lanes.iter().map(|x| x.stage).collect::<Vec<_>>(), "shore": l.shore,
        "level": sea.level, "since": sea.since, "lane_used": sea.lane_used, "voyages": sea.voyages,
        "voyagers": sea.voyagers,
        "log": sea.log.iter().map(|e| json!({"year": e.year, "species": e.species, "stage": e.stage, "row": e.row,
            "how": if e.invented { "invented" } else { "learned" }, "first": e.first})).collect::<Vec<_>>(),
        "landfalls": sea.landfalls.iter().map(|e| json!({"year": e.year, "species": e.species, "shore": e.shore,
            "row": e.row, "from_row": e.from_row, "stage": e.stage, "people": e.people, "first": e.first}))
            .collect::<Vec<_>>(),
        "pop": peoples.people.pop, "comm": comm,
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
