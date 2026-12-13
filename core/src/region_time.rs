//! What happened in a region, and what is tense there now (legacy/python/histsim/export_region.py, the end of Region): the timeline,
//! the ages, the tensions and the hooks for a session. Items are JSON objects, as Python's dicts were.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::{json, Value};

use crate::region::*;

const AGE_MIN_YEARS: i64 = 200;
const RECENT_YEARS: i64 = 60;
const REALM_KINDS: [&str; 12] = ["war", "peace", "realm_founded", "realm_fell", "crowned", "ruler_died", "succession_crisis",
    "converted", "capital_moved", "unrest", "sacked", "razed"];
const ABROAD_KINDS: [&str; 7] = ["sacked", "razed", "taken", "subdued", "battle", "joined", "rising"];
const KNOWN_KINDS: [&str; 23] = ["war", "peace", "realm_founded", "realm_fell", "crowned", "ruler_died", "succession_crisis",
    "converted", "capital_moved", "unrest", "sacked", "razed", "founded", "named", "resettled", "struck", "abandoned",
    "joined", "subdued", "battle", "taken", "rising", "faith_founded"];
const KNOWN_MORE: [&str; 4] = ["faith_split", "faith_died", "command_void", "sundered"];

fn known(kind: &str) -> bool {
    KNOWN_KINDS.contains(&kind) || KNOWN_MORE.contains(&kind)
}

impl Region<'_> {
    /// An event of the log, as it touched this region.
    pub fn event_sentence(&self, e: &Value) -> String {
        let name = self.event_name(e, true);
        let kind = e.s("type");
        let eff = &e["effects"];
        let where_ = self.where_(self.event_row(e), if e.ok("year") { Some(e.i("year")) } else { None });
        let deaths = eff.f("deaths");
        let tail = if deaths != 0.0 { format!("; in all it killed about {}", count(deaths)) } else { String::new() };
        match kind {
            "eruption" => {
                let ash = if e.yes("radius_km") { format!(", and ash fell up to {} km downwind", count(e.f("radius_km"))) } else { String::new() };
                let cool = if eff.yes("cooling_c") { format!("; the world grew {} °C colder for a few years", fnum(&eff["cooling_c"])) } else { String::new() };
                return format!("{name}: the volcano {where_} erupted{ash}{cool}{tail}.");
            }
            "curse_winter" => {
                let c = if eff.ok("cooling_c") { fnum(&eff["cooling_c"]) } else { "?".into() };
                return format!("{name}: a magical winter, up to {c} °C colder than usual, centred {where_}{tail}.");
            }
            "wild_surge" => {
                let change = eff.f("magic_change");
                let after = if change < 0.0 { " and left the land's magic weaker" } else if change != 0.0 { " and left the land's magic stronger" } else { "" };
                return format!("{name}: wild magic broke loose {where_}{after}{tail}.");
            }
            "drought" => {
                let n = if e.yes("ended") { Some(e.i("ended") - e.i("year") + 1) } else { None };
                let span = n.filter(|&n| n > 1).map(|n| format!(" for {}", years(n))).unwrap_or_default();
                return format!("{name}: the rains failed {where_}{span}{tail}.");
            }
            "plague" => {
                let mut order: Vec<String> = Vec::new();
                for p in e.v("path") {
                    if p["settlement"].as_i64().is_some_and(|s| self.region_towns_ever.contains(&s)) {
                        let t = self.town_name(p.i("settlement"));
                        if !order.contains(&t) {
                            order.push(t);
                        }
                    }
                }
                let more = order.len() as i64 - 6;
                let towns = if more > 0 {
                    let mut shown: Vec<String> = order[..6].to_vec();
                    shown.push(format!("{more} more"));
                    join(&shown)
                } else {
                    join(&order)
                };
                let struck = if order.len() > 1 { format!("; here it reached {towns}, in that order") } else if !towns.is_empty() { format!("; here it reached {towns}") } else { String::new() };
                return format!("{name} came along the roads{struck}{tail}.");
            }
            _ => {}
        }
        let fell: Vec<String> = e.ids("towns").iter().map(|&i| self.town_name(i)).collect();
        let fallen = if fell.is_empty() { String::new() } else { format!("; {} {} destroyed", join(&fell), if fell.len() == 1 { "was" } else { "were" }) };
        match kind {
            "earthquake" => format!("{name}: the ground shook {where_}{fallen}{tail}."),
            "tsunami" => {
                let area = if eff.yes("coast_struck_km2") { format!(", striking about {} km² of low coast", count(eff.f("coast_struck_km2"))) } else { String::new() };
                format!("{name}: a great wave came ashore {where_}{area}{fallen}{tail}.")
            }
            "flood" => {
                let area = if eff.yes("flooded_km2") { format!(", flooding about {} km²", count(eff.f("flooded_km2"))) } else { String::new() };
                let wet = if eff.f("wetness") >= 1.3 { " after a wet year" } else { "" };
                format!("{name}: the river burst its banks {where_}{wet}{area}{fallen}{tail}.")
            }
            "sundering" => {
                if e.s("how") == "rise" {
                    let bridge = if eff.yes("crossings_raised") { " and joined shores the sea had parted" } else { "" };
                    return format!("{name}: the land rose from the sea {where_}{bridge}{tail}.");
                }
                let drowned: Vec<String> = e.ids("towns_drowned").iter().map(|&i| self.town_name(i)).collect();
                let lost = if drowned.is_empty() { String::new() } else { format!(", and {} went down with it", join(&drowned)) };
                let fled = if eff.yes("fled") { format!("; about {} fled to the land left", count(eff.f("fled"))) } else { String::new() };
                let area = if eff.yes("sunk_km2") { format!("about {} km² of ", count(eff.f("sunk_km2"))) } else { String::new() };
                format!("{name}: {area}land sank beneath the sea {where_}{lost}{fled}{tail}.")
            }
            _ => format!("{name}: {} {where_}{tail}.", plain(kind)),
        }
    }

    // ── the timeline ──
    /// What happened here, oldest first: annals of the region's towns and of realms ruled from here, events that
    /// reached it, firsts of farming, speech and the sea.
    pub(crate) fn timeline(&self) -> Vec<Value> {
        let mut out: Vec<Value> = Vec::new();
        let mut struck: BTreeMap<i64, Vec<&Value>> = BTreeMap::new();
        let ids = &self.region_towns_ever;
        let home = self.home_realms();
        for a in &self.book.log {
            if a.i("year") > self.year {
                break;
            }
            if !self.kingdoms {
                break;
            }
            let k = a.s("kind");
            let ss = a.ids("settlements");
            let local = ss.iter().any(|i| ids.contains(i));
            let ruled = a.ids("realms").first().is_some_and(|r| home.get(r).is_some_and(|spans| spans.iter().any(|&(x, y)| x <= a.i("year") && y.is_none_or(|y| a.i("year") <= y))));
            let fig = &a["figures"];
            if !local && !(ruled && (REALM_KINDS.contains(&k) || !known(k) || (k == "taken" && fig.yes("capital")))) {
                continue;
            }
            if k == "crowned" && ["heir", "founder", "rebel", "elected"].contains(&fig.s("how")) {
                continue;
            }
            if k == "ruler_died" && ["old age", "natural"].contains(&fig.s("how")) && !local {
                continue;
            }
            if k == "peace" && ["conquered", "fell", "ended"].contains(&fig.s("how")) {
                continue;
            }
            if k == "named" || k == "command_void" {
                continue;
            }
            if k == "struck" && local && !a.ids("events").is_empty() && fig.ok("loss") && !ss.is_empty() {
                struck.entry(a.ids("events")[0]).or_default().push(a);
                continue;
            }
            let mut text = self.sentence(a);
            if !local && !ss.is_empty() && k != "realm_fell" && k != "peace" {
                let i = ss[0];
                if let (Some(row), Some(anchor)) = (self.place_row(i), self.anchor) {
                    text += &format!(" ({} lies outside the region, {}.)", self.town_name(i), self.relative(row, anchor.row, &self.town_name(anchor.id as i64), false, false));
                }
            }
            let mut item = json!({"year": a["year"], "kind": k, "source": format!("annal {}", a.i("id")), "id": a["id"], "text": text,
                "weight": Self::weight(a) - if local { 0.0 } else { 1.0 }, "local": local});
            if !local && ABROAD_KINDS.contains(&k) {
                item["abroad"] = json!(true);
            }
            out.push(item);
        }
        for (eid, records) in &struck {
            out.push(self.struck(*eid, records));
        }
        for e in &self.events {
            if self.touches(e) {
                let deaths = e["effects"].f("deaths");
                out.push(json!({"year": e["year"], "kind": if e.ok("type") { e.s("type") } else { "event" }, "source": format!("event {}", e.i("id")),
                    "id": e["id"], "text": self.event_sentence(e),
                    "weight": 2.0 + (3.0f64).min((1.0 + deaths).log10() / 2.0) + (if e.ok("size") { e.f("size") } else { 1.0 }) / 2.0}));
            }
        }
        self.once(&mut out);
        out.extend(self.firsts());
        let order = |x: &Value| (x.i("year"), x.s("source").split(' ').next() != Some("first"), if x["id"].is_i64() || x["id"].is_u64() { x.i("id") } else { 0 });
        out.sort_by(|a, b| order(a).cmp(&order(b)));
        out
    }

    /// One happening told once: a sinking or rising is told by its event (the annal of the land moving, and the towns it
    /// drowned or destroyed, are folded into it: kept for the towns' own pasts, not the timeline).
    fn once(&self, out: &mut [Value]) {
        let told: BTreeMap<i64, usize> = out.iter().enumerate().filter(|(_, x)| x.s("source").starts_with("event ")).map(|(k, x)| (x.i("id"), k)).collect();
        for k in 0..out.len() {
            if !out[k].s("source").starts_with("annal ") || out[k].yes("sources") {
                continue;
            }
            let a = &self.book.log[out[k].i("id") as usize];
            let Some(&e) = a.ids("events").iter().find_map(|e| told.get(e)) else { continue };
            let fig = &a["figures"];
            let kind = out[k].s("kind").to_string();
            if kind == "sundered" {
                out[k]["folded"] = json!(true);
                let towns: Vec<String> = a.ids("settlements").iter().map(|&i| self.town_name(i)).collect();
                if fig.s("how") == "rise" && !towns.is_empty() && !out[e].s("text").contains("stood dry") {
                    let t = format!("{}; the drowned ruins of {} stood dry again.", out[e].s("text").trim_end_matches('.'), join(&towns));
                    out[e]["text"] = json!(t);
                }
            } else if kind == "abandoned" && ["drowned", "destroyed"].contains(&fig.s("cause")) && !a.ids("settlements").is_empty()
                && out[e].s("text").contains(&self.town_name(a.ids("settlements")[0])) {
                out[k]["folded"] = json!(true);
            }
        }
    }

    /// The towns of the region one disaster struck, in one entry (the worst first).
    fn struck(&self, eid: i64, records: &[&Value]) -> Value {
        if records.len() == 1 {
            let a = records[0];
            return json!({"year": a["year"], "kind": "struck", "source": format!("annal {}", a.i("id")), "id": a["id"], "text": self.sentence(a), "weight": Self::weight(a), "local": true});
        }
        let mut kept: BTreeMap<i64, f64> = BTreeMap::new();
        for a in records {
            let i = a.ids("settlements")[0];
            *kept.entry(i).or_insert(1.0) *= 1.0 - a["figures"].f("loss");
        }
        let blank = json!({"id": eid, "type": "disaster"});
        let ev = self.events.iter().find(|e| e.i("id") == eid).unwrap_or(&blank);
        let name = self.event_name(ev, false);
        let first = records.iter().map(|a| a.i("year")).min().unwrap();
        let last = records.iter().map(|a| a.i("year")).max().unwrap();
        let weight = records.iter().map(|a| Self::weight(a)).fold(f64::NEG_INFINITY, f64::max);
        let mut sources: Vec<i64> = records.iter().map(|a| a.i("id")).collect();
        sources.sort_unstable();
        if kept.len() == 1 {
            let (i, left) = kept.iter().next().map(|(a, b)| (*a, *b)).unwrap();
            let a = records[0];
            let text = format!("{} struck {} from {first} to {last}: about {} in 100 of its people died or fled.", upper(&name), self.town_name(i), (100.0 * (1.0 - left)).round_ties_even() as i64);
            return json!({"year": first, "kind": "struck", "source": format!("annal {}", a.i("id")), "id": a["id"], "text": text, "weight": weight, "local": true, "sources": sources});
        }
        let span = if first == last { format!("in {first}") } else { format!("from {first} to {last}") };
        let mut order: Vec<(i64, f64)> = kept.iter().map(|(a, b)| (*a, *b)).collect();
        order.sort_by(|a, b| a.1.total_cmp(&b.1).then(a.0.cmp(&b.0)));
        let parts: Vec<String> = order.iter().map(|&(i, left)| format!("{} about {}", self.town_name(i), (100.0 * (1.0 - left)).round_ties_even() as i64)).collect();
        let text = format!("{} struck {} towns here {span}; the share of their people who died or fled, in 100: {}.", upper(&name), kept.len(), join(&parts));
        let first_id = sources[0];
        json!({"year": first, "kind": "struck", "source": format!("annal {first_id}"), "id": first_id, "text": text, "weight": weight + 1.0, "local": true, "sources": sources})
    }

    /// Realms whose capital was in the region: the spans (from, until) of each.
    fn home_realms(&self) -> BTreeMap<i64, Vec<(i64, Option<i64>)>> {
        let mut spans: BTreeMap<i64, Vec<(i64, Option<i64>, bool)>> = BTreeMap::new();
        let inside = |i: i64| self.place_row(i).is_some_and(|r| self.inside[r]);
        for a in &self.book.log {
            if a.i("year") > self.year {
                break;
            }
            let (ss, rs) = (a.ids("settlements"), a.ids("realms"));
            if a.s("kind") == "realm_founded" && !ss.is_empty() && !rs.is_empty() {
                spans.entry(rs[0]).or_default().push((a.i("year"), None, inside(ss[0])));
            } else if a.s("kind") == "capital_moved" && ss.len() > 1 && !rs.is_empty() {
                let list = spans.entry(rs[0]).or_default();
                if let Some(l) = list.last_mut() {
                    l.1 = Some(a.i("year"));
                }
                list.push((a.i("year"), None, inside(ss[1])));
            }
        }
        spans.into_iter().filter_map(|(r, s)| {
            let inside: Vec<(i64, Option<i64>)> = s.into_iter().filter(|x| x.2).map(|x| (x.0, x.1)).collect();
            (!inside.is_empty()).then_some((r, inside))
        }).collect()
    }

    pub(crate) fn weight(a: &Value) -> f64 {
        let (k, f) = (a.s("kind"), &a["figures"]);
        let mut base = match k {
            "realm_founded" | "realm_fell" | "razed" => 5.0,
            "sacked" | "abandoned" => 4.5,
            "war" => 3.5,
            "taken" | "faith_founded" => 4.0,
            "battle" | "struck" | "capital_moved" | "subdued" | "resettled" => 3.0,
            "rising" | "faith_split" => 3.5,
            "succession_crisis" | "crowned" | "converted" | "faith_died" => 2.5,
            "ruler_died" | "peace" | "joined" | "founded" | "unrest" => 2.0,
            _ => 3.0,
        };
        if k == "struck" {
            base += 2.0 * f.f("loss");
        }
        if k == "ruler_died" && ["battle", "overthrown", "plague"].contains(&f.s("how")) {
            base += 1.5;
        }
        base
    }

    fn firsts(&self) -> Vec<Value> {
        let mut out: Vec<Value> = Vec::new();
        let e = self.e;
        let f = self.f;
        let since: Vec<i32> = self.rows.iter().map(|&r| f.farmed_since[r]).collect();
        for h in &e.peoples.people.hearths {
            if h.year <= self.year && self.inside[h.row] {
                out.push(json!({"year": h.year, "kind": "hearth", "source": "first farming", "id": h.row, "weight": 5.0,
                    "text": format!("{} {} began to farm, the first anywhere near to do so.", self.species[h.species], self.where_(Some(h.row), Some(h.year)))}));
            }
        }
        if since.iter().any(|&x| x >= 0) && !out.iter().any(|x| x.s("kind") == "hearth") {
            let y = since.iter().copied().filter(|&x| x >= 0).min().unwrap();
            let row = self.rows[since.iter().position(|&x| x == y).unwrap()];
            out.push(json!({"year": y, "kind": "farming", "source": "first farming", "id": row, "weight": 4.0,
                "text": format!("Farming reached the region, {}.", self.where_(Some(row), Some(i64::from(y))))}));
        }
        if let Some(sea) = &e.seafaring {
            for x in &sea.log {
                if x.year <= self.year && self.inside[x.row] {
                    let how = if x.invented && x.first { "were the first to build" } else if x.invented { "built" } else { "learned to build" };
                    let ships = if (x.stage as usize) < 4 { SEA_STAGES[x.stage as usize] } else { "ships" };
                    out.push(json!({"year": x.year, "kind": "seafaring", "source": "first ships", "id": x.row, "weight": 3.5 + f64::from(x.stage) / 2.0,
                        "text": format!("{} {} {how} {ships}.", self.species[x.species], self.where_(Some(x.row), Some(x.year)))}));
                }
            }
            for x in &sea.landfalls {
                if x.year <= self.year && self.inside[x.row] && x.first {
                    let far = self.row_km(x.row, x.from_row);
                    out.push(json!({"year": x.year, "kind": "landfall", "source": "first landfall", "id": x.row, "weight": 4.5,
                        "text": format!("{} came over the sea from about {} km away and landed {}, where none of their kind had lived.",
                            self.species[x.species], count(far), self.where_(Some(x.row), Some(x.year)))}));
                }
            }
        }
        for lang in &self.languages {
            if lang.ok("born") && lang.i("born") > 0 && lang.i("born") <= self.year && lang.ok("parent") {
                out.push(json!({"year": lang["born"], "kind": "language", "source": "language born", "id": lang["id"], "weight": 2.5,
                    "text": format!("The {} tongue, spoken here, had drifted so far from {} that it was a language of its own.", lang.s("name"), lang.s("parent_name"))}));
            }
        }
        out
    }

    // ── ages ──
    /// The region's history cut into ages by who held it, from the records.
    pub(crate) fn ages(&self) -> Vec<Value> {
        type Label = (String, Option<i64>);
        let mut labels: Vec<(i64, Label)> = Vec::new();
        for (&y, frame) in &self.frames {
            if y > self.year {
                break;
            }
            let nrows = frame.rows();
            let nsp = frame.species;
            let here = frame.towns.iter().any(|p| self.inside[p.row]);
            let people: Vec<f64> = self.rows.iter().map(|&r| (0..nsp).map(|s| f64::from(frame.pop[s * nrows + r])).sum()).collect();
            let total: f64 = people.iter().sum();
            let mut label: Label = ("people".into(), None);
            if self.rows.iter().any(|&r| frame.farmed_since[r] >= 0) {
                label = ("farms".into(), None);
            }
            if here {
                label = ("towns".into(), None);
            }
            if let (Some((owner, _)), true, true) = (&frame.realms, total > 0.0, here) {
                let mut shares: BTreeMap<i64, f64> = BTreeMap::new();
                for (k, &r) in self.rows.iter().enumerate() {
                    if owner[r] >= 0 {
                        *shares.entry(i64::from(owner[r])).or_default() += people[k] / total;
                    }
                }
                if !shares.is_empty() {
                    let top = shares.iter().fold((i64::MIN, f64::NEG_INFINITY), |b, (&r, &s)| if s > b.1 || (s == b.1 && -r > -b.0) { (r, s) } else { b });
                    if top.1 >= 0.5 {
                        label = ("realm".into(), Some(top.0));
                    } else if shares.values().sum::<f64>() >= 0.5 {
                        label = ("divided".into(), None);
                    }
                }
            }
            labels.push((y, label));
        }
        if labels.is_empty() {
            labels.push((0, ("people".into(), None)));
        }
        // [start, [(label, start)]]: one label, from its first record
        let mut runs: Vec<(i64, Vec<(Label, i64)>)> = Vec::new();
        for (y, label) in labels {
            if runs.last().is_none_or(|r| r.1.last().unwrap().0 != label) {
                let at = if runs.is_empty() { 0 } else { y };
                runs.push((at, vec![(label, at)]));
            }
        }
        let span = |runs: &[(i64, Vec<(Label, i64)>)], k: usize| (if k + 1 < runs.len() { runs[k + 1].0 } else { self.year + 1 }) - runs[k].0;
        while runs.len() > 1 {
            let short: Vec<usize> = (0..runs.len()).filter(|&k| span(&runs, k) < AGE_MIN_YEARS).collect();
            let Some(&k) = short.iter().min_by_key(|&&k| (span(&runs, k), k)) else { break };
            let j = if k > 0 { k - 1 } else { k + 1 };
            let (a, b) = (j.min(k), j.max(k));
            let last = runs[a].1.last().unwrap().0.clone();
            let extra: Vec<(Label, i64)> = runs[b].1.iter().filter(|x| x.0 != last).cloned().collect();
            runs[a].1.extend(extra);
            runs.remove(b);
        }
        runs.iter().enumerate().map(|(k, (start, parts))| {
            let end = if k + 1 < runs.len() { runs[k + 1].0 - 1 } else { self.year };
            let label: Vec<Value> = parts.iter().map(|p| { let mut v = vec![json!(p.0 .0)]; if let Some(r) = p.0 .1 { v.push(json!(r)); } Value::Array(v) }).collect();
            json!({"start": start, "end": end, "label": label, "title": self.age_title_of(parts, end)})
        }).collect()
    }

    /// One label's title, or what held the land in turn ('Free towns, then under the kingdom of X').
    fn age_title_of(&self, parts: &[((String, Option<i64>), i64)], end: i64) -> String {
        let lasted: Vec<(&(String, Option<i64>), i64)> = parts.iter().enumerate().map(|(k, (label, start))| {
            let stop = if k + 1 < parts.len() { parts[k + 1].1 } else { end + 1 };
            (label, (stop - start).max(0))
        }).collect();
        let total = lasted.iter().map(|x| x.1).sum::<i64>().max(1);
        let mut main: Vec<&(String, Option<i64>)> = lasted.iter().filter(|x| x.1 as f64 >= 0.2 * total as f64).map(|x| x.0).collect();
        if main.is_empty() {
            main.push(lasted[0].0);
        }
        let mut seen: Vec<&(String, Option<i64>)> = Vec::new();
        for l in main {
            if !seen.contains(&l) {
                seen.push(l);
            }
        }
        let titles: Vec<String> = seen.iter().map(|l| self.age_title(l)).collect();
        if titles.len() == 1 {
            return titles[0].clone();
        }
        let rest: Vec<String> = titles[1..].iter().map(|t| if t.starts_with("Under") { lower_first(t) } else { t.to_lowercase() }).collect();
        format!("{}, then {}", titles[0], rest.join(", then "))
    }

    fn age_title(&self, label: &(String, Option<i64>)) -> String {
        match label.0.as_str() {
            "people" => "Hunters and gatherers".into(),
            "farms" => "The first farms".into(),
            "towns" => "Free towns".into(),
            "divided" => "A land divided between realms".into(),
            _ => format!("Under {}", self.realm_name(label.1.unwrap_or(-1), true)),
        }
    }

    // ── tensions ──
    /// What is tense now: each with its weight, the sentence and its sources.
    pub(crate) fn tensions(&self) -> Vec<Value> {
        let mut out: Vec<Value> = Vec::new();
        let y = self.year;
        let mut seen: BTreeSet<i64> = BTreeSet::new();
        for r in &self.realms {
            for war in r.v("wars") {
                if war["ended"].is_null() && seen.insert(war.i("id")) {
                    let attacker = war["attacker"].as_bool() == Some(true);
                    let (att, dfn) = if attacker { (r.s("title").to_string(), war.s("with_name").to_string()) } else { (war.s("with_name").to_string(), r.s("title").to_string()) };
                    const WHY: [(&str, &str); 11] = [("other faith", "over faith"), ("other species", "against another people"), ("lost lands", "to win back lost towns"),
                        ("turmoil", "while its foe was in turmoil"), ("stronger", "trusting in greater strength"), ("rich neighbour", "for its wealth"),
                        ("better arms", "with better arms"), ("plunder", "to make good an empty treasury"), ("hire", "with hired swords"),
                        ("raid", "to raid and plunder"), ("expansion", "in a bid for wider lands")];
                    let reasons: Vec<String> = war.v("why").iter().filter_map(Value::as_str).filter_map(|x| {
                        if let Some(c) = x.strip_prefix("covets ") { return Some(format!("to have its {}", c.replace('_', " "))); }
                        WHY.iter().find(|w| w.0 == x).map(|w| w.1.to_string())
                    }).collect();
                    let reasons = join(&reasons);
                    let n = war.i("towns_taken");
                    let taken = if n > 0 { format!("; {n} town{} have changed hands", if n != 1 { "s" } else { "" }) } else { String::new() };
                    out.push(json!({"weight": 10, "source": format!("war {}", war.i("id")),
                        "text": format!("War: {att} has been fighting {dfn} since {}{}{taken}.", war.i("began"), if reasons.is_empty() { String::new() } else { format!(" ({reasons})") })}));
                }
            }
            let unrest = r.f("unrest");
            if unrest >= 0.45 {
                let s = self.strains(r.i("id"));
                let strains = if s.is_empty() { "no one cause stands out in the record".to_string() } else { s };
                out.push(json!({"weight": 6.0 + 4.0 * unrest.min(1.0), "source": format!("realm {}", r.i("id")),
                    "text": format!("{} is {}: {strains}.", upper(r.s("title")), unrest_word(unrest))}));
            }
            let ruler = &r["ruler"];
            if ruler.is_object() {
                if ruler["child"].as_bool() == Some(true) {
                    out.push(json!({"weight": 5, "source": format!("ruler {}", ruler.i("id")),
                        "text": format!("{} is ruled in the name of a child, {}, aged {}.", upper(r.s("title")), ruler.s("name"), ruler.i("age"))}));
                } else if ruler["old"].as_bool() == Some(true) {
                    out.push(json!({"weight": 4, "source": format!("ruler {}", ruler.i("id")),
                        "text": format!("{} of {} is old ({}); who comes next is an open question.", ruler.s("name"), r.s("name"), ruler.i("age"))}));
                } else if ruler.s("how") == "usurper" && y - ruler.i("since") <= RECENT_YEARS {
                    out.push(json!({"weight": 5, "source": format!("ruler {}", ruler.i("id")),
                        "text": format!("{} seized the throne of {} only in {}.", ruler.s("name"), r.s("name"), ruler.i("since"))}));
                }
            }
        }
        let held: Vec<&Value> = self.realms.iter().filter(|r| !r.v("towns_here").is_empty()).collect();
        if held.len() >= 2 {
            let names = join(&held.iter().take(4).map(|r| r.s("title").to_string()).collect::<Vec<_>>());
            out.push(json!({"weight": 5, "source": "borders", "text": format!("The region is split between {names}; their towns face each other across it.")}));
        }
        let free: Vec<&Value> = self.towns.iter().filter(|t| !t.ok("realm")).collect();
        if !held.is_empty() && !free.is_empty() {
            out.push(json!({"weight": 3, "source": "free towns", "text": format!("{} {} free of any realm, with {} close by.",
                join(&free.iter().take(4).map(|t| self.town_name(t.i("id"))).collect::<Vec<_>>()), if free.len() == 1 { "is" } else { "are" }, held[0].s("title"))}));
        }
        let faiths: BTreeSet<i64> = self.towns.iter().filter(|t| t.ok("faith")).map(|t| t.i("faith")).collect();
        if faiths.len() >= 2 {
            let names = join(&faiths.iter().take(4).map(|&f| self.faith_name(f)).collect::<Vec<_>>());
            out.push(json!({"weight": 3.5, "source": "faiths", "text": format!("Faiths meet here: {names} are each kept in some of the towns.")}));
        }
        for e in &self.events {
            if (!e.ok("ended") || e.i("ended") >= y - 2) && self.touches(e) && e.i("year") >= y - 15 {
                out.push(json!({"weight": 8, "source": format!("event {}", e.i("id")), "text": format!("Lately: {}", self.event_sentence(e))}));
            }
        }
        for item in &self.happened {
            if item.yes("folded") {
                continue;
            }
            if (!item.ok("local") || item["local"].as_bool() == Some(true)) && item.i("year") >= y - RECENT_YEARS
                && ["sacked", "razed", "abandoned", "rising", "taken", "realm_fell", "faith_founded", "faith_split", "struck"].contains(&item.s("kind")) {
                let text = item.s("text");
                let told = if text.starts_with("The ") { format!("t{}", &text[1..]) } else { text.to_string() };
                out.push(json!({"weight": 3.0 + item.f("weight") / 2.0 - (y - item.i("year")) as f64 / 30.0, "source": item["source"],
                    "text": format!("In {}: {told}", item.i("year"))}));
            }
        }
        out.sort_by(|a, b| b.f("weight").total_cmp(&a.f("weight")).then(a.s("source").cmp(b.s("source"))));
        out
    }

    // ── hooks ──
    /// Openings for a game, each read off the history (with its source): ruins and why they fell, towns fought over
    /// and who claims them, the nearest towns across a war, towns keeping another faith than their realm, rich ground
    /// no town sits on, a volcano that has woken. Nothing in them is invented.
    pub(crate) fn hooks(&self) -> Vec<Value> {
        let mut out: Vec<Value> = Vec::new();
        let y = self.year;
        for t in self.ruins.iter().take(6) {
            if !t.ok("abandoned") {
                continue;
            }
            let mut why = t.s("why").split(" Behind it:").next().unwrap_or("").split(" Before that:").next().unwrap_or("").trim().to_string();
            let near = self.towns.iter().min_by(|a, b| self.row_km(t.i("row") as usize, a.i("row") as usize).total_cmp(&self.row_km(t.i("row") as usize, b.i("row") as usize)).then(a.i("id").cmp(&b.i("id"))));
            let reach = near.map(|n| format!(" The nearest living town is {}, {} km away.", self.town_name(n.i("id")), count(self.row_km(t.i("row") as usize, n.i("row") as usize)))).unwrap_or_default();
            let peak = if t.yes("peak") { format!(", once home to about {} people ({})", count(t.f("peak")), t.i("peak_year")) } else { String::new() };
            let mut state = format!("has stood empty for {}", years(y - t.i("abandoned")));
            if t.ok("drowned") {
                state = format!("sank beneath the sea in {}{}", t.i("drowned"), if t.yes("rose") { format!(" and rose from it again in {}", t.i("rose")) } else { " and lies under it still".into() });
                if t.i("abandoned") == t.i("drowned") {
                    why.clear();
                }
            }
            out.push(json!({"weight": 6.0 + 3.0f64.min(t.f("peak") / 2000.0), "source": format!("place {}", t.i("id")),
                "text": format!("The ruin of {} ({}){peak}, {state}.{}{reach}", self.town_name(t.i("id")), t.s("where"), if why.is_empty() { String::new() } else { format!(" {why}") })}));
        }
        if self.kingdoms {
            let ids: BTreeMap<i64, &Value> = self.towns.iter().map(|t| (t.i("id"), t)).collect();
            let mut hands: BTreeMap<i64, Vec<&Value>> = BTreeMap::new();
            for a in &self.book.log {
                if a.i("year") > y {
                    break;
                }
                let ss = a.ids("settlements");
                if a.s("kind") == "taken" && !ss.is_empty() && ids.contains_key(&ss[0]) {
                    hands.entry(ss[0]).or_default().push(a);
                }
            }
            let mut order: Vec<(i64, Vec<&Value>)> = hands.into_iter().collect();
            order.sort_by(|a, b| b.1.len().cmp(&a.1.len()).then(a.0.cmp(&b.0)));
            for (i, got) in order {
                let last = got[got.len() - 1];
                if got.len() < 2 && y - last.i("year") > 150 {
                    continue;
                }
                let t = ids[&i];
                let rs = last.ids("realms");
                let loser = rs.get(1).copied();
                let holder = if t.ok("realm") { self.realm_name(t.i("realm"), true) } else { "no realm".into() };
                let mut claim = String::new();
                if let Some(l) = loser.filter(|&l| !t.ok("realm") || l != t.i("realm")) {
                    let gone = self.e.realms.realms.get(l as usize).and_then(|r| r.ended);
                    if gone.is_none_or(|g| g > y) {
                        claim = format!("; {}, which lost it in {}, still stands", self.realm_name(l, true), last.i("year"));
                    }
                }
                let lead = if got.len() > 1 {
                    format!("{} has changed hands {} since {}; ", self.town_name(i), if got.len() == 2 { "twice".to_string() } else { format!("{} times", got.len()) }, got[0].i("year"))
                } else {
                    format!("{} was taken in war in {}; ", self.town_name(i), last.i("year"))
                };
                out.push(json!({"weight": 7.0 + got.len() as f64 / 2.0, "source": format!("annal {}", last.i("id")), "text": format!("{lead}{holder} holds it now{claim}.")}));
            }
            let mut seen: BTreeSet<i64> = BTreeSet::new();
            for r in &self.realms {
                for war in r.v("wars") {
                    if !war["ended"].is_null() || !seen.insert(war.i("id")) {
                        continue;
                    }
                    let mine: Vec<&Value> = self.towns.iter().filter(|t| t.ok("realm") && t.i("realm") == r.i("id")).collect();
                    let theirs: Vec<&Value> = self.towns.iter().filter(|t| t.ok("realm") && t.i("realm") == war.i("with")).collect();
                    if mine.is_empty() || theirs.is_empty() {
                        continue;
                    }
                    let mut best: Option<(f64, i64, i64, &Value, &Value)> = None;
                    for a in &mine {
                        for b in &theirs {
                            let d = self.row_km(a.i("row") as usize, b.i("row") as usize);
                            let key = (d, a.i("id"), b.i("id"));
                            if best.is_none_or(|x| (key.0, key.1, key.2) < (x.0, x.1, x.2)) {
                                best = Some((d, key.1, key.2, a, b));
                            }
                        }
                    }
                    let (d, _, _, a, b) = best.unwrap();
                    out.push(json!({"weight": 9, "source": format!("war {}", war.i("id")),
                        "text": format!("{} and {} have been at war since {}; the nearest of their towns here, {} and {}, lie {} km apart.",
                            upper(r.s("title")), war.s("with_name"), war.i("began"), self.town_name(a.i("id")), self.town_name(b.i("id")), count(d))}));
                }
            }
            let faith_of: BTreeMap<i64, i64> = self.realms.iter().map(|r| (r.i("id"), r.i("faith"))).collect();
            let odd: Vec<&Value> = self.towns.iter().filter(|t| t.ok("realm") && t.ok("faith") && faith_of.get(&t.i("realm")).is_some_and(|&f| f != -1 && f != t.i("faith"))).collect();
            for t in odd.iter().take(2) {
                out.push(json!({"weight": 5, "source": format!("place {}", t.i("id")),
                    "text": format!("{} keeps {}, while its realm, {}, keeps {}.", self.town_name(t.i("id")), self.faith_name(t.i("faith")), self.realm_name(t.i("realm"), true), self.faith_name(faith_of[&t.i("realm")]))}));
            }
        }
        for m in &self.landmarks {
            if m.s("kind") == "deposit" && m.s("grade") == "rich" {
                let near = self.towns.iter().map(|t| self.row_km(m.i("row") as usize, t.i("row") as usize)).fold(None, |b: Option<f64>, x| Some(b.map_or(x, |b| b.min(x))));
                if near.is_none_or(|n| n > GOODS_KM) {
                    out.push(json!({"weight": 4.5, "source": format!("landmark deposit at row {}", m.i("row")),
                        "text": format!("Rich {} lies {}, with no town within {} km of it.", m.s("name").to_lowercase(), self.where_(Some(m.i("row") as usize), None), count(GOODS_KM))}));
                }
            } else if m.s("kind") == "volcano" && m.yes("eruptions") {
                let close: Vec<String> = self.towns.iter().filter(|t| self.row_km(m.i("row") as usize, t.i("row") as usize) <= 100.0).map(|t| self.town_name(t.i("id"))).collect();
                out.push(json!({"weight": 5, "source": format!("landmark volcano at row {}", m.i("row")),
                    "text": format!("{}{}", m.s("text"), if close.is_empty() { String::new() } else { format!(" Towns within 100 km: {}.", join(&close)) })}));
            }
        }
        out.sort_by(|a, b| b.f("weight").total_cmp(&a.f("weight")).then(a.s("source").cmp(b.s("source"))));
        out.truncate(8);
        out
    }
}

/// A JSON number as Python prints it (4.0 stays 4.0, 3 stays 3).
pub fn fnum(v: &Value) -> String {
    match v {
        Value::Number(n) if n.is_f64() => {
            let x = n.as_f64().unwrap_or(0.0);
            if x.fract() == 0.0 { format!("{x:.1}") } else { x.to_string() }
        }
        other => other.to_string(),
    }
}
