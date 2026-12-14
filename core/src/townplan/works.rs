//! The works of a town: taverns, artisans, civic and learned buildings, more markets and temples. What a town has follows what it
//! knew in the year drawn (`spec.town.known`) and how many people it has; none of it moves a street. A town whose spec carries no
//! `town` block (the plans drawn without a history) has none of them.

use std::f64::consts::TAU;

use super::{n, shade, Plan, INK, V};

#[derive(Clone, Copy, PartialEq)]
enum Zone {
    /// near the market
    Centre,
    /// among the houses
    Mid,
    /// at the edge of the town
    Edge,
    /// at the gates, where the main roads leave
    Gate,
    /// by the river
    River,
    /// by the water's edge
    Harbour,
}

#[derive(Clone, Copy)]
enum Look {
    Tavern,
    /// a workshop: roof colour, whether it smokes
    Craft(&'static str, bool),
    /// a stone hall, with or without a tower
    Civic(bool),
    /// a hall round a court
    Learned,
    Store,
}

pub struct Work {
    pub id: &'static str,
    english: &'static str,
    /// the two meanings its name in the town's language is made of
    pub mean: (&'static str, &'static str),
    /// the technologies of which the town must know one (none: always)
    techs: &'static [&'static str],
    /// the fewest people
    min: f64,
    /// one more for so many more people (0: one only)
    per: f64,
    most: usize,
    zone: Zone,
    look: Look,
}

macro_rules! work {
    ($id:expr, $en:expr, ($a:expr, $b:expr), $techs:expr, $min:expr, $per:expr, $most:expr, $zone:expr, $look:expr) => {
        Work { id: $id, english: $en, mean: ($a, $b), techs: $techs, min: $min, per: $per, most: $most, zone: $zone, look: $look }
    };
}

/// In the order they are set down: an earlier one keeps its ground when a later one is added or taken away.
pub const WORKS: &[Work] = &[
    work!("tavern", "Tavern", ("drink", "home"), &[], 250.0, 450.0, 24, Zone::Centre, Look::Tavern),
    work!("inn", "Inn", ("sleep", "home"), &[], 700.0, 1500.0, 8, Zone::Gate, Look::Tavern),
    work!("smithy", "Smithy", ("fire", "hit"), &["bronze-working", "iron-working", "smelting"], 300.0, 1500.0, 10, Zone::Mid, Look::Craft("#4a3f3a", true)),
    work!("potter", "Potter", ("earth", "hand"), &["pottery"], 300.0, 2500.0, 6, Zone::Edge, Look::Craft("#a85d3a", true)),
    work!("weaver", "Weaver", ("sew", "hand"), &["weaving"], 300.0, 2500.0, 6, Zone::Mid, Look::Craft("#8a7a5a", false)),
    work!("dyer", "Dyer", ("red", "water"), &["dyeing"], 800.0, 4000.0, 4, Zone::River, Look::Craft("#7a4e86", false)),
    work!("tanner", "Tanner", ("skin", "water"), &["tanning"], 600.0, 4000.0, 4, Zone::Edge, Look::Craft("#6b5a42", false)),
    work!("carpenter", "Carpenter", ("tree", "hand"), &["carpentry"], 300.0, 3000.0, 6, Zone::Mid, Look::Craft("#8b6b3f", false)),
    work!("brewery", "Brewery", ("drink", "water"), &["brewing"], 600.0, 3000.0, 6, Zone::River, Look::Craft("#9a6a2f", true)),
    work!("mason", "Mason", ("stone", "hand"), &["masonry", "quarrying"], 1500.0, 5000.0, 5, Zone::Mid, Look::Craft("#8d8a82", false)),
    work!("apothecary", "Apothecary", ("root", "drink"), &["apothecary", "herbalism"], 1500.0, 6000.0, 4, Zone::Centre, Look::Craft("#4f7a5a", false)),
    work!("courthouse", "Court", ("say", "right"), &["courts", "code-of-law"], 2500.0, 0.0, 1, Zone::Centre, Look::Civic(false)),
    work!("guildhall", "Guildhall", ("many", "hand"), &["guilds"], 3000.0, 8000.0, 4, Zone::Mid, Look::Civic(false)),
    work!("school", "School", ("know", "child"), &["schools"], 2000.0, 8000.0, 4, Zone::Mid, Look::Learned),
    work!("glassworks", "Glassworks", ("sand", "fire"), &["glassmaking"], 3000.0, 8000.0, 3, Zone::Edge, Look::Craft("#5a8a9a", true)),
    work!("papermaker", "Papermaker", ("leaf", "hand"), &["papermaking"], 3000.0, 8000.0, 3, Zone::River, Look::Craft("#c9c0a8", false)),
    work!("baths", "Baths", ("wash", "home"), &["public-baths"], 3000.0, 12000.0, 3, Zone::River, Look::Civic(false)),
    work!("granary", "Granary", ("seed", "hold"), &["granaries"], 1500.0, 6000.0, 4, Zone::Edge, Look::Store),
    work!("shipyard", "Shipyard", ("float", "hand"), &["shipbuilding"], 1500.0, 8000.0, 3, Zone::Harbour, Look::Craft("#7a5a3a", false)),
    work!("warehouse", "Warehouse", ("many", "hold"), &["seafaring", "roads", "wheel"], 3000.0, 6000.0, 6, Zone::Harbour, Look::Store),
    work!("mint", "Mint", ("count", "stone"), &["minting"], 4000.0, 0.0, 1, Zone::Centre, Look::Civic(true)),
    work!("library", "Library", ("know", "leaf"), &["libraries"], 4000.0, 12000.0, 3, Zone::Centre, Look::Learned),
    work!("barracks", "Barracks", ("fight", "home"), &["standing-army"], 4000.0, 15000.0, 3, Zone::Gate, Look::Civic(true)),
    work!("printer", "Printer", ("say", "leaf"), &["printing"], 5000.0, 10000.0, 4, Zone::Centre, Look::Craft("#5a5a66", false)),
    work!("observatory", "Observatory", ("star", "see"), &["astronomy"], 5000.0, 0.0, 1, Zone::Edge, Look::Learned),
    work!("mage_tower", "Mage tower", ("star", "hand"), &["spellcraft", "enchanting", "high-magic"], 1500.0, 10000.0, 4, Zone::Centre, Look::Civic(true)),
    work!("bank", "Bank", ("count", "give"), &["banking"], 6000.0, 12000.0, 3, Zone::Centre, Look::Civic(false)),
    work!("clockmaker", "Clockmaker", ("day", "count"), &["clockwork"], 6000.0, 0.0, 1, Zone::Centre, Look::Craft("#7a7a82", false)),
    work!("hospital", "Hospital", ("live", "home"), &["hospitals"], 6000.0, 15000.0, 3, Zone::Mid, Look::Learned),
    work!("foundry", "Foundry", ("stone", "fire"), &["blast-furnace", "steelmaking"], 6000.0, 12000.0, 3, Zone::Edge, Look::Craft("#3f3a38", true)),
    work!("university", "University", ("know", "big"), &["universities"], 8000.0, 0.0, 1, Zone::Centre, Look::Learned),
    work!("pithead", "Pit head", ("stone", "dig"), &["mining", "deep-mining", "delving"], 600.0, 6000.0, 4, Zone::Edge, Look::Craft("#4a4540", true)),
    work!("pesthouse", "Pest house", ("live", "bad"), &["quarantine", "hospitals"], 3000.0, 0.0, 1, Zone::Edge, Look::Civic(false)),
    work!("arsenal", "Arsenal", ("fire", "fight"), &["gunpowder", "blast-furnace"], 8000.0, 0.0, 1, Zone::Gate, Look::Civic(true)),
];

fn text(v: &serde_json::Value, key: &str) -> Option<String> {
    v[key].as_str().filter(|s| !s.is_empty()).map(String::from)
}

impl Plan {
    /// A spot for a building of this size in the zone, with the ground it needs reserved; None if there is no room.
    fn work_spot(&mut self, zone: Zone, w: f64, d: f64) -> Option<V> {
        let r = self.r;
        let gates = self.main_angles.clone();
        for _ in 0..300 {
            let (a, dist) = match zone {
                Zone::Centre => (self.g.uniform(0.0, TAU), self.g.uniform(self.plaza + w * 0.8, (r * 0.45).max(self.plaza + w * 3.0))),
                Zone::Mid => (self.g.uniform(0.0, TAU), self.g.uniform(r * 0.3, r * 0.8)),
                Zone::Edge => (self.g.uniform(0.0, TAU), self.g.uniform(r * 0.7, r * 1.0)),
                Zone::Gate => {
                    let base = if gates.is_empty() { self.g.uniform(0.0, TAU) } else { gates[self.g.below(gates.len())] };
                    (base + self.g.uniform(-0.3, 0.3), self.g.uniform(r * 0.6, r * 0.95))
                }
                Zone::River | Zone::Harbour => (self.g.uniform(0.0, TAU), self.g.uniform(r * 0.2, r * 1.0)),
            };
            let p = self.centre + V::dir(a) * dist;
            let near = |line: &[V], within: f64| line.iter().any(|&q| (q - p).len() < within);
            let wanted = match zone {
                Zone::River => self.river_line.as_ref().is_none_or(|l| near(l, 40.0)),
                Zone::Harbour => self.shore.is_empty() || near(&self.shore, 70.0),
                _ => true,
            };
            if wanted && self.ground.take(p.0, p.1, 0.0, w, d, 3.0, Some(&self.within), false) {
                self.ground.reserve(p.0, p.1, w + 6.0, d + 6.0);
                return Some(p);
            }
        }
        None
    }

    /// A work's building, its label (in the town's language, the English beneath) is left to the caller.
    fn work_building(&mut self, p: V, look: Look, size: f64) {
        let V(x, y) = p;
        let m = self.mat.clone();
        let stone = if m.kind != "adobe" { "#b9b2a4" } else { "#dcc298" };
        let accent = self.spec["accent"].as_str().unwrap_or("#4a6a9a").to_string();
        match look {
            Look::Tavern => {
                let t = self.house(x, y, 0.0, size * 1.1, size * 0.8, None, Some("#a6502f"));
                self.top.push(t);
                // a hanging sign, and barrels by the door
                self.top.push(format!(
                    "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{accent}\" stroke=\"{INK}\" stroke-width=\"0.7\"/><circle cx=\"{}\" cy=\"{}\" r=\"1.3\" fill=\"#8b6b3f\" stroke=\"{INK}\" stroke-width=\"0.5\"/><circle cx=\"{}\" cy=\"{}\" r=\"1.3\" fill=\"#8b6b3f\" stroke=\"{INK}\" stroke-width=\"0.5\"/>",
                    n(x - size * 0.6), n(y - size * 0.1), n(size * 0.13), n(x + size * 0.7), n(y + size * 0.5), n(x + size * 0.7 + 2.8), n(y + size * 0.5)
                ));
            }
            Look::Craft(colour, smoke) => {
                let t = self.house(x, y, 0.0, size * 1.2, size * 0.9, None, Some(colour));
                self.top.push(t);
                if smoke {
                    self.top.push(format!(
                        "<rect x=\"{}\" y=\"{}\" width=\"2.4\" height=\"2.4\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"0.6\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#d8d4cc\" opacity=\"0.5\"/>",
                        n(x + size * 0.35), n(y - size * 0.3), shade(stone, 0.8), n(x + size * 0.5), n(y - size * 0.6), n(size * 0.28)
                    ));
                }
            }
            Look::Civic(tower) => {
                let t = self.house(x, y, 0.0, size * 1.6, size * 1.0, Some("slate"), Some("#77808c"));
                self.top.push(t);
                if tower {
                    let t = self.tower(V(x + size * 0.9, y - size * 0.2), size * 0.2, stone, true);
                    self.top.push(t);
                }
            }
            Look::Learned => {
                // a hall round a court
                let s = size * 1.5;
                self.top.push(format!(
                    "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"0.9\"/>",
                    n(x - s / 2.0), n(y - s / 2.0), n(s), n(s), shade(m.street, 0.94)
                ));
                for (bx, by, bw, bd) in [(0.0, -0.38, 1.0, 0.24), (0.0, 0.38, 1.0, 0.24), (-0.38, 0.0, 0.24, 0.52), (0.38, 0.0, 0.24, 0.52)] {
                    let t = self.house(x + bx * s, y + by * s, 0.0, bw * s, bd * s, Some("slate"), Some("#7a8290"));
                    self.top.push(t);
                }
            }
            Look::Store => {
                let t = self.house(x, y, 0.0, size * 1.5, size * 0.9, None, Some("#9a8f78"));
                self.top.push(t);
            }
        }
    }

    /// A district market: a small square of stalls and a well.
    fn district_market(&mut self, p: V, size: f64) {
        let V(x, y) = p;
        let accent = self.spec["accent"].as_str().unwrap_or("#4a6a9a").to_string();
        let cloths = ["#b5483a", "#3f7f77", "#c79a3b", accent.as_str(), "#7a4e86", "#e8dcc0"];
        self.top.push(format!(
            "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{}\" opacity=\"0.9\"/>",
            n(x), n(y), n(size * 0.62), shade(self.mat.street, 0.93)
        ));
        for _ in 0..((size * size) / 90.0).clamp(4.0, 14.0) as usize {
            let (a, dist) = (self.g.uniform(0.0, TAU), self.g.uniform(size * 0.15, size * 0.5));
            let fill = cloths[self.g.below(cloths.len())];
            let (w, d) = (self.g.uniform(3.0, 4.4), self.g.uniform(2.4, 3.2));
            self.top.push(format!(
                "<g transform=\"translate({} {}) rotate({})\"><rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{fill}\" stroke=\"{INK}\" stroke-width=\"0.5\"/></g>",
                n(x + a.cos() * dist), n(y + a.sin() * dist), n(self.g.uniform(0.0, 180.0)), n(-w / 2.0), n(-d / 2.0), n(w), n(d)
            ));
        }
        self.top.push(format!("<circle cx=\"{}\" cy=\"{}\" r=\"2.6\" fill=\"#b9b2a4\" stroke=\"{INK}\" stroke-width=\"0.8\"/><circle cx=\"{}\" cy=\"{}\" r=\"1.4\" fill=\"{}\"/>", n(x), n(y), n(x), n(y), self.mat.deep));
    }

    /// Another temple: a stone hall with a tower and the colour of its faith's people.
    fn lesser_temple(&mut self, p: V, size: f64) {
        let V(x, y) = p;
        let accent = self.spec["accent"].as_str().unwrap_or("#4a6a9a").to_string();
        let stone = if self.mat.kind != "adobe" { "#b9b2a4" } else { "#dcc298" };
        let t = self.house(x, y, 0.0, size * 1.1, size * 0.45, None, Some("#6d7f8c"));
        self.top.push(t);
        let t = self.house(x - size * 0.1, y, 0.0, size * 0.4, size * 0.9, None, Some("#6d7f8c"));
        self.top.push(t);
        let t = self.tower(V(x + size * 0.58, y), size * 0.16, stone, true);
        self.top.push(t);
        self.top.push(format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{accent}\" stroke=\"{INK}\" stroke-width=\"0.7\"/>", n(x), n(y), n(size * 0.12)));
    }

    /// A label of a work: its name in the town's language, the English beneath it.
    fn work_label(&mut self, p: V, size: f64, local: Option<&str>, english: &str) {
        match local {
            Some(l) if !l.is_empty() && l != english => {
                self.labels.push((p.0, p.1 + size * 0.75 + 7.0, l.to_string(), 0.8));
                self.labels.push((p.0, p.1 + size * 0.75 + 7.0 + 10.0, english.to_string(), 0.55));
            }
            _ => self.labels.push((p.0, p.1 + size * 0.75 + 8.0, english.to_string(), 0.7)),
        }
    }

    /// The works, markets and temples the town has now.
    pub fn works(&mut self) {
        let Some(town) = self.spec.get("town").cloned() else { return };
        if self.cavern {
            return;
        }
        let saved = std::mem::replace(&mut self.g, super::G::new(self.seed, "works"));
        let first = self.top.len();
        let known: Vec<String> = town["known"].as_array().into_iter().flatten().filter_map(|t| t.as_str().map(String::from)).collect();
        let locals = self.spec["works"].clone();
        let people = self.pop as f64;
        let r = self.r;
        let mine = town["mine"].as_f64().unwrap_or(0.0);
        let magic = town["magic"].as_f64().unwrap_or(0.0);
        // ward stones round the town where magic runs strong, and a precinct wall about the great temple
        if magic >= 0.3 && people >= 1500.0 {
            self.g = super::G::new(self.seed, "works/wards");
            let count = (6.0 + magic * 10.0) as usize;
            let ring = r * 0.62;
            let off = self.g.uniform(0.0, TAU);
            for i in 0..count {
                let a = off + TAU * i as f64 / count as f64;
                let p = self.centre + V::dir(a) * ring;
                if self.within.at(p) && !self.ground.water.at(p) && !self.ground.rock.at(p) {
                    self.top.push(format!(
                        "<circle cx=\"{}\" cy=\"{}\" r=\"4.2\" fill=\"#6f5fb0\" opacity=\"0.25\"/><rect x=\"{}\" y=\"{}\" width=\"2.2\" height=\"2.2\" fill=\"#b9b2a4\" stroke=\"{INK}\" stroke-width=\"0.6\"/>",
                        n(p.0), n(p.1), n(p.0 - 1.1), n(p.1 - 1.1)
                    ));
                }
            }
        }
        if people >= 3000.0 && town["faiths"].as_array().is_some_and(|f| !f.is_empty()) {
            if let Some(V(x, y)) = self.spots.get("worship").copied() {
                self.top.push(format!(
                    "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"none\" stroke=\"#8f877a\" stroke-width=\"1.6\" stroke-dasharray=\"6 2\"/>",
                    n(x), n(y), n((r * 0.15).min(46.0).max(24.0) * 1.15)
                ));
            }
        }
        for work in WORKS {
            if (work.id == "pithead" && mine < 0.05) || people < work.min || (!work.techs.is_empty() && !work.techs.iter().any(|t| known.iter().any(|k| k == t))) {
                continue;
            }
            let count = if work.per > 0.0 { (1 + ((people - work.min) / work.per) as usize).min(work.most) } else { 1 };
            let size = (r * 0.05).clamp(9.0, 24.0);
            let (w, d) = (size * 1.7, size * 1.2);
            let local = text(&locals, work.id);
            for i in 0..count {
                self.g = super::G::new(self.seed, &format!("works/{}/{}", work.id, i));
                // taverns and inns beyond the first sit in the market's side streets and at the gates by turns
                let zone = if work.id == "tavern" && i % 3 == 2 { Zone::Gate } else { work.zone };
                let Some(p) = self.work_spot(zone, w, d) else { continue };
                self.work_building(p, work.look, size);
                if i == 0 {
                    self.work_label(p, size, local.as_deref(), work.english);
                }
            }
        }
        // the seat of the regime in the middle of a town that is not a capital (a capital has its citadel)
        let regime = town["regime"].as_str().unwrap_or("");
        let seat = match regime {
            "merchant" | "oligarchy" | "republic" | "commune" if people >= 1500.0 => Some(("Assembly hall", Look::Civic(false), "civic_hall")),
            "feudal" | "dictatorship" if people >= 2000.0 && !self.spec["capital"].as_bool().unwrap_or(false) => Some(("Governor's hall", Look::Civic(true), "governor")),
            _ => None,
        };
        if let Some((english, look, id)) = seat {
            let size = (r * 0.06).clamp(12.0, 28.0);
            self.g = super::G::new(self.seed, "works/seat");
            if let Some(p) = self.work_spot(Zone::Centre, size * 1.8, size * 1.2) {
                self.work_building(p, look, size);
                self.work_label(p, size, text(&locals, id).as_deref(), english);
            }
        }
        // the plague pits of a town the plague passed through
        if town["events"].as_array().is_some_and(|ev| ev.iter().any(|e| e[0].as_str() == Some("plague") && e[1].as_i64().is_some_and(|y| town["year"].as_i64().unwrap_or(0) - y <= 80))) && people >= 600.0 {
            self.g = super::G::new(self.seed, "works/pits");
            let size = (r * 0.07).clamp(16.0, 34.0);
            if let Some(V(x, y)) = self.work_spot(Zone::Edge, size * 1.4, size) {
                self.top.push(format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"0.8\"/>", n(x - size * 0.7), n(y - size * 0.5), n(size * 1.4), n(size), shade(self.mat.ground, 0.88)));
                for row in 0..3 {
                    for k in 0..7 {
                        self.top.push(format!("<rect x=\"{}\" y=\"{}\" width=\"2\" height=\"1.2\" fill=\"#8f877a\"/>", n(x - size * 0.6 + k as f64 * size * 0.19), n(y - size * 0.35 + row as f64 * size * 0.3)));
                    }
                }
                self.work_label(V(x, y), size * 0.6, None, "Plague pits");
            }
        }
        // more markets: one for each district of a great town, a fish market on the quay
        let markets = if people >= 8000.0 { (1 + ((people - 8000.0) / 8000.0) as usize).min(6) } else { 0 };
        for i in 0..markets {
            self.g = super::G::new(self.seed, &format!("works/market/{i}"));
            let size = (r * 0.12).clamp(24.0, 60.0);
            if let Some(p) = self.work_spot(Zone::Mid, size, size) {
                self.district_market(p, size);
                if i == 0 {
                    self.work_label(p, size * 0.6, text(&locals, "market").as_deref(), "District market");
                }
            }
        }
        if people >= 3000.0 && !self.shore.is_empty() {
            self.g = super::G::new(self.seed, "works/fish");
            let size = (r * 0.09).clamp(20.0, 44.0);
            if let Some(p) = self.work_spot(Zone::Harbour, size, size) {
                self.district_market(p, size);
                self.work_label(p, size * 0.6, text(&locals, "fish_market").as_deref(), "Fish market");
            }
        }
        // more temples: one for each other faith in the town, and a parish temple for each 6,000 people
        let faiths: Vec<String> = town["faiths"].as_array().into_iter().flatten().filter_map(|f| f.as_str().map(String::from)).collect();
        let others = faiths.len().saturating_sub(1);
        let temples = (others + (people / 6000.0) as usize + usize::from(regime == "theocracy")).min(8);
        if self.trad.plan != "dome" {
            for i in 0..temples {
                self.g = super::G::new(self.seed, &format!("works/temple/{i}"));
                let size = (r * 0.12).clamp(22.0, 40.0);
                if let Some(p) = self.work_spot(if i % 2 == 0 { Zone::Mid } else { Zone::Edge }, size * 1.2, size) {
                    self.lesser_temple(p, size);
                    if i < 3 {
                        let faith = faiths.get(i + 1).cloned();
                        let english = faith.map_or_else(|| "Temple".to_string(), |f| format!("Temple of {f}"));
                        self.work_label(p, size, text(&locals, "temple").as_deref(), &english);
                    }
                }
            }
        }
        // (all of them under one layer, for the page's switch)
        let made: Vec<String> = self.top.drain(first..).collect();
        if !made.is_empty() {
            self.top.push(format!("<g class=\"l-works\">{}</g>", made.concat()));
        }
        self.g = saved;
    }
}

/// The works a town of this many people with these technologies has, as English names with how many.
pub fn works_of(known: &[String], people: f64, mine: f64) -> Vec<(&'static str, usize)> {
    WORKS
        .iter()
        .filter(|w| people >= w.min && (w.techs.is_empty() || w.techs.iter().any(|t| known.iter().any(|k| k == t))) && (w.id != "pithead" || mine >= 0.05))
        .map(|w| (w.english, if w.per > 0.0 { (1 + ((people - w.min) / w.per) as usize).min(w.most) } else { 1 }))
        .collect()
}
