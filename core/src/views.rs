//! The history views that read the engine's present together with a recorded frame (Runner.log, Runner.network ...
//! in sim/engine.py). Each is called on the engine's thread.

use serde_json::{json, Map, Value};

use crate::engine::Engine;
use crate::events::TYPES;
use crate::frames::Frame;

fn r(v: f64, digits: i32) -> f64 {
    let k = 10f64.powi(digits);
    (v * k).round_ties_even() / k
}

fn at(e: &Engine, row: usize) -> Value {
    json!([r(e.world.lat[row], 2), r(e.world.lon[row], 2)])
}

/// The latest happenings that had begun by `until`.
pub fn events(e: &Engine, until: Option<i64>, most: usize) -> Value {
    let until = until.unwrap_or(e.year);
    let found: Vec<&crate::events::Event> = e.events.log.iter().filter(|x| x.year <= until).collect();
    let skip = found.len().saturating_sub(most);
    Value::Array(
        found[skip..]
            .iter()
            .map(|x| {
                let mut m = Map::new();
                m.insert("id".into(), json!(x.id));
                m.insert("type".into(), json!(TYPES[x.kind]));
                m.insert("year".into(), json!(x.year));
                m.insert("month".into(), json!(x.month));
                m.insert("lat".into(), json!(x.lat));
                m.insert("lon".into(), json!(x.lon));
                m.insert("row".into(), json!(x.row));
                m.insert("radius_km".into(), json!(x.radius_km));
                m.insert("size".into(), json!(x.size));
                m.insert("origin".into(), json!(x.origin));
                m.insert("causes".into(), Value::Array(x.causes.clone()));
                m.insert("effects".into(), Value::Object(x.effects.clone()));
                m.insert("name".into(), json!(x.name));
                m.insert("ended".into(), json!(x.ended));
                if let Some(s) = x.settlement {
                    m.insert("settlement".into(), json!(s));
                }
                if TYPES[x.kind] == "plague" {
                    let path: Vec<Value> = x
                        .path
                        .iter()
                        .map(|s| {
                            let mut h = Map::new();
                            h.insert("year".into(), json!(s.year));
                            h.insert("settlement".into(), json!(s.settlement));
                            h.insert("from".into(), json!(s.from));
                            h.insert("row".into(), json!(s.row));
                            for (key, place) in [("settlement", s.settlement), ("from", s.from)] {
                                if let Some(p) = place {
                                    let row = e.settlements.towns[p].row;
                                    h.insert(format!("{key}_at"), at(e, row));
                                }
                            }
                            Value::Object(h)
                        })
                        .collect();
                    m.insert("path".into(), Value::Array(path));
                }
                if TYPES[x.kind] == "sundering" {
                    m.insert("how".into(), json!(if x.rise == Some(true) { "rise" } else { "sink" }));
                    m.insert("rows".into(), json!(x.rows));
                }
                Value::Object(m)
            })
            .collect(),
    )
}

/// The settlements and routes of a recorded year, placed on the globe.
pub fn network(e: &Engine, f: &Frame) -> Value {
    let rows = f.rows();
    let mut places: Vec<Value> = f
        .towns
        .iter()
        .map(|p| json!({"id": p.id, "row": p.row, "size": f64::from(p.size).round_ties_even() as i64, "name": p.name,
                        "at": at(e, p.row)}))
        .collect();
    if let Some((under, _)) = &f.mining {
        for (q, p) in places.iter_mut().zip(&f.towns) {
            let (mut below, mut total) = (0.0f64, 0.0f64);
            for s in 0..f.species {
                let pop = f64::from(f.pop[s * rows + p.row]);
                below += f64::from(under[s * rows + p.row]) / 255.0 * pop;
                total += pop;
            }
            q["under"] = json!(r(below / total.max(1e-9), 2));
        }
    }
    let routes: Vec<Value> = match &f.routes {
        None => Vec::new(),
        Some(t) => (0..t.a.len())
            .map(|k| {
                let path: Vec<Value> = t.path[t.path_start[k] as usize..t.path_start[k + 1] as usize]
                    .iter()
                    .map(|&row| at(e, row as usize))
                    .collect();
                json!({"a": t.a[k], "b": t.b[k], "flow": r(f64::from(t.flow[k]), 3), "sea": t.sea[k],
                       "lane": t.lane[k], "path": path})
            })
            .collect(),
    };
    json!({"year": f.year, "places": places, "routes": routes, "ruins": ruins(e, f)})
}

/// The places founded by a recorded year and not lived in then, with the year each was forsaken.
fn ruins(e: &Engine, f: &Frame) -> Value {
    let living: std::collections::BTreeSet<usize> = f.towns.iter().map(|p| p.id).collect();
    let until = f.year;
    let mut out = Vec::new();
    for (i, t) in e.settlements.towns.iter().enumerate() {
        if t.founded > until || living.contains(&i) {
            continue;
        }
        let mut when: Option<i64> = None;
        if e.scenario.kingdoms.enabled {
            for &a in e.realms.annals.about_settlement(i) {
                let rec = &e.realms.annals.log[a];
                if rec.kind == "abandoned" && rec.year <= until {
                    when = Some(rec.year);
                }
            }
        } else if t.abandoned >= 0 && t.abandoned <= until {
            when = Some(t.abandoned);
        }
        let name = e.town_names.get(i).and_then(|n| n.as_ref()).filter(|n| n.year <= until).map(|n| n.name.clone());
        let sunk = t.drowned.as_ref().is_some_and(|d| d.year <= until && !d.rose.is_some_and(|y| y <= until));
        out.push(json!({"id": i, "row": t.row, "name": name, "abandoned": when, "at": at(e, t.row), "drowned": sunk}));
    }
    Value::Array(out)
}

/// The realms of a recorded year, the most peopled first.
pub fn realms(f: &Frame) -> Result<Value, String> {
    let Some((realms, _)) = &f.standing else { return Err("this scenario has no kingdoms".into()) };
    let mut out = realms.clone();
    let key = |v: &Value| (-(v["people"].as_f64().unwrap_or(0.0)), v["id"].as_i64().unwrap_or(0));
    out.sort_by(|a, b| key(a).partial_cmp(&key(b)).unwrap());
    Ok(Value::Array(out))
}

/// Every faith that had arisen by a recorded year; "towns" as they were then.
pub fn faiths(e: &Engine, f: &Frame) -> Result<Value, String> {
    let Some((_, then)) = &f.standing else { return Err("this scenario has no kingdoms".into()) };
    let until = f.year;
    let mut out = Vec::new();
    for mut v in crate::snapshot::faiths_list(&e.realms) {
        if v["founded"].as_i64().unwrap_or(0) > until {
            continue;
        }
        if until >= e.year {
            out.push(v);
            continue;
        }
        let id = v["id"].clone();
        if let Some(t) = then.iter().find(|x| x["id"] == id) {
            for (k, val) in t.as_object().unwrap() {
                v[k] = val.clone();
            }
            v["ended"] = Value::Null;
        } else {
            let ended = v["ended"].as_i64().filter(|&y| y <= until).unwrap_or(until);
            v["towns"] = json!(0);
            v["ended"] = json!(ended);
        }
        out.push(v);
    }
    Ok(Value::Array(out))
}
