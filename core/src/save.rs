//! The save format (version 1, docs/rust-plan.md decision 3: histories made by the Python engine are not carried over).
//!
//! A save holds what a history was made from, not what it became: the scenario text, its seed, the orders given and
//! the year reached, with a digest of the state then. Loading plays the history again from year 0, which the engine
//! does the same way every time, and refuses the file if the digest it reaches differs (a changed engine or file).
//! This keeps every part of the engine out of the format: no part has to be written down or read back, so the
//! format does not change when a part does. (Snapshots to skip the replay can be added to the format later.)

use serde_json::{json, Value};

use crate::blake2b::digest;
use crate::engine::{Engine, Order};
use crate::events::Command;
use crate::realms::Command as RealmCommand;

pub const FORMAT: i64 = 1;

/// A short fingerprint of the state of a history: people, places, realms, annals, languages and dress.
pub fn fingerprint(e: &Engine) -> String {
    let mut bytes: Vec<u8> = Vec::new();
    bytes.extend(e.year.to_le_bytes());
    bytes.extend(e.peoples.people.pop.iter().flat_map(|p| p.to_le_bytes()));
    bytes.extend(e.peoples.people.farming.iter().flat_map(|p| p.to_le_bytes()));
    bytes.extend(e.comm.iter().flat_map(|c| c.to_le_bytes()));
    let towns = &e.settlements.towns;
    bytes.extend((towns.len() as u64).to_le_bytes());
    bytes.extend(towns.iter().flat_map(|t| (t.size.to_le_bytes()).into_iter().chain((t.abandoned).to_le_bytes())));
    bytes.extend((e.realms.annals.log.len() as u64).to_le_bytes());
    bytes.extend((e.realms.realms.len() as u64).to_le_bytes());
    bytes.extend((e.tongues.languages.len() as u64).to_le_bytes());
    bytes.extend(e.culture.state().to_string().into_bytes());
    let d = digest(&bytes, 32, [0; 16]);
    d.iter().take(4).map(|w| format!("{w:016x}")).collect()
}

fn order_value(year: i64, order: &Order) -> Value {
    match order {
        Order::Event(c) => json!({"year": year, "kind": "event", "type": c.kind, "row": c.row, "at": c.at,
            "size": c.size, "month": c.month, "settlement": c.settlement, "rise": c.rise, "wetness": c.wetness}),
        Order::Realm(RealmCommand::Unrest { realm, amount }) => {
            json!({"year": year, "kind": "unrest", "realm": realm, "amount": amount})
        }
        Order::Realm(RealmCommand::War { realm, against }) => {
            json!({"year": year, "kind": "war", "realm": realm, "against": against})
        }
        Order::Realm(RealmCommand::Prophet { settlement }) => {
            json!({"year": year, "kind": "prophet", "settlement": settlement})
        }
    }
}

fn order_of(v: &Value) -> Result<(i64, Order), String> {
    let year = v["year"].as_i64().ok_or("an order has no year")?;
    let at = |k: &str| v[k].as_u64().map(|x| x as usize);
    let order = match v["kind"].as_str() {
        Some("event") => Order::Event(Command {
            kind: at("type").ok_or("an event order has no type")?,
            row: at("row"),
            at: v["at"].as_array().and_then(|a| Some((a.first()?.as_f64()?, a.get(1)?.as_f64()?))),
            size: v["size"].as_i64(),
            month: v["month"].as_i64(),
            settlement: at("settlement"),
            rise: v["rise"].as_bool(),
            wetness: v["wetness"].as_f64(),
            why: None,
        }),
        Some("unrest") => Order::Realm(RealmCommand::Unrest {
            realm: at("realm").ok_or("no realm")?,
            amount: v["amount"].as_f64().unwrap_or(0.0),
        }),
        Some("war") => Order::Realm(RealmCommand::War {
            realm: at("realm").ok_or("no realm")?,
            against: at("against").ok_or("no rival")?,
        }),
        Some("prophet") => Order::Realm(RealmCommand::Prophet { settlement: at("settlement").ok_or("no place")? }),
        other => return Err(format!("an order of an unknown kind: {other:?}")),
    };
    Ok((year, order))
}

/// What to write for a history: with the scenario's own text, so a save stands alone.
pub fn save(e: &Engine, scenario_text: &str) -> Value {
    json!({
        "format": FORMAT,
        "engine": env!("CARGO_PKG_VERSION"),
        "scenario": scenario_text,
        "seed": e.seed,
        "year": e.year,
        "orders": e.orders.iter().map(|(y, o)| order_value(*y, o)).collect::<Vec<_>>(),
        "digest": fingerprint(e),
    })
}

/// The orders and year of a save; its format must be this one.
pub fn read(v: &Value) -> Result<(Vec<(i64, Order)>, i64, String), String> {
    match v["format"].as_i64() {
        Some(FORMAT) => {}
        Some(other) => return Err(format!("a save of format {other}; this engine reads format {FORMAT}")),
        None => return Err("not a save: it has no format".into()),
    }
    let orders = v["orders"].as_array().map_or(Ok(Vec::new()), |a| a.iter().map(order_of).collect())?;
    Ok((orders, v["year"].as_i64().ok_or("no year")?, v["digest"].as_str().unwrap_or("").to_string()))
}

/// Play the saved history again to its year, and say whether it came out the same.
pub fn replay(e: &mut Engine, orders: Vec<(i64, Order)>, year: i64, digest: &str) -> Result<(), String> {
    e.orders = orders;
    while e.year < year {
        e.step();
    }
    let now = fingerprint(e);
    if !digest.is_empty() && now != digest {
        return Err(format!("the history played again differs from the save (digest {now}, saved {digest})"));
    }
    Ok(())
}
