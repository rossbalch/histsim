//! Scars: the parts of a town that fire, sack, razing, plague or a great quake or flood took in the last century and a half, and what
//! became of them. The annals say what happened and when (`spec.town.events`); what became of each part follows the time since and
//! whether the town has since shrunk: soon after, it is burnt; later, a shrunken town leaves it ruined and then overgrown, a town
//! that held its size rebuilds it. A part of the history does not say which, so a hash of the town's seed and the year turns a
//! sixth of them to common ground (a park or green given over where people no longer built) and another sixth the other way
//! (a ruin in a town that grew, a rebuilt quarter in one that shrank), so the long outcomes differ from town to town.
//! A picture only; the houses of a scar are drawn by `build_one` as the state says.

use super::{n, shade, Plan, INK, V};

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum State {
    Burnt,
    Ruin,
    Rebuilding,
    Overgrown,
    Rebuilt,
    Green,
    Emptied,
}

impl State {
    pub fn name(self) -> &'static str {
        match self {
            State::Burnt => "Burnt quarter",
            State::Ruin => "Ruined quarter",
            State::Rebuilding => "Quarter being rebuilt",
            State::Overgrown => "Overgrown ruins",
            State::Rebuilt => "Rebuilt quarter",
            State::Green => "Common ground",
            State::Emptied => "Plague-stricken quarter",
        }
    }

    fn roof(self) -> Option<&'static str> {
        match self {
            State::Burnt => Some("#3a3330"),
            State::Ruin => Some("#5a4f48"),
            State::Rebuilding => Some("#d6b07a"),
            State::Overgrown => Some("#6b6458"),
            State::Rebuilt => Some("#d0a070"),
            State::Green => None,
            State::Emptied => Some("#7a6f66"),
        }
    }
}

#[derive(Clone, Debug)]
pub struct Scar {
    pub at: V,
    pub radius: f64,
    pub state: State,
}

/// A number in 0..1 from a place, the same for the same place whatever else is drawn.
pub fn place_unit(x: f64, y: f64, k: u32) -> f64 {
    let mut h = (x * 10.0) as i64 as u64 ^ ((y * 10.0) as i64 as u64).rotate_left(29) ^ u64::from(k).wrapping_mul(0x2545_F491_4F6C_DD1D);
    h = h.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ (h >> 31);
    h = h.wrapping_mul(0xBF58_476D_1CE4_E5B9);
    ((h >> 20) & 0xFFFF) as f64 / 65535.0
}

impl Plan {
    /// Lay the scars out from the town's events, over the town as it will be at its greatest.
    pub fn scars(&mut self) {
        self.scar_list.clear();
        let Some(events) = self.spec["town"]["events"].as_array().cloned() else { return };
        if self.pop < 600 || self.cavern {
            return;
        }
        let r = super::steps()[self.step_for(self.peak)];
        let shrunk = (self.pop as f64) < self.peak as f64 * 0.85;
        let mut g = self.stream("scars");
        for ev in events {
            let (kind, year, loss, cause) = (ev[0].as_str().unwrap_or(""), ev[1].as_i64().unwrap_or(0), ev[2].as_f64().unwrap_or(0.0), ev[3].as_str().unwrap_or(""));
            let age = self.spec["town"]["year"].as_i64().unwrap_or(year + 50) - year;
            let (cx, cy) = (g.uniform(0.0, std::f64::consts::TAU), g.uniform(0.15, 0.8));
            let roll = place_unit(self.seed as f64, year as f64, 7);
            let counts = match kind {
                "sacked" | "razed" => true,
                "taken" | "battle" => roll < 0.5,
                "plague" => loss >= 0.08 || roll < 0.3,
                "struck" => matches!(cause, "flood" | "quake" | "earthquake" | "eruption" | "fire" | "storm" | "wildfire"),
                _ => false,
            };
            if !counts {
                continue;
            }
            let mut state = if kind == "plague" && age <= 8 {
                State::Emptied
            } else if age <= 5 {
                State::Burnt
            } else if age <= 25 {
                if shrunk { State::Ruin } else { State::Rebuilding }
            } else if shrunk {
                State::Overgrown
            } else {
                State::Rebuilt
            };
            // the long outcomes differ: some parts are given to common ground, some go the other way
            if age > 5 && state != State::Emptied {
                let v = place_unit(self.seed as f64, year as f64, 11);
                if v < 0.17 {
                    state = State::Green;
                } else if v < 0.34 {
                    state = match state {
                        State::Ruin | State::Overgrown => State::Rebuilt,
                        State::Rebuilding | State::Rebuilt => State::Ruin,
                        s => s,
                    };
                }
            }
            let size = (60.0 + 260.0 * loss.max(0.2) * if kind == "razed" { 1.6 } else { 1.0 }).min(r * 0.4);
            self.scar_list.push(Scar { at: self.centre + V::dir(cx) * (r * cy), radius: size, state });
            if self.scar_list.len() >= 4 {
                break;
            }
        }
        // a tint under the scar: soot, or the green of ground given over
        let tints: Vec<String> = self
            .scar_list
            .iter()
            .filter_map(|s| match s.state {
                State::Burnt | State::Ruin | State::Emptied => Some(format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#2a2420\" opacity=\"0.22\"/>", n(s.at.0), n(s.at.1), n(s.radius))),
                State::Green => Some(format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#8fb15a\" opacity=\"0.85\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#a8c46a\" opacity=\"0.6\"/>", n(s.at.0), n(s.at.1), n(s.radius * 0.8), n(s.at.0 - s.radius * 0.15), n(s.at.1 - s.radius * 0.15), n(s.radius * 0.45))),
                _ => None,
            })
            .collect();
        if !tints.is_empty() {
            self.base_art.push(format!("<g class=\"l-districts\">{}</g>", tints.concat()));
        }
    }

    pub fn scar_at(&self, p: V) -> Option<&Scar> {
        self.scar_list.iter().find(|s| (s.at - p).len() < s.radius)
    }

    pub fn scar_roof(&self, p: V) -> Option<&'static str> {
        self.scar_at(p).and_then(|s| s.state.roof())
    }

    /// What a scar does to a house about to be raised at a spot: Some(true) it stands as if done (a ruin or nothing was set down),
    /// Some(false) there is nothing here, None the house is built (its roof perhaps toned by `scar_roof`).
    pub fn scarred(&mut self, x: f64, y: f64, a: f64, scale: f64, within: Option<&super::Grid>) -> Option<bool> {
        let state = self.scar_at(V(x, y))?.state;
        let u = place_unit(x, y, 3);
        let footprint = |plan: &mut Plan| -> bool {
            let (w, d) = (7.0 * scale, 5.5 * scale);
            if !plan.ground.take(x, y, a, w, d, 0.8, within, false) {
                return false;
            }
            let dash = format!("{} {}", n(2.0 + u * 3.0), n(1.0 + u * 2.0));
            plan.top.push(format!(
                "<rect transform=\"translate({} {}) rotate({})\" x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{}\" stroke=\"{}\" stroke-width=\"0.8\" stroke-dasharray=\"{dash}\" opacity=\"0.9\"/>",
                n(x), n(y), n(a.to_degrees()), n(-w / 2.0), n(-d / 2.0), n(w), n(d), shade(plan.mat.ground, 0.8), shade(INK, 1.8)
            ));
            true
        };
        match state {
            State::Green => Some(false),
            State::Burnt if u < 0.5 => Some(footprint(self)),
            State::Ruin if u < 0.65 => Some(footprint(self)),
            State::Overgrown if u < 0.5 => Some(footprint(self)),
            State::Overgrown if u < 0.9 => Some(true),
            State::Rebuilding if u < 0.4 => Some(false),
            State::Emptied if u < 0.3 => Some(false),
            _ => None,
        }
    }

    pub fn scar_labels(&mut self) {
        let list = self.scar_list.clone();
        for s in list {
            if self.seen(s.at, -20.0) {
                self.quarter_names.insert(s.state.name().to_string());
                self.labels.push((s.at.0, s.at.1, s.state.name().to_string(), 0.9));
            }
        }
    }
}
