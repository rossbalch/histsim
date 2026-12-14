//! An update of the economy from a state captured by legacy/core-tests/wares.py. Prints what came of it.
//!     wares <scenario.toml> <histsim folder> <captured.json>

mod shared;

use histsim_core::bundle::Bundle;
use histsim_core::economy::{Around, Economy, First, Orders};
use histsim_core::goods::tables;
use histsim_core::peoples::{Conditions, People, Peoples};
use histsim_core::scenario::Scenario;
use histsim_core::settlements::Town;
use histsim_core::trade::Route;
use histsim_core::world::World;
use serde_json::{json, Map, Value};
use shared::{at, bools, floats, int, land, list};

type Done = Result<(), Box<dyn std::error::Error>>;

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("wares <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let world = land(&bundle, &base, &given["land"]);
    let year = int(&given["year"]);
    let n = world.size;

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
    let magic0 = floats(&given["magic0"]);
    let mut economy =
        Economy::new(&bundle, &base, &scenario, scenario.time.seed, (!magic0.is_empty()).then_some(&magic0[..]));

    let state = &given["state"];
    let rows = |v: &Value| list(v).iter().map(bools).collect::<Vec<_>>();
    economy.known = rows(&state["known"]);
    economy.since = list(&state["since"]).iter().map(|r| floats(r).iter().map(|&v| v as i32).collect()).collect();
    economy.ferment = floats(&state["ferment"]).iter().map(|&v| v as i32).collect();
    economy.wealth = floats(&state["wealth"]);
    economy.arms = floats(&state["arms"]);
    economy.sup = list(&state["sup"]).iter().map(|r| floats(r).iter().map(|&v| v as f32).collect()).collect();
    economy.lost = int(&state["lost"]) as u64;
    let how = |v: &Value| ["local", "trade", "spread", "inspired", "cascade"].iter().position(|&h| v == h).unwrap_or(0);
    for (tech, f) in state["first"].as_object().into_iter().flatten() {
        let first = First { year: int(&f["year"]), place: at(&f["place"]), how: how(&f["how"]) as u8 };
        economy.first.insert(tech.clone(), first);
    }
    for (tech, c) in state["counts"].as_object().into_iter().flatten() {
        let mut counts = [0u64; 5];
        for (h, v) in c.as_object().into_iter().flatten() {
            counts[how(&json!(h))] = int(v) as u64;
        }
        economy.counts.insert(tech.clone(), counts);
    }
    for p in list(&given["patron"]) {
        economy.patron.insert(at(&p[0]), p[1].as_f64().unwrap_or(0.0));
    }

    let mut towns: Vec<Town> = list(&given["towns"])
        .iter()
        .map(|t| Town { row: at(&t[0]), abandoned: int(&t[1]) as _, size: t[2].as_f64().unwrap_or(0.0), ..Town::default() })
        .collect();
    let territory: Vec<Option<usize>> =
        list(&given["territory"]).iter().map(|v| v.as_i64().filter(|&i| i >= 0).map(|i| i as usize)).collect();
    let routes: Vec<Route> = list(&given["routes"])
        .iter()
        .map(|r| Route {
            a: at(&r[0]),
            b: at(&r[1]),
            flow: r[2].as_f64().unwrap_or(0.0),
            cost: r[3].as_f64().unwrap_or(f64::INFINITY),
            sea: r[4] == true,
            ..Route::default()
        })
        .collect();
    let ships: Vec<i8> = floats(&given["ships"]).iter().map(|&v| v as i8).collect();
    let miners = bools(&given["miners"]);
    let cleared: Vec<f32> = floats(&given["cleared"]).iter().map(|&v| v as f32).collect();
    let magic = floats(&given["magic"]);
    let o = &given["orders"];
    let (hop, learn, wealth, farm) = (floats(&o["hop"]), floats(&o["learn"]), floats(&o["wealth"]), floats(&o["farm"]));
    let some = |v: &'static str| !given["orders"][v].is_null();
    let around = Around {
        ships: (!ships.is_empty()).then_some(&ships[..]),
        miners: (!miners.is_empty()).then_some(&miners[..]),
        cleared: (!cleared.is_empty()).then_some(&cleared[..]),
        magic: (!magic.is_empty()).then_some(&magic[..]),
        orders: Orders {
            hop: some("hop").then_some(&hop[..]),
            learn: some("learn").then_some(&learn[..]),
            wealth: some("wealth").then_some(&wealth[..]),
            farm: some("farm").then_some(&farm[..]),
        },
    };
    economy.step(&world, year, &mut towns, &territory, &routes, &peoples, &around);

    let mut conditions = Conditions::usual(scenario.species.len(), n);
    conditions.death.fill(0.01);
    economy.apply(&mut conditions, &territory, &around.orders);

    let t = tables();
    let tech = |i: usize| t.techs[i].id.clone();
    let names = ["local", "trade", "spread", "inspired", "cascade"];
    let counts: Map<String, Value> = economy
        .counts
        .iter()
        .map(|(k, c)| {
            let by: Map<String, Value> =
                names.iter().zip(c).filter(|(_, &v)| v > 0).map(|(h, &v)| (h.to_string(), json!(v))).collect();
            (k.clone(), Value::Object(by))
        })
        .collect();
    let first: Map<String, Value> = economy
        .first
        .iter()
        .map(|(k, f)| (k.clone(), json!({"year": f.year, "place": f.place, "how": names[f.how as usize]})))
        .collect();
    let pairs: Vec<(usize, usize)> = (1..towns.len()).step_by(7).map(|i| (i - 1, i)).collect();
    let out = json!({
        "suit": economy.suit, "price": economy.price,
        "known": economy.known, "since": economy.since, "ferment": economy.ferment, "wealth": economy.wealth,
        "arms": economy.arms, "sup": economy.sup, "lost": economy.lost, "counts": counts, "first": first,
        "recent": economy.recent.iter().map(|&(i, p, h)| json!([i, p, tech(i), names[h as usize]])).collect::<Vec<_>>(),
        "town_wealth": towns.iter().map(|t| t.wealth).collect::<Vec<_>>(),
        "town_health": towns.iter().map(|t| t.health).collect::<Vec<_>>(),
        "farm_factor": conditions.farm_factor, "wild_factor": conditions.wild_factor, "death": conditions.death,
        "complement": pairs.iter().map(|&(a, b)| economy.complement(a, b)).collect::<Vec<_>>(),
        "covets": pairs.iter().map(|&(a, b)| { let c = economy.covets(a, b); json!([c.0, c.1]) }).collect::<Vec<_>>(),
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
