//! The people of a tile of the map: a few faces drawn from those who live there, with what they do, and the tile's farming,
//! towns, realms and recent troubles (histsim/atlas_api.py society, export_faces.faces).

use std::collections::BTreeSet;

use serde_json::{json, Value};

use crate::engine::Engine;
use crate::frames::Frame;
use crate::names::Namer;
use crate::rng::Draws;
use crate::spoken::Spoken;

const FOLK: usize = 5;
const MARK_WINDOW: i64 = 50;
/// shares of a lifespan, taken in turn
const AGES: [f64; 6] = [0.12, 0.3, 0.42, 0.52, 0.65, 0.84];
const TOWN_TRADES: [&str; 12] = ["smith", "merchant", "weaver", "potter", "scribe", "priest", "town guard", "innkeeper", "mason", "baker", "carpenter", "tanner"];
const FARM_TRADES: [&str; 8] = ["farmer", "farmer", "farmer", "herder", "miller", "farmhand", "midwife", "brewer"];
const WILD_TRADES: [&str; 7] = ["hunter", "gatherer", "herder", "trapper", "storyteller", "healer", "tracker"];

fn place_name(e: &Engine, s: usize, row: usize) -> Option<String> {
    let rows = e.world.size;
    let n = *e.tongues.name_of.get(s * rows + row)?;
    let name = e.tongues.names.get(usize::try_from(n).ok()?)?;
    (name.dormant < 0).then(|| e.tongues.spell_name(&name.form, name.found))
}

/// The people of the tile whose top-left corner is (lat0, lon0) and side `deg` degrees.
pub fn society(e: &Engine, f: &Frame, lat0: f64, lon0: f64, deg: f64, only: i64) -> Result<Value, String> {
    if !(deg > 0.0 && deg <= 30.0) {
        return Err("a tile is 0 to 30 degrees".into());
    }
    let w = &e.world;
    let rows_n = w.lat.len();
    let until = f.year;
    let inside = |r: usize| w.lat[r] <= lat0 && w.lat[r] > lat0 - deg && (w.lon[r] - lon0).rem_euclid(360.0) < deg;
    let rows: Vec<usize> = (0..rows_n).filter(|&r| inside(r)).collect();
    let species = &e.scenario.species;
    let ns = species.len();
    let mut per = vec![0.0f64; ns];
    for (s, p) in per.iter_mut().enumerate() {
        if only < 0 || only as usize == s {
            *p = rows.iter().map(|&r| f64::from(f.pop[s * rows_n + r])).sum();
        }
    }
    let total: f64 = per.iter().sum();
    let mut out = json!({"year": until, "people": total.round_ties_even() as i64, "folk": [],
        "peoples": per.iter().enumerate().filter(|(_, v)| **v >= 1.0).map(|(k, v)| json!({"id": k, "name": species[k].name, "people": v.round_ties_even() as i64})).collect::<Vec<_>>()});
    if total < 1.0 {
        return Ok(out);
    }
    // how many of each people: in proportion, the largest remainders rounding up
    let want: Vec<f64> = per.iter().map(|p| p / total * FOLK as f64).collect();
    let mut count: Vec<usize> = want.iter().map(|x| x.floor() as usize).collect();
    let mut order: Vec<usize> = (0..ns).collect();
    order.sort_by(|&a, &b| (want[b] - count[b] as f64).total_cmp(&(want[a] - count[a] as f64)).then(a.cmp(&b)));
    let short = FOLK.saturating_sub(count.iter().sum());
    for &k in order.iter().take(short) {
        count[k] += 1;
    }
    let alive: Vec<&crate::frames::Place> = f.towns.iter().filter(|t| t.size > 0.0 && inside(t.row)).collect();
    let towns: BTreeSet<usize> = alive.iter().map(|t| t.row).collect();
    let (mut warring, mut fought) = (BTreeSet::new(), BTreeSet::new());
    if e.scenario.kingdoms.enabled {
        for war in &e.realms.wars {
            if war.began <= until && war.ended.is_none_or(|x| x > until - MARK_WINDOW) {
                fought.extend([war.a as i64, war.b as i64]);
                if war.ended.is_none_or(|x| x > until) {
                    warring.extend([war.a as i64, war.b as i64]);
                }
            }
        }
    }
    let salt = ((lat0 + 90.0) / deg) as i64 * 1009 + ((lon0 + 180.0) / deg) as i64 + (deg * 100.0) as i64 * 100_003;
    let spoken = Spoken::new(&e.tongues, &e.comm, rows_n, e.seed);
    let owner = f.realms.as_ref().map(|r| &r.0);
    let who_draws = Draws::new(e.seed, "faces.who", e.year, 0);
    let below = Draws::new(e.seed, "faces.below", 0, 0);
    let trade_draws = Draws::new(e.seed, "atlas.trade", 0, 0);
    let mut folk = Vec::new();
    for (s, &many) in count.iter().enumerate().filter(|(_, c)| **c > 0) {
        let live: Vec<usize> = rows.iter().copied().filter(|&r| f.pop[s * rows_n + r] > 0.0).collect();
        if live.is_empty() {
            continue;
        }
        let mut run = 0.0;
        let cumulative: Vec<f64> = live.iter().map(|&r| { run += f64::from(f.pop[s * rows_n + r]); run }).collect();
        let spec = &species[s];
        for n in 0..many {
            let key = s as i64 * 1_000_003 + salt * 7919 + n as i64;
            let u = who_draws.uniform(key as u64);
            let at = cumulative.partition_point(|&c| c <= u * cumulative[cumulative.len() - 1]).min(live.len() - 1);
            let row = live[at];
            let female = (n as i64 + salt / 6) % 2 == 0;
            let age = AGES[((n as i64 / 2 + n as i64 % 2 * 3 + salt).rem_euclid(AGES.len() as i64)) as usize];
            let lid = spoken.language(s, row);
            let comm = e.comm.get(s * rows_n + row).copied().unwrap_or(-1);
            let language = usize::try_from(comm).ok().and_then(|k| e.tongues.comms.get(k)).map(|c| c.lang).filter(|&l| l >= 0).map(|l| l as usize);
            let dress = language.and_then(|l| e.culture.wear_of(l));
            let under = f.mining.as_ref().map_or(0.0, |m| f64::from(m.0[s * rows_n + row]) / 255.0);
            let lamp = f.mining.is_some() && age >= 0.2 && below.uniform(key as u64) < under;
            let features = e.looks.person(s, row, key, &[]);
            let person = crate::portraits::Person {
                features, key, seed: e.seed, body: &spec.body, male: !female, age, temp: w.temp_year[row], rain: w.rain_year[row], size: 150,
                notable: false, marks: &spec.marks, dress: dress.as_ref(), arms: None, hue: e.looks.hue_of(s, row, key), lamp,
            };
            let svg = crate::portraits::draw(&person);
            let child = age < 0.2;
            let name = (lid >= 0).then(|| spoken.person(lid, "atlas.folk", until, key as u64).0);
            // what they do
            let realm = owner.and_then(|o| o.get(row)).map_or(-1, |&r| i64::from(r));
            let (u0, u1, u2) = (trade_draws.uniform(key as u64), trade_draws.uniform(key as u64 + 1), trade_draws.uniform(key as u64 + 2));
            let trade = if child {
                "child"
            } else if age >= 0.8 {
                "elder"
            } else if fought.contains(&realm) && warring.contains(&realm) && u0 < 0.3 {
                "soldier"
            } else if f.mining.is_some() && u1 < under {
                "miner"
            } else if towns.contains(&row) {
                TOWN_TRADES[(u2 * TOWN_TRADES.len() as f64) as usize]
            } else if f64::from(f.farming[s * rows_n + row]) / 255.0 >= 0.5 {
                FARM_TRADES[(u2 * FARM_TRADES.len() as f64) as usize]
            } else {
                WILD_TRADES[(u2 * WILD_TRADES.len() as f64) as usize]
            };
            let who = match (child, female) { (true, true) => "Girl", (true, false) => "Boy", (false, true) => "Woman", _ => "Man" };
            folk.push(json!({"species": spec.name, "svg": svg, "name": name, "who": who,
                "years": (age * spec.lifespan).round_ties_even() as i64, "place": place_name(e, s, row),
                "language": language.map_or("?".to_string(), |l| e.tongues.languages[l].name.clone()), "trade": trade}));
        }
    }
    out["folk"] = Value::Array(folk);
    // the tile: its farming, towns, rulers, and recent troubles
    let farm: f64 = (0..ns).map(|s| rows.iter().map(|&r| f64::from(f.farming[s * rows_n + r]) / 255.0 * f64::from(f.pop[s * rows_n + r])).sum::<f64>()).sum();
    out["farming"] = json!((farm / total.max(1e-9) * 100.0).round_ties_even() / 100.0);
    let mut named: Vec<&&crate::frames::Place> = alive.iter().filter(|t| t.name.is_some()).collect();
    named.sort_by(|a, b| b.size.total_cmp(&a.size).then(a.id.cmp(&b.id)));
    out["towns"] = Value::Array(named.iter().take(5).map(|t| json!({"name": t.name, "people": f64::from(t.size).round_ties_even() as i64})).collect());
    out["town_count"] = json!(alive.len());
    let top = rows.iter().copied().max_by(|&a, &b| {
        let (pa, pb): (f32, f32) = ((0..ns).map(|s| f.pop[s * rows_n + a]).sum(), (0..ns).map(|s| f.pop[s * rows_n + b]).sum());
        pa.total_cmp(&pb).then(b.cmp(&a))
    });
    let lead = per.iter().enumerate().fold((0, f64::MIN), |m, (k, &v)| if v > m.1 { (k, v) } else { m }).0;
    out["place"] = top.and_then(|t| place_name(e, lead, t)).map_or(Value::Null, Value::from);
    let mut realms = Vec::new();
    if let Some(owner) = owner {
        let mut cells: std::collections::BTreeMap<i64, usize> = std::collections::BTreeMap::new();
        for &r in &rows {
            if owner[r] >= 0 {
                *cells.entry(i64::from(owner[r])).or_default() += 1;
            }
        }
        let mut order: Vec<(i64, usize)> = cells.into_iter().collect();
        order.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
        for (r, _) in order.into_iter().take(3) {
            realms.push(json!({"id": r, "name": e.realms.realms[r as usize].name, "at_war": warring.contains(&r), "fought": fought.contains(&r)}));
        }
    }
    out["realms"] = Value::Array(realms);
    out["troubles"] = if e.scenario.kingdoms.enabled {
        let book = e.book();
        let teller = crate::chronicle::Teller::new(&book);
        let mine: BTreeSet<i64> = alive.iter().map(|t| t.id as i64).collect();
        let near: Vec<&Value> = book.log.iter().filter(|a| {
            let y = a["year"].as_i64().unwrap_or(0);
            until - crate::views::LIFE_WINDOW < y && y <= until
                && crate::views::TROUBLES.contains(&a["kind"].as_str().unwrap_or(""))
                && a["settlements"].as_array().is_some_and(|ss| ss.iter().any(|x| x.as_i64().is_some_and(|i| mine.contains(&i))))
        }).collect();
        Value::Array(near[near.len().saturating_sub(6)..].iter().map(|a| crate::views::told(e, &teller, a)).collect())
    } else {
        json!([])
    };
    Ok(out)
}
