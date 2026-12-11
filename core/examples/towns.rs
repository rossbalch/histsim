//! A year's update of captured settlements, and what core/tests/towns.py then does to them. Prints the states.
//!     towns <scenario.toml> <histsim folder> <captured.json>

use histsim_core::bundle::Bundle;
use histsim_core::peoples::{People, Peoples};
use histsim_core::scenario::Scenario;
use histsim_core::settlements::{Cause, Drowned, Fell, Folk, Settlements, Shock, Town};
use histsim_core::world::{Shape, World};
use serde_json::{json, Map, Value};

type Done = Result<(), Box<dyn std::error::Error>>;

fn floats(v: &Value) -> Vec<f64> {
    v.as_array().map_or(Vec::new(), |a| a.iter().map(|x| x.as_f64().unwrap_or(x.as_bool().unwrap_or(false) as u8 as f64)).collect())
}

fn int(v: &Value) -> i64 {
    v.as_i64().unwrap_or(0)
}

fn cause(v: &Value) -> Cause {
    Cause { kind: v["kind"].as_str().unwrap_or("").to_string(), event: v["event"].as_i64(), annal: v["annal"].as_i64(),
        realm: v["realm"].as_i64(), from: v["from"].as_i64() }
}

fn shock(v: &Value) -> Option<Shock> {
    (!v.is_null()).then(|| Shock { cause: cause(v), year: int(&v["year"]), loss: v["loss"].as_f64().unwrap_or(0.0) })
}

fn shock_value(s: &Shock) -> Value {
    let mut m = Map::new();
    m.insert("kind".into(), json!(s.cause.kind));
    if let Some(e) = s.cause.event {
        m.insert("event".into(), json!(e));
    }
    for (k, v) in [("realm", s.cause.realm), ("from", s.cause.from)] {
        if let Some(v) = v {
            m.insert(k.into(), json!(v));
        }
    }
    if let Some(a) = s.cause.annal {
        m.insert("annal".into(), json!(a));
    }
    m.insert("year".into(), json!(s.year));
    m.insert("loss".into(), json!((s.loss * 1000.0).round() / 1000.0));
    Value::Object(m)
}

fn fell_value(f: &Fell) -> Value {
    let shock = match (&f.struck_by, &f.shock) {
        (Some(c), _) => {
            let mut m = Map::new();
            m.insert("kind".into(), json!(c.kind));
            for (k, v) in [("event", c.event), ("annal", c.annal), ("realm", c.realm), ("from", c.from)] {
                if let Some(v) = v {
                    m.insert(k.into(), json!(v));
                }
            }
            Value::Object(m)
        }
        (None, Some(s)) => shock_value(s),
        _ => Value::Null,
    };
    let drops: Map<String, Value> = ["country", "soil", "trade", "fortune", "blight"]
        .iter()
        .zip(&f.drops)
        .map(|(k, v)| (k.to_string(), json!((v * 1000.0).round() / 1000.0)))
        .collect();
    json!({"year": f.year, "cause": f.cause, "shock": shock, "peak": f.peak, "peak_year": f.peak_year, "drops": drops})
}

fn state(s: &Settlements) -> Value {
    let t = &s.towns;
    macro_rules! list {
        ($f:expr) => {
            json!(t.iter().map($f).collect::<Vec<_>>())
        };
    }
    let mut m = Map::new();
    let mut put = |k: &str, v: Value| m.insert(k.to_string(), v);
    put("row", list!(|t| t.row));
    put("founded", list!(|t| t.founded));
    put("abandoned", list!(|t| t.abandoned));
    put("resettled", list!(|t| t.resettled));
    put("species", list!(|t| t.species));
    put("size", list!(|t| t.size));
    put("trade", list!(|t| t.trade));
    put("market", list!(|t| t.market));
    put("fortune", list!(|t| t.fortune));
    put("wealth", list!(|t| t.wealth));
    put("health", list!(|t| t.health));
    put("year", json!(s.year));
    put("blight", list!(|t| t.blight));
    put("shock", list!(|t| t.shock.as_ref().map(shock_value)));
    put("fell", list!(|t| t.fell.as_ref().map(fell_value)));
    put("peak", list!(|t| t.peak.to_vec()));
    put("gone_now", json!(s.gone_now));
    let drowned: Vec<Value> = t
        .iter()
        .enumerate()
        .filter_map(|(i, t)| t.drowned.as_ref().map(|d| json!([i, d.year, d.event, d.rose])))
        .collect();
    if !drowned.is_empty() {
        put("drowned", json!(drowned));
    }
    let why: Vec<Value> = t.iter().enumerate().filter_map(|(i, t)| t.why.as_ref().map(|w| json!([i, w]))).collect();
    if !why.is_empty() {
        put("why", json!(why));
    }
    Value::Object(m)
}

fn load(s: &mut Settlements, v: &Value) {
    let n = floats(&v["row"]).len();
    let col = |k: &str| floats(&v[k]);
    let (row, founded, abandoned, resettled, species) =
        (col("row"), col("founded"), col("abandoned"), col("resettled"), col("species"));
    let (size, trade, market, fortune, wealth, health, blight) = (
        col("size"), col("trade"), col("market"), col("fortune"), col("wealth"), col("health"), col("blight"));
    s.year = int(&v["year"]);
    s.towns = (0..n)
        .map(|i| {
            let f = &v["fell"][i];
            let peak = floats(&v["peak"][i]);
            Town {
                row: row[i] as usize,
                founded: founded[i] as i64,
                abandoned: abandoned[i] as i64,
                resettled: resettled[i] as i64,
                species: species[i] as usize,
                size: size[i],
                trade: trade[i],
                market: market[i],
                wealth: wealth[i],
                health: health[i],
                fortune: fortune[i],
                blight: blight[i],
                shock: shock(&v["shock"][i]),
                fell: (!f.is_null()).then(|| {
                    let struck = f["drops"].as_object().is_some_and(|d| d.is_empty());
                    Fell {
                        year: int(&f["year"]),
                        cause: f["cause"].as_str().unwrap_or("").to_string(),
                        shock: if struck { None } else { shock(&f["shock"]) },
                        struck_by: struck.then(|| cause(&f["shock"])),
                        peak: f["peak"].as_f64().unwrap_or(0.0),
                        peak_year: int(&f["peak_year"]),
                        drops: ["country", "soil", "trade", "fortune", "blight"]
                            .iter()
                            .filter_map(|k| f["drops"][k].as_f64())
                            .collect(),
                    }
                }),
                peak: std::array::from_fn(|k| peak.get(k).copied().unwrap_or(0.0)),
                drowned: None,
                why: None,
            }
        })
        .collect();
    for d in v["drowned"].as_array().into_iter().flatten() {
        s.towns[int(&d[0]) as usize].drowned = Some(Drowned { year: int(&d[1]), event: int(&d[2]), rose: d[3].as_i64() });
    }
    for w in v["why"].as_array().into_iter().flatten() {
        s.towns[int(&w[0]) as usize].why = w[1].as_str().map(str::to_string);
    }
    s.at_row.fill(None);
    s.ruin_row.fill(None);
    for (i, t) in s.towns.iter().enumerate() {
        if t.living() {
            s.at_row[t.row] = Some(i);
        } else {
            s.ruin_row[t.row] = Some(i);
        }
    }
}

fn run(args: &[String]) -> Done {
    let [scenario, base, file] = args else { return Err("towns <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, base)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let world = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let year = int(&given["year"]);
    let pop = floats(&given["pop"]);
    let farming: Vec<f32> = floats(&given["farming"]).iter().map(|&v| v as f32).collect();
    let soil = floats(&given["soil"]);
    let below = (!given["below"].is_null()).then(|| floats(&given["below"]));
    let rule = (!given["rule"].is_null()).then(|| floats(&given["rule"]));
    let mut comm: Vec<i32> = floats(&given["comm"]).iter().map(|&v| v as i32).collect();

    let mut towns = Settlements::new(&bundle, &world, &scenario, scenario.time.seed);
    load(&mut towns, &given["state"]);
    // the land as it was then
    let land = &given["land"];
    let at = |v: &Value| v.as_u64().unwrap_or(0) as usize;
    let list = |v: &Value| v.as_array().cloned().unwrap_or_default();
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
    let base = world;
    let world = base.changed(&bundle, &drowned, &raised, shape.as_ref());
    towns.reland(&bundle, &world);
    let folk = Folk { pop: &pop, farming: &farming, soil: Some(&soil), below: below.as_deref() };
    towns.step(year, &folk, rule.as_deref());
    let after = state(&towns);

    let mut peoples = Peoples::new(&world, &scenario, scenario.time.seed);
    let size = pop.len();
    peoples.load(People {
        pop: pop.clone(),
        farming: farming.clone(),
        tech: vec![0; size],
        farmed_since: vec![-1; size],
        soil: soil.clone(),
        hearths: Vec::new(),
        year,
    });
    // (a loaded copy forgets what had just gone, as in Python)
    let mut copy = Settlements::new(&bundle, &world, &scenario, scenario.time.seed);
    load(&mut copy, &after);
    copy.reland(&bundle, &world);
    let todo = &given["do"];
    let list = |k: &str| floats(&todo[k]).iter().map(|&v| v as usize).collect::<Vec<_>>();
    for i in list("strike") {
        copy.strike(i, 0.4, year, &Cause { kind: "war".into(), event: None, annal: None, realm: None, from: None });
    }
    for i in list("destroy") {
        copy.destroy(i, year, &Cause { kind: "flood".into(), event: None, annal: None, realm: None, from: None }, "destroyed");
    }
    copy.drown(&list("drown"), year, 3);
    copy.risen(&list("drown"), year);
    for pair in todo["found"].as_array().into_iter().flatten() {
        let (row, s) = (int(&pair[0]) as usize, int(&pair[1]) as usize);
        copy.found_at(&world, row, year, s, 500.0, "colony", &mut peoples, &mut comm, below.as_deref());
    }
    println!("{}", json!({"after": after, "trial": state(&copy), "pop": peoples.people.pop}));
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Err(message) = run(&args) {
        eprintln!("{message}");
        std::process::exit(1);
    }
}
