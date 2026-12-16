//! Districts: the parts of a large town and the class of people in each. A picture only: the simulation has no classes. What a district
//! is follows the town's wealth, trade, what it knew that year (`spec.town`) and where it lies (middle, river, quay, edge); a class
//! sets the size of its houses and the tone of their roofs, and the district is named on the plan. A town with no `spec.town`, or
//! under 1,800 people, has no districts.

use std::f64::consts::TAU;

use super::{n, Plan, INK, V};

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Class {
    Noble,
    Merchant,
    Artisan,
    Labouring,
    Industrial,
    Learned,
    Military,
    Foreign,
}

impl Class {
    pub fn name(self) -> &'static str {
        match self {
            Class::Noble => "Noble quarter",
            Class::Merchant => "Merchants' quarter",
            Class::Artisan => "Artisans' quarter",
            Class::Labouring => "Lower town",
            Class::Industrial => "Works quarter",
            Class::Learned => "Learned quarter",
            Class::Military => "Garrison quarter",
            Class::Foreign => "Foreign quarter",
        }
    }

    /// How big the houses are, against the town's own.
    pub fn size(self) -> f64 {
        match self {
            Class::Noble => 1.3,
            Class::Merchant => 1.12,
            Class::Artisan => 1.0,
            Class::Labouring => 0.82,
            Class::Industrial => 0.9,
            Class::Learned => 1.1,
            Class::Military => 0.95,
            Class::Foreign => 1.0,
        }
    }

    pub fn roof(self) -> Option<&'static str> {
        match self {
            Class::Noble => Some("#6d7f8c"),
            Class::Merchant => Some("#a6502f"),
            Class::Artisan => None,
            Class::Labouring => Some("#8a7457"),
            Class::Industrial => Some("#5d5753"),
            Class::Learned => Some("#7a8a9a"),
            Class::Military => Some("#7b6a5c"),
            Class::Foreign => Some("#3f8f8a"),
        }
    }

    pub fn tint(self) -> &'static str {
        match self {
            Class::Noble => "#6f5fb0",
            Class::Merchant => "#c8892f",
            Class::Artisan => "#4f9a6a",
            Class::Labouring => "#8f7a5a",
            Class::Industrial => "#555a60",
            Class::Learned => "#3f7fb0",
            Class::Military => "#b04a3f",
            Class::Foreign => "#2f9a9a",
        }
    }
}

impl Plan {
    fn knows_any(&self, ids: &[&str]) -> bool {
        self.spec["town"]["known"].as_array().is_some_and(|k| k.iter().any(|t| t.as_str().is_some_and(|t| ids.contains(&t))))
    }

    /// Lay the districts out: their centres over the town as it will be at its greatest, and the class of each.
    pub fn districts(&mut self) {
        self.district_list.clear();
        if self.spec.get("town").is_none() || self.pop < 1800 || self.cavern {
            return;
        }
        let r = super::steps()[self.step_for(self.peak)];
        let count = (2 + self.pop / 1500).clamp(3, 12) as usize;
        let wealth = self.spec["town"]["wealth"].as_f64().unwrap_or(0.4);
        let capital = self.spec["capital"].as_bool().unwrap_or(false);
        let coast = !self.shore.is_empty() || self.spec["coast"].is_object() || self.spec["river"].as_bool().unwrap_or(false);
        let industrial = self.knows_any(&["smelting", "blast-furnace", "steelmaking", "steam", "iron-working"]);
        let learned = self.knows_any(&["schools", "libraries", "universities"]);
        let military = self.knows_any(&["standing-army", "gunpowder"]);
        let guilds = self.knows_any(&["guilds", "banking", "minting"]);
        let mut g = self.stream("districts");
        let turn = g.uniform(0.0, TAU);
        // centres: one by the middle, the rest round it, further out the later they come
        let mut seeds: Vec<V> = vec![self.centre + V::dir(turn) * (r * 0.12)];
        for i in 1..count {
            let a = turn + i as f64 * 2.399963 + g.uniform(-0.3, 0.3);
            let d = r * (0.3 + 0.62 * (i as f64 / count as f64).sqrt()) * g.uniform(0.9, 1.05);
            seeds.push(self.centre + V::dir(a) * d);
        }
        // classes by the middle outwards: who is nearest the market, who is furthest from it
        let regime = self.spec["town"]["regime"].as_str().unwrap_or("").to_string();
        let no_nobles = matches!(regime.as_str(), "republic" | "commune" | "tribal");
        let mut wanted: Vec<Class> = Vec::new();
        wanted.push(match regime.as_str() {
            "feudal" => Class::Noble,
            "merchant" | "oligarchy" | "republic" => Class::Merchant,
            "theocracy" => Class::Learned,
            "commune" | "tribal" => Class::Artisan,
            _ if capital || wealth > 0.55 => Class::Noble,
            _ => Class::Merchant,
        });
        if matches!(regime.as_str(), "dictatorship" | "commune") {
            wanted.push(Class::Military);
        }
        if regime == "feudal" {
            wanted.push(Class::Noble);
        }
        if guilds && coast && wealth > 0.3 {
            wanted.push(Class::Merchant);
        }
        if learned {
            wanted.push(Class::Learned);
        }
        if (capital || wealth > 0.65) && !no_nobles {
            wanted.push(Class::Noble);
        }
        while wanted.len() < count {
            let k = wanted.len();
            let mix = [Class::Artisan, Class::Labouring, Class::Artisan, Class::Merchant, Class::Labouring, Class::Industrial, Class::Labouring, Class::Military];
            let mut c = mix[(k - 1) % mix.len()];
            if (c == Class::Industrial && !industrial) || (c == Class::Military && !military) {
                c = Class::Labouring;
            }
            if c == Class::Merchant && wealth < 0.25 {
                c = Class::Labouring;
            }
            wanted.push(c);
        }
        wanted.truncate(count);
        // a quarter for each other people living in the town, at its outer districts
        let others: Vec<String> = self.spec["town"]["peoples"].as_array().into_iter().flatten().filter_map(|p| p[0].as_str().map(String::from)).collect();
        self.foreign.clear();
        for (j, name) in others.into_iter().enumerate() {
            let k = count - 1 - j;
            if k >= 2 {
                wanted[k] = Class::Foreign;
                self.foreign.insert(k, name);
            }
        }
        // where the ground rises the better-off build, where it lies low the poor: the classes are dealt out by height
        // (the first centre, by the market, keeps its class)
        let high: Vec<f64> = seeds.iter().map(|&p| self.height(p)).collect();
        let (lo, hi) = high.iter().fold((f64::MAX, f64::MIN), |(l, h), &v| (l.min(v), h.max(v)));
        if hi - lo > 6.0 {
            let rank = |c: Class| match c {
                Class::Noble => 0,
                Class::Learned => 1,
                Class::Merchant => 2,
                Class::Military => 3,
                Class::Artisan => 4,
                Class::Industrial => 5,
                _ => 6,
            };
            let mut idx: Vec<usize> = (1..count).filter(|i| !self.foreign.contains_key(i)).collect();
            idx.sort_by(|&a, &b| high[b].total_cmp(&high[a]));
            let mut classes: Vec<Class> = idx.iter().map(|&i| wanted[i]).collect();
            classes.sort_by_key(|&c| rank(c));
            for (&i, c) in idx.iter().zip(classes) {
                wanted[i] = c;
            }
        }
        self.district_list = seeds.into_iter().zip(wanted).collect();
        // a tint of each district's colour under the houses
        let tints: Vec<String> = self
            .district_list
            .iter()
            .map(|&(p, c)| format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{}\" opacity=\"0.2\"/>", n(p.0), n(p.1), n(r * 0.3), c.tint()))
            .collect();
        self.base_art.push(format!("<g class=\"l-districts\">{}</g>", tints.concat()));
        let _ = INK;
    }

    /// The class of the district a spot lies in.
    pub fn class_at(&self, p: V) -> Option<Class> {
        self.district_list.iter().min_by(|a, b| (a.0 - p).len().total_cmp(&(b.0 - p).len())).map(|d| d.1)
    }

    /// The names of the districts, set on the plan.
    pub fn district_labels(&mut self) {
        let list = self.district_list.clone();
        for (i, (p, c)) in list.into_iter().enumerate() {
            if !self.seen(p, -20.0) {
                continue;
            }
            // named for a word of the town's language, the class in English beneath it
            if let Some(people) = self.foreign.get(&i).cloned() {
                self.quarter_names.insert(format!("{people} quarter"));
                self.labels.push((p.0, p.1, format!("{people} quarter"), 1.0));
                continue;
            }
            let name = match self.word_at(20 + i) {
                Some(w) => {
                    self.quarter_names.insert(format!("{w} Quarter"));
                    // the kind of quarter it is stands beneath the name, as one label
                    format!("{w} Quarter\n{}", c.name())
                }
                None => {
                    self.quarter_names.insert(c.name().to_string());
                    c.name().to_string()
                }
            };
            self.labels.push((p.0, p.1, name, 1.0));
        }
    }
}
