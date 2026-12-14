//! A year of events from a state captured by legacy/core-tests/blows.py: `step`, then `after`.
//!     blows <scenario.toml> <histsim folder> <captured.json>

mod shared;

use histsim_core::bundle::Bundle;
use histsim_core::events::{Active, Command, Env, Event, Events, Step, TYPES};
use histsim_core::magic::{Magic, Scar};
use histsim_core::scenario::Scenario;
use histsim_core::settlements::{Settlements, Town};
use histsim_core::trade::Route;
use histsim_core::world::World;
use serde_json::{json, Value};
use shared::{at, floats, int, land, list};

type Done = Result<(), Box<dyn std::error::Error>>;

fn float(v: &Value) -> f64 {
    v.as_f64().unwrap_or(0.0)
}

fn maybe(v: &Value) -> Option<usize> {
    v.as_u64().map(|x| x as usize)
}

fn kind(v: &Value) -> usize {
    TYPES.iter().position(|&t| Some(t) == v.as_str()).expect("a kind of event")
}

fn rows(v: &Value) -> Vec<usize> {
    list(v).iter().map(at).collect()
}

fn pairs(v: &Value) -> Vec<(usize, usize)> {
    list(v).iter().map(|p| (at(&p[0]), at(&p[1]))).collect()
}

fn active(a: &Value) -> Active {
    Active {
        id: at(&a["id"]),
        kind: kind(&a["type"]),
        row: at(&a["row"]),
        size: int(&a["size"]),
        month: int(&a["month"]),
        start: int(&a["start"]),
        end: int(&a["end"]),
        killed: float(&a["killed"]),
        starved: float(&a["starved"]),
        cooling_deaths: a["cooling_deaths"].as_f64(),
        births_lost: a["births_lost"].as_f64(),
        new_vent: a["new_vent"].as_bool().unwrap_or(false),
        settlement: maybe(&a["settlement"]),
        rise: a["how"].as_str().map(|h| h == "rise"),
        wetness: a["wetness"].as_f64(),
        susceptible: a["susceptible"].as_array().map(|_| floats(&a["susceptible"])).unwrap_or_default(),
        sink: a["sink"].as_array().map(|_| rows(&a["sink"])).unwrap_or_default(),
        flee: a["flee"].as_array().map(|l| l.iter().map(|p| (at(&p[0]), int(&p[1]))).collect()).unwrap_or_default(),
        raise: a["raise"].as_array().map(|_| pairs(&a["raise"])).unwrap_or_default(),
        up: a["up"].as_array().map(|_| rows(&a["up"])).unwrap_or_default(),
    }
}

fn event(r: &Value) -> Event {
    Event {
        id: at(&r["id"]),
        kind: kind(&r["type"]),
        year: int(&r["year"]),
        month: int(&r["month"]),
        lat: float(&r["lat"]),
        lon: float(&r["lon"]),
        row: at(&r["row"]),
        radius_km: float(&r["radius_km"]),
        size: int(&r["size"]),
        effects: r["effects"].as_object().cloned().unwrap_or_default(),
        ended: r["ended"].as_i64(),
        causes: list(&r["causes"]).to_vec(),
        rows: r["rows"].as_array().map(|_| rows(&r["rows"])).unwrap_or_default(),
        towns: r["towns"].as_array().map(|_| rows(&r["towns"])).unwrap_or_default(),
        path: r["path"].as_array().map(|l| {
            l.iter()
                .map(|p| Step { year: int(&p["year"]), settlement: maybe(&p["settlement"]), from: maybe(&p["from"]),
                                row: at(&p["row"]) })
                .collect()
        }).unwrap_or_default(),
        ..Event::default()
    }
}

fn record(r: &Event) -> Value {
    json!({"id": r.id, "type": TYPES[r.kind], "year": r.year, "month": r.month, "lat": r.lat, "lon": r.lon,
        "row": r.row, "radius_km": r.radius_km, "size": r.size, "causes": r.causes, "effects": r.effects,
        "ended": r.ended, "rows": r.rows, "towns": r.towns,
        "path": r.path.iter().map(|p| json!([p.year, p.settlement, p.from, p.row])).collect::<Vec<_>>()})
}

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("blows <scenario> <histsim folder> <captured>".into()) };
    let scenario = Scenario::load(scenario, folder)?;
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file)?)?;
    let world = land(&bundle, &base, &given["land"]);
    let year = int(&given["year"]);
    let seed = scenario.time.seed;

    let mut events = Events::new(&base, &scenario, seed);
    events.reland(&world);
    for (r, v) in events.rate.iter_mut().zip(floats(&given["rate"])) {
        *r = v;
    }
    let state = &given["state"];
    events.log = list(&state["log"]).iter().map(event).collect();
    events.active = list(&state["active"]).iter().map(active).collect();
    events.quiet_until = int(&state["quiet_until"]);
    events.resist = list(&state["resist"]).iter().map(|r| (at(&r[0]), (float(&r[1]), int(&r[2])))).collect();

    let mut magic = Magic::new(&bundle, &base, &scenario);
    let scars: Vec<Scar> = list(&given["scars"])
        .iter()
        .map(|s| Scar { row: at(&s["row"]), radius_km: float(&s["radius_km"]), delta: float(&s["delta"]) })
        .collect();
    magic.restore(&world, &scars);
    magic.strain = floats(&given["strain"]).iter().map(|&v| v as f32).collect();

    let mut towns = Settlements::new(&bundle, &base, &scenario, seed);
    towns.falls = given["falls"].as_bool().unwrap_or(false);
    for (i, t) in list(&given["towns"]).iter().enumerate() {
        let town = Town { row: at(&t[0]), species: at(&t[1]), size: float(&t[2]), abandoned: int(&t[3]),
                          trade: float(&t[4]), ..Town::default() };
        if town.abandoned < 0 {
            towns.at_row[town.row] = Some(i);
        }
        towns.towns.push(town);
    }
    let routes: Vec<Route> = list(&given["routes"])
        .iter()
        .map(|r| Route { a: at(&r[0]), b: at(&r[1]), flow: float(&r[2]), ..Route::default() })
        .collect();
    let commands: Vec<Command> = list(&given["commands"])
        .iter()
        .map(|c| Command { kind: kind(&c["type"]), row: maybe(&c["row"]), size: c["size"].as_i64(),
                           month: c["month"].as_i64(), settlement: maybe(&c["settlement"]),
                           rise: c["how"].as_str().map(|h| h == "rise"), ..Command::default() })
        .collect();
    let pop = floats(&given["pop"]);

    let written = events.log.len();
    let mut env = Env { bundle: &bundle, w: &world, magic: &mut magic, towns: Some(&mut towns),
                        routes: Some(&routes[..]), pop: &pop };
    let cond = events.step(year, &mut env, &commands);
    let changes: Vec<Value> = events.take_land().iter().map(|c| json!({"event": c.event, "sink": c.sink,
        "flee": c.flee, "raise": c.raise, "up": c.up})).collect();
    let started: Vec<Value> = events.log[written..].iter().map(record).collect();

    let later: Vec<f64> = pop.iter().map(|&p| p * 0.97).collect();
    let env = Env { bundle: &bundle, w: &world, magic: &mut magic, towns: Some(&mut towns), routes: None,
                    pop: &later };
    let size = world.size;
    let share = |f: f64| -> Vec<f64> {
        (0..size).map(|l| later.chunks(size).map(|plane| plane[l]).sum::<f64>() * f).collect()
    };
    events.after(year, &env, Some(&share(0.01)), Some(&share(0.02)), Some(&share(0.005)));

    let out = json!({
        "started": started,
        "records": events.log.iter().map(record).collect::<Vec<_>>(),
        "active": events.active.iter().map(|a| json!([a.id, a.end, a.killed, a.starved, a.cooling_deaths,
            a.births_lost])).collect::<Vec<_>>(),
        "quiet_until": events.quiet_until,
        "resist": events.resist.iter().map(|(r, v)| json!([r, v.0, v.1])).collect::<Vec<_>>(),
        "farm_factor": cond.farm_factor,
        "wild_factor": cond.wild_factor,
        "death": cond.death,
        "species_death": cond.species_death.unwrap_or_default(),
        "changes": changes,
        "voided": events.voided.len(),
        "strength": magic.strength,
        "abandoned": towns.towns.iter().map(|t| t.abandoned).collect::<Vec<_>>(),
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
