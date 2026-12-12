//! The history's realms, rulers, wars and faiths as the screens read them: the same keys as the Python dicts
//! (sim/realms.py `_public`, `ruler_detail`, sim/faiths.py).

use serde_json::{json, Map, Value};

use crate::faiths::Faith;
use crate::realms::{self, Realms, Ruler, War};

fn r(v: f64, digits: i32) -> f64 {
    let k = 10f64.powi(digits);
    (v * k).round_ties_even() / k
}

pub const REGIMES: [(&str, &str, &str); 8] = [
    ("tribal", "chiefdom", "chief"),
    ("feudal", "feudal kingdom", "king"),
    ("oligarchy", "oligarchy", "high councillor"),
    ("merchant", "merchant republic", "doge"),
    ("republic", "republic", "president"),
    ("commune", "commune", "general secretary"),
    ("dictatorship", "dictatorship", "dictator"),
    ("theocracy", "theocracy", "high priest"),
];
const STANCES: [(&str, &str); 6] = [
    ("neutral", "no settled aim"),
    ("expansionist", "expansionist"),
    ("isolationist", "isolationist"),
    ("colonialist", "colonialist"),
    ("city_state", "city-state"),
    ("nomadic", "nomadic"),
];
const ROMAN: [&str; 13] = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"];

/// The ruler's name with its number (ruler_name in sim/realms.py).
pub fn ruler_name(x: &Ruler) -> String {
    let mut name = x.name.clone();
    if x.number > 1 {
        name.push(' ');
        name.push_str(&if x.number < ROMAN.len() { ROMAN[x.number].to_string() } else { x.number.to_string() });
    }
    name
}

pub fn realm_public(rs: &Realms, id: usize) -> Value {
    let x = &rs.realms[id];
    let ruler = x.ruler.map(|k| json!({"id": k, "name": ruler_name(&rs.rulers[k])}));
    let mut out = json!({
        "id": id, "name": x.name, "meaning": x.meaning, "title": realms::title(x), "species": x.species,
        "language": x.language, "capital": x.capital, "founded": x.founded, "ended": x.ended, "end": x.end,
        "parent": x.parent, "ruler": ruler, "faith": x.faith, "towns": x.towns, "people": x.people, "share": x.share,
        "unrest": r(x.unrest, 3), "peak_towns": x.peak_towns, "peak_people": x.peak_people, "peak_year": x.peak_year,
    });
    if rs.politics.is_some() && !x.order.regime.is_empty() {
        let reg = REGIMES.iter().find(|g| g.0 == x.order.regime);
        let st = STANCES.iter().find(|g| g.0 == x.order.stance);
        out["regime"] = json!(x.order.regime);
        out["regime_label"] = json!(reg.map(|g| g.1));
        out["ruler_title"] = json!(reg.map(|g| g.2));
        out["stance"] = json!(x.order.stance);
        out["stance_label"] = json!(st.map(|g| g.1));
        out["treasury_years"] = json!(rs.years(id).map(|v| r(v, 2)));
        out["bankrupt"] = json!(x.order.bankrupt);
    }
    out
}

/// The realms living in `year` (None: now).
pub fn realms_list(rs: &Realms, year: Option<i64>) -> Vec<Value> {
    (0..rs.realms.len())
        .filter(|&i| {
            let x = &rs.realms[i];
            match year {
                None => x.ended.is_none(),
                Some(y) => x.founded <= y && x.ended.is_none_or(|e| e > y),
            }
        })
        .map(|i| realm_public(rs, i))
        .collect()
}

pub fn ruler_detail(rs: &Realms, id: usize) -> Value {
    let x = &rs.rulers[id];
    let t = x.traits;
    let d = &x.deeds;
    let mut out = Map::new();
    out.insert("id".into(), json!(id));
    out.insert("name".into(), json!(x.name));
    out.insert("meaning".into(), json!(x.meaning));
    out.insert("number".into(), json!(x.number));
    out.insert("realm".into(), json!(x.realm));
    out.insert("house".into(), json!(x.house));
    out.insert("born".into(), json!(x.born));
    out.insert("crowned".into(), json!(x.crowned));
    out.insert("died".into(), json!(x.died));
    out.insert("end".into(), json!(x.end));
    if let Some(e) = x.reign_end {
        out.insert("reign_end".into(), json!(e));
    }
    out.insert("how".into(), json!(x.how));
    out.insert("traits".into(), json!({"martial": t[0], "ambition": t[1], "justice": t[2], "zeal": t[3], "cruelty": t[4], "ability": t[5]}));
    out.insert("death_age".into(), json!(x.death_age));
    out.insert("deeds".into(), json!({"won": d.won, "lost": d.lost, "sacked": d.sacked, "razed": d.razed,
        "crushed": d.crushed, "wars": d.wars, "joined": d.joined, "capital_lost": d.capital_lost, "converted": d.converted}));
    out.insert("epithet".into(), json!(x.epithet));
    out.insert("species".into(), json!(x.species));
    out.insert("skill".into(), json!({"rule": x.skill.0, "war": x.skill.1}));
    if let Some(t) = x.twin {
        out.insert("twin".into(), json!(t));
    }
    out.insert("full_name".into(), json!(ruler_name(x)));
    Value::Object(out)
}

pub fn war_json(rs: &Realms, id: usize) -> Value {
    let w: &War = &rs.wars[id];
    json!({"id": id, "a": w.a, "b": w.b, "began": w.began, "ended": w.ended, "annal": w.annal, "turns": w.turns,
        "won": w.won, "lost": w.lost, "taken": w.taken, "dead": w.dead.round_ties_even() as i64,
        "outcome": w.outcome, "why": w.why})
}

pub fn faith_json(id: usize, f: &Faith) -> Value {
    json!({"id": id, "name": f.name, "meaning": f.worships, "worships": f.worships, "founded": f.founded,
        "origin": f.origin, "row": f.row, "prophet": f.prophet, "prophet_meaning": f.prophet_meaning,
        "species": f.species, "parent": f.parent, "zeal": r(f.zeal, 3), "ended": f.ended, "towns": f.towns,
        "peak": f.peak, "language": f.language})
}

pub fn faiths_list(rs: &Realms) -> Vec<Value> {
    rs.belief.faiths.iter().enumerate().map(|(i, f)| faith_json(i, f)).collect()
}

pub fn faiths_living(rs: &Realms) -> Vec<Value> {
    rs.belief.faiths.iter().enumerate().filter(|(_, f)| f.ended.is_none()).map(|(i, f)| faith_json(i, f)).collect()
}
