//! A year of sickness and hunger from a state captured by legacy/core-tests/plagues.py: `step`, then `apply` for the next
//! year. Prints what came of it.
//!     plagues <scenario.toml> <histsim folder> <captured.json>

mod shared;

use histsim_core::bundle::Bundle;
use histsim_core::climate::Climate;
use histsim_core::disease::{Disease, Famine, Hunger, Rates, Realms, Spell, Strain};
use histsim_core::economy::Economy;
use histsim_core::peoples::{Conditions, People, Peoples};
use histsim_core::scenario::Scenario;
use histsim_core::settlements::{Settlements, Town};
use histsim_core::trade::Route;
use histsim_core::world::World;
use serde_json::{json, Map, Value};
use shared::{at, bools, floats, int, land, list};

type Done = Result<(), Box<dyn std::error::Error>>;

fn text(v: &Value) -> String {
    v.as_str().unwrap_or("").to_string()
}

fn float(v: &Value) -> f64 {
    v.as_f64().unwrap_or(0.0)
}

fn entries(v: &Value) -> impl Iterator<Item = (&String, &Value)> {
    v.as_object().into_iter().flatten()
}

fn run(args: &[String]) -> Done {
    let [scenario, folder, file] = args else { return Err("plagues <scenario> <histsim folder> <captured>".into()) };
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
    peoples.last_starved = floats(&given["starved"]);
    let mut comm: Vec<i32> = floats(&given["comm"]).iter().map(|&v| v as i32).collect();

    let mut towns = Settlements::new(&bundle, &base, &scenario, scenario.time.seed);
    towns.towns = list(&given["towns"])
        .iter()
        .map(|t| Town {
            row: at(&t[0]),
            abandoned: int(&t[1]) as _,
            size: float(&t[2]),
            trade: float(&t[3]) as _,
            species: at(&t[4]) as _,
            ..Town::default()
        })
        .collect();
    let names: Vec<Option<String>> = list(&given["names"]).iter().map(|n| n.as_str().map(str::to_string)).collect();
    let names = |i: usize| names.get(i).cloned().flatten();
    let routes: Vec<Route> = list(&given["routes"])
        .iter()
        .map(|r| Route { a: at(&r[0]), b: at(&r[1]), flow: float(&r[2]), sea: r[3] == true, ..Route::default() })
        .collect();
    let territory: Vec<Option<usize>> =
        list(&given["territory"]).iter().map(|v| v.as_i64().filter(|&i| i >= 0).map(|i| i as usize)).collect();

    // the economy as far as sickness asks it: what places know, make and when they were last worked out
    let eco = &given["economy"];
    let magic0 = floats(&given["magic0"]);
    let economy = (!eco.is_null()).then(|| {
        let mut e =
            Economy::new(&bundle, &base, &scenario, scenario.time.seed, (!magic0.is_empty()).then_some(&magic0[..]));
        e.year = int(&eco["year"]);
        e.known = list(&eco["known"]).iter().map(bools).collect();
        e.sup = list(&eco["sup"]).iter().map(|r| floats(r).iter().map(|&v| v as f32).collect()).collect();
        e
    });
    let climate = (!given["climate"].is_null()).then(|| {
        let mut c = Climate::new(&base, &scenario, scenario.time.seed);
        c.reland(&world);
        c
    });

    let rates = &given["rates"];
    let mut disease = Disease::new(
        scenario.time.seed,
        Rates {
            plague: float(&rates["plague"]),
            famine: float(&rates["famine"]),
            shortage: float(&rates["shortage"]),
            migration: float(&rates["migration"]),
        },
    );
    let s = &given["state"];
    disease.strains = list(&s["strains"])
        .iter()
        .map(|x| Strain {
            id: at(&x["id"]),
            start: int(&x["start"]),
            origin: at(&x["origin"]),
            might: float(&x["might"]),
            lethal: float(&x["lethal"]),
            spread: float(&x["spread"]),
            infect: x["infect"].as_i64().unwrap_or(2),
            name: text(&x["name"]),
            struck: entries(&x["struck"]).map(|(k, v)| (k.parse().unwrap_or(0), int(v))).collect(),
            path: list(&x["path"]).iter().map(|p| (at(&p[0]), int(&p[1]), int(&p[2]))).collect(),
            dead: float(&x["dead"]),
            done: x["done"] == true,
            seen: list(&x["seen"]).iter().map(at).collect(),
            exposed: x["exposed"].as_f64(),
        })
        .collect();
    disease.immune = floats(&s["immune"]);
    disease.immune_year = floats(&s["immune_year"]).iter().map(|&v| v as i64).collect();
    disease.met = entries(&s["met"])
        .filter_map(|(k, v)| k.split_once('/').map(|(a, b)| ((a.parse().unwrap_or(0), b.parse().unwrap_or(0)), int(v))))
        .map(|((a, b), y)| ((a as _, b as _), y))
        .collect();
    disease.famine = entries(&s["famine"])
        .map(|(k, e)| {
            let famine = Famine {
                start: int(&e["start"]),
                dead: float(&e["dead"]),
                people: float(&e["people"]),
                last_people: e["last_people"].as_f64(),
                cause: text(&e["cause"]),
            };
            (k.parse().unwrap_or(0), famine)
        })
        .collect();
    disease.got = entries(&s["got"])
        .map(|(k, v)| (k.parse().unwrap_or(0), (float(&v[0]), float(&v[1]), int(&v[2]), int(&v[3]))))
        .collect();
    disease.hunger = list(&s["hunger"])
        .iter()
        .map(|h| Hunger {
            place: at(&h["place"]),
            start: int(&h["start"]),
            until: int(&h["until"]),
            share: float(&h["share"]),
            staple: text(&h["staple"]),
            good: text(&h["good"]),
            dead: float(&h["dead"]),
            lost: at(&h["lost"]),
            cause: text(&h["cause"]),
        })
        .collect();
    let spell = &s["spell"];
    disease.spell = (!spell.is_null()).then(|| Spell {
        cold: spell["kind"] == "cold",
        start: int(&spell["start"]),
        out: floats(&spell["out"]),
        into: floats(&spell["in"]),
        to: floats(&spell["to"]).iter().map(|&v| v as i64).collect(),
    });
    const COUNTS: [&str; 6] = ["plague", "famine", "shortage", "migration", "outbreaks", "great"];
    const DEAD: [&str; 3] = ["plague", "famine", "shortage"];
    disease.counts = COUNTS.map(|k| int(&s["counts"][k]) as u64);
    disease.dead = DEAD.map(|k| float(&s["dead"][k]));
    disease.moved = float(&s["moved"]);

    let kingdoms = !given["owner"].is_null();
    let owner: Vec<i64> = list(&given["owner"]).iter().map(int).collect();
    let warring: Vec<usize> = list(&given["at_war"]).iter().map(at).collect();
    let ravaged: Vec<usize> = list(&given["ravaged"]).iter().map(at).collect();
    let at_war = |r: usize| warring.contains(&r);
    let burning = |_: i64, row: usize| ravaged.contains(&row);
    let realms = Realms { owner: kingdoms.then_some(&owner[..]), at_war: Some(&at_war), ravaged: Some(&burning) };

    disease.step(&world, year, &towns, &routes, Some(&territory), economy.as_ref(), climate.as_ref(), &mut peoples,
                 &mut comm, &realms);
    let mut cond = Conditions::usual(scenario.species.len(), world.size);
    cond.death.fill(0.01);
    disease.apply(&world, year + 1, &towns.towns, &names, &routes, economy.as_ref(), &peoples, &mut cond, &realms);

    let strains: Vec<Value> = disease
        .strains
        .iter()
        .map(|x| {
            let struck: Map<String, Value> = x.struck.iter().map(|(k, v)| (k.to_string(), json!(v))).collect();
            let mut m = json!({"id": x.id, "start": x.start, "origin": x.origin, "might": x.might, "lethal": x.lethal,
                "spread": x.spread, "infect": x.infect, "name": x.name, "struck": struck, "path": x.path,
                "dead": x.dead, "done": x.done});
            if !x.done && x.exposed.is_some() {
                m["seen"] = json!(x.seen);
            }
            if let Some(e) = x.exposed {
                m["exposed"] = json!(e);
            }
            m
        })
        .collect();
    let famine: Map<String, Value> = disease
        .famine
        .iter()
        .map(|(k, e)| {
            let mut m = json!({"start": e.start, "dead": e.dead, "people": e.people, "cause": e.cause});
            if let Some(v) = e.last_people {
                m["last_people"] = json!(v);
            }
            (k.to_string(), m)
        })
        .collect();
    let got: Map<String, Value> =
        disease.got.iter().map(|(k, v)| (k.to_string(), json!([v.0, v.1, v.2, v.3]))).collect();
    let met: Map<String, Value> =
        disease.met.iter().map(|((a, b), y)| (format!("{a}/{b}"), json!(y))).collect();
    let hunger: Vec<Value> = disease
        .hunger
        .iter()
        .map(|h| json!({"place": h.place, "start": h.start, "until": h.until, "share": h.share, "staple": h.staple,
            "good": h.good, "dead": h.dead, "lost": h.lost, "cause": h.cause}))
        .collect();
    let spell = disease.spell.as_ref().map(|s| {
        json!({"kind": if s.cold { "cold" } else { "dry" }, "start": s.start, "out": s.out, "in": s.into, "to": s.to})
    });
    let counts: Map<String, Value> =
        COUNTS.iter().zip(disease.counts).map(|(k, v)| (k.to_string(), json!(v))).collect();
    let dead: Map<String, Value> = DEAD.iter().zip(disease.dead).map(|(k, v)| (k.to_string(), json!(v))).collect();
    let records: Vec<Value> = disease
        .records
        .iter()
        .map(|r| json!({"year": r.year, "kind": r.kind, "realms": r.realms, "settlements": r.settlements,
            "figures": r.figures, "why": r.why}))
        .collect();
    let out = json!({
        "strains": strains, "immune": disease.immune, "immune_year": disease.immune_year, "met": met,
        "famine": famine, "got": got, "hunger": hunger, "spell": spell, "counts": counts, "dead": dead,
        "moved": disease.moved, "records": records, "pop": peoples.people.pop, "farming": peoples.people.farming,
        "comm": comm, "death": cond.death,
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
