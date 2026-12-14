//! A rebuild of the trade routes from a state captured by legacy/core-tests/routes.py. Prints what came of it.
//!     routes <scenario.toml> <histsim folder> <captured.json>

use histsim_core::bundle::Bundle;
use histsim_core::scenario::Scenario;
use histsim_core::settlements::{Settlements, Town};
use histsim_core::trade::{Aid, Trade};
use histsim_core::world::{Shape, World};
use serde_json::{json, Value};

type Done = Result<(), Box<dyn std::error::Error>>;

fn list(v: &Value) -> &[Value] {
    v.as_array().map_or(&[], Vec::as_slice)
}

fn floats(v: &Value) -> Vec<f64> {
    list(v).iter().map(|x| x.as_f64().unwrap_or(0.0)).collect()
}

fn bools(v: &Value) -> Vec<bool> {
    list(v).iter().map(|x| x.as_bool().unwrap_or(false)).collect()
}

fn run(args: &[String]) -> Done {
    let [scenario, base, file] = args else { return Err("routes <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, base)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let at = |v: &Value| v.as_u64().unwrap_or(0) as usize;
    let land = &given["land"];
    let drowned: Vec<usize> = list(&land["drowned"]).iter().map(at).collect();
    let raised: Vec<(usize, usize)> = list(&land["raised"]).iter().map(|p| (at(&p[0]), at(&p[1]))).collect();
    let s = &land["shape"];
    let ratios = |v: &Value| list(v).iter().map(|p| (at(&p[0]), p[1].as_f64().unwrap_or(1.0))).collect();
    let moves = |v: &Value| list(v).iter().map(|p| (at(&p[0]), at(&p[1]))).collect();
    let shape = (!s.is_null()).then(|| Shape {
        ice: list(&s["ice"]).iter().map(at).collect(),
        delta: ratios(&s["delta"]),
        coast: ratios(&s["coast"]),
        river: moves(&s["river"]),
        built: moves(&s["built"]),
        sea_m: s["sea_m"].as_f64().unwrap_or(0.0),
    });
    let world = base.changed(&bundle, &drowned, &raised, shape.as_ref());

    let state = &given["towns"];
    let (rows, abandoned, species, sizes) =
        (floats(&state["row"]), floats(&state["abandoned"]), floats(&state["species"]), floats(&state["size"]));
    let mut towns = Settlements::new(&bundle, &base, &scenario, scenario.time.seed);
    towns.towns = (0..rows.len())
        .map(|i| Town {
            row: rows[i] as usize,
            founded: 0,
            abandoned: abandoned[i] as i64,
            resettled: -1,
            species: species[i] as usize,
            size: sizes[i],
            trade: 0.0,
            market: 0.0,
            wealth: 0.5,
            health: 0.0,
            fortune: 0.0,
            blight: 0.0,
            shock: None,
            fell: None,
            peak: [0.0; 7],
            drowned: None,
            why: None,
        })
        .collect();

    let mut trade = Trade::new(&bundle, &world);
    trade.territory = list(&given["territory"]).iter().map(|v| v.as_i64().filter(|&i| i >= 0).map(|i| i as usize)).collect();
    let pop = floats(&given["pop"]);
    let comm: Vec<i32> = floats(&given["comm"]).iter().map(|&v| v as i32).collect();
    let (mobility, sea, sup, worth, mined) = (floats(&given["mobility"]), floats(&given["sea"]), floats(&given["sup"]),
        floats(&given["worth"]), floats(&given["mined"]));
    let (tunnels, open) = (bools(&given["tunnels"]), bools(&given["open"]));
    let ships: Vec<i32> = floats(&given["ships"]).iter().map(|&v| v as i32).collect();
    let has = |k: &str| !given[k].is_null();
    let aid = Aid {
        mobility: has("mobility").then_some(mobility.as_slice()),
        sea: has("sea").then_some(sea.as_slice()),
        makes: has("sup").then_some((sup.as_slice(), worth.as_slice())),
        tunnels: has("tunnels").then_some(tunnels.as_slice()),
        mined: has("mined").then_some(mined.as_slice()),
        open: has("open").then_some(open.as_slice()),
        ships: has("ships").then_some(ships.as_slice()),
    };
    trade.step(&bundle, &world, given["year"].as_i64().unwrap_or(0), &mut towns, &pop, &aid);

    let r = &trade.routes;
    macro_rules! column {
        ($f:expr) => {
            json!(r.iter().map($f).collect::<Vec<_>>())
        };
    }
    let mut starts = vec![0];
    for route in r {
        starts.push(starts[starts.len() - 1] + route.path.len());
    }
    let out = json!({
        "a": column!(|r| r.a), "b": column!(|r| r.b), "flow": column!(|r| r.flow),
        "cost": column!(|r| r.cost.is_finite().then_some(r.cost)), "sea": column!(|r| r.sea),
        "size_a": column!(|r| r.size_a), "size_b": column!(|r| r.size_b),
        "species_a": column!(|r| r.species_a), "species_b": column!(|r| r.species_b),
        "row_a": column!(|r| r.row_a), "row_b": column!(|r| r.row_b), "lane": column!(|r| r.lane),
        "path_start": starts, "path": r.iter().flat_map(|r| r.path.clone()).collect::<Vec<_>>(),
        "territory": trade.territory.iter().map(|t| t.map_or(-1, |i| i as i64)).collect::<Vec<_>>(),
        "market_id": trade.market.iter().map(|m| m.0).collect::<Vec<_>>(),
        "market": trade.market.iter().map(|m| m.1).collect::<Vec<_>>(),
        "places": [towns.towns.iter().map(|t| t.trade).collect::<Vec<_>>(),
                   towns.towns.iter().map(|t| t.market).collect::<Vec<_>>()],
        "contacts": trade.contacts(&comm).iter().map(|c| json!([c.0, c.1, c.2])).collect::<Vec<_>>(),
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
