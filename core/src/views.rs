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

fn lived_in(e: &Engine, i: usize, year: i64) -> bool {
    let t = &e.settlements.towns[i];
    if t.founded > year {
        return false;
    }
    let mut last: Option<&str> = None;
    if e.scenario.kingdoms.enabled {
        for &a in e.realms.annals.about_settlement(i) {
            let rec = &e.realms.annals.log[a];
            if rec.year <= year && matches!(rec.kind, "founded" | "abandoned" | "resettled") {
                last = Some(rec.kind);
            }
        }
    }
    if let Some(k) = last {
        return k != "abandoned";
    }
    let (gone, back) = (t.abandoned, t.resettled);
    !((0..=year).contains(&gone) && !(gone < back && back <= year))
}

fn drowned(e: &Engine, i: usize, until: i64) -> Value {
    match &e.settlements.towns[i].drowned {
        Some(d) if d.year <= until => {
            json!({"year": d.year, "event": d.event, "rose": d.rose.filter(|&r| r <= until)})
        }
        _ => Value::Null,
    }
}

/// The annals as sentences, oldest first, the last `most`: [{id, year, kind, text}].
pub fn chronicle(e: &Engine, year: Option<i64>, realm: Option<usize>, most: usize) -> Result<Value, String> {
    if !e.scenario.kingdoms.enabled {
        return Err("this scenario has no kingdoms".into());
    }
    if realm.is_some_and(|r| r >= e.realms.realms.len()) {
        return Err("no such realm".into());
    }
    let book = e.book();
    let teller = crate::chronicle::Teller::new(&book);
    let lines = teller.chronicle(None, Some(year.unwrap_or(e.year)), realm, most);
    Ok(Value::Array(lines.into_iter().map(|(id, y, kind, text)| json!({"id": id, "year": y, "kind": kind, "text": text})).collect()))
}

/// A settlement's story and, for a ruin, why it fell, as it stood in a recorded year.
pub fn story(e: &Engine, f: &Frame, i: usize) -> Result<Value, String> {
    let towns = &e.settlements.towns;
    if i >= towns.len() {
        return Err("no such settlement".into());
    }
    let t = &towns[i];
    let until = f.year;
    let past = until < e.year;
    if past && t.founded > until {
        return Err(format!("that settlement was not founded until year {}", t.founded));
    }
    let living = lived_in(e, i, until);
    let size = f.towns.iter().find(|p| p.id == i).map_or(0, |p| f64::from(p.size).round_ties_even() as i64);
    let naming = e.town_names.get(i).and_then(|n| n.as_ref());
    let named = naming.filter(|n| n.year <= until);
    if !e.scenario.kingdoms.enabled {
        let abandoned = if living { None } else { (0..=until).contains(&t.abandoned).then_some(t.abandoned) };
        let item = json!({"id": i, "name": named.map(|n| &n.name), "meaning": named.map(|n| &n.meaning),
            "language": named.map(|n| &n.language), "founded": t.founded, "size": size, "realm": null, "faith": null,
            "abandoned": abandoned, "drowned": drowned(e, i, until)});
        let mut lines = vec![json!({"id": null, "year": t.founded, "kind": "founded", "text": "It was founded."})];
        if let Some(year) = abandoned {
            let fell = t.fell.as_ref();
            let eid = fell
                .filter(|f| matches!(f.cause.as_str(), "destroyed" | "drowned"))
                .and_then(|f| f.shock.as_ref())
                .and_then(|s| s.cause.event)
                .unwrap_or(-1);
            let name = (eid >= 0).then(|| e.events.log.get(eid as usize).map(|x| x.name.clone())).flatten().filter(|n| !n.is_empty());
            let mut line = json!({"id": null, "year": year, "kind": "abandoned", "text": "It was abandoned."});
            if let Some(n) = name {
                let sank = fell.is_some_and(|f| f.cause == "drowned");
                line["text"] = json!(if sank { format!("It sank beneath the sea in {n}.") } else { format!("It was destroyed by {n}.") });
                line["event"] = json!(eid);
            }
            lines.push(line);
        }
        return Ok(json!({"settlement": item, "story": lines, "why": null, "year": until, "kingdoms": false}));
    }
    let book = e.book();
    let teller = crate::chronicle::Teller::new(&book);
    let mut lines: Vec<Value> = teller
        .story(i)
        .into_iter()
        .map(|(id, y, kind, text)| json!({"id": id, "year": y, "kind": kind, "text": text}))
        .collect();
    let rs = &e.realms;
    let records: Vec<&Value> = {
        let mut v: Vec<&Value> = book.about_town_records(i);
        v.sort_by_key(|a| (a["year"].as_i64().unwrap_or(0), a["id"].as_u64().unwrap_or(0)));
        v
    };
    let fell: Vec<&Value> = records.iter().copied().filter(|a| a["kind"] == "abandoned").collect();
    let mut why = if t.abandoned >= 0 && !fell.is_empty() { teller.why(fell[fell.len() - 1], i) } else { Value::Null };
    let owner = rs.owner.get(i).copied().filter(|&o| o >= 0);
    let faith = rs.belief.held.get(i).copied().filter(|&h| h >= 0);
    let mut item = json!({"id": i, "name": naming.map(|n| &n.name), "meaning": naming.map(|n| &n.meaning),
        "language": naming.map(|n| &n.language), "founded": t.founded,
        "abandoned": if t.abandoned >= 0 { json!(t.abandoned) } else { Value::Null },
        "size": f64::from(t.size as f32).round_ties_even() as i64, "realm": owner, "faith": faith});
    if past {
        lines.retain(|l| l["year"].as_i64().unwrap_or(0) <= until);
        item["size"] = json!(size);
        if named.is_none() {
            item["name"] = Value::Null;
            item["meaning"] = Value::Null;
            item["language"] = Value::Null;
        }
        let (o, h) = f.realms.as_ref().map_or((-1, -1), |(o, h)| (i64::from(o[t.row]), i64::from(h[t.row])));
        item["realm"] = if living && o >= 0 { json!(o) } else { Value::Null };
        item["faith"] = if living && h >= 0 { json!(h) } else { Value::Null };
        item["abandoned"] = Value::Null;
        why = Value::Null;
        if !living {
            let gone: Vec<&Value> = fell.iter().copied().filter(|a| a["year"].as_i64().unwrap_or(0) <= until).collect();
            if let Some(last) = gone.last() {
                item["abandoned"] = last["year"].clone();
                why = teller.why(last, i);
            }
        }
    }
    item["drowned"] = drowned(e, i, until);
    Ok(json!({"settlement": item, "story": lines, "why": why, "year": until, "kingdoms": true}))
}

/// One realm with its rulers, wars and finances, as it stood in a recorded year (Runner.realm and realm_view).
pub fn realm(e: &Engine, f: &Frame, number: usize) -> Result<Value, String> {
    use crate::snapshot::{realm_public, ruler_detail, war_json};
    if !e.scenario.kingdoms.enabled {
        return Err("this scenario has no kingdoms".into());
    }
    let rs = &e.realms;
    if number >= rs.realms.len() {
        return Err("no such realm".into());
    }
    let x = &rs.realms[number];
    let until = f.year;
    let mut out = realm_public(rs, number);
    out["rulers"] = Value::Array(x.rulers.iter().map(|&k| ruler_detail(rs, k)).collect());
    let mut wars: Vec<Value> = x.wars.iter().map(|&w| war_json(rs, w)).collect();
    for w in &mut wars {
        let (a, b) = (w["a"].as_u64().unwrap_or(0) as usize, w["b"].as_u64().unwrap_or(0) as usize);
        w["a_name"] = json!(rs.realms[a].name);
        w["b_name"] = json!(rs.realms[b].name);
    }
    out["wars"] = Value::Array(wars);
    out["members"] = if x.ended.is_none() { json!(rs.members(number)) } else { json!([]) };
    let present = until >= e.year;
    if !x.order.regime.is_empty() {
        let order = &x.order;
        let banking = e.economy.as_ref().is_some_and(|c| c.knows(x.capital, "banking"));
        let bank = if banking { crate::politics::DEBT_BANKING } else { crate::politics::DEBT_NO_BANKING };
        let debt_limit = rs.mods(number).debt.max(0.0) * bank * order.income;
        let last = order.last.unwrap_or((0.0, 0.0));
        let law = e.economy.as_ref().is_some_and(|c| c.knows(x.capital, "code-of-law"));
        let fx = rs.realm_effect(number, e.year, law);
        let mut development = serde_json::Map::new();
        if let Some(eco) = &e.economy {
            if x.ended.is_none() {
                let members = rs.members(number);
                if !members.is_empty() {
                    let mean = members.iter().map(|&i| eco.place_wealth(i)).sum::<f64>() / members.len() as f64;
                    development.insert("mean_wealth".into(), json!(r(mean, 3)));
                }
                if let Some(k) = eco.known.get(x.capital) {
                    development.insert("techs_at_capital".into(), json!(k.iter().filter(|&&b| b).count()));
                }
            }
        }
        development.insert("effects".into(), json!({"learn": r(fx.learn, 3), "trade": r(fx.trade, 3),
            "border": r(fx.border, 3), "growth": r(fx.growth, 3), "farm": r(fx.farm, 3), "wealth": r(fx.wealth, 3)}));
        development.insert("bankruptcy_drag".into(), json!(r(rs.drag(number, e.year), 3)));
        let flows: serde_json::Map<String, Value> = order.flows.iter().map(|(k, v)| (k.clone(), json!(r(*v, 1)))).collect();
        out["treasury"] = json!(r(order.treasury, 1));
        out["income_year"] = json!(r(order.income, 1));
        out["income_turn"] = json!(r(last.0, 1));
        out["expenses_turn"] = json!(r(last.1, 1));
        out["flows"] = Value::Object(flows);
        out["debt_limit"] = json!(r(debt_limit, 1));
        out["regime_log"] = json!(order.regime_log.iter().map(|(y, k)| json!([y, k])).collect::<Vec<_>>());
        out["stance_log"] = json!(order.stance_log.iter().map(|(y, k)| json!([y, k])).collect::<Vec<_>>());
        out["kin"] = Value::Array(order.kin.iter().map(|(realm, house, year, ruler)| json!({"realm": realm,
            "house": house, "year": year, "ruler": ruler})).collect());
        out["development"] = Value::Object(development);
        out["debt"] = json!(r((-order.treasury).max(0.0), 1));
    }
    out["year"] = json!(until);
    out["emblem"] = Value::Null;
    let town = |i: usize| {
        e.town_names.get(i).and_then(|n| n.as_ref()).filter(|n| n.year <= until).map(|n| n.name.clone())
    };
    if present {
        out["standing"] = json!(x.ended.is_none());
        out["capital_name"] = json!(town(x.capital));
        return Ok(out);
    }
    // a past year: what the realm's own records give; money and members are not recorded
    let then = f.standing.as_ref().and_then(|(l, _)| l.iter().find(|v| v["id"].as_u64() == Some(number as u64)));
    out["standing"] = json!(then.is_some());
    match then {
        Some(t) => {
            for (k, v) in t.as_object().unwrap() {
                out[k] = v.clone();
            }
        }
        None if x.founded > until => {
            out["ended"] = Value::Null;
            out["end"] = Value::Null;
        }
        None => {}
    }
    out["members"] = json!([]);
    for k in ["treasury", "income_year", "income_turn", "expenses_turn", "flows", "debt_limit", "debt", "development"] {
        if out.get(k).is_some() {
            out[k] = Value::Null;
        }
    }
    let at = |log: &[(i64, String)]| log.iter().filter(|(y, _)| *y <= until).last().map(|(_, k)| k.clone());
    if let Some(g) = at(&x.order.regime_log) {
        out["regime"] = json!(g);
    }
    if let Some(g) = at(&x.order.stance_log) {
        out["stance"] = json!(g);
    }
    let rulers: Vec<Value> = out["rulers"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|v| v["crowned"].as_i64().unwrap_or(0) <= until)
        .cloned()
        .map(|mut v| {
            if v["died"].as_i64().is_some_and(|d| d > until) {
                v["died"] = Value::Null;
                v["end"] = Value::Null;
                v["epithet"] = Value::Null;
                v["full_name"] = json!(crate::snapshot::ruler_name(&rs.rulers[v["id"].as_u64().unwrap_or(0) as usize]));
            }
            v
        })
        .collect();
    out["rulers"] = Value::Array(rulers);
    let wars: Vec<Value> = out["wars"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|v| v["began"].as_i64().unwrap_or(0) <= until)
        .cloned()
        .map(|mut v| {
            if v["ended"].as_i64().is_some_and(|y| y > until) {
                v["ended"] = Value::Null;
                v["outcome"] = Value::Null;
                v["dead"] = Value::Null;
            }
            v
        })
        .collect();
    out["wars"] = Value::Array(wars);
    out["capital_name"] = json!(town(x.capital));
    Ok(out)
}

/// The languages spoken in a recorded year, the most spoken first.
pub fn languages(f: &Frame) -> Value {
    let mut out = f.languages.clone();
    out.sort_by_key(|v| std::cmp::Reverse(v["speakers"].as_i64().unwrap_or(0)));
    Value::Array(out)
}

/// Every language there has been, with its parent.
pub fn tree(e: &Engine) -> Value {
    Value::Array(
        e.tongues
            .languages
            .iter()
            .enumerate()
            .map(|(i, l)| {
                json!({"id": i, "name": l.name, "parent": if l.parent >= 0 { json!(l.parent) } else { Value::Null },
                    "born": l.born, "died": if l.died >= 0 { json!(l.died) } else { Value::Null },
                    "species": l.species, "speakers": l.speakers.round_ties_even() as i64})
            })
            .collect(),
    )
}

const STAGES: [&str; 4] = ["rafts", "boats", "sailing ships", "ocean-going ships"];

fn land_change(f: &Frame) -> Vec<i8> {
    let g = &f.ground;
    let mut out = vec![0i8; g.bundle_cells];
    if g.changed {
        for (k, &d) in g.drowned.iter().enumerate() {
            if d {
                out[g.cells[k] as usize] = 1;
            }
        }
        for &c in &g.risen_cells {
            out[c] = 2;
        }
    }
    out
}

/// How the land stood in a recorded year: cells drowned and cells risen.
pub fn land(f: &Frame) -> Value {
    let change = land_change(f);
    let pick = |v: i8| -> Vec<usize> { change.iter().enumerate().filter(|(_, &c)| c == v).map(|(i, _)| i).collect() };
    json!({"year": f.year, "drowned": pick(1), "risen": pick(2)})
}

/// What one map cell held in a recorded year.
pub fn place(e: &Engine, f: &Frame, cell: i64) -> Result<Value, String> {
    if cell < 0 || cell as usize >= e.bundle.cells {
        return Err("no such cell".into());
    }
    let cell = cell as usize;
    let row = e.bundle.land_row[cell];
    if row < 0 {
        return Ok(json!({"land": false, "risen": land_change(f)[cell] == 2}));
    }
    let row = row as usize;
    if f.ground.drowned[row] {
        return Ok(json!({"land": false, "drowned": true, "year": f.year}));
    }
    let rows = f.rows();
    let names: std::collections::BTreeMap<i64, &str> =
        e.tongues.languages.iter().enumerate().map(|(i, l)| (i as i64, l.name.as_str())).collect();
    let present = f.year == e.year;
    let mut groups = Vec::new();
    for (s, sp) in e.scenario.species.iter().enumerate() {
        let people = f64::from(f.pop[s * rows + row]);
        if people <= 0.0 {
            continue;
        }
        let tongue = i64::from(f.language[row]);
        let place_name = if present {
            let n = e.tongues.name_of[s * rows + row];
            if n >= 0 && e.tongues.names[n as usize].dormant < 0 {
                let name = &e.tongues.names[n as usize];
                let lang = name.lang;
                json!({"name": e.tongues.spell_name(&name.form, name.found), "meaning": name.meaning,
                    "given": name.given, "language": if lang >= 0 { json!(e.tongues.languages[lang as usize].name) } else { Value::Null },
                    "original": e.tongues.spell_name(&name.original, if lang >= 0 { e.tongues.languages[lang as usize].found } else { None })})
            } else {
                Value::Null
            }
        } else {
            Value::Null
        };
        groups.push(json!({"species": sp.name, "people": people.round_ties_even() as i64,
            "farming": r(f64::from(f.farming[s * rows + row]) / 255.0, 2), "language": tongue,
            "language_name": names.get(&tongue), "place_name": place_name}));
    }
    let town = f.towns.iter().find(|p| p.row == row)
        .map(|p| json!({"id": p.id, "name": p.name, "size": f64::from(p.size).round_ties_even() as i64}));
    let since = f.farmed_since[row];
    let mut mined = Vec::new();
    if let Some((under, output)) = &f.mining {
        let below: f64 = (0..f.species).map(|s| f64::from(under[s * rows + row]) / 255.0 * f64::from(f.pop[s * rows + row])).sum();
        if below >= 1.0 {
            mined.push(format!("Living under the mountain: some {} people.", crate::chronicle::commas_pub(below.round_ties_even() as i64)));
        }
        if let Some(m) = &e.mining {
            if output[row] > 0 && m.kind[row] >= 0 {
                mined.push(format!("Mines here are worked for {}.", m.kinds[m.kind[row] as usize].to_lowercase()));
            }
        }
    }
    Ok(json!({"land": true, "year": f.year, "groups": groups, "town": town, "mining": mined,
        "seafaring": f.sea.as_ref().filter(|s| s[row] >= 0).map(|s| STAGES[s[row] as usize]),
        "magic": r(f64::from(f.magic[row]) / 255.0, 2), "strain": r(f64::from(f.strain[row]) / 255.0, 2),
        "farmed_since": if since >= 0 { json!(since) } else { Value::Null }}))
}

fn spelt(e: &Engine, lid: usize, words: &[Vec<u8>], at: &[usize]) -> Vec<String> {
    let scheme = e.tongues.kit.scheme(e.tongues.languages[lid].found);
    at.iter().map(|&m| crate::spelling::spell(words.get(m).map_or(&[][..], Vec::as_slice), scheme, false)).collect()
}

/// The same meanings in several languages, as they are spoken in the present year.
pub fn words(e: &mut Engine, languages: &[i64], count: usize) -> Result<Value, String> {
    use crate::words::MEANINGS;
    if !(1..=8).contains(&languages.len()) {
        return Err("choose one to eight languages".into());
    }
    let n = e.tongues.languages.len() as i64;
    if languages.iter().any(|&i| !(0..n).contains(&i)) {
        return Err("no such language".into());
    }
    let count = count.min(MEANINGS.len());
    let at: Vec<usize> = (0..count).collect();
    let meanings: Vec<&str> = MEANINGS[..count].to_vec();
    let mut columns = Vec::new();
    for &i in languages {
        let lid = i as usize;
        let lex = e.tongues.lexicon_of(lid);
        let ws = crate::wordcraft::words_of(&lex.0);
        columns.push(json!({"id": i, "name": e.tongues.languages[lid].name, "words": spelt(e, lid, &ws, &at)}));
    }
    let loans = |e: &Engine, a: i64, b: i64| -> Vec<&'static str> {
        // words b borrowed from a along trade contacts that it still holds
        let events: std::collections::BTreeSet<i64> =
            e.tongues.loan_log.iter().filter(|r| r[2] == a && r[6] == 2).map(|r| r[7]).collect();
        let (_, _, loan) = e.tongues.lexicon_of(b as usize);
        (0..MEANINGS.len()).filter(|&m| loan.get(m).is_some_and(|l| events.contains(l))).map(|m| MEANINGS[m]).take(6).collect()
    };
    let mut pairs = Vec::new();
    for (k, &a) in languages.iter().enumerate() {
        for &b in &languages[k + 1..] {
            let (la, lb) = (e.tongues.lexicon_of(a as usize), e.tongues.lexicon_of(b as usize));
            let root = la.1.iter().zip(&lb.1).map(|(x, y)| x == y).collect::<Vec<_>>();
            let m = root.len().max(1) as f64;
            let inherited = root.iter().enumerate().filter(|&(i, &r)| r && la.2.get(i) == lb.2.get(i)).count() as f64;
            let borrowed = root.iter().enumerate().filter(|&(i, &r)| r && la.2.get(i) != lb.2.get(i)).count() as f64;
            let intel = e.tongues.intelligibility((&la.0, &la.1), (&lb.0, &lb.1));
            pairs.push(json!({"a": a, "b": b, "shared": r(inherited / m, 3), "borrowed": r(borrowed / m, 3),
                "intelligibility": r(intel, 3), "traded": [loans(e, a, b), loans(e, b, a)]}));
        }
    }
    Ok(json!({"year": e.year, "meanings": meanings, "languages": columns, "pairs": pairs}))
}

/// A short English sentence put into a language.
pub fn phrase(e: &Engine, language: i64, text: &str) -> Result<Value, String> {
    let clause = crate::grammar::parse(text)?;
    if language < 0 || language as usize >= e.tongues.languages.len() {
        return Err("no such language".into());
    }
    let mut wider = crate::wider::Wider::new(&e.tongues);
    let g = crate::grammar::Grammar::new(&e.tongues, &mut wider, language as usize)?;
    let said = g.say(&e.tongues, &clause);
    Ok(json!({"year": e.year, "language": e.tongues.languages[language as usize].name, "text": said.text,
        "words": said.words, "gloss": said.gloss, "grammar": g.describe()}))
}

const AGES: [&str; 6] = ["Foraging", "Farming", "Bronze", "Iron", "Steel", "Industry"];

/// float32 per bundle cell: the wealth of the place whose hinterland the cell lies in; NaN elsewhere.
pub fn wealth(f: &Frame) -> Result<Vec<f32>, String> {
    let Some(econ) = &f.econ else { return Err("this scenario has no economy".into()) };
    let rows = f.rows();
    let mut values = vec![f32::NAN; rows];
    for (r, &at) in econ.hinterland.iter().enumerate() {
        if at != 65535 {
            values[r] = f32::from(econ.wealth[at as usize]) / 255.0;
        }
    }
    for (k, p) in f.towns.iter().enumerate() {
        values[p.row] = f32::from(econ.wealth[k]) / 255.0;
    }
    let mut out = vec![f32::NAN; f.ground.bundle_cells];
    for r in 0..rows {
        if !f.ground.drowned[r] {
            out[f.ground.cells[r] as usize] = values[r];
        }
    }
    Ok(out)
}

/// The technologies as of a recorded year: where each is known, and the year and way it was first learned.
pub fn economy(e: &Engine, f: &Frame) -> Value {
    let (Some(eco), Some(econ)) = (&e.economy, &f.econ) else { return json!({"enabled": false, "techs": []}) };
    let until = f.year;
    let tables = crate::goods::tables();
    let rows: Vec<Value> = tables
        .techs
        .iter()
        .enumerate()
        .map(|(i, t)| {
            let first = eco.first.get(&t.id).filter(|x| x.year <= until).map(|x| {
                let place = e.town_names.get(x.place).and_then(|n| n.as_ref()).map(|n| n.name.clone());
                json!({"year": x.year, "how": crate::economy::Economy::how_name(x.how), "place": place})
            });
            let hows = ["local", "trade", "spread", "inspired", "cascade"];
            let ways: serde_json::Map<String, Value> = econ
                .counts
                .get(&t.id)
                .map(|c| hows.iter().zip(c).filter(|(_, &n)| n > 0).map(|(h, &n)| ((*h).to_string(), json!(n))).collect())
                .unwrap_or_default();
            json!({"id": t.id, "name": t.name, "age": AGES[t.age], "age_index": t.age,
                "places": econ.tech_places[i], "first": first, "ways": ways})
        })
        .collect();
    json!({"enabled": true, "year": until, "places": f.towns.len(), "recorded": until < e.year, "lost": econ.lost,
        "now": until >= e.year, "techs": rows})
}

/// The places that know one technology in a recorded year: id, name and wealth of each.
pub fn tech_places(e: &Engine, f: &Frame, tech: &str) -> Result<Value, String> {
    let Some(econ) = &f.econ else { return Ok(json!({"enabled": false, "places": []})) };
    let Some(t) = crate::goods::tables().techs.iter().position(|x| x.id == tech) else { return Err("no such technology".into()) };
    let places: Vec<Value> = f
        .towns
        .iter()
        .enumerate()
        .filter(|(k, _)| econ.know[*k][t])
        .map(|(k, p)| {
            let name = e.town_names.get(p.id).and_then(|n| n.as_ref()).map(|n| n.name.clone());
            json!({"id": p.id, "name": name, "wealth": r(f64::from(econ.wealth[k]) / 255.0, 3)})
        })
        .collect();
    Ok(json!({"enabled": true, "year": f.year, "tech": tech, "places": places}))
}

/// Wealth, arms, technologies known and the three best goods of one settlement.
pub fn place_economy(e: &Engine, f: &Frame, i: usize) -> Result<Value, String> {
    let Some(eco) = &e.economy else { return Ok(json!({"enabled": false})) };
    if i >= e.settlements.towns.len() {
        return Err("no such settlement".into());
    }
    if e.settlements.towns[i].founded > f.year {
        return Err("that settlement was not yet founded".into());
    }
    let tables = crate::goods::tables();
    let of = tables.techs.len();
    if i >= eco.known.len() {
        return Ok(json!({"enabled": true, "wealth": null, "arms": null, "techs": 0, "of": of, "goods": []}));
    }
    let known = eco.known[i].iter().filter(|&&b| b).count();
    let present = f.year >= e.year;
    let (wealth, arms, goods) = if present {
        let names: Vec<&str> = tables.goods.iter().map(|g| g.name.as_str()).chain(tables.recipes.iter().map(|g| g.name.as_str())).collect();
        let sup = &eco.sup[i];
        let worth = eco.worth();
        let mut order: Vec<usize> = (0..sup.len()).collect();
        order.sort_by(|&a, &b| (f64::from(sup[b]) * worth[b]).total_cmp(&(f64::from(sup[a]) * worth[a])));
        let best: Vec<&str> = order.into_iter().take(3).filter(|&k| sup[k] > 0.05).map(|k| names[k]).collect();
        (json!(r(eco.place_wealth(i), 3)), json!(r(eco.place_arms(i), 3)), json!(best))
    } else {
        let k = f.towns.iter().position(|p| p.id == i);
        let w = k.and_then(|k| f.econ.as_ref().map(|c| r(f64::from(c.wealth[k]) / 255.0, 3)));
        (json!(w), Value::Null, json!([]))
    };
    let known = if present { known } else {
        f.towns.iter().position(|p| p.id == i).and_then(|k| f.econ.as_ref().map(|c| c.know[k].iter().filter(|&&b| b).count())).unwrap_or(0)
    };
    Ok(json!({"enabled": true, "wealth": wealth, "arms": arms, "techs": known, "of": of, "goods": goods}))
}

/// The anomaly now and its course over the whole history so far, with the spells.
pub fn climate(e: &Engine, f: &Frame) -> Value {
    let Some(c) = &e.climate else { return json!({"enabled": false}) };
    let until = f.year;
    let (dt, dr) = c.anomaly(until);
    let spells: Vec<Value> = c
        .spells(until)
        .iter()
        .map(|s| {
            let kind = match s.kind {
                crate::climate::Kind::Cold => "cold",
                crate::climate::Kind::Warm => "warm",
                crate::climate::Kind::Dry => "dry",
                crate::climate::Kind::Wet => "wet",
            };
            json!({"kind": kind, "start": s.start, "end": s.end, "degrees": r(s.degrees, 2), "rain": r(s.rain, 2)})
        })
        .collect();
    let mut years: Vec<i64> = (0..=until).step_by(10).collect();
    if years.last() != Some(&until) {
        years.push(until);
    }
    let series: Vec<Value> = years.iter().map(|&y| {
        let (a, b) = c.anomaly(y);
        json!([y, r(a, 3), r(b, 4)])
    }).collect();
    json!({"enabled": true, "year": until, "degrees": r(dt, 2), "rain": r(dr, 3), "spells": spells, "series": series})
}

/// Realms standing by regime, now and over time to then.
pub fn regime_strip(e: &Engine, f: &Frame) -> Value {
    use crate::snapshot::REGIMES;
    if !e.scenario.kingdoms.enabled || e.realms.politics.is_none() {
        return json!({"enabled": false});
    }
    let until = f.year;
    let step = (until / 80).max(1);
    let mut years: Vec<i64> = (0..=until).step_by(step as usize).collect();
    if years.last() != Some(&until) {
        years.push(until);
    }
    let mut counts = vec![vec![0usize; years.len()]; REGIMES.len()];
    let mut changes = 0;
    for realm in &e.realms.realms {
        let log = &realm.order.regime_log;
        if log.is_empty() {
            continue;
        }
        changes += log[1..].iter().filter(|(y, _)| *y <= until).count();
        for (i, &y) in years.iter().enumerate() {
            if realm.founded <= y && realm.ended.is_none_or(|x| x > y) {
                let here = log.iter().rev().find(|(yr, _)| *yr <= y).map_or(&log[0].1, |(_, k)| k);
                if let Some(k) = REGIMES.iter().position(|g| g.0 == here) {
                    counts[k][i] += 1;
                }
            }
        }
    }
    let used: Vec<Value> = REGIMES
        .iter()
        .enumerate()
        .filter(|(k, _)| counts[*k].iter().any(|&n| n > 0))
        .map(|(k, g)| json!({"key": g.0, "label": g.1, "title": g.2, "code": k + 1,
            "now": counts[k].last(), "counts": counts[k]}))
        .collect();
    json!({"enabled": true, "year": until, "years": years, "changes": changes, "regimes": used})
}

/// The realm layer coloured by regime: 1 + the regime's place in the table, 0 unruled, NaN sea.
pub fn regime_values(f: &Frame) -> Result<Vec<f32>, String> {
    use crate::snapshot::REGIMES;
    let owned = f.layer("realm", -1)?;
    let Some((realms, _)) = &f.standing else { return Err("this scenario has no kingdoms".into()) };
    let of: std::collections::BTreeMap<i64, f32> = realms
        .iter()
        .filter_map(|v| {
            let k = REGIMES.iter().position(|g| Some(g.0) == v["regime"].as_str())?;
            Some((v["id"].as_i64()?, k as f32 + 1.0))
        })
        .collect();
    Ok(owned
        .iter()
        .map(|&v| if v.is_finite() && v > 0.0 { of.get(&(v as i64 - 1)).copied().unwrap_or(0.0) } else { v })
        .collect())
}

const HAZARD_KINDS: [&str; 6] = ["earthquake", "eruption", "flood", "river_moved", "sea_rose", "sea_fell"];
const DISEASE_KINDS: [&str; 4] = ["plague", "famine", "shortage", "migration"];
const INSTITUTIONS: [&str; 15] = ["customary-law", "code-of-law", "courts", "bureaucracy", "census", "taxation",
    "standing-army", "civil-service", "guilds", "banking", "universities", "parliament", "constitution", "public-health",
    "quarantine"];
const LIFE_WINDOW: i64 = 100;
const LIFE_MOST: usize = 40;
const MARK_WINDOW: i64 = 50;
const MARK_MOST: usize = 400;
const TROUBLES: [&str; 18] = ["earthquake", "eruption", "flood", "river_moved", "sea_rose", "sea_fell", "plague", "famine",
    "shortage", "battle", "taken", "rising", "coup", "unrest", "sundered", "realm_fell", "bankruptcy", "succession_crisis"];

fn at_settlement(e: &Engine, i: usize) -> Option<Value> {
    e.settlements.towns.get(i).map(|t| at(e, t.row))
}

/// One annal as the life and marks views tell it.
fn told(e: &Engine, teller: &crate::chronicle::Teller, a: &Value) -> Value {
    let text = teller.sentence(a);
    let f = &a["figures"];
    let dead = ["killed", "dead", "deaths"].iter().find_map(|k| f[k].as_f64().map(|_| f[k].clone()));
    let ss = a["settlements"].as_array().cloned().unwrap_or_default();
    let kind = a["kind"].as_str().unwrap_or("");
    json!({"id": a["id"], "year": a["year"], "kind": kind,
        "text": text.filter(|t| !t.is_empty()).unwrap_or_else(|| kind.replace('_', " ")),
        "dead": dead, "at": ss.first().and_then(|s| s.as_u64()).and_then(|s| at_settlement(e, s as usize)),
        "towns": ss.len()})
}

/// Where a record happened: its first town, else its first realm's capital.
fn where_of(e: &Engine, a: &Value) -> Option<Value> {
    for s in a["settlements"].as_array().into_iter().flatten() {
        if let Some(v) = s.as_u64().and_then(|s| at_settlement(e, s as usize)) {
            return Some(v);
        }
    }
    for r in a["realms"].as_array().into_iter().flatten() {
        if let Some(x) = r.as_u64().and_then(|r| e.realms.realms.get(r as usize)) {
            if let Some(v) = at_settlement(e, x.capital) {
                return Some(v);
            }
        }
    }
    None
}

/// The wars under way in a recorded year, and the troubles of the 50 years before it, for the map's badges.
pub fn marks(e: &Engine, f: &Frame) -> Value {
    let until = f.year;
    if !e.scenario.kingdoms.enabled {
        return json!({"year": until, "wars": [], "troubles": []});
    }
    let rs = &e.realms;
    let since = until - MARK_WINDOW;
    let cap = |r: usize| where_of(e, &json!({"realms": [r]}));
    let wars: Vec<Value> = rs
        .wars
        .iter()
        .enumerate()
        .filter(|(_, w)| w.began <= until && w.ended.is_none_or(|x| x > since))
        .map(|(i, w)| {
            let over = w.ended.is_some_and(|x| x <= until);
            json!({"id": i, "a": w.a, "b": w.b, "began": w.began, "ended": if over { json!(w.ended) } else { Value::Null },
                "outcome": if over { json!(w.outcome) } else { Value::Null },
                "a_name": rs.realms[w.a].name, "b_name": rs.realms[w.b].name, "a_at": cap(w.a), "b_at": cap(w.b)})
        })
        .collect();
    let book = e.book();
    let teller = crate::chronicle::Teller::new(&book);
    let mut troubles = Vec::new();
    for a in &book.log {
        let y = a["year"].as_i64().unwrap_or(0);
        if y <= since || !TROUBLES.contains(&a["kind"].as_str().unwrap_or("")) {
            continue;
        }
        if y > until {
            break;
        }
        let Some(place) = where_of(e, a) else { continue };
        let mut t = told(e, &teller, a);
        t["at"] = place;
        troubles.push(t);
    }
    let skip = troubles.len().saturating_sub(MARK_MOST);
    json!({"year": until, "window": MARK_WINDOW, "wars": wars, "troubles": troubles.split_off(skip)})
}

/// Hazards and disease near the year shown, deaths over time, and the realms by the institutions they know.
pub fn life(e: &Engine, f: &Frame) -> Value {
    let until = f.year;
    let book = if e.scenario.kingdoms.enabled { Some(e.book()) } else { None };
    let log: &[Value] = book.as_ref().map_or(&[], |b| b.log.as_slice());
    let teller = book.as_ref().map(crate::chronicle::Teller::new);
    let since = until - LIFE_WINDOW;
    let near: Vec<&Value> = log.iter().filter(|a| a["year"].as_i64().is_some_and(|y| since < y && y <= until)).collect();
    let tell = |kinds: &[&str]| -> Vec<Value> {
        let all: Vec<Value> = near
            .iter()
            .filter(|a| kinds.contains(&a["kind"].as_str().unwrap_or("")))
            .map(|a| told(e, teller.as_ref().unwrap(), a))
            .collect();
        all[all.len().saturating_sub(LIFE_MOST)..].to_vec()
    };
    let (hazards, sick) = if teller.is_some() { (tell(&HAZARD_KINDS), tell(&DISEASE_KINDS)) } else { (vec![], vec![]) };
    let step = ((until / 60) / 10 * 10).max(10);
    let bins: Vec<i64> = (0..=until).step_by(step as usize).collect();
    let (mut plague, mut famine) = (vec![0.0f64; bins.len()], vec![0.0f64; bins.len()]);
    let mut counts: std::collections::BTreeMap<String, i64> = std::collections::BTreeMap::new();
    for a in log {
        let y = a["year"].as_i64().unwrap_or(0);
        if y > until {
            continue;
        }
        let kind = a["kind"].as_str().unwrap_or("").to_string();
        *counts.entry(kind.clone()).or_default() += 1;
        if kind == "plague" || kind == "famine" {
            let n = ["dead", "killed", "deaths"].iter().find_map(|k| a["figures"][k].as_f64()).unwrap_or(0.0);
            let k = ((y / step) as usize).min(bins.len() - 1);
            if kind == "plague" { plague[k] += n } else { famine[k] += n }
        }
    }
    let count_of = |kinds: &[&str]| -> Value {
        Value::Object(kinds.iter().map(|k| ((*k).to_string(), json!(counts.get(*k).copied().unwrap_or(0)))).collect())
    };
    let any = |kinds: &[&str]| kinds.iter().any(|k| counts.contains_key(*k));
    json!({"year": until, "window": LIFE_WINDOW,
        "hazards": {"enabled": e.hazards.is_some() || any(&HAZARD_KINDS), "recent": hazards, "part": null,
            "counts": count_of(&HAZARD_KINDS)},
        "disease": {"enabled": e.disease.is_some() || any(&DISEASE_KINDS), "recent": sick, "part": null,
            "counts": count_of(&DISEASE_KINDS), "series": {"years": bins, "plague": plague, "famine": famine}},
        "institutions": institutions(e, f, log)})
}

fn institutions(e: &Engine, f: &Frame, log: &[Value]) -> Value {
    if !e.scenario.kingdoms.enabled {
        return json!({"enabled": false, "realms": []});
    }
    let until = f.year;
    let tables = crate::goods::tables();
    let have: Vec<(&str, usize)> = INSTITUTIONS
        .iter()
        .filter_map(|t| tables.techs.iter().position(|x| x.id == *t).filter(|_| e.economy.is_some()).map(|k| (*t, k)))
        .collect();
    let standing = f.standing.as_ref().map(|s| s.0.clone()).unwrap_or_default();
    let mut from_annals: std::collections::BTreeMap<i64, Vec<String>> = Default::default();
    for a in log {
        if a["kind"] == "institution" && a["year"].as_i64().is_some_and(|y| y <= until) {
            if let Some(r) = a["realms"].get(0).and_then(Value::as_i64) {
                from_annals.entry(r).or_default().push(a["figures"]["tech"].as_str().unwrap_or("?").to_string());
            }
        }
    }
    let mut rows: Vec<(i64, i64, Value)> = Vec::new();
    for r in &standing {
        let id = r["id"].as_i64().unwrap_or(0);
        let capital = r["capital"].as_u64().map(|c| c as usize);
        let mut known: Option<Vec<String>> = None;
        let mut source: Option<&str> = None;
        let j = capital.and_then(|c| f.towns.iter().position(|p| p.id == c));
        if let (Some(econ), Some(j)) = (&f.econ, j) {
            known = Some(have.iter().filter(|(_, k)| econ.know[j][*k]).map(|(t, _)| (*t).to_string()).collect());
            source = Some("capital");
        } else if until >= e.year {
            if let (Some(eco), Some(c)) = (&e.economy, capital) {
                if c < eco.known.len() {
                    known = Some(have.iter().filter(|(_, k)| eco.known[c][*k]).map(|(t, _)| (*t).to_string()).collect());
                    source = Some("capital");
                }
            }
        }
        if let Some(a) = from_annals.get(&id).filter(|a| !a.is_empty()) {
            let mut set: std::collections::BTreeSet<String> = known.clone().unwrap_or_default().into_iter().collect();
            set.extend(a.iter().cloned());
            known = Some(set.into_iter().collect());
            source = source.or(Some("annals"));
        }
        let k = known.unwrap_or_default();
        rows.push((-(k.len() as i64), id, json!({"id": id, "name": r["name"], "regime": r["regime_label"],
            "count": k.len(), "known": k, "source": source})));
    }
    rows.sort_by_key(|x| (x.0, x.1));
    json!({"enabled": !have.is_empty() || !from_annals.is_empty(), "of": have.len(),
        "ids": have.iter().map(|x| x.0).collect::<Vec<_>>(), "realms": rows.into_iter().map(|x| x.2).collect::<Vec<_>>()})
}
