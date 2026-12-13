//! What a region export knows of the land's marks, routes, realms, peoples and faiths (legacy/python/histsim/export_region.py, the
//! middle of Region): landmarks, islands, routes, realms, rulers, languages, species and faiths.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::{json, Value};

use crate::region::*;

/// The meanings the word lists of a region's languages give.
pub const WORDS: [&str; 49] = ["person", "man", "woman", "child", "mother", "father", "name", "home", "water", "fire", "stone",
    "earth", "river", "lake", "sea", "mountain", "hill", "forest", "field", "road", "sun", "moon", "star", "night", "day",
    "salt", "fish", "dog", "blood", "bone", "big", "small", "old", "new", "good", "bad", "white", "black", "red", "one",
    "two", "three", "eat", "drink", "die", "kill", "fight", "see", "give"];

impl Region<'_> {
    // ── landmarks ──
    pub(crate) fn landmarks(&self) -> Vec<Value> {
        let (w, b, land) = (&self.e.world, self.e.bundle, &self.land);
        let mut out: Vec<Value> = Vec::new();
        if land.f("highest_m") >= 600.0 {
            let row = land.i("highest_row") as usize;
            out.push(json!({"kind": "heights", "row": row,
                "text": format!("The highest ground, about {} m, lies {}.", count(land.f("highest_m")), self.where_(Some(row), None))}));
        }
        for &v in &self.e.events.vents {
            if !self.inside[v] || self.f.ground.drowned[v] {
                continue;
            }
            let done: Vec<&Value> = self.events.iter().filter(|e| e.s("type") == "eruption" && e["row"].as_u64().is_some_and(|r| (r as usize) < self.e.world.size) && self.row_km(e.i("row") as usize, v) < 60.0).collect();
            let name = done.last().map(|e| e.s("name").split_once("of ").map_or(e.s("name"), |x| x.1).to_string());
            let mut text = format!("A volcano {}", self.where_(Some(v), None));
            let times = match done.len() { 1 => "once, in".to_string(), 2 => "twice, last in".to_string(), n => format!("{n} times, last in") };
            match (&name, done.last()) {
                (Some(n), Some(last)) => text += &format!(", {n}; it erupted {times} {}.", last.i("year")),
                _ => text += ", quiet in all the years recorded.",
            }
            out.push(json!({"kind": "volcano", "row": v, "name": name, "eruptions": done.len(), "text": text}));
        }
        if land.f("magic_max") >= 0.5 {
            let row = land.i("magic_row") as usize;
            out.push(json!({"kind": "magic", "row": row, "text": format!("Magic runs strongest {} ({:.2} of the greatest strength on this world's scale).", self.where_(Some(row), None), land.f("magic_max"))}));
        }
        let boundary = b.u8s("boundary");
        let names = b.manifest["legends"]["boundary"].as_array().cloned().unwrap_or_default();
        let kinds: BTreeSet<u8> = self.rows.iter().map(|&r| boundary[w.cells[r] as usize]).filter(|&x| x > 0).collect();
        for k in kinds {
            let at = *self.rows.iter().find(|&&r| boundary[w.cells[r] as usize] == k).unwrap();
            let label = names.get(k as usize).and_then(|v| v.as_str()).map_or_else(|| k.to_string(), str::to_string);
            out.push(json!({"kind": "fault", "row": at, "text": format!("The edge of two plates of the earth ({label}) runs {}: ground that shakes and builds mountains.", self.where_(Some(at), None))}));
        }
        if b.has("resource") {
            let legend = b.manifest["legends"]["resource"].as_array().cloned().unwrap_or_default();
            let (moderate, rich) = (b.manifest["resource_grades"]["moderate"].as_f64().unwrap_or(0.4), b.manifest["resource_grades"]["rich"].as_f64().unwrap_or(0.7));
            let res = b.f32s("resource");
            for (k, name) in legend.iter().enumerate() {
                if (k + 1) * b.cells > res.len() {
                    break;
                }
                let (mut best, mut v) = (self.rows[0], f64::NEG_INFINITY);
                for &r in &self.rows {
                    let x = f64::from(res[k * b.cells + w.cells[r] as usize]);
                    if x > v { v = x; best = r; }
                }
                if v >= moderate {
                    let name = name.as_str().unwrap_or("");
                    let grade = if v >= rich { "rich" } else { "fair" };
                    out.push(json!({"kind": "deposit", "row": best, "name": name, "grade": grade,
                        "text": format!("{}: {grade} deposits {}{}.", upper(name), self.where_(Some(best), None), self.worked(best, k as i32))}));
                }
            }
        }
        for piece in self.islands() {
            let big = *piece.iter().max_by(|&&a, &&b| self.f.ground.area_km2[a].total_cmp(&self.f.ground.area_km2[b]).then(b.cmp(&a))).unwrap();
            let area: f64 = piece.iter().map(|&r| self.f.ground.area_km2[r]).sum();
            let set: BTreeSet<usize> = piece.iter().copied().collect();
            let towns: Vec<String> = self.towns.iter().filter(|t| set.contains(&(t.i("row") as usize))).map(|t| self.town_name(t.i("id"))).collect();
            out.push(json!({"kind": "island", "row": big, "area_km2": area.round_ties_even() as i64,
                "text": format!("An island of about {} km² {}{}", count(area), self.where_(Some(big), None),
                    if towns.is_empty() { ", with no town.".to_string() } else { format!(", with {}.", join(&towns)) })}));
        }
        out
    }

    /// ", worked out" or ", dug now" where the history's mining has taken that deposit.
    fn worked(&self, row: usize, kind: i32) -> &'static str {
        // (what the miners have taken is known only as of now: a past year says nothing of it)
        let Some(m) = self.e.mining.as_ref().filter(|_| self.year >= self.now) else { return "" };
        if m.kind[row] != kind {
            return "";
        }
        if m.left[row] <= 0.12 {
            ", worked out by the miners"
        } else if m.output[row] > 0.0 {
            ", dug now"
        } else {
            ""
        }
    }

    /// Land pieces wholly inside the circle.
    fn islands(&self) -> Vec<Vec<usize>> {
        let w = &self.e.world;
        let mut seen: BTreeSet<usize> = BTreeSet::new();
        let mut out: Vec<Vec<usize>> = Vec::new();
        for &r in &self.rows {
            if seen.contains(&r) {
                continue;
            }
            let (mut piece, mut edge, mut whole) = (vec![r], vec![r], true);
            seen.insert(r);
            while !edge.is_empty() {
                let mut next = Vec::new();
                for &x in &edge {
                    for e in &w.edges[w.edge_start[x]..w.edge_start[x + 1]] {
                        if e.sea {
                            continue;
                        }
                        let y = e.dst as usize;
                        if seen.contains(&y) {
                            continue;
                        }
                        if !self.inside[y] {
                            whole = false;
                            continue;
                        }
                        seen.insert(y);
                        piece.push(y);
                        next.push(y);
                    }
                }
                edge = next;
            }
            if whole && (piece.len() as f64) < 0.6 * self.rows.len() as f64 {
                piece.sort_unstable();
                out.push(piece);
            }
        }
        // the biggest six, not the first six met
        let area = |piece: &Vec<usize>| -> f64 { piece.iter().map(|&r| self.f.ground.area_km2[r]).sum() };
        out.sort_by(|a, b| area(b).total_cmp(&area(a)).then(a.cmp(b)));
        out.truncate(6);
        out
    }

    // ── routes ──
    pub(crate) fn routes(&self) -> Vec<Value> {
        let Some(t) = &self.f.routes else { return Vec::new() };
        let ids: BTreeSet<i64> = self.towns.iter().map(|x| x.i("id")).collect();
        let mut out = Vec::new();
        for k in 0..t.a.len() {
            let (a, b) = (i64::from(t.a[k]), i64::from(t.b[k]));
            if !(ids.contains(&a) || ids.contains(&b)) {
                continue;
            }
            let path: Vec<usize> = t.path[t.path_start[k] as usize..t.path_start[k + 1] as usize].iter().filter(|&&p| (p as usize) < self.e.world.size).map(|&p| p as usize).collect();
            let km: f64 = path.windows(2).map(|x| self.row_km(x[0], x[1])).sum();
            let sea = t.sea[k];
            out.push(json!({"a": a, "b": b, "flow": (f64::from(t.flow[k]) * 1000.0).round_ties_even() / 1000.0, "sea": sea,
                "lane": t.lane.get(k).copied().unwrap_or(0), "path": path, "km": km.round_ties_even() as i64,
                "days": ((km / if sea { SAIL_KM_DAY } else { FOOT_KM_DAY }).round_ties_even() as i64).max(1)}));
        }
        out
    }

    // ── realms ──
    pub(crate) fn realms_facts(&self) -> Vec<Value> {
        let Some((owner_rows, _)) = &self.f.realms else { return Vec::new() };
        let standing: BTreeMap<i64, &Value> = self.f.standing.as_ref().map(|s| s.0.iter().filter_map(|v| Some((v["id"].as_i64()?, v))).collect()).unwrap_or_default();
        let nrows = self.f.rows();
        let people: Vec<f64> = self.rows.iter().map(|&r| (0..self.species.len()).map(|s| f64::from(self.f.pop[s * nrows + r])).sum()).collect();
        let mut held: Vec<(i64, f64)> = Vec::new();
        let mut ids: Vec<i64> = self.rows.iter().map(|&r| i64::from(owner_rows[r])).filter(|&x| x >= 0).collect::<BTreeSet<_>>().into_iter().collect();
        ids.sort_unstable();
        for r in ids {
            let here: f64 = self.rows.iter().zip(&people).filter(|(&row, _)| i64::from(owner_rows[row]) == r).map(|(_, p)| p).sum();
            held.push((r, here));
        }
        for t in &self.towns {
            if t.ok("realm") && !held.iter().any(|h| h.0 == t.i("realm")) {
                held.push((t.i("realm"), 0.0));
            }
        }
        let mut out: Vec<Value> = held.iter().filter_map(|&(r, here)| standing.get(&r).map(|p| self.realm(r, p, here))).collect();
        out.sort_by(|a, b| b.i("people_here").cmp(&a.i("people_here")).then(a.i("id").cmp(&b.i("id"))));
        out
    }

    fn realm(&self, r: i64, public: &Value, here: f64) -> Value {
        let rs = &self.e.realms;
        let realm = &rs.realms[r as usize]; // (r is of a realm the region has already found in the annals)
        let rid = self.ruler_at(r as usize);
        let ruler = rid.map(|rid| {
            let x = &rs.rulers[rid];
            let age = self.year - x.born;
            let span = self.e.scenario.species.get(x.species).map_or(1.0, |s| s.lifespan);
            json!({"id": rid, "name": self.ruler_name(rid as i64), "meaning": if x.meaning.is_empty() { Value::Null } else { json!(x.meaning) },
                "age": age, "since": x.crowned, "how": x.how, "house": x.house, "traits": Self::traits(&x.traits),
                "child": x.how == "child" && (age as f64) < 0.27 * span, "old": age as f64 >= 0.8 * span})
        });
        let capital = if public.ok("capital") { public.i("capital") } else { realm.capital as i64 };
        let towns_here: Vec<i64> = self.towns.iter().filter(|t| t.ok("realm") && t.i("realm") == r).map(|t| t.i("id")).collect();
        let mut wars = Vec::new();
        for &wid in &realm.wars {
            let war = &rs.wars[wid];
            if war.began > self.year {
                continue;
            }
            let other = if war.a as i64 == r { war.b } else { war.a } as i64;
            let going = war.ended.is_none_or(|e| e > self.year);
            let pair = if war.a as i64 == r { [r, other] } else { [other, r] };
            let taken = self.book.by_realm.get(&(r as usize)).into_iter().flatten().map(|&k| &self.book.log[k]).filter(|a| {
                a.s("kind") == "taken" && a.i("year") <= self.year && a.ids("realms").iter().take(2).copied().collect::<Vec<_>>() == pair
                    && war.began <= a.i("year") && a.i("year") <= war.ended.filter(|&e| e != 0).unwrap_or(self.year)
            }).count();
            wars.push(json!({"id": wid, "with": other, "with_name": self.realm_name(other, true), "began": war.began,
                "ended": if going { Value::Null } else { json!(war.ended) }, "attacker": war.a as i64 == r, "why": war.why,
                "outcome": if going { Value::Null } else { json!(war.outcome) }, "towns_taken": taken}));
        }
        let rulers: Vec<usize> = realm.rulers.iter().copied().filter(|&x| rs.rulers[x].crowned <= self.year).collect();
        // the tongue spoken at its seat in the year (its founders' may have died out or changed since)
        let seat = self.e.settlements.towns[capital as usize].row;
        let nrows = self.f.rows();
        let nsp = self.species.len();
        let mut lid = if realm.species < nsp { i64::from(self.f.language[realm.species * nrows + seat]) } else { -1 };
        if lid < 0 {
            lid = (0..nsp).map(|s| i64::from(self.f.language[s * nrows + seat])).find(|&x| x >= 0).unwrap_or(-1);
        }
        let language = if lid >= 0 { json!(self.language_name(lid)) } else { json!(realm.language) };
        json!({"id": r, "name": realm.name, "meaning": if realm.meaning.is_empty() { Value::Null } else { json!(realm.meaning) },
            "title": self.realm_name(r, true), "species": realm.species, "language": language, "founding_language": realm.language,
            "capital": capital, "capital_name": self.town_name(capital), "capital_inside": self.inside[seat],
            "founded": realm.founded, "parent": realm.parent, "ruler": ruler,
            "faith": if public.ok("faith") { public.i("faith") } else { -1 }, "towns": public["towns"], "people": public["people"],
            "share": public["share"], "unrest": if public.ok("unrest") { public.f("unrest") } else { 0.0 },
            "people_here": here.round_ties_even() as i64, "share_here": (here / self.people.max(1.0) * 1000.0).round_ties_even() / 1000.0,
            "towns_here": towns_here, "wars": wars, "rulers": rulers[rulers.len().saturating_sub(8)..].to_vec(), "ruler_count": rulers.len(),
            "arms": self.arms(r)})
    }

    /// A realm's arms as they stood in the year: drawn (SVG), in words, and how they came to be.
    fn arms(&self, r: i64) -> Value {
        let v = crate::views::emblem(self.e, r as usize, self.year);
        if v.is_null() {
            return Value::Null;
        }
        json!({"blazon": v["blazon"], "story": v["story"], "svg": v["svg"]})
    }

    fn ruler_at(&self, r: usize) -> Option<usize> {
        let realm = &self.e.realms.realms[r];
        let mut best = None;
        for &x in &realm.rulers {
            let ruler = &self.e.realms.rulers[x];
            if ruler.crowned > self.year {
                continue;
            }
            let end = ruler.died.or(ruler.reign_end);
            if end.is_none_or(|e| e > self.year) || (end == Some(self.year) && realm.ended.is_none() && realm.ruler == Some(x)) {
                best = Some(x);
            }
        }
        best
    }

    fn traits(t: &[f64; 6]) -> Vec<&'static str> {
        let (martial, ambition, justice, zeal, cruelty, ability) = (t[0], t[1], t[2], t[3], t[4], t[5]);
        let mut out = Vec::new();
        if martial >= 0.7 { out.push("a warrior"); }
        if ambition >= 0.75 { out.push("ambitious"); }
        if justice >= 0.75 { out.push("just"); } else if justice <= 0.2 { out.push("unjust"); }
        if zeal >= 0.75 { out.push("zealous"); }
        if cruelty >= 0.75 { out.push("cruel"); } else if cruelty <= 0.15 { out.push("merciful"); }
        if ability >= 0.8 { out.push("able"); } else if ability <= 0.2 { out.push("weak"); }
        out
    }

    // ── peoples and speech ──
    /// The spelt words of a language for some meanings (None where one is not among the meanings languages have).
    pub fn words_in(&self, lid: usize, parts: &[&str]) -> Option<Vec<String>> {
        let at: Vec<usize> = parts.iter().map(|p| crate::words::MEANINGS.iter().position(|m| m == p)).collect::<Option<Vec<_>>>()?;
        let lex = self.e.tongues.lexicon_of(lid);
        let ws = crate::wordcraft::words_of(&lex.0);
        Some(crate::views::spelt(self.e, lid, &ws, &at))
    }

    pub(crate) fn speech(&mut self) {
        let e = self.e;
        let (f, nrows, nsp) = (self.f, self.f.rows(), self.species.len());
        let mut speakers: BTreeMap<i64, f64> = BTreeMap::new();
        let mut towns_of: BTreeMap<i64, Vec<String>> = BTreeMap::new();
        for s in 0..nsp {
            for &r in &self.rows {
                let (lid, n) = (i64::from(f.language[s * nrows + r]), f64::from(f.pop[s * nrows + r]));
                if lid >= 0 && n > 0.0 {
                    *speakers.entry(lid).or_default() += n;
                }
            }
        }
        for t in &self.towns {
            let lid = i64::from(f.language[t.i("species") as usize * nrows + t.i("row") as usize]);
            if lid >= 0 {
                towns_of.entry(lid).or_default().push(self.town_name(t.i("id")));
            }
        }
        let mut order: Vec<(i64, f64)> = speakers.into_iter().collect();
        order.sort_by(|a, b| b.1.total_cmp(&a.1).then(a.0.cmp(&b.0)));
        let mut langs: Vec<Value> = Vec::new();
        for (lid, n) in order {
            if n < 100.0f64.max(0.01 * self.people) && !towns_of.contains_key(&lid) {
                continue;
            }
            let x = &e.tongues.languages[lid as usize];
            let fam = e.tongues.family(lid as usize) as i64;
            let words = self.words_in(lid as usize, &WORDS);
            let dead = if x.died >= 0 { json!(x.died) } else { Value::Null };
            let wmap: serde_json::Map<String, Value> = words.map(|ws| WORDS.iter().zip(ws).map(|(k, w)| ((*k).to_string(), json!(w))).collect()).unwrap_or_default();
            langs.push(json!({"id": lid, "name": x.name, "species": x.species, "speakers_here": n.round_ties_even() as i64, "family": fam,
                "family_name": self.language_name(fam), "parent": if x.parent >= 0 { json!(x.parent) } else { Value::Null },
                "parent_name": if x.parent >= 0 { json!(self.language_name(x.parent)) } else { Value::Null },
                "born": x.born, "died": dead, "words": wmap, "words_year": if x.died >= 0 { x.died } else { self.now },
                "towns": towns_of.get(&lid).cloned().unwrap_or_default(), "names": [], "dress": self.dress(lid)}));
        }
        self.languages = langs;
        // (each place's name told once, under the first tongue it belongs to)
        let mut used: BTreeSet<String> = BTreeSet::new();
        for k in 0..self.languages.len() {
            let names: Vec<Value> = self.names_in(self.languages[k].i("id")).into_iter().filter(|n| !used.contains(n.s("name"))).collect();
            used.extend(names.iter().map(|n| n.s("name").to_string()));
            self.languages[k]["names"] = json!(names);
        }
        // how well neighbours understand each other (the words as now)
        for k in 0..self.languages.len() {
            let mut u = serde_json::Map::new();
            let x = self.languages[k].clone();
            for y in &self.languages {
                if y.i("id") != x.i("id") && y.i("family") == x.i("family") {
                    let v = e.tongues.intelligibility_ro(x.i("id") as usize, y.i("id") as usize);
                    u.insert(y.i("id").to_string(), json!(if v >= 0.85 { "each other almost wholly" } else if v >= 0.6 { "each other mostly" } else if v >= 0.3 { "each other in part" } else { "little" }));
                }
            }
            self.languages[k]["understands"] = Value::Object(u);
        }
        for k in 0..self.languages.len() {
            let lid = self.languages[k].i("id") as usize;
            let mut wider = crate::wider::Wider::new(&e.tongues);
            if let Ok(g) = crate::grammar::Grammar::new(&e.tongues, &mut wider, lid) {
                self.languages[k]["grammar"] = json!(g.describe());
                let said: Vec<Value> = g.sayings(&e.tongues).into_iter().filter_map(|(english, s)| s.ok().map(|s| json!({"english": english, "said": s.text}))).take(4).collect();
                self.languages[k]["sayings"] = json!(said);
            }
        }
        // the species
        let mut species: Vec<Value> = Vec::new();
        for s in 0..nsp {
            let n = self.pop[s];
            if n < 1.0 {
                continue;
            }
            let sp = &e.scenario.species[s];
            let farming: f64 = self.rows.iter().map(|&r| f64::from(f.farming[s * nrows + r]) / 255.0 * f64::from(f.pop[s * nrows + r])).sum::<f64>() / n;
            let stage = f.sea.as_ref().and_then(|lv| self.rows.iter().filter(|&&r| f.pop[s * nrows + r] > 0.0 && lv[r] >= 0).map(|&r| lv[r]).max());
            species.push(json!({"id": s, "name": self.species[s], "people": n.round_ties_even() as i64, "share": (n / self.people.max(1.0) * 1000.0).round_ties_even() / 1000.0,
                "farming": (farming * 100.0).round_ties_even() / 100.0, "lifespan": sp.lifespan, "temperature_c": sp.temperature_c,
                "elevation_m": sp.elevation_m, "rain_mm": sp.rain_mm, "warlike": sp.warlike, "seafaring": sp.seafaring,
                "magic_affinity": sp.magic_affinity, "sea_stage": stage,
                "towns": self.towns.iter().filter(|t| t.i("species") == s as i64).count(), "below": self.below(s)}));
        }
        species.sort_by(|a, b| b.i("people").cmp(&a.i("people")).then(a.i("id").cmp(&b.i("id"))));
        self.species_facts = species;
    }

    /// How many of species s here live below ground (the history's halls under the mountains).
    fn below(&self, s: usize) -> i64 {
        let Some((under, _)) = &self.f.mining else { return 0 };
        let nrows = self.f.rows();
        self.rows.iter().map(|&r| f64::from(under[s * nrows + r]) / 255.0 * f64::from(self.f.pop[s * nrows + r])).sum::<f64>().round_ties_even() as i64
    }

    /// A people's dress as it was in the year, in words, with its last few changes.
    fn dress(&self, lid: i64) -> Value {
        crate::culture_words::dress_words(self.e, lid as usize, self.year).map_or(Value::Null, |d| {
            let h = d["history"].as_array().cloned().unwrap_or_default();
            json!({"ordinary": d["ordinary"], "notable": d["notable"], "history": h[h.len().saturating_sub(4)..].to_vec()})
        })
    }

    /// Names of the region's places coined in this language or in one it comes down from (names given long ago, in a
    /// forebear of the tongue spoken there now), with the words they came from as spoken now: first the towns where
    /// this language is spoken, then any other place named in its line.
    fn names_in(&self, lid: i64) -> Vec<Value> {
        let t = &self.e.tongues;
        let (mut line, mut x) = (Vec::new(), Some(lid));
        while let Some(l) = x.filter(|&l| l >= 0 && (l as usize) < t.languages.len() && !line.contains(&l)) {
            line.push(l);
            let p = t.languages[l as usize].parent;
            x = if p >= 0 { Some(p) } else { None };
        }
        let names: BTreeSet<String> = line.iter().map(|&l| t.languages[l as usize].name.clone()).collect();
        let spoken: BTreeSet<String> = self.languages.iter().find(|y| y.i("id") == lid).map(|y| y.v("towns").iter().filter_map(|n| n.as_str().map(str::to_string)).collect()).unwrap_or_default();
        let mut picks: Vec<(bool, i64, &Value)> = Vec::new();
        for p in self.towns.iter().chain(self.ruins.iter()) {
            if !p["language"].as_str().is_some_and(|l| names.contains(l)) || !p["meaning"].as_str().is_some_and(|m| !m.is_empty()) {
                continue;
            }
            picks.push((!spoken.contains(p.s("name")), p.i("id"), p));
        }
        picks.sort_by(|a, b| (a.0, a.1).cmp(&(b.0, b.1)));
        let mut out = Vec::new();
        for (_, _, p) in picks {
            let parts: Vec<&str> = p.s("meaning").split_whitespace().collect();
            let words = self.words_in(lid as usize, &parts);
            let map: serde_json::Map<String, Value> = words.map(|ws| parts.iter().zip(ws).map(|(k, w)| ((*k).to_string(), json!(w))).collect()).unwrap_or_default();
            out.push(json!({"name": p["name"], "meaning": p["meaning"], "parts": map, "named_in": p["language"],
                "forebear": p.s("language") != self.language_name(lid)}));
        }
        out.truncate(12);
        out
    }

    pub(crate) fn faiths_facts(&self) -> Vec<Value> {
        let mut held: BTreeMap<i64, Vec<String>> = BTreeMap::new();
        for t in &self.towns {
            if t.ok("faith") {
                held.entry(t.i("faith")).or_default().push(self.town_name(t.i("id")));
            }
        }
        let mut order: Vec<(i64, Vec<String>)> = held.into_iter().collect();
        order.sort_by(|a, b| b.1.len().cmp(&a.1.len()).then(a.0.cmp(&b.0)));
        let mut out = Vec::new();
        for (f, towns) in order {
            let Some(x) = self.e.realms.belief.faiths.get(f as usize) else { continue };
            let origin_row = x.row;
            let realms: Vec<String> = self.realms.iter().filter(|r| r.i("faith") == f).map(|r| r.s("title").to_string()).collect();
            out.push(json!({"id": f, "name": x.name, "worships": x.worships, "founded": x.founded, "prophet": x.prophet,
                "prophet_meaning": x.prophet_meaning, "origin": self.town_name(x.origin as i64), "origin_inside": self.inside[origin_row],
                "origin_where": if self.inside[origin_row] { json!(self.where_(Some(origin_row), None)) } else { Value::Null },
                "parent": x.parent, "parent_name": x.parent.map(|p| self.faith_name(p as i64)), "zeal": x.zeal,
                "towns_here": towns, "realms": realms, "language": x.language, "species": x.species}));
        }
        out
    }

    /// What has strained a realm lately, from its own record of strains (the present), or from the annals of the years
    /// before (a past year); else the slow strains every realm bears (its size, a ruling class long in power).
    pub fn strains(&self, r: i64) -> String {
        const WORD: [(&str, &str); 12] = [("succession_crisis", "a quarrel over the throne"), ("taken", "towns lost"), ("battle", "battles lost"),
            ("struck", "hard years in its towns"), ("crowned", "a child on the throne"), ("rising", "risings"), ("unrest", "unrest"),
            ("ruler_died", "the death of its ruler"), ("sacked", "a town sacked"), ("razed", "a town razed"),
            ("capital_moved", "the loss of its capital"), ("realm_founded", "towns breaking away")];
        let realm = &self.e.realms.realms[r as usize];
        let mut texts: Vec<&'static str> = Vec::new();
        let child = self.realms.iter().any(|x| x.i("id") == r && x["ruler"]["child"].as_bool() == Some(true));
        let add = |k: &str, texts: &mut Vec<&'static str>| {
            let word = WORD.iter().find(|w| w.0 == k).map(|w| w.1).filter(|_| k != "crowned" || child);
            if let Some(w) = word {
                if !texts.contains(&w) {
                    texts.push(w);
                }
            }
        };
        if self.present {
            let weight = |t: &(usize, f64, i64)| t.1 * (-((self.year - t.2) as f64) / 40.0).exp();
            let mut s = realm.strains.clone();
            s.sort_by(|a, b| weight(b).total_cmp(&weight(a)));
            for (aid, _, when) in s {
                if aid < self.book.log.len() && self.year - when <= 80 {
                    add(self.book.log[aid].s("kind"), &mut texts);
                }
                if texts.len() >= 3 {
                    break;
                }
            }
        } else {
            let list: Vec<&Value> = self.book.by_realm.get(&(r as usize)).into_iter().flatten().map(|&k| &self.book.log[k]).collect();
            for a in list.iter().rev() {
                if a.i("year") > self.year {
                    continue;
                }
                if self.year - a.i("year") > 80 || texts.len() >= 3 {
                    break;
                }
                let (k, rs, fig) = (a.s("kind"), a.ids("realms"), &a["figures"]);
                let second = rs.get(1).copied();
                let first = rs.first().copied();
                let lost = (k == "taken" && second == Some(r)) || (k == "battle" && fig["winner"].as_i64().is_some_and(|w| w != r)) || (matches!(k, "sacked" | "razed") && second == Some(r));
                if lost || (matches!(k, "succession_crisis" | "rising" | "capital_moved" | "struck" | "unrest") && first == Some(r))
                    || (k == "crowned" && fig.s("how") == "child" && first == Some(r)) {
                    add(k, &mut texts);
                }
            }
        }
        if texts.is_empty() {
            let towns = self.realms.iter().find(|x| x.i("id") == r).map_or(0, |x| x.i("towns"));
            let mut slow = Vec::new();
            if towns >= 15 {
                slow.push(format!("the weight of ruling {towns} towns"));
            }
            if self.year - realm.founded >= 250 {
                slow.push("a ruling class long in power".to_string());
            }
            return join(&slow);
        }
        join(&texts.iter().map(|s| s.to_string()).collect::<Vec<_>>())
    }
}
