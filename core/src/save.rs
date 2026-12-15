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
/// A save that also holds the state of the history (docs/snapshot-plan.md): the recipe as in format 1, so that it can
/// always be played again, and `state` saying what the state file next to it is. Opening uses the state when it can.
pub const FORMAT_STATE: i64 = 2;
/// Bumped whenever a part of the engine changes what it saves (a field added, removed or changed in meaning). A save
/// with another number is played again instead.
pub const STATE_VERSION: i64 = 1;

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

/// What to write for a history with its state: the save (format 2) and the state, deflated.
pub fn save_state(e: &Engine, scenario_text: &str) -> (Value, Vec<u8>) {
    use std::io::Write;
    let raw = e.state_save();
    let mut z = flate2::write::ZlibEncoder::new(Vec::new(), flate2::Compression::fast());
    z.write_all(&raw).expect("writing to memory");
    let z = z.finish().expect("writing to memory");
    let mut v = save(e, scenario_text);
    v["format"] = json!(FORMAT_STATE);
    v["state"] = json!({"version": STATE_VERSION, "raw": raw.len(), "bytes": z.len()});
    (v, z)
}

/// Whether a save's state (if it names one) is of the kind this engine reads.
pub fn state_wanted(v: &Value) -> bool {
    v["format"].as_i64() == Some(FORMAT_STATE) && v["state"]["version"].as_i64() == Some(STATE_VERSION)
}

/// Put a saved state into an engine just made for the save's scenario, and check it is the history that was saved.
pub fn open_state(e: &mut Engine, save: &Value, deflated: &[u8], year: i64, digest: &str) -> Result<(), String> {
    use std::io::Read;
    let raw_len = save["state"]["raw"].as_u64().ok_or("the save names no state size")? as usize;
    let mut raw = Vec::with_capacity(raw_len.min(1 << 30));
    flate2::read::ZlibDecoder::new(deflated).take(raw_len as u64 + 1).read_to_end(&mut raw).map_err(|e| format!("the saved state is damaged: {e}"))?;
    if raw.len() != raw_len {
        return Err("the saved state is not the size the save says".into());
    }
    e.state_load(&raw)?;
    if e.year != year {
        return Err(format!("the saved state is of year {}, not {year}", e.year));
    }
    let now = fingerprint(e);
    if !digest.is_empty() && now != digest {
        return Err(format!("the saved state differs from the save's digest ({now}, saved {digest})"));
    }
    Ok(())
}

/// The orders and year of a save; its format must be one of these.
pub fn read(v: &Value, longest: i64) -> Result<(Vec<(i64, Order)>, i64, String), String> {
    match v["format"].as_i64() {
        Some(FORMAT) | Some(FORMAT_STATE) => {}
        Some(other) => return Err(format!("a save of format {other}; this engine reads formats {FORMAT} and {FORMAT_STATE}")),
        None => return Err("not a save: it has no format".into()),
    }
    if let Some(seed) = v.get("seed") {
        if !seed.as_i64().is_some_and(|s| (0..2i64.pow(31)).contains(&s)) {
            return Err("the save's seed must be a whole number from 0 to 2147483647".into());
        }
    }
    let year = v["year"].as_i64().ok_or("no year")?;
    if !(0..=longest).contains(&year) {
        return Err(format!("the save's year must be from 0 to {longest}"));
    }
    let digest = v["digest"].as_str().filter(|d| !d.is_empty()).ok_or("the save has no digest to check it by")?.to_string();
    let orders = v["orders"].as_array().map_or(Ok(Vec::new()), |a| a.iter().map(order_of).collect())?;
    Ok((orders, year, digest))
}

/// Refuse orders that cannot belong to this world, before any is played (a hand-edited or damaged save).
pub fn vet(orders: &[(i64, Order)], e: &Engine, longest: i64) -> Result<(), String> {
    for (year, o) in orders {
        if !(1..=longest).contains(year) {
            return Err(format!("an order of year {year}: orders are for years 1 to {longest}"));
        }
        match o {
            Order::Event(c) => {
                if c.kind >= crate::events::TYPES.len() {
                    return Err(format!("an order of event type {}: there are {}", c.kind, crate::events::TYPES.len()));
                }
                if c.row.is_some_and(|r| r >= e.world.size) {
                    return Err("an order names a place this world does not have".into());
                }
                if c.size.is_some_and(|s| !(1..=4).contains(&s)) || c.month.is_some_and(|m| !(0..=11).contains(&m)) {
                    return Err("an order has a size or month out of range".into());
                }
                if c.at.is_some_and(|(a, b)| !a.is_finite() || !b.is_finite() || a.abs() > 90.0 || b.abs() > 180.0) {
                    return Err("an order has a place off the globe".into());
                }
            }
            Order::Realm(RealmCommand::War { realm, against }) if realm == against => {
                return Err("an order sets a realm at war with itself".into());
            }
            Order::Realm(RealmCommand::Unrest { amount, .. }) if !(*amount > 0.0 && *amount <= 2.0) => {
                return Err("an order has an unrest amount out of range".into());
            }
            _ => {}
        }
    }
    Ok(())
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
