//! The text files of a region's export (legacy/python/histsim/export_text.py): README.md, gazetteer.md, realms.md, peoples.md and
//! timeline.md, each written from a Region's facts.

use std::collections::BTreeMap;

use serde_json::{json, Value};

use crate::region::*;

const TIMELINE_PER_AGE: usize = 28;

fn where_of(t: &Value) -> String {
    format!("{} ({}; map {:+} km east, {:+} km north)", t.s("where"), latlon(t.f("lat"), t.f("lon")), t.i("east_km"), t.i("north_km"))
}

fn named(t: &Value) -> String {
    let mut bits = Vec::new();
    if t.yes("meaning") {
        bits.push(format!("“{}”", t.s("meaning")));
    }
    if t.yes("language") {
        bits.push(format!("in {}", t.s("language")));
    }
    bits.join(" ")
}

fn when(r: &Region) -> String {
    let mut text = format!("year {}", r.year);
    if r.asked != r.year && r.asked < r.now {
        text += &format!(" (the latest record before year {})", r.asked);
    }
    text
}

fn s(n: usize) -> &'static str {
    if n != 1 { "s" } else { "" }
}

fn pct(x: f64) -> i64 {
    (x * 100.0).round_ties_even() as i64
}

fn more(names: Vec<String>, shown: usize) -> Vec<String> {
    let mut out: Vec<String> = names.iter().take(shown).cloned().collect();
    if names.len() > shown {
        out.push(format!("{} more", names.len() - shown));
    }
    out
}

// ── README ──
pub fn readme(r: &Region) -> String {
    let land = &r.land;
    let world = r.e.bundle.manifest["name"].as_str().map(str::to_string).unwrap_or_else(|| r.e.bundle.folder.file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default());
    let mut out: Vec<String> = vec![format!("# {}", r.title()), String::new(),
        format!("A circle of {} km round {} on the world *{world}*, as it stood in {} of a history of {} years (history seed {}). Everything here comes from that history; only the names in `names.md` are newly coined, and the rumours in `rumours.md` are muddled on purpose (the key at their end says how).",
            count(r.radius), latlon(r.lat, r.lon), when(r), r.now, r.e.seed), String::new()];
    if !r.present {
        out.push(format!("Present knowledge only: the words of the languages are as spoken in year {}, not {}.", r.now, r.year));
        out.push(String::new());
    }
    let cell = median(r.rows.iter().map(|&x| r.f.ground.area_km2[x]).collect()).unwrap_or(0.0);
    if std::f64::consts::PI * r.radius.powi(2) < 2.0 * cell {
        let n = r.rows.len();
        out.push(format!("The circle is small beside the history's cells (about {} km² each): the land and the people below are those of the {} cell{} whose centre{} fall{} inside it.",
            count(cell), if n != 1 { n.to_string() } else { "one".into() }, s(n), s(n), if n != 1 { "" } else { "s" }));
        out.push(String::new());
    }
    out.push("## The land".into());
    out.push(String::new());
    let sea = if land.f("sea_share") >= 0.05 { format!(", the rest ({} in 100) sea", pct(land.f("sea_share"))) } else { String::new() };
    let kinds = join(&land.v("climates").iter().take(3).map(|c| format!("{} ({} in 100)", c.s("kind"), pct(c.f("share")))).collect::<Vec<_>>());
    out.push(format!("About {} km² of land{sea}: {kinds}. Through the year it is about {:.0} °C on average, {:.0} °C in the coldest month and {:.0} °C in the warmest, with {} mm of rain. The land lies at {} m on average{}",
        count(land.f("land_km2")), land.f("temp_year"), land.f("temp_cold"), land.f("temp_warm"), count(land.f("rain_year")), count(land.f("elevation_mean")),
        if land.f("highest_m") > land.f("elevation_mean") + 50.0 { format!(" and rises to {} m.", count(land.f("highest_m"))) } else { ".".into() }));
    if let Some(big) = r.rivers.first() {
        let towns: Vec<String> = big.v("towns").iter().filter_map(|t| t.as_str().map(str::to_string)).take(3).collect();
        let along = if towns.is_empty() { String::new() } else { format!(", past {}", join(&towns)) };
        out.push(format!("{} river{} worth naming; the greatest carries about {} m³ a second{along}.", r.rivers.len(), s(r.rivers.len()), count(big.f("flow"))));
    }
    let marks: Vec<&Value> = r.landmarks.iter().filter(|m| ["volcano", "magic", "island"].contains(&m.s("kind"))).take(2).collect();
    if !marks.is_empty() {
        out.push(marks.iter().map(|m| m.s("text")).collect::<Vec<_>>().join(" "));
    }
    out.push(String::new());
    out.push("## Who lives there".into());
    out.push(String::new());
    if r.people < 1.0 {
        out.push("Nobody lives here.".into());
    } else {
        let sp = join(&r.species_facts.iter().map(|x| format!("{} ({} in 100)", x.s("name"), pct(x.f("share")))).collect::<Vec<_>>());
        let towns = if r.towns.is_empty() { "no town".to_string() } else { format!("{} town{}", r.towns.len(), s(r.towns.len())) };
        let ruins = if r.ruins.is_empty() { String::new() } else { format!(" and {} ruin{}", r.ruins.len(), s(r.ruins.len())) };
        out.push(format!("About {} people: {sp}; {towns}{ruins}.", count(r.people)));
        if r.towns.iter().map(|t| t.f("people")).sum::<f64>() > 0.6 * r.people {
            out.push("(A town's people are drawn from the country round it, beyond the circle too; so its size may be large beside the people counted here.)".into());
        }
        if let Some(k) = r.chief {
            let c = &r.towns[k];
            let is_anchor = r.anchor.is_some_and(|a| a.id as i64 == c.i("id"));
            out.push(format!("The chief town is {} ({}), with about {} people, {}{}.", r.town_name(c.i("id")), named(c), count(c.f("people")), c.s("setting"),
                if is_anchor { String::new() } else { format!(", {}", c.s("where")) }));
        }
        let langs: Vec<String> = r.languages.iter().take(3).map(|x| format!("{} ({})", x.s("name"), count(x.f("speakers_here")))).collect();
        if !langs.is_empty() {
            out.push(format!("They speak {}.", join(&langs)));
        }
        if !r.faiths.is_empty() {
            out.push(format!("Faiths: {}.", join(&r.faiths.iter().take(3).map(|f| format!("the {} faith, worshipping the {} ({} town{})", f.s("name"), f.s("worships"), f.v("towns_here").len(), s(f.v("towns_here").len()))).collect::<Vec<_>>())));
        }
    }
    out.push(String::new());
    out.push("## Who rules".into());
    out.push(String::new());
    if !r.kingdoms {
        out.push("This history has no kingdoms.".into());
    } else if r.realms.is_empty() {
        out.push("No realm holds any of this land; its towns, if any, govern themselves.".into());
    } else {
        for x in r.realms.iter().take(8) {
            let ruler = &x["ruler"];
            let who = if ruler.is_object() { format!("{}, aged {}", ruler.s("name"), ruler.i("age")) } else { "no ruler at present".into() };
            let seat = format!("from {}{}", x.s("capital_name"), if x["capital_inside"].as_bool() == Some(true) { "" } else { " (outside the region)" });
            out.push(format!("- {} ({} in 100 of the people here), ruled {seat} by {who}; {}.", upper(x.s("title")), pct(x.f("share_here")), unrest_word(x.f("unrest"))));
        }
        if r.realms.len() > 8 {
            out.push(format!("- And {} more realms with a little land here: {}.", r.realms.len() - 8, join(&r.realms[8..].iter().map(|x| x.s("title").to_string()).collect::<Vec<_>>())));
        }
        let free: Vec<&Value> = r.towns.iter().filter(|t| !t.ok("realm")).collect();
        if !free.is_empty() {
            out.push(format!("- Free: {}.", join(&more(free.iter().map(|t| r.town_name(t.i("id"))).collect(), 6))));
        }
    }
    out.push(String::new());
    out.push("## What is tense now".into());
    out.push(String::new());
    let mut picked: Vec<&Value> = Vec::new();
    for t in &r.tensions {
        if !picked.iter().any(|p| p.s("text") == t.s("text")) {
            picked.push(t);
        }
        if picked.len() >= 6 {
            break;
        }
    }
    if picked.is_empty() {
        out.push("- Nothing is recorded as stirring: a quiet corner of the world.".into());
    }
    out.extend(picked.iter().map(|t| format!("- {}", t.s("text"))));
    if !r.hooks.is_empty() {
        out.push(String::new());
        out.push("## Hooks for a session".into());
        out.push(String::new());
        out.push("Each is read off the history (sources in region.json); what the players make of it is yours.".into());
        out.push(String::new());
        out.extend(r.hooks.iter().map(|h| format!("- {}", h.s("text"))));
    }
    out.extend(["", "## Files", "", "| File | Holds |", "|---|---|",
        "| `gazetteer.md` | Towns, ruins and why they fell, rivers, notable land, with positions |",
        "| `realms.md` | The realms holding land here: rulers, faith, strength, wars |",
        "| `peoples.md` | Species, languages (word lists, how names are built) and faiths |",
        "| `timeline.md` | What happened here, oldest first, by age |",
        "| `names.md` | Fresh names coined from the local languages |",
        "| `rumours.md` | What locals say, and a key to the truth |",
        "| `map.svg` | The region: coast, rivers, relief, borders, roads, towns, ruins |",
        "| `region.json` | The same facts as data |", ""].map(String::from));
    out.join("\n")
}

// ── gazetteer ──
pub fn gazetteer(r: &Region) -> String {
    let mut out: Vec<String> = vec![format!("# Gazetteer: {}", r.title()), String::new(),
        format!("As of {}. Positions are latitude and longitude, and kilometres east and north of the centre of the circle (the grid of `map.svg`). Sizes count the people of the town itself. Trade routes are the history's own, with their length along the way they run; days of travel assume {} km a day on foot or by cart and {} km a day by ship (an assumption of this export, not of the history: weather, war and the season will change them).",
            when(r), count(FOOT_KM_DAY), count(SAIL_KM_DAY)), String::new()];
    let names: BTreeMap<i64, String> = r.towns.iter().map(|t| (t.i("id"), r.town_name(t.i("id")))).collect();
    let mut roads: BTreeMap<i64, Vec<(i64, bool, f64, i64)>> = BTreeMap::new();
    for x in &r.routes {
        for (a, b) in [(x.i("a"), x.i("b")), (x.i("b"), x.i("a"))] {
            if names.contains_key(&a) {
                roads.entry(a).or_default().push((b, x["sea"].as_bool() == Some(true), x.f("km"), x.i("days")));
            }
        }
    }
    out.push(format!("## Towns ({})", r.towns.len()));
    out.push(String::new());
    if r.towns.is_empty() {
        out.push("No town stands here.".into());
        out.push(String::new());
    }
    for t in r.towns.iter().take(TOWNS_IN_FULL) {
        out.extend(town(r, t, roads.get(&t.i("id")).map_or(&[][..], |v| v.as_slice())));
    }
    if r.towns.len() > TOWNS_IN_FULL {
        out.extend(["### Smaller towns", "", "| Town | Meaning | People | Realm | Where |", "|---|---|---|---|---|"].map(String::from));
        for t in &r.towns[TOWNS_IN_FULL..] {
            let realm = if t.ok("realm") { r.realm_name(t.i("realm"), false) } else { "free".into() };
            out.push(format!("| {} | {} | {} | {realm} | {} |", r.town_name(t.i("id")), t["meaning"].as_str().unwrap_or(""), count(t.f("people")), t.s("where")));
        }
        out.push(String::new());
    }
    out.push(format!("## Ruins ({})", r.ruins.len()));
    out.push(String::new());
    if r.ruins.is_empty() {
        out.push("No ruin is recorded here.".into());
        out.push(String::new());
    }
    for t in r.ruins.iter().take(RUINS_IN_FULL) {
        out.push(format!("### {}", r.town_name(t.i("id"))));
        out.push(String::new());
        let mut head: Vec<String> = Some(named(t)).filter(|x| !x.is_empty()).into_iter().collect();
        if t.yes("peak") {
            head.push(format!("at its greatest about {} people ({})", count(t.f("peak")), t.i("peak_year")));
        }
        head.push(format!("founded {}", t.i("founded")));
        if t.ok("abandoned") {
            head.push(format!("abandoned {}", t.i("abandoned")));
        }
        if t.ok("drowned") {
            head.push(format!("sank beneath the sea {}{}", t.i("drowned"), if t.yes("rose") { format!(", rose again {}", t.i("rose")) } else { String::new() }));
        }
        out.push(format!("*{}*", head.join(" · ")));
        out.push(String::new());
        out.push(format!("- Where: {}; {}.", where_of(t), t.s("setting")));
        out.extend(twins(r, t));
        if t.yes("why") {
            out.push(format!("- Why it fell: {}", t.s("why")));
        }
        if let Some(near) = r.towns.iter().find(|x| r.row_km(x.i("row") as usize, t.i("row") as usize) < 60.0) {
            let nm = r.town_name(near.i("id"));
            let rel = r.relative(t.i("row") as usize, near.i("row") as usize, &nm, false, false).replace(&format!(" of {nm}"), "").replace(&format!("at {nm}"), "beside it").replace(&format!("near {nm}"), "close by");
            out.push(format!("- Living town near by: {nm} ({rel})."));
        }
        out.push(String::new());
    }
    if r.ruins.len() > RUINS_IN_FULL {
        out.push(format!("Other ruins: {}.", join(&r.ruins[RUINS_IN_FULL..].iter().map(|t| format!("{} (abandoned {})", r.town_name(t.i("id")), t.i("abandoned"))).collect::<Vec<_>>())));
        out.push(String::new());
    }
    out.push("## Rivers".into());
    out.push(String::new());
    if r.rivers.is_empty() {
        out.push("No large river runs here.".into());
        out.push(String::new());
    } else {
        let said = join(&r.languages.iter().take(3).map(|x| format!("{} *{}*", x.s("name"), x["words"]["river"].as_str().unwrap_or("?"))).collect::<Vec<_>>());
        out.push(format!("Rivers have no names of their own in the history: each is known by the towns on it. Words for *river* in the local tongues: {said}."));
        out.push(String::new());
    }
    for x in &r.rivers {
        let (end, at) = (x.s("end"), x.i("end_row") as usize);
        let (rise, fall) = (r.where_(Some(x.i("source_row") as usize), None), r.where_(Some(at), None));
        let same = rise == fall;
        let enters = x["enters"].as_bool() == Some(true);
        let mut course = vec![format!("{}{rise}", if enters { "flows in " } else { "rises " })];
        let there = if same { "close by".to_string() } else { fall.clone() };
        match end {
            "joins" => {
                let into = if x.ok("joins_name") { x.s("joins_name").to_string() } else { "a larger river".into() };
                let stripped = there.strip_prefix("about ").unwrap_or(&there);
                course.push(format!("joins {into}{}", if into.contains(stripped) { String::new() } else { format!(" {there}") }));
            }
            "sea" => course.push(format!("reaches the sea {there}")),
            "lake" => course.push(format!("runs into a lake {there}")),
            "leaves" => {
                course = if same { vec![format!("{} {rise}", if enters { "crosses a corner of the region" } else { "rises and soon leaves the region" })] } else { let mut c = course; c.push(format!("flows on out of the region {fall}")); c };
            }
            _ => course.push(format!("sinks into the ground {there}")),
        }
        let towns: Vec<String> = x.v("towns").iter().filter_map(|t| t.as_str().map(str::to_string)).collect();
        let ruins: Vec<String> = x.v("ruins").iter().filter_map(|t| t.as_str().map(str::to_string)).collect();
        let along = if towns.is_empty() { String::new() } else { format!(" Towns on it, upstream first: {}.", join(&towns)) };
        let ruined = if ruins.is_empty() { String::new() } else { format!(" Ruins on its banks: {}.", join(&ruins)) };
        out.push(format!("- **{}**: about {} m³ of water a second at its lowest point here; {} km of it lies in the region. It {}.{along}{ruined}",
            upper(x.s("name")), count(x.f("flow")), count(x.f("km_inside")), join(&course)));
    }
    out.push(String::new());
    out.push("## Notable land".into());
    out.push(String::new());
    if r.landmarks.is_empty() {
        out.push("- Nothing stands out.".into());
    }
    out.extend(r.landmarks.iter().map(|m| format!("- {}", m.s("text"))));
    out.push(String::new());
    out.join("\n")
}

/// A line warning of other places here with the same name (the history may give one name to several).
fn twins(r: &Region, t: &Value) -> Vec<String> {
    let same: Vec<&Value> = r.towns.iter().chain(r.ruins.iter()).filter(|x| x.s("name") == t.s("name") && x.i("id") != t.i("id")).collect();
    if same.is_empty() {
        return Vec::new();
    }
    let told: Vec<String> = same.iter().map(|x| format!("{} {} ({})", if x.ok("people") { "the town" } else { "the ruin" }, r.town_name(x.i("id")), x.s("where"))).collect();
    vec![format!("- Name: the history calls it {}, like {}; this export calls it {} throughout to tell them apart.", t.s("name"), join(&told), r.town_name(t.i("id")))]
}

fn town(r: &Region, t: &Value, roads: &[(i64, bool, f64, i64)]) -> Vec<String> {
    let mut head: Vec<String> = Some(named(t)).filter(|x| !x.is_empty()).into_iter().collect();
    head.push(format!("about {} people", count(t.f("people"))));
    head.push(r.species.get(t.i("species") as usize).cloned().unwrap_or_else(|| "people".into()));
    if t.ok("realm") {
        let cap = r.realms.iter().find(|x| x.i("id") == t.i("realm")).is_some_and(|x| x.i("capital") == t.i("id"));
        head.push(format!("{}{}", if cap { "capital of " } else { "" }, r.realm_name(t.i("realm"), true)));
    } else if r.kingdoms {
        head.push("free".into());
    }
    if t.ok("faith") {
        head.push(format!("keeps {}", r.faith_name(t.i("faith"))));
    }
    let mut lines: Vec<String> = vec![format!("### {}", r.town_name(t.i("id"))), String::new(), format!("*{}*", head.join(" · ")), String::new(), format!("- Where: {}.", where_of(t))];
    lines.extend(twins(r, t));
    lines.push(format!("- Setting: {}.", t.s("setting")));
    let by = r.founders(t.i("id"));
    let mut founded = format!("- Founded in {}{}", t.i("founded"), by.map(|b| format!(" by {b}")).unwrap_or_default());
    if t.ok("resettled") {
        founded += &format!("; abandoned, and lived in again from {}", t.i("resettled"));
    }
    lines.push(founded + ".");
    if !roads.is_empty() {
        let mut best: BTreeMap<(String, bool), (f64, i64)> = BTreeMap::new();
        for &(b, sea, km, days) in roads {
            let key = (r.town_name(b), sea);
            if best.get(&key).is_none_or(|x| km < x.0) {
                best.insert(key, (km, days));
            }
        }
        let mut keys: Vec<&(String, bool)> = best.keys().collect();
        keys.sort_by(|a, b| best[*a].0.total_cmp(&best[*b].0).then(a.0.cmp(&b.0)));
        let leg = |k: &(String, bool)| { let (km, days) = best[k]; format!("{} ({} km, {days} day{})", k.0, count(km), if days != 1 { "s" } else { "" }) };
        let land: Vec<String> = keys.iter().filter(|k| !k.1).map(|k| leg(k)).collect();
        let sea: Vec<String> = keys.iter().filter(|k| k.1).map(|k| leg(k)).collect();
        let mut bits = Vec::new();
        if !land.is_empty() {
            bits.push(format!("by road to {}", join(&land)));
        }
        if !sea.is_empty() {
            bits.push(format!("by sea to {}", join(&sea)));
        }
        lines.push(format!("- Trade routes: {}.", bits.join("; ")));
    }
    if t.yes("goods") {
        lines.push(format!("- Within {} km: {} (deposits; the history's trade weighs them in what passes between towns).", count(GOODS_KM),
            join(&t.v("goods").iter().map(|g| format!("{} {}", g.s("grade"), g.s("name"))).collect::<Vec<_>>())));
    }
    let log = &r.book.log;
    let mut past: Vec<Value> = Vec::new();
    for x in &r.happened {
        if !x.s("source").starts_with("annal") || ["founded", "realm_fell", "peace"].contains(&x.s("kind")) {
            continue;
        }
        if x.yes("sources") {
            if let Some(a) = x.ids("sources").iter().map(|&i| &log[i as usize]).find(|a| a.ids("settlements").first() == Some(&t.i("id"))) {
                let mut y = x.clone();
                y["year"] = a["year"].clone();
                y["text"] = json!(r.sentence(a));
                past.push(y);
            }
        } else if log[x.i("id") as usize].ids("settlements").first() == Some(&t.i("id")) {
            past.push(x.clone());
        }
    }
    past.sort_by(|a, b| b.f("weight").total_cmp(&a.f("weight")).then(b.i("year").cmp(&a.i("year"))));
    let mut keep: Vec<&Value> = past.iter().take(4).collect();
    keep.sort_by_key(|x| x.i("year"));
    if !keep.is_empty() {
        lines.push(format!("- Past: {}", keep.iter().map(|x| format!("({}) {}", x.i("year"), x.s("text"))).collect::<Vec<_>>().join(" ")));
    }
    lines.push(String::new());
    lines
}

// ── realms ──
pub fn realms(r: &Region) -> String {
    let mut out: Vec<String> = vec![format!("# Realms: {}", r.title()), String::new(),
        format!("As of {}: the realms that hold land or towns in the region, the greatest here first. Unrest is the realm's strain, from calm through uneasy and troubled to close to breaking.", when(r)), String::new()];
    if !r.kingdoms {
        out.push("This history has no kingdoms.".into());
        out.push(String::new());
        return out.join("\n");
    }
    if r.realms.is_empty() {
        out.push("No realm holds land here.".into());
        out.push(String::new());
    }
    for x in &r.realms {
        out.extend(realm(r, x));
    }
    let fallen = fallen(r);
    if !fallen.is_empty() {
        out.push("## Realms that once ruled here".into());
        out.push(String::new());
        for f in &fallen {
            out.push(format!("- {} ({}–{}), ruled from {}: {}", upper(&r.realm_name(f.i("id"), true)), f.i("founded"), f.i("ended"), r.town_name(f.i("first_capital")), f.s("text")));
        }
        out.push(String::new());
    }
    out.join("\n")
}

fn realm(r: &Region, x: &Value) -> Vec<String> {
    let meaning = if x.yes("meaning") { format!(" (“{}”)", x.s("meaning")) } else { String::new() };
    let mut out: Vec<String> = vec![format!("## {}{meaning}", upper(x.s("title"))), String::new()];
    let capital = x.i("capital");
    let seat = format!("{}{}", x.s("capital_name"), if x["capital_inside"].as_bool() == Some(true) { " (in the region)".to_string() } else {
        format!(" (outside the region, {})", r.where_(r.place_row(capital), None)) });
    out.push(format!("- **Seat**: {seat}. Founded in {}{}.", x.i("founded"), if x.ok("parent") { format!(", breaking from {}", r.realm_name(x.i("parent"), true)) } else { String::new() }));
    if x.yes("arms") {
        let story = x["arms"].v("story");
        let mut told: Vec<&Value> = story.iter().take(1).collect();
        if story.len() > 1 {
            told.extend(&story[1..][(story.len() - 1).saturating_sub(2)..]);
        }
        out.push(format!("- **Arms**: {} {}", x["arms"].s("blazon"), told.iter().map(|s| format!("{} ({})", s.s("text"), s.i("year"))).collect::<Vec<_>>().join(" ")));
    }
    let ruler = &x["ruler"];
    if ruler.is_object() {
        let traits: Vec<String> = ruler.v("traits").iter().filter_map(|t| t.as_str().map(str::to_string)).collect();
        let traits = if traits.is_empty() { "unremarkable".to_string() } else { join(&traits) };
        let how = match ruler.s("how") { "child" => "as a child", "usurper" => "by seizing the throne", "chosen" => "chosen by the great", "heir" => "as heir", "founder" => "as founder", "rebel" => "as leader of a breakaway", _ => "" };
        let meaning = if ruler.yes("meaning") { format!(" (“{}”)", ruler.s("meaning")) } else { String::new() };
        let house = if ruler.s("house") == ruler.s("name").split(' ').next().unwrap_or("") { format!("first of the house of {}", ruler.s("house")) } else { format!("of the house of {}", ruler.s("house")) };
        out.push(format!("- **Ruler**: {}{meaning}, aged {}, {house}; on the throne since {}{}. {}.", ruler.s("name"), ruler.i("age"), ruler.i("since"),
            if how.is_empty() { String::new() } else { format!(", {how}") }, upper(&traits)));
    } else {
        out.push("- **Ruler**: none at present.".into());
    }
    let sp = r.species.get(x.i("species") as usize).cloned().unwrap_or_else(|| "people".into());
    let faith = if x.ok("faith") && x.i("faith") >= 0 { r.faith_name(x.i("faith")) } else { "no faith of its own".into() };
    let then = if x.yes("founding_language") && x["founding_language"] != x["language"] { format!(" (its founders spoke {})", x.s("founding_language")) } else { String::new() };
    out.push(format!("- **People**: ruled by {sp}; its seat speaks {}{then}; keeps {faith}.", if x.yes("language") { x.s("language") } else { "an unknown tongue" }));
    let share = if x.yes("share") { format!(" ({:.1} in 100 of all the world's people)", x.f("share") * 100.0) } else { String::new() };
    let here: Vec<String> = x.ids("towns_here").iter().map(|&i| r.town_name(i)).collect();
    out.push(format!("- **Strength**: {} town{} and about {} people in all{share}. Here: about {} people{}.", x.i("towns"), if x.i("towns") != 1 { "s" } else { "" },
        count(x.f("people")), count(x.f("people_here")), if here.is_empty() { String::new() } else { format!(", in {}", join(&more(here, 8))) }));
    let strains = if x.f("unrest") >= 0.2 { r.strains(x.i("id")) } else { String::new() };
    out.push(format!("- **Mood**: {}{}.", unrest_word(x.f("unrest")), if strains.is_empty() { String::new() } else { format!(" ({strains})") }));
    let wars = x.v("wars");
    let going: Vec<&Value> = wars.iter().filter(|w| w["ended"].is_null()).collect();
    let past: Vec<&Value> = wars.iter().filter(|w| !w["ended"].is_null()).collect();
    if !going.is_empty() {
        out.push(format!("- **At war**: {}.", going.iter().map(|w| format!("with {} since {} ({})", w.s("with_name"), w.i("began"), if w["attacker"].as_bool() == Some(true) { "attacking" } else { "defending" })).collect::<Vec<_>>().join("; ")));
    }
    if !past.is_empty() {
        let mut foes: BTreeMap<i64, Vec<&Value>> = BTreeMap::new();
        for w in &past {
            foes.entry(w.i("with")).or_default().push(w);
        }
        let mut order: Vec<(i64, Vec<&Value>)> = foes.into_iter().collect();
        order.sort_by(|a, b| b.1.len().cmp(&a.1.len()).then(a.0.cmp(&b.0)));
        let bits: Vec<String> = order.iter().map(|(other, ws)| {
            let last = ws.iter().max_by_key(|w| w.i("began")).unwrap();
            format!("{} ({} war{}, the last {}–{})", r.realm_name(*other, true), ws.len(), s(ws.len()), last.i("began"), last.i("ended"))
        }).collect();
        out.push(format!("- **Old quarrels**: {}.", join(&bits.into_iter().take(5).collect::<Vec<_>>())));
    }
    let claims = claims(r, x.i("id"));
    if !claims.is_empty() {
        out.push(format!("- **Claims**: {claims}"));
    }
    let rulers = x.ids("rulers");
    if rulers.len() > 1 {
        let mut lines = Vec::new();
        let before = &rulers[..rulers.len() - 1];
        for &rid in &before[before.len().saturating_sub(5)..] {
            let q = &r.book.rulers[rid as usize];
            let end = if q.ok("died") { q["died"].clone() } else { q["reign_end"].clone() };
            let why = match q.s("end") { "old age" => "died old", "natural" => "died", "battle" => "fell in battle", "plague" => "died of plague", "overthrown" => "overthrown", "realm fell" => "the realm fell", other => other };
            lines.push(format!("{} ({}–{}{})", r.ruler_name(rid), q.i("crowned"), if end.is_null() { "?".to_string() } else { end.to_string() }, if why.is_empty() { String::new() } else { format!(", {why}") }));
        }
        out.push(format!("- **Rulers before** ({} in all; the last few): {}.", x.i("ruler_count") - 1, lines.join("; ")));
    }
    out.push(String::new());
    out
}

/// Towns this realm lost by war that another realm still holds in the year.
fn claims(r: &Region, rid: i64) -> String {
    let mut lost: BTreeMap<i64, (i64, i64)> = BTreeMap::new();
    for a in r.book.by_realm.get(&(rid as usize)).into_iter().flatten().map(|&k| &r.book.log[k]) {
        if a.i("year") > r.year {
            break;
        }
        let (rs, ss) = (a.ids("realms"), a.ids("settlements"));
        if a.s("kind") == "taken" && rs.len() > 1 && rs[1] == rid && !ss.is_empty() {
            lost.insert(ss[0], (rs[0], a.i("year")));
        }
    }
    let mut order: Vec<(&i64, &(i64, i64))> = lost.iter().collect();
    order.sort_by_key(|x| x.1 .1);
    let bits: Vec<String> = order.iter().filter(|(&i, &(by, _))| r.owner_of.get(&(i as usize)) == Some(&by))
        .map(|(&i, &(by, year))| format!("{}, lost to {} in {year}", r.town_name(i), r.realm_name(by, true))).collect();
    if bits.is_empty() { String::new() } else { format!("{}.", join(&bits[bits.len().saturating_sub(4)..])) }
}

fn fallen(r: &Region) -> Vec<Value> {
    let mut seen: BTreeMap<i64, ()> = BTreeMap::new();
    let living: Vec<i64> = r.realms.iter().map(|x| x.i("id")).collect();
    for a in &r.book.log {
        if a.i("year") > r.year {
            break;
        }
        if ["realm_founded", "joined", "subdued", "taken"].contains(&a.s("kind")) && !a.ids("realms").is_empty() && a.ids("settlements").iter().any(|i| r.region_towns_ever.contains(i)) {
            let rid = a.ids("realms")[0];
            let Some(realm) = r.e.realms.realms.get(rid as usize) else { continue };
            if living.contains(&rid) || realm.ended.is_none_or(|e| e > r.year) {
                continue;
            }
            seen.entry(rid).or_default();
        }
    }
    let mut order: Vec<i64> = seen.keys().copied().collect();
    order.sort_by_key(|&k| (r.e.realms.realms[k as usize].founded, k));
    order.into_iter().map(|rid| {
        let realm = &r.e.realms.realms[rid as usize];
        let end = r.book.by_realm.get(&(rid as usize)).into_iter().flatten().map(|&k| &r.book.log[k]).find(|a| a.s("kind") == "realm_fell");
        let text = end.map(|a| r.sentence(a)).unwrap_or_else(|| format!("it ended in {}.", realm.ended.unwrap_or(0)));
        json!({"id": rid, "founded": realm.founded, "ended": realm.ended, "first_capital": realm.first_capital, "text": text})
    }).collect()
}

// ── peoples ──
pub fn peoples(r: &Region) -> String {
    let mut out: Vec<String> = vec![format!("# Peoples: {}", r.title()), String::new(), format!("As of {}.", when(r)), String::new(), "## Species".into(), String::new()];
    for sp in &r.species_facts {
        out.push(format!("### {}", sp.s("name")));
        out.push(String::new());
        out.push(format!("About {} here ({} in 100 of the people), in {} of the towns; {} in 100 of them farm or herd.", count(sp.f("people")), pct(sp.f("share")), sp.i("towns"), pct(sp.f("farming"))));
        if sp.yes("below") {
            out.push(format!("About {} of them live below ground, in halls dug into the mountains.", count(sp.f("below"))));
        }
        let mut lines: Vec<String> = Vec::new();
        if sp.yes("lifespan") {
            lines.push(format!("They live to about {} years.", count(sp.f("lifespan"))));
        }
        let (t, e) = (sp.v("temperature_c"), sp.v("elevation_m"));
        if t.len() == 4 {
            let mut where_ = format!("They are happiest where the year averages {} to {} °C", crate::region_time::fnum(&t[1]), crate::region_time::fnum(&t[2]));
            if e.len() == 4 {
                where_ += &if e[1].as_f64().unwrap_or(0.0) > 0.0 { format!(", at {} to {} m", count(e[1].as_f64().unwrap_or(0.0)), count(e[2].as_f64().unwrap_or(0.0))) } else { format!(", below {} m", count(e[2].as_f64().unwrap_or(0.0))) };
            }
            lines.push(where_ + ".");
        }
        if sp.ok("warlike") && sp.f("warlike") != 1.0 {
            lines.push(format!("They are {}", if sp.f("warlike") > 1.0 { "quick to fight." } else { "slow to fight." }));
        }
        if sp.ok("magic_affinity") {
            let m = sp.f("magic_affinity");
            if m >= 0.7 || m <= 0.3 {
                lines.push(if m >= 0.7 { "Magic comes easily to them." } else { "Magic comes hard to them." }.into());
            }
        }
        if sp.ok("sea_stage") {
            if let Some(stage) = SEA_STAGES.get(sp.i("sea_stage") as usize) {
                lines.push(format!("The best craft they build here are {stage}."));
            }
        }
        if !lines.is_empty() {
            out.push(lines.join(" "));
        }
        out.push(String::new());
    }
    out.push("## Languages".into());
    out.push(String::new());
    if !r.present {
        out.push(format!("Words are given as spoken in year {} (the present of the history), the only words kept; a language that has died since is given as last spoken.", r.now));
        out.push(String::new());
    }
    let mut shown: Vec<&Value> = Vec::new();
    for x in &r.languages {
        out.extend(language(r, x, &shown));
        shown.push(x);
    }
    out.push("## Faiths".into());
    out.push(String::new());
    if !r.kingdoms {
        out.push("This history has no faiths.".into());
        out.push(String::new());
    } else if r.faiths.is_empty() {
        out.push("No town here keeps a faith.".into());
        out.push(String::new());
    }
    for f in &r.faiths {
        let origin_where = f.s("origin_where");
        let inside = f["origin_inside"].as_bool() == Some(true);
        let where_ = format!("at {}{}", f.s("origin"), if f.yes("origin_where") && !origin_where.starts_with("at ") { format!(", {origin_where}") } else if inside { String::new() } else { " (outside the region)".into() });
        let prophet = format!("the prophet {}{}", f.s("prophet"), if f.yes("prophet_meaning") { format!(" (“{}”)", f.s("prophet_meaning")) } else { String::new() });
        let zeal = if f.ok("zeal") && f.f("zeal") >= 1.2 { "fiery" } else if f.ok("zeal") && f.f("zeal") <= 0.8 { "mild" } else { "steady" };
        let parent = if f.yes("parent_name") { format!(", breaking away from {}", f.s("parent_name")) } else { String::new() };
        let towns: Vec<String> = f.v("towns_here").iter().filter_map(|t| t.as_str().map(str::to_string)).collect();
        let realms: Vec<String> = f.v("realms").iter().filter_map(|t| t.as_str().map(str::to_string)).collect();
        out.push(format!("### The {} faith", f.s("name")));
        out.push(String::new());
        out.push(format!("Worships the {}. Founded in {} {where_} by {prophet}{parent}; a {zeal} faith. Kept here in {}.{}", f.s("worships"), f.i("founded"), join(&more(towns, 8)),
            if realms.is_empty() { String::new() } else { format!(" It is the faith of {}.", join(&realms)) }));
        out.push(String::new());
    }
    out.join("\n")
}

fn language(r: &Region, x: &Value, shown: &[&Value]) -> Vec<String> {
    let sp = if x.ok("species") { r.species.get(x.i("species") as usize).cloned().unwrap_or_else(|| "?".into()) } else { "?".into() };
    let family = if x.i("family") == x.i("id") { String::new() } else { format!(", of the {} family", x.s("family_name")) };
    let born = if x.yes("parent_name") { format!("; its own tongue since {}, out of {}", x.i("born"), x.s("parent_name")) } else { String::new() };
    let dead = if x.ok("died") { format!(" It has since died out (year {}).", x.i("died")) } else { String::new() };
    let towns: Vec<String> = x.v("towns").iter().filter_map(|t| t.as_str().map(str::to_string)).collect();
    let mut out: Vec<String> = vec![format!("### {}", x.s("name")), String::new(),
        format!("Spoken by {sp}{family}{born}: about {} speakers here.{}{dead}", count(x.f("speakers_here")), if towns.is_empty() { String::new() } else { format!(" Towns: {}.", join(&towns.iter().take(10).cloned().collect::<Vec<_>>())) }), String::new()];
    let words = x["words"].as_object().cloned().unwrap_or_default();
    let mut kin: Option<&Value> = None;
    for y in shown {
        if y.i("family") == x.i("family") && y["words"].as_object().is_some_and(|w| !w.is_empty()) {
            let same = words.iter().filter(|(m, w)| y["words"].get(m.as_str()) == Some(*w)).count();
            if !words.is_empty() && same as f64 >= 0.5 * words.len() as f64 {
                kin = Some(y);
                break;
            }
        }
    }
    if let Some(k) = kin {
        let differ: Vec<(&String, &Value)> = words.iter().filter(|(m, w)| k["words"].get(m.as_str()) != Some(*w)).collect();
        let order: Vec<&str> = crate::region_story::WORDS.to_vec();
        let mut differ = differ;
        differ.sort_by_key(|(m, _)| order.iter().position(|o| o == m).unwrap_or(usize::MAX));
        let understood = x["understands"][k.i("id").to_string()].as_str();
        let hear = understood.map(|u| format!(" Speakers of the two understand {u}.")).unwrap_or_default();
        out.push(format!("Close kin of {}: {} of the {} words below are the same.{hear} It differs in: {}.", k.s("name"), words.len() - differ.len(), words.len(),
            differ.iter().map(|(m, w)| format!("{m} *{}*", w.as_str().unwrap_or(""))).collect::<Vec<_>>().join(", ")));
        out.push(String::new());
    } else if !words.is_empty() {
        out.push("| Meaning | Word | Meaning | Word | Meaning | Word |".into());
        out.push("|---|---|---|---|---|---|".into());
        let items: Vec<(&str, &str)> = crate::region_story::WORDS.iter().filter_map(|m| words.get(*m).map(|w| (*m, w.as_str().unwrap_or("")))).collect();
        let third = items.len().div_ceil(3);
        for k in 0..third {
            let mut cells: Vec<String> = Vec::new();
            for col in 0..3 {
                let j = k + col * third;
                if j < items.len() {
                    cells.push(items[j].0.to_string());
                    cells.push(format!("*{}*", items[j].1));
                } else {
                    cells.push(String::new());
                    cells.push(String::new());
                }
            }
            out.push(format!("| {} |", cells.join(" | ")));
        }
        out.push(String::new());
    }
    if x.yes("dress") {
        let d = &x["dress"];
        let hist = d.v("history");
        out.push(format!("**Dress.** {} {}{}", d.s("ordinary"), d.s("notable"),
            if hist.is_empty() { String::new() } else { format!(" {}", hist[hist.len().saturating_sub(2)..].iter().map(|h| format!("{} ({})", h.s("text"), h.i("year"))).collect::<Vec<_>>().join(" ")) }));
        out.push(String::new());
    }
    if x.yes("grammar") {
        let g: Vec<String> = x.v("grammar").iter().filter_map(|t| t.as_str().map(str::to_string)).collect();
        out.push(format!("**Grammar.** {}", g.join(" ")));
        out.push(String::new());
        out.push(format!("**Sayings.** {}", x.v("sayings").iter().map(|s| format!("“{}”: *{}*", s.s("english"), s.s("said"))).collect::<Vec<_>>().join("; ")));
        out.push(String::new());
    }
    if !x.v("names").is_empty() {
        out.push("**How place names are built.** A place is named for its land (river, ford, hill, shore, forest …), often with a word before or after it (a colour, a size, an animal); then the name wears down as the language changes, so old names no longer match today's words exactly. Names here:".into());
        out.push(String::new());
        for n in x.v("names").iter().take(6) {
            let parts: Vec<String> = n["parts"].as_object().map(|p| p.iter().map(|(m, w)| format!("*{}* “{m}”", w.as_str().unwrap_or(""))).collect()).unwrap_or_default();
            let given = if n["forebear"].as_bool() == Some(true) { format!(", named in {}, a forebear of {}", n.s("named_in"), x.s("name")) } else { String::new() };
            out.push(format!("- {}: “{}”{given}{}", n.s("name"), n.s("meaning"), if parts.is_empty() { String::new() } else { format!(" (today: {})", parts.join(", ")) }));
        }
        out.push(String::new());
    }
    out
}

// ── timeline ──
fn kind_words(kind: &str) -> (String, String) {
    const WORDS: [(&str, &str, &str); 34] = [("founded", "town founded", "towns founded"), ("joined", "town joining a realm", "towns joining realms"),
        ("battle", "battle", "battles"), ("crowned", "ruler crowned", "rulers crowned"), ("ruler_died", "death of a ruler", "deaths of rulers"),
        ("peace", "peace", "peaces"), ("war", "war begun", "wars begun"), ("struck", "town struck by hard years", "towns struck by hard years"),
        ("taken", "town taken", "towns taken"), ("subdued", "town subdued", "towns subdued"), ("succession_crisis", "quarrel over a throne", "quarrels over a throne"),
        ("converted", "realm changing faith", "realms changing faith"), ("eruption", "eruption", "eruptions"), ("drought", "drought", "droughts"),
        ("language", "language born", "languages born"), ("seafaring", "first at sea", "firsts at sea"), ("landfall", "landfall", "landfalls"),
        ("sacked", "town sacked", "towns sacked"), ("razed", "town razed", "towns razed"), ("capital_moved", "capital moved", "capitals moved"),
        ("rising", "rising", "risings"), ("faith_founded", "faith founded", "faiths founded"), ("plague", "plague", "plagues"),
        ("resettled", "ruin resettled", "ruins resettled"), ("earthquake", "earthquake", "earthquakes"), ("tsunami", "great wave", "great waves"),
        ("flood", "flood", "floods"), ("sundering", "sundering of the land", "sunderings of the land"), ("sundered", "land sunk or risen", "lands sunk or risen"),
        ("abandoned", "town abandoned", "towns abandoned"), ("wild_surge", "wild surge of magic", "wild surges of magic"),
        ("curse_winter", "cursed winter", "cursed winters"), ("hearth", "hearth of farming", "hearths of farming"), ("farming", "arrival of farming", "arrivals of farming")];
    WORDS.iter().find(|w| w.0 == kind).map_or_else(|| (kind.replace('_', " "), format!("{}s", kind.replace('_', " "))), |w| (w.1.to_string(), w.2.to_string()))
}

fn counted(n: usize, kind: &str) -> String {
    let (one, many) = kind_words(kind);
    format!("{n} {}", if n == 1 { one } else { many })
}

/// Runs told as one line: rulers of one realm overthrown again and again, battles fought over one town in one stretch of
/// years, a realm changing faith back and forth, faiths founded one after another.
fn fold(r: &Region, items: Vec<Value>) -> Vec<Value> {
    let log = &r.book.log;
    let mut groups: Vec<(Vec<i64>, Vec<usize>)> = Vec::new();
    let put = |key: Vec<i64>, k: usize, groups: &mut Vec<(Vec<i64>, Vec<usize>)>| {
        match groups.iter_mut().find(|g| g.0 == key) { Some(g) => g.1.push(k), None => groups.push((key, vec![k])) }
    };
    for (k, x) in items.iter().enumerate() {
        if !x.s("source").starts_with("annal ") || x.yes("sources") {
            continue;
        }
        let a = &log[x.i("id") as usize];
        let (kind, f) = (a.s("kind"), &a["figures"]);
        let (rs, ss) = (a.ids("realms"), a.ids("settlements"));
        // keys: 1 overthrown, 2 fight, 3 converted, 4 faiths, 5 crisis
        if kind == "ruler_died" && ["overthrown", "killed", "murdered"].contains(&f.s("how")) && !rs.is_empty() {
            put(vec![1, rs[0]], k, &mut groups);
        } else if (kind == "battle" || kind == "taken") && !ss.is_empty() && rs.len() >= 2 {
            let (lo, hi) = (rs[0].min(rs[1]), rs[0].max(rs[1]));
            put(vec![2, ss[0], lo, hi], k, &mut groups);
        } else if kind == "converted" && !rs.is_empty() {
            put(vec![3, rs[0]], k, &mut groups);
        } else if kind == "faith_founded" {
            put(vec![4], k, &mut groups);
        } else if kind == "succession_crisis" && !rs.is_empty() {
            put(vec![5, rs[0]], k, &mut groups);
        } else if kind == "crowned" && f.s("how") == "chosen" && !rs.is_empty() {
            put(vec![5, rs[0]], k, &mut groups);
        }
    }
    let mut gone: Vec<bool> = vec![false; items.len()];
    let mut out: Vec<Value> = Vec::new();
    for (key, mut xs) in groups {
        xs.sort_by_key(|&k| (items[k].i("year"), items[k].i("id")));
        let mut runs: Vec<Vec<usize>> = Vec::new();
        let mut cur: Vec<usize> = Vec::new();
        for k in xs {
            if !cur.is_empty() && key[0] == 2 && items[k].i("year") - items[*cur.last().unwrap()].i("year") > 40 {
                runs.push(std::mem::take(&mut cur));
            }
            cur.push(k);
        }
        runs.push(cur);
        for run in runs {
            let least = if key[0] == 2 { 2 } else { 3 };
            if key[0] == 2 && run.iter().filter(|&&k| items[k].s("kind") == "battle").count() < 2 {
                continue;
            }
            if key[0] == 5 && run.iter().filter(|&&k| items[k].s("kind") == "succession_crisis").count() < 3 {
                continue;
            }
            if run.len() < least {
                continue;
            }
            let annals: Vec<&Value> = run.iter().map(|&k| &log[items[k].i("id") as usize]).collect();
            let Some(text) = fold_text(r, &key, &annals) else { continue };
            for &k in &run {
                gone[k] = true;
            }
            let (first, last) = (items[run[0]].i("year"), items[*run.last().unwrap()].i("year"));
            out.push(json!({"year": first, "end": last, "text": text, "weight": run.iter().map(|&k| items[k].f("weight")).fold(f64::NEG_INFINITY, f64::max) + 1.0,
                "kind": items[run[0]]["kind"], "source": "folded"}));
        }
    }
    let mut kept: Vec<Value> = items.into_iter().enumerate().filter(|(k, _)| !gone[*k]).map(|(_, x)| x).collect();
    kept.extend(out);
    kept
}

fn fold_text(r: &Region, key: &[i64], annals: &[&Value]) -> Option<String> {
    const NUMBER_WORDS: [&str; 13] = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"];
    match key[0] {
        1 => {
            let who: Vec<String> = annals.iter().filter(|a| !a.ids("rulers").is_empty()).map(|a| format!("{} ({})", r.ruler_name(a.ids("rulers")[0]), a.i("year"))).collect();
            Some(format!("{} rulers of {} were overthrown and killed: {}.", annals.len(), r.realm_name(key[1], true), join(&more(who, 6))))
        }
        2 => {
            let town = r.town_name(key[1]);
            let battles: Vec<&&Value> = annals.iter().filter(|a| a.s("kind") == "battle").collect();
            let mut wins: BTreeMap<i64, i64> = BTreeMap::new();
            let mut dead = 0.0;
            for a in &battles {
                let f = &a["figures"];
                if let Some(w) = f["winner"].as_i64() {
                    *wins.entry(w).or_default() += 1;
                }
                dead += f.v("dead").iter().filter_map(Value::as_f64).sum::<f64>() + f.f("civilians");
            }
            let sides = [key[2], key[3]];
            let short = |s: i64| r.realm_name(s, false).rsplit(" of ").next().unwrap_or("").to_string();
            let winners: Vec<i64> = sides.iter().copied().filter(|s| wins.get(s).is_some_and(|&w| w > 0)).collect();
            let score = if winners.len() == 1 {
                format!("{} won {}", short(winners[0]), if battles.len() == 2 { "both" } else { "all of them" })
            } else {
                join(&sides.iter().map(|&s| format!("{} won {}", short(s), wins.get(&s).copied().unwrap_or(0))).collect::<Vec<_>>())
            };
            let hands: Vec<String> = annals.iter().filter(|a| a.s("kind") == "taken").map(|a| format!("{} took it in {}", r.realm_name(a.ids("realms")[0], false).rsplit(" of ").next().unwrap_or(""), a.i("year"))).collect();
            let n = battles.len();
            let word = if n < NUMBER_WORDS.len() { NUMBER_WORDS[n].to_string() } else { n.to_string() };
            Some(format!("{} battles at {town} between {}: {score}; about {} died.{}", upper(&word), join(&sides.iter().map(|&s| r.realm_name(s, true)).collect::<Vec<_>>()), count(dead),
                if hands.is_empty() { String::new() } else { format!(" {}.", upper(&join(&hands))) }))
        }
        3 => {
            let took: Vec<String> = annals.iter().filter_map(|a| a.ids("faiths").first().copied().and_then(|f| r.e.realms.belief.faiths.get(f as usize))
                .map(|f| format!("the {} ({})", f.name, a.i("year")))).collect();
            Some(format!("{} changed its faith {} times: {}.", upper(&r.realm_name(key[1], true)), took.len(), join(&took)))
        }
        4 => {
            let told: Vec<String> = annals.iter().map(|a| {
                let f = &a["figures"];
                let faith = a.ids("faiths").first().and_then(|&x| r.e.realms.belief.faiths.get(x as usize)).map_or("a faith".to_string(), |x| x.name.clone());
                let place = a.ids("settlements").first().map_or("an unknown place".to_string(), |&i| r.town_name(i));
                format!("the {faith} at {place} ({}{})", a.i("year"), if f.yes("worships") { format!(", the {}", f.s("worships")) } else { String::new() })
            }).collect();
            Some(format!("New faiths were taught here, one after another: {}.", join(&more(told, 6))))
        }
        5 => {
            let crises = annals.iter().filter(|a| a.s("kind") == "succession_crisis").count();
            let chosen: Vec<String> = annals.iter().filter(|a| a.s("kind") == "crowned" && !a.ids("rulers").is_empty()).map(|a| format!("{} ({})", r.ruler_name(a.ids("rulers")[0]), a.i("year"))).collect();
            Some(format!("{crises} times a ruler of {} died with no heir and the realm was torn by a quarrel over the throne{}.", r.realm_name(key[1], true),
                if chosen.is_empty() { String::new() } else { format!("; the great chose new houses: {}", join(&more(chosen, 6))) }))
        }
        _ => None,
    }
}

pub fn timeline(r: &Region) -> String {
    let mut out: Vec<String> = vec![format!("# Timeline: {}", r.title()), String::new(),
        format!("What happened here, oldest first, to {}, grouped by who held the land. Runs of like happenings are told as one line; what is left out is counted at the end of each age. Every entry's source in the history (annal or event number) is in region.json.", when(r)), String::new()];
    let items: Vec<&Value> = r.happened.iter().filter(|x| !x.yes("folded")).collect();
    for age in &r.ages {
        let (start, end) = (age.i("start"), age.i("end"));
        let inside: Vec<Value> = items.iter().filter(|x| start <= x.i("year") && x.i("year") <= end).map(|x| (*x).clone()).collect();
        out.push(format!("## {} ({start}–{end})", age.s("title")));
        out.push(String::new());
        let abroad: Vec<&Value> = inside.iter().filter(|x| x.yes("abroad")).collect();
        let rest: Vec<Value> = inside.iter().filter(|x| !x.yes("abroad")).cloned().collect();
        let mut inside = if r.kingdoms { fold(r, rest) } else { rest };
        inside.sort_by_key(|x| (x.i("year"), if x.ok("end") { x.i("end") } else { x.i("year") }));
        if inside.is_empty() {
            out.push("Nothing is recorded.".into());
            out.push(String::new());
            continue;
        }
        let mut keep: Vec<usize> = (0..inside.len()).collect();
        if inside.len() > TIMELINE_PER_AGE {
            let mut ranked: Vec<usize> = (0..inside.len()).collect();
            ranked.sort_by(|&a, &b| inside[b].f("weight").total_cmp(&inside[a].f("weight")).then(inside[a].i("year").cmp(&inside[b].i("year"))).then(a.cmp(&b)));
            keep = ranked[..TIMELINE_PER_AGE].to_vec();
            keep.sort_unstable();
        }
        let mut lines: Vec<(String, String, String)> = Vec::new();
        for &k in &keep {
            let x = &inside[k];
            let when = if x.ok("end") && x.i("end") != x.i("year") { format!("{}–{}", x.i("year"), x.i("end")) } else { x.i("year").to_string() };
            if let Some(last) = lines.last_mut().filter(|l| l.0 == when && (l.1 == "succession_crisis" || l.1 == "ruler_died") && x.s("kind") == "crowned") {
                let then = if x.s("text").starts_with("The ") { lower_first(x.s("text")) } else { x.s("text").to_string() };
                *last = (when, "joined".into(), format!("{}; {then}", last.2.trim_end_matches('.')));
            } else {
                lines.push((when, x.s("kind").to_string(), x.s("text").to_string()));
            }
        }
        out.extend(lines.iter().map(|(w, _, t)| format!("- **{w}** {t}")));
        let left: Vec<&Value> = (0..inside.len()).filter(|k| !keep.contains(k)).map(|k| &inside[k]).collect();
        let mut notes: Vec<String> = Vec::new();
        if !left.is_empty() {
            let mut kinds: BTreeMap<String, usize> = BTreeMap::new();
            for x in &left {
                *kinds.entry(x.s("kind").to_string()).or_default() += 1;
            }
            let mut order: Vec<(String, usize)> = kinds.into_iter().collect();
            order.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
            notes.push(format!("in these years, {}", join(&order.iter().map(|(k, n)| counted(*n, k)).collect::<Vec<_>>())));
        }
        if !abroad.is_empty() {
            let deeds = if abroad.len() == 1 { "one deed".to_string() } else { counted(abroad.len(), "deed") };
            notes.push(format!("abroad, {deeds} of realms ruled from here (towns taken, sacked or fought over beyond the circle)"));
        }
        if !notes.is_empty() {
            out.push(format!("- *Also: {}.*", notes.join("; ")));
        }
        out.push(String::new());
    }
    out.join("\n")
}
