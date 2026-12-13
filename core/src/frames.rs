//! What is recorded of a year so that a view can show it later without playing the history again (the Rust side of
//! legacy/python/histsim/sim/frames.py). A frame is cheap to keep: arrays are per row of land, and the land itself (cells, areas,
//! drowned rows) is shared between frames until it changes.

use std::sync::Arc;

/// The land as it stood: which bundle cell each row is, its area, and which rows lie under the sea.
pub struct Ground {
    pub cells: Vec<u32>,
    pub area_km2: Vec<f64>,
    pub drowned: Vec<bool>,
    pub risen_cells: Vec<usize>,
    pub changed: bool,
    /// the engine's `land_version` when this picture was taken
    pub version: u64,
    pub bundle_cells: usize,
}

pub struct Place {
    pub id: usize,
    pub row: usize,
    pub size: f32,
    pub name: Option<String>,
}

/// The routes of a year: the rows of route k are `path[path_start[k]..path_start[k + 1]]`.
pub struct Routes {
    pub a: Vec<i32>,
    pub b: Vec<i32>,
    pub flow: Vec<f32>,
    pub sea: Vec<bool>,
    pub lane: Vec<i8>,
    pub path_start: Vec<i32>,
    pub path: Vec<u32>,
}

/// What a frame holds of the economy: per living place (in the order of `towns`) its wealth 0..255 and the
/// technologies it knows, per row the index of the living place whose hinterland it lies in (65535: none), and the
/// number of places knowing each technology.
pub struct EconFrame {
    pub wealth: Vec<u8>,
    pub hinterland: Vec<u16>,
    pub know: Vec<Vec<bool>>,
    pub tech_places: Vec<u32>,
    pub counts: std::collections::BTreeMap<String, [u64; 5]>,
    pub lost: u64,
}

pub struct Frame {
    pub econ: Option<EconFrame>,
    pub towns: Vec<Place>,
    pub routes: Option<Routes>,
    pub year: i64,
    pub ground: Arc<Ground>,
    pub species: usize,
    /// (species, rows)
    pub pop: Vec<f32>,
    /// (species, rows), 0..255
    pub farming: Vec<u8>,
    /// (rows) the language spoken there, -1: nobody
    pub language: Vec<i32>,
    pub farmed_since: Vec<i32>,
    pub people: Vec<f64>,
    pub farming_share: f64,
    pub places: usize,
    /// the languages spoken then, with this year's speakers counted
    pub languages: Vec<serde_json::Value>,
    pub magic: Vec<u8>,
    pub strain: Vec<u8>,
    /// the share of the woods felled, 0..255
    pub cleared: Option<Vec<u8>>,
    /// (rows) the best seafaring stage there, -1: nobody
    pub sea: Option<Vec<i8>>,
    /// seafaring lanes used in the last 100 years, by number; and the summary (stage by species, voyages, people by stage)
    pub sea_lanes: Vec<usize>,
    pub sea_summary: Option<serde_json::Value>,
    /// (species, rows) share of the people living under the mountain, and (rows) the mines' output, 0..255
    pub mining: Option<(Vec<u8>, Vec<u8>)>,
    /// (rows) the realm and the faith holding each place, -1: none
    pub realms: Option<(Vec<i16>, Vec<i16>)>,
    /// the realms standing and the faiths living then, as the screens read them
    pub standing: Option<(Vec<serde_json::Value>, Vec<serde_json::Value>)>,
}

impl Frame {
    pub fn rows(&self) -> usize {
        self.ground.cells.len()
    }

    fn chosen(&self, species: i64) -> (usize, usize) {
        if species < 0 {
            (0, self.species)
        } else {
            (species as usize, species as usize + 1)
        }
    }

    /// float32 per bundle cell, NaN where there is nothing to say (Runner.layer in Python), for the layers that read
    /// only what a frame always holds.
    pub fn layer(&self, key: &str, species: i64) -> Result<Vec<f32>, String> {
        self.layer_against(key, species, None)
    }

    /// As `layer`; `against` is the frame of another branch, for the difference layer.
    pub fn layer_against(&self, key: &str, species: i64, against: Option<&Frame>) -> Result<Vec<f32>, String> {
        if species < -1 || species >= self.species as i64 || self.species == 0 {
            return Err("no such species".into());
        }
        let rows = self.rows();
        let (a, b) = self.chosen(species);
        let total: Vec<f64> = (0..rows).map(|r| (a..b).map(|s| f64::from(self.pop[s * rows + r])).sum()).collect();
        let top: Vec<usize> = (0..rows)
            .map(|r| {
                let mut best = (a, f64::from(self.pop[a * rows + r]));
                for s in a + 1..b {
                    let v = f64::from(self.pop[s * rows + r]);
                    if v > best.1 {
                        best = (s, v);
                    }
                }
                best.0
            })
            .collect();
        let mut lived: Vec<bool> = total.iter().map(|&t| t > 0.0).collect();
        let values: Vec<f64> = match key {
            "people" => (0..rows).map(|r| total[r] / self.ground.area_km2[r]).collect(),
            "headcount" => total.clone(),
            "species" => (0..rows).map(|r| (if species < 0 { top[r] } else { species as usize }) as f64 + 1.0).collect(),
            "farming" => (0..rows)
                .map(|r| {
                    let sum: f64 = (a..b).map(|s| f64::from(self.farming[s * rows + r]) / 255.0 * f64::from(self.pop[s * rows + r])).sum();
                    sum / total[r].max(1e-9)
                })
                .collect(),
            "farmed_since" => {
                lived = self.farmed_since.iter().map(|&v| v >= 0).collect();
                self.farmed_since.iter().map(|&v| f64::from(v)).collect()
            }
            "cleared" => {
                lived = vec![true; rows];
                match &self.cleared {
                    Some(c) => c.iter().map(|&v| f64::from(v) / 255.0).collect(),
                    None => vec![0.0; rows],
                }
            }
            "magic" | "strain" => {
                lived = vec![true; rows];
                let a = if key == "magic" { &self.magic } else { &self.strain };
                a.iter().map(|&v| f64::from(v) / 255.0).collect()
            }
            "sea" => {
                let level: Vec<i8> = self.sea.clone().unwrap_or_else(|| vec![-1; rows]);
                lived = level.iter().map(|&v| v >= 0).collect();
                level.iter().map(|&v| f64::from(v)).collect()
            }
            "realm" | "faith" => {
                let Some((owner, faith)) = &self.realms else { return Err("this scenario has no kingdoms".into()) };
                let a = if key == "realm" { owner } else { faith };
                let v: Vec<f64> = a.iter().map(|&x| f64::from(x) + 1.0).collect();
                lived = v.iter().map(|&x| x > 0.0).collect();
                v
            }
            "under" | "mines" => {
                let Some((under, output)) = &self.mining else { return Err("this scenario has no mining".into()) };
                if key == "under" {
                    let v: Vec<f64> = (0..rows)
                        .map(|r| {
                            let sum: f64 = (a..b).map(|s| f64::from(under[s * rows + r]) / 255.0 * f64::from(self.pop[s * rows + r])).sum();
                            sum / total[r].max(1e-9)
                        })
                        .collect();
                    lived = v.iter().map(|&x| x > 0.01).collect();
                    v
                } else {
                    let v: Vec<f64> = output.iter().map(|&x| f64::from(x) / 255.0).collect();
                    lived = v.iter().map(|&x| x > 0.0).collect();
                    v
                }
            }
            "difference" => {
                let Some(other) = against else { return Err("choose a branch to compare with".into()) };
                if other.rows() != rows || other.species != self.species {
                    return Err("those two histories are on different lands".into());
                }
                let theirs: Vec<f64> = (0..rows).map(|r| (a..b).map(|s| f64::from(other.pop[s * rows + r])).sum()).collect();
                let most: Vec<f64> = (0..rows).map(|r| total[r].max(theirs[r])).collect();
                lived = most.iter().map(|&m| m > 0.0).collect();
                (0..rows).map(|r| (total[r] - theirs[r]) / most[r].max(1e-9)).collect()
            }
            "language" => (0..rows).map(|r| f64::from(self.language[r]) + 1.0).collect(),
            other => return Err(format!("no history layer called {other:?}")),
        };
        let mut out = vec![f32::NAN; self.ground.bundle_cells];
        for r in 0..rows {
            if lived[r] && !self.ground.drowned[r] {
                out[self.ground.cells[r] as usize] = values[r] as f32;
            }
        }
        Ok(out)
    }
}
