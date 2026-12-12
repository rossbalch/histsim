//! Export a region for a game: a circle on the map at a year of the history, as one zip of plain files a game master can
//! prepare a session from (README.md, gazetteer.md, realms.md, peoples.md, timeline.md, map.svg and region.json).
//! A leaner pack than histsim/export_region.py: it has no rivers, landmarks, coined names or rumours, but every fact of
//! the people, towns, ruins, realms, faiths, tongues and happenings of the circle is read from the history, and nothing
//! is invented. Read only.

use std::collections::{BTreeMap, BTreeSet};
use std::fmt::Write;

use serde_json::{json, Value};

use crate::engine::Engine;
use crate::frames::Frame;

const EARTH_KM: f64 = 6371.0;
const SMALLEST_KM: f64 = 20.0;
const LARGEST_KM: f64 = 2500.0;
const FOOT_KM_DAY: f64 = 30.0;
const SAIL_KM_DAY: f64 = 80.0;
const TIMELINE_MOST: usize = 250;
const COMPASS: [&str; 8] = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"];
const REALM_KINDS: [&str; 12] = ["war", "peace", "realm_founded", "realm_fell", "crowned", "ruler_died", "succession_crisis",
    "converted", "capital_moved", "unrest", "sacked", "razed"];

fn unit(lat: f64, lon: f64) -> [f64; 3] {
    let (la, lo) = (lat.to_radians(), lon.to_radians());
    [la.cos() * lo.cos(), la.cos() * lo.sin(), la.sin()]
}

fn latlon(lat: f64, lon: f64) -> String {
    format!("{:.2}°{}, {:.2}°{}", lat.abs(), if lat >= 0.0 { "N" } else { "S" }, lon.abs(), if lon >= 0.0 { "E" } else { "W" })
}

fn count(x: f64) -> String {
    let n = x.round_ties_even() as i64;
    let s = n.abs().to_string();
    let mut out = String::new();
    for (i, c) in s.chars().enumerate() {
        if i > 0 && (s.len() - i) % 3 == 0 {
            out.push(',');
        }
        out.push(c);
    }
    if n < 0 { format!("-{out}") } else { out }
}

fn upper(text: &str) -> String {
    let mut c = text.chars();
    c.next().map(|f| f.to_uppercase().collect::<String>()).unwrap_or_default() + c.as_str()
}

fn esc(s: &str) -> String {
    s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;")
}

/// Where (east and north of the centre, in km) a point lies, and its bearing in degrees.
fn offset(lat0: f64, lon0: f64, lat: f64, lon: f64) -> (f64, f64) {
    let dlon = ((lon - lon0 + 540.0).rem_euclid(360.0) - 180.0).to_radians();
    (EARTH_KM * dlon * lat0.to_radians().cos(), EARTH_KM * (lat - lat0).to_radians())
}

fn compass(east: f64, north: f64) -> &'static str {
    let deg = east.atan2(north).to_degrees().rem_euclid(360.0);
    COMPASS[((deg + 22.5) / 45.0) as usize % 8]
}

fn colour_of(id: i64) -> String {
    format!("hsl({},45%,62%)", (id * 137 + 20).rem_euclid(360))
}

struct Region<'a> {
    e: &'a Engine<'a>,
    f: &'a Frame,
    lat: f64,
    lon: f64,
    radius: f64,
    rows: Vec<usize>,
}

impl Region<'_> {
    fn km(&self, row: usize) -> f64 {
        let (c, p) = (unit(self.lat, self.lon), self.e.world.xyz[row]);
        EARTH_KM * (c[0] * p[0] + c[1] * p[1] + c[2] * p[2]).clamp(-1.0, 1.0).acos()
    }

    fn off(&self, row: usize) -> (f64, f64) {
        offset(self.lat, self.lon, self.e.world.lat[row], self.e.world.lon[row])
    }

    fn where_is(&self, row: usize) -> String {
        let (east, north) = self.off(row);
        let km = east.hypot(north);
        if km < 3.0 { "at the centre".into() } else { format!("{:.0} km {} of the centre", km, compass(east, north)) }
    }

    fn realm_name(&self, r: i64) -> String {
        usize::try_from(r).ok().and_then(|k| self.e.realms.realms.get(k)).map_or_else(|| "no realm".into(), |x| x.name.clone())
    }

    fn faith_name(&self, f: i64) -> Option<String> {
        usize::try_from(f).ok().and_then(|k| self.e.realms.belief.faiths.get(k)).map(|x| x.name.clone())
    }

    fn language_name(&self, l: i64) -> Option<String> {
        usize::try_from(l).ok().and_then(|k| self.e.tongues.languages.get(k)).map(|x| x.name.clone())
    }

    fn species_name(&self, s: usize) -> String {
        self.e.scenario.species[s].name.clone()
    }

    fn town_name(&self, i: usize) -> String {
        self.e.town_names.get(i).and_then(|n| n.as_ref()).filter(|n| n.year <= self.f.year).map_or_else(|| "an unnamed place".into(), |n| n.name.clone())
    }
}

/// The pack as (file name, bytes) for a circle at a recorded year.
pub fn export(e: &Engine, f: &Frame, lat: f64, lon: f64, radius: f64, asked: Option<i64>) -> Result<(String, Vec<u8>), String> {
    if !(-90.0..=90.0).contains(&lat) || !lon.is_finite() || !lat.is_finite() {
        return Err("a circle needs a latitude and a longitude".into());
    }
    if !(SMALLEST_KM..=LARGEST_KM).contains(&radius) {
        return Err(format!("the radius must be {SMALLEST_KM:.0} to {LARGEST_KM:.0} km"));
    }
    let lon = (lon + 180.0).rem_euclid(360.0) - 180.0;
    let mut r = Region { e, f, lat, lon, radius, rows: Vec::new() };
    r.rows = (0..e.world.lat.len()).filter(|&row| r.km(row) <= radius && !e.world.drowned.get(row).copied().unwrap_or(false)).collect();
    if r.rows.is_empty() {
        return Err("there is no land in that circle".into());
    }
    let year = f.year;
    let present = year == e.year;
    let rows_n = e.world.lat.len();
    let inside: BTreeSet<usize> = r.rows.iter().copied().collect();

    // peoples
    let mut folk: Vec<(usize, f64)> = (0..e.scenario.species.len()).map(|s| (s, r.rows.iter().map(|&row| f64::from(f.pop[s * rows_n + row])).sum())).filter(|x| x.1 >= 1.0).collect();
    folk.sort_by(|a, b| b.1.total_cmp(&a.1));
    let people: f64 = folk.iter().map(|x| x.1).sum();
    // towns
    let mut towns: Vec<&crate::frames::Place> = f.towns.iter().filter(|t| inside.contains(&t.row)).collect();
    towns.sort_by(|a, b| b.size.total_cmp(&a.size).then(a.id.cmp(&b.id)));
    let owner = f.realms.as_ref().map(|x| &x.0);
    let faith = f.realms.as_ref().map(|x| &x.1);
    let town_json: Vec<Value> = towns.iter().map(|t| {
        let (east, north) = r.off(t.row);
        let lead = (0..e.scenario.species.len()).max_by(|&a, &b| f.pop[a * rows_n + t.row].total_cmp(&f.pop[b * rows_n + t.row]));
        let realm = owner.map_or(-1, |o| i64::from(o[t.row]));
        json!({"id": t.id, "name": t.name, "people": f64::from(t.size).round_ties_even() as i64, "row": t.row,
            "east_km": east.round() as i64, "north_km": north.round() as i64, "direction": compass(east, north), "from_centre_km": east.hypot(north).round() as i64,
            "realm": if realm >= 0 { json!(r.realm_name(realm)) } else { Value::Null },
            "faith": faith.and_then(|x| r.faith_name(i64::from(x[t.row]))),
            "language": r.language_name(i64::from(f.language[t.row])),
            "people_of": lead.map(|s| r.species_name(s)),
            "lat": e.world.lat[t.row], "lon": e.world.lon[t.row]})
    }).collect();
    // ruins
    let ruins: Vec<Value> = crate::views::ruins_in(e, f).into_iter().filter(|x| inside.contains(&(x["row"].as_u64().unwrap_or(u64::MAX) as usize))).map(|mut x| {
        let row = x["row"].as_u64().unwrap_or(0) as usize;
        x["where"] = json!(r.where_is(row));
        x
    }).collect();
    // realms
    let mut held: BTreeMap<i64, usize> = BTreeMap::new();
    if let Some(o) = owner {
        for &row in &r.rows {
            if o[row] >= 0 {
                *held.entry(i64::from(o[row])).or_default() += 1;
            }
        }
    }
    let standing: BTreeMap<i64, &Value> = f.standing.as_ref().map(|s| s.0.iter().filter_map(|v| Some((v["id"].as_i64()?, v))).collect()).unwrap_or_default();
    let mut realm_ids: Vec<(i64, usize)> = held.into_iter().collect();
    realm_ids.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
    let realms_json: Vec<Value> = realm_ids.iter().map(|&(id, cells)| {
        let v = standing.get(&id);
        let arms = e.culture.arms.get(&id).and_then(|vs| vs.iter().rev().find(|x| x["year"].as_i64().unwrap_or(0) <= year)).map(|x| x["arms"].clone());
        let capital = v.and_then(|v| v["capital"].as_u64()).map(|c| r.town_name(c as usize));
        json!({"id": id, "name": r.realm_name(id), "land_cells_in_circle": cells, "title": v.map(|v| v["title"].clone()), "ruler": v.map(|v| v["ruler"].clone()),
            "capital": capital, "people": v.map(|v| v["people"].clone()), "towns": v.map(|v| v["towns"].clone()), "unrest": v.map(|v| v["unrest"].clone()),
            "faith": v.and_then(|v| r.faith_name(v["faith"].as_i64().unwrap_or(-1))), "founded": v.map(|v| v["founded"].clone()),
            "blazon": arms.as_ref().map(|a| crate::culture_words::blazon(e, a))})
    }).collect();
    // faiths
    let mut kept: BTreeMap<i64, usize> = BTreeMap::new();
    if let Some(fa) = faith {
        for &row in &r.rows {
            if fa[row] >= 0 {
                *kept.entry(i64::from(fa[row])).or_default() += 1;
            }
        }
    }
    let faiths_json: Vec<Value> = kept.iter().filter_map(|(&id, &cells)| {
        let x = e.realms.belief.faiths.get(id as usize)?;
        Some(json!({"id": id, "name": x.name, "worships": x.worships, "founded": x.founded, "prophet": x.prophet, "land_cells_in_circle": cells}))
    }).collect();
    // speech
    let mut spoken: BTreeMap<i64, f64> = BTreeMap::new();
    for &row in &r.rows {
        let l = i64::from(f.language[row]);
        if l >= 0 {
            *spoken.entry(l).or_default() += (0..e.scenario.species.len()).map(|s| f64::from(f.pop[s * rows_n + row])).sum::<f64>();
        }
    }
    let mut speech: Vec<(i64, f64)> = spoken.into_iter().collect();
    speech.sort_by(|a, b| b.1.total_cmp(&a.1));
    let speech_json: Vec<Value> = speech.iter().map(|&(l, n)| {
        let lang = &e.tongues.languages[l as usize];
        json!({"id": l, "name": lang.name, "people": n.round_ties_even() as i64, "dress": e.culture.wear_of(l as usize)})
    }).collect();
    // routes
    let routes: Vec<Value> = f.routes.as_ref().map(|t| (0..t.a.len()).filter_map(|k| {
        let ends = &t.path[t.path_start[k] as usize..t.path_start[k + 1] as usize];
        let touches = ends.iter().any(|&row| inside.contains(&(row as usize)));
        touches.then(|| {
            let (a, b) = (t.a[k] as usize, t.b[k] as usize);
            json!({"from": r.town_name(a), "to": r.town_name(b), "sea": t.sea[k], "flow": (f64::from(t.flow[k]) * 1000.0).round() / 1000.0,
                "days": (ends.len() as f64 * 50.0 / if t.sea[k] { SAIL_KM_DAY } else { FOOT_KM_DAY }).round()})
        })
    }).collect()).unwrap_or_default();
    // happenings
    let book = e.book();
    let teller = crate::chronicle::Teller::new(&book);
    let ids: BTreeSet<i64> = towns.iter().map(|t| t.id as i64).chain(ruins.iter().filter_map(|x| x["id"].as_i64())).collect();
    let realm_set: BTreeSet<i64> = realm_ids.iter().map(|x| x.0).collect();
    let mut timeline: Vec<Value> = book.log.iter().filter(|a| {
        let y = a["year"].as_i64().unwrap_or(i64::MAX);
        if y > year {
            return false;
        }
        let touches = a["settlements"].as_array().is_some_and(|s| s.iter().any(|x| x.as_i64().is_some_and(|i| ids.contains(&i))));
        let realmish = REALM_KINDS.contains(&a["kind"].as_str().unwrap_or(""))
            && a["realms"].as_array().is_some_and(|s| s.iter().any(|x| x.as_i64().is_some_and(|i| realm_set.contains(&i))));
        touches || realmish
    }).map(|a| {
        let told = crate::views::told(e, &teller, a);
        json!({"year": a["year"], "kind": a["kind"], "text": told["text"]})
    }).collect();
    let skipped = timeline.len().saturating_sub(TIMELINE_MOST);
    timeline.drain(..skipped);

    // the title
    let chief = towns.iter().find(|t| { let (x, y) = r.off(t.row); x.hypot(y) <= (0.35 * radius).max(40.0) }).or(towns.first());
    let title = match (chief, ruins.first()) {
        (Some(t), _) if t.name.is_some() => format!("The country round {}", t.name.as_deref().unwrap_or("")),
        (_, Some(x)) if x["name"].is_string() => format!("The country round the ruins of {}", x["name"].as_str().unwrap_or("")),
        _ => format!("The land at {}", latlon(lat, lon)),
    };

    // the files
    let mut readme = format!("# {title}\n\nA region of a world of seed {}, as it stood in the year {year}.\n\n", e.seed);
    let _ = writeln!(readme, "- Circle: centre {}, radius {:.0} km", latlon(lat, lon), radius);
    if asked.is_some_and(|a| a != year) {
        let _ = writeln!(readme, "- Year asked {}; the nearest recorded year not after it is {year}.", asked.unwrap_or(year));
    }
    if !present {
        let _ = writeln!(readme, "- This is a past year: the history now stands at {}. What only the present holds (the words of the languages) is of the present.", e.year);
    }
    let _ = writeln!(readme, "- People: about {} in {} towns ({} ruins). Land cells in the circle: {}.", count(people), towns.len(), ruins.len(), r.rows.len());
    let _ = writeln!(readme, "- Travel (an assumption): {FOOT_KM_DAY:.0} km a day on foot or by cart along a road, {SAIL_KM_DAY:.0} km a day by ship.");
    if !realms_json.is_empty() {
        let _ = writeln!(readme, "- Realms: {}.", realm_ids.iter().map(|x| r.realm_name(x.0)).collect::<Vec<_>>().join(", "));
    }
    readme += "\n## Files\n\n- `gazetteer.md`: the towns and ruins\n- `realms.md`: realms, rulers, arms and faiths\n- `peoples.md`: peoples, tongues and dress\n- `timeline.md`: what happened here\n- `map.svg`: a map of the circle\n- `region.json`: the same facts as data\n\nThis is the lean edition of the pack: it holds no rivers, landmarks, coined names or rumours. Everything in it is read from the history.\n";

    let mut gazetteer = format!("# Gazetteer: {title}\n\n");
    for t in town_json.iter().take(30) {
        let _ = writeln!(gazetteer, "## {}\n", t["name"].as_str().unwrap_or("An unnamed town"));
        let _ = writeln!(gazetteer, "{} people ({}), {} km {} of the centre{}{}{}.\n",
            count(t["people"].as_f64().unwrap_or(0.0)), t["people_of"].as_str().unwrap_or("folk"), t["from_centre_km"], t["direction"].as_str().unwrap_or(""),
            t["realm"].as_str().map(|x| format!("; in {x}")).unwrap_or_default(), t["faith"].as_str().map(|x| format!("; of the {x} faith")).unwrap_or_default(),
            t["language"].as_str().map(|x| format!("; speaking {x}")).unwrap_or_default());
    }
    if town_json.len() > 30 {
        gazetteer += "## Other towns\n\n| Town | People | Place |\n|---|---|---|\n";
        for t in &town_json[30..] {
            let _ = writeln!(gazetteer, "| {} | {} | {} km {} |", t["name"].as_str().unwrap_or("unnamed"), count(t["people"].as_f64().unwrap_or(0.0)), t["from_centre_km"], t["direction"].as_str().unwrap_or(""));
        }
        gazetteer += "\n";
    }
    if !ruins.is_empty() {
        gazetteer += "## Ruins\n\n";
        for x in ruins.iter().take(25) {
            let _ = writeln!(gazetteer, "- {}, {}{}{}", x["name"].as_str().unwrap_or("an unnamed place"), x["where"].as_str().unwrap_or(""),
                x["abandoned"].as_i64().map(|y| format!("; forsaken in {y}")).unwrap_or_default(), if x["drowned"].as_bool() == Some(true) { "; under the sea" } else { "" });
        }
        gazetteer += "\n";
    }
    if !routes.is_empty() {
        gazetteer += "## Routes\n\n";
        for x in routes.iter().take(40) {
            let _ = writeln!(gazetteer, "- {} to {}, {} (about {} days)", x["from"].as_str().unwrap_or(""), x["to"].as_str().unwrap_or(""), if x["sea"].as_bool() == Some(true) { "by sea" } else { "by road" }, x["days"]);
        }
    }

    let mut realms_md = format!("# Realms: {title}\n\n");
    if realms_json.is_empty() {
        realms_md += "No realm holds land here.\n";
    }
    for x in &realms_json {
        let _ = writeln!(realms_md, "## {}\n", x["name"].as_str().unwrap_or(""));
        let mut bits = Vec::new();
        if let Some(t) = x["title"].as_str() { bits.push(upper(t)); }
        if let Some(n) = x["ruler"]["name"].as_str() { bits.push(format!("ruled by {n}")); }
        if let Some(c) = x["capital"].as_str() { bits.push(format!("capital {c}")); }
        if let Some(p) = x["people"].as_f64() { bits.push(format!("{} people", count(p))); }
        if let Some(y) = x["founded"].as_i64() { bits.push(format!("founded {y}")); }
        if let Some(u) = x["unrest"].as_f64() { bits.push(format!("unrest {u:.2}")); }
        let _ = writeln!(realms_md, "{}.\n", bits.join("; "));
        if let Some(b) = x["blazon"].as_str() { let _ = writeln!(realms_md, "Arms: {b}\n"); }
    }
    if !faiths_json.is_empty() {
        realms_md += "## Faiths\n\n";
        for x in &faiths_json {
            let _ = writeln!(realms_md, "- **{}**, worshipping {}, founded {} by {}", x["name"].as_str().unwrap_or(""), x["worships"].as_str().unwrap_or("the unknown"), x["founded"], x["prophet"].as_str().unwrap_or("an unknown prophet"));
        }
    }

    let mut peoples_md = format!("# Peoples: {title}\n\n");
    for &(s, n) in &folk {
        let sp = &e.scenario.species[s];
        let _ = writeln!(peoples_md, "- **{}**: about {} ({:.0} %). {}", sp.name, count(n), 100.0 * n / people.max(1.0), sp.about);
    }
    peoples_md += "\n## Tongues\n\n";
    for x in &speech_json {
        let _ = writeln!(peoples_md, "### {}\n\nSpoken by about {}.", x["name"].as_str().unwrap_or(""), count(x["people"].as_f64().unwrap_or(0.0)));
        let d = &x["dress"];
        if d.is_object() {
            let w = |k: &str| d[k].as_str().unwrap_or("").to_string();
            let _ = writeln!(peoples_md, "\nDress: a {} of {} ({} pattern), in {}, {} and {}; hair {}.", w("cut"), w("material"), w("pattern"), w("colour"), w("second"), w("accent"), w("hair_m"));
        }
        peoples_md += "\n";
    }

    let mut timeline_md = format!("# Timeline: {title}\n\nThe happenings of the circle and of the realms that hold it, to the year {year}.");
    if skipped > 0 {
        let _ = write!(timeline_md, " The {skipped} earliest are left out.");
    }
    timeline_md += "\n\n";
    for x in &timeline {
        let _ = writeln!(timeline_md, "- **{}**: {}", x["year"], x["text"].as_str().unwrap_or(""));
    }

    // the map
    let scale = 380.0 / (radius * 1.04);
    let px = |east: f64, north: f64| (400.0 + east * scale, 400.0 - north * scale);
    let mut svg = format!("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 800 800\" width=\"800\" height=\"800\"><title>{}</title><rect width=\"800\" height=\"800\" fill=\"#cfd9e0\"/>", esc(&title));
    let cell = (e.world.lat.len() as f64 / 510.0e6).recip().sqrt().max(1.0);
    let half = (cell * scale * 0.56).max(3.0);
    for &row in &r.rows {
        let (east, north) = r.off(row);
        let (x, y) = px(east, north);
        let fill = owner.filter(|o| o[row] >= 0).map_or_else(|| "#d8d2b8".to_string(), |o| colour_of(i64::from(o[row])));
        let _ = write!(svg, "<rect x=\"{:.1}\" y=\"{:.1}\" width=\"{:.1}\" height=\"{:.1}\" fill=\"{fill}\" opacity=\"0.8\"/>", x - half, y - half, half * 2.0, half * 2.0);
    }
    let _ = write!(svg, "<circle cx=\"400\" cy=\"400\" r=\"{:.1}\" fill=\"none\" stroke=\"#333\" stroke-width=\"2\"/>", radius * scale);
    if let Some(t) = &f.routes {
        for k in 0..t.a.len() {
            let ends = &t.path[t.path_start[k] as usize..t.path_start[k + 1] as usize];
            if !ends.iter().any(|&row| inside.contains(&(row as usize))) {
                continue;
            }
            let pts: Vec<String> = ends.iter().map(|&row| { let (x, y) = px(r.off(row as usize).0, r.off(row as usize).1); format!("{x:.1},{y:.1}") }).collect();
            let _ = write!(svg, "<polyline points=\"{}\" fill=\"none\" stroke=\"{}\" stroke-width=\"1.4\"{}/>", pts.join(" "), if t.sea[k] { "#2b5c8a" } else { "#6b4a2a" }, if t.sea[k] { " stroke-dasharray=\"5 4\"" } else { "" });
        }
    }
    for x in &ruins {
        let row = x["row"].as_u64().unwrap_or(0) as usize;
        let (px_, py_) = { let (a, b) = r.off(row); px(a, b) };
        let _ = write!(svg, "<path d=\"M{:.1},{:.1} l6,6 m0,-6 l-6,6\" stroke=\"#444\" stroke-width=\"1.6\"/>", px_ - 3.0, py_ - 3.0);
    }
    for (k, t) in towns.iter().enumerate() {
        let (a, b) = r.off(t.row);
        let (x, y) = px(a, b);
        let rad = (2.5 + f64::from(t.size).max(1.0).log10() * 1.6).min(12.0);
        let _ = write!(svg, "<circle cx=\"{x:.1}\" cy=\"{y:.1}\" r=\"{rad:.1}\" fill=\"#fff\" stroke=\"#222\" stroke-width=\"1.5\"/>");
        if k < 40 {
            if let Some(n) = &t.name {
                let _ = write!(svg, "<text x=\"{:.1}\" y=\"{:.1}\" font-family=\"serif\" font-size=\"11\" fill=\"#111\">{}</text>", x + rad + 2.0, y + 3.5, esc(n));
            }
        }
    }
    let _ = write!(svg, "<text x=\"14\" y=\"24\" font-family=\"serif\" font-size=\"16\" fill=\"#111\">{}, year {year}</text><text x=\"14\" y=\"786\" font-family=\"serif\" font-size=\"11\" fill=\"#333\">north is up; the circle is {radius:.0} km in radius</text></svg>", esc(&title));

    let data = json!({"format": "histsim region export 1 (lean)", "circle": {"lat": lat, "lon": lon, "radius_km": radius},
        "year_asked": asked.unwrap_or(year), "year": year, "present_year": e.year, "is_present": present, "seed": e.seed,
        "title": title, "people": people.round_ties_even() as i64, "species": folk.iter().map(|&(s, n)| json!({"name": r.species_name(s), "people": n.round_ties_even() as i64})).collect::<Vec<_>>(),
        "towns": town_json, "ruins": ruins, "routes": routes, "realms": realms_json, "faiths": faiths_json, "speech": speech_json,
        "timeline": timeline, "travel_assumed_km_a_day": {"road": FOOT_KM_DAY, "sea": SAIL_KM_DAY}});
    let files: Vec<(String, Vec<u8>)> = vec![
        ("region/README.md".into(), readme.into_bytes()), ("region/gazetteer.md".into(), gazetteer.into_bytes()),
        ("region/map.svg".into(), svg.into_bytes()), ("region/peoples.md".into(), peoples_md.into_bytes()),
        ("region/realms.md".into(), realms_md.into_bytes()), ("region/region.json".into(), (serde_json::to_string_pretty(&data).map_err(|x| x.to_string())? + "\n").into_bytes()),
        ("region/timeline.md".into(), timeline_md.into_bytes()),
    ];
    let name = format!("region_{lat:.2}_{lon:.2}_{radius:.0}km_{year}.zip").replace('-', "m");
    Ok((name, crate::dictionary::stored_zip(&files)))
}
