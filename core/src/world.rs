//! The land as the simulation sees it: the land cells of a bundle, what each is like, and who neighbours whom
//! (legacy/python/histsim/sim/world.py). Everything is indexed by LAND ROW (0 … size-1), not by cell number; `cells` maps rows
//! to cells. Changed land (stage 2 of docs/rust-plan.md) and sea routes (stage 3) are not here yet.

use std::collections::{BTreeSet, HashMap};

use crate::bundle::Bundle;
use crate::maths::{acos, cos, exp, sin};

const RAIN_MONTH_MAX_MM: f64 = 1000.0; // Orogen has rare absurdly wet spots
const RAIN_YEAR_MAX_MM: f64 = 6000.0;
const SEA_HOP_MAX_KM: f64 = 280.0; // the widest water early boats cross
const SEA_HOPS_PER_CELL: usize = 4;
const NAV_Q: f64 = 200.0; // navigable rivers: discharge (m3/s) ...
pub(crate) const NAV_SLOPE: f64 = 4.0; // ... gentleness (m per km) ...
const NAV_FACTOR: f64 = 0.2; // ... and the cost of a barge's journey against the distance
const WILD_PEOPLE: f64 = 0.3;
const GAME_PEOPLE: f64 = 0.08;
const FISH_PEOPLE: f64 = 2.5;
const FISH_SHARE: f64 = 0.35;
const FRESH_PEOPLE: f64 = 0.5;
const RAFT_KM: f64 = 90.0; // sea hops this short are crossed on rafts; longer hops need boats
use crate::maths::EARTH_KM;
const THAW_FLOOR: f64 = 0.02; // people per km2 a row freed from ice can feed at once
const DROWN_AT: f64 = 0.1; // a row whose dry land falls to this share is lost to the sea
const SEA_SPREAD_M: f64 = 10.0;
const SEA_GAIN_MAX: f64 = 0.5;
const SEA_RINGS: usize = 4;

/// A directed edge to a neighbouring row (every edge exists in both directions).
#[derive(Clone, Copy, Debug)]
pub struct Edge {
    pub src: u32,
    pub dst: u32,
    pub km: f64,
    /// the effort of the journey in "easy kilometres"
    pub travel: f64,
    /// a hop over water
    pub sea: bool,
    /// along a navigable river
    pub nav: bool,
}

/// The states of an exported climate: temperature and rain per state per row (state * size + row), and each state's
/// global anomaly.
#[derive(Clone)]
pub struct ClimateStates {
    pub temp: Vec<f64>,
    pub rain: Vec<f64>,
    pub dt: Vec<f64>,
}

#[derive(Clone)]
pub struct World {
    pub size: usize,
    pub cells: Vec<u32>,
    pub lat: Vec<f64>,
    pub lon: Vec<f64>,
    pub xyz: Vec<[f64; 3]>,
    /// dry ground
    pub area_km2: Vec<f64>,
    /// the whole cell
    pub cell_km2: Vec<f64>,
    pub temp_year: Vec<f64>,
    pub temp_cold: Vec<f64>,
    pub temp_warm: Vec<f64>,
    pub rain_year: Vec<f64>,
    pub rain_driest: Vec<f64>,
    pub elevation_m: Vec<f64>,
    pub relief_m: Vec<f64>,
    pub slope: Vec<f64>,
    pub rock: Vec<u8>,
    pub coast: Vec<bool>,
    pub ice: Vec<bool>,
    /// rows under the sea (none until the land changes: stage 2)
    pub drowned: Vec<bool>,
    /// pairs of rows joined by new land, and the sea cells now land
    pub raised: Vec<(usize, usize)>,
    pub risen_cells: Vec<usize>,
    /// m3/s; 0 on ice (`river_q_open`: before ice takes it)
    pub river_q: Vec<f64>,
    pub river_q_open: Vec<f64>,
    pub soil: Vec<f64>,
    pub flood: Vec<f64>,
    pub canal: Vec<f64>,
    pub wetland: Vec<f64>,
    pub pasture: Vec<f64>,
    pub volcano: Vec<f64>,
    /// people per km2 the land could feed, per technique mask (mask * size + row); 0 on ice
    pub capacity: Vec<f64>,
    pub capacity_open: Vec<f64>,
    pub rock_age_myr: Option<Vec<f64>>,
    pub cover_km: Option<Vec<f64>>,
    pub exhum_km: Option<Vec<f64>>,
    pub wild_food: Vec<f64>,
    pub fish_food: Vec<f64>,
    pub wild_from_bundle: bool,
    /// 1 a sea mouth, 2 ends inland
    pub river_end: Vec<u8>,
    pub states: Option<ClimateStates>,
    /// m: the depth of the sea off a row (infinite where it has none)
    pub shelf_depth: Vec<f64>,
    pub sea_share: Vec<f64>,
    /// the row each row's river flows into (-1: none)
    pub down: Vec<i64>,
    /// sorted by source; row r's are `edges_from(r)`
    pub edges: Vec<Edge>,
    pub edge_start: Vec<usize>,
}

fn ramp(x: f64, a: f64, b: f64) -> f64 {
    ((x - a) / (b - a)).clamp(0.0, 1.0)
}

/// The distance between two points of the unit sphere, on an Earth-sized planet.
pub fn arc_km(a: [f64; 3], b: [f64; 3]) -> f64 {
    // (NumPy adds the three in this order: acos near 1 magnifies a last bit of the sum a hundredfold and more)
    EARTH_KM * acos((a[0] * b[0] + a[2] * b[2] + a[1] * b[1]).clamp(-1.0, 1.0))
}

impl World {
    pub fn new(bundle: &Bundle) -> Result<World, String> {
        let n = bundle.cells;
        if bundle.i32s("land_cells").iter().any(|&c| c < 0 || c as usize >= n) {
            return Err("land_cells names a cell the world does not have".into());
        }
        let rows: Vec<usize> = bundle.i32s("land_cells").iter().map(|&c| c as usize).collect();
        let size = rows.len();
        let pick = |key: &str| -> Vec<f64> {
            let all = bundle.f32s(key);
            rows.iter().map(|&c| all[c] as f64).collect()
        };
        let months = |key: &str, row: usize| -> [f64; 12] {
            let all = bundle.f32s(key);
            std::array::from_fn(|m| all[m * n + rows[row]] as f64)
        };

        let (mut temp_year, mut temp_cold, mut temp_warm) = (vec![0.0; size], vec![0.0; size], vec![0.0; size]);
        let (mut rain_year, mut rain_driest) = (vec![0.0; size], vec![0.0; size]);
        let (mut warm_months, mut rain_months) = (vec![0usize; size], vec![0usize; size]);
        for row in 0..size {
            let temp = months("temp_c", row);
            let rain = months("precip_mm", row).map(|v| v.min(RAIN_MONTH_MAX_MM));
            temp_year[row] = temp.iter().sum::<f64>() / 12.0;
            temp_cold[row] = temp.iter().copied().fold(f64::INFINITY, f64::min);
            temp_warm[row] = temp.iter().copied().fold(f64::NEG_INFINITY, f64::max);
            rain_year[row] = rain.iter().sum::<f64>().min(RAIN_YEAR_MAX_MM);
            rain_driest[row] = rain.iter().copied().fold(f64::INFINITY, f64::min);
            warm_months[row] = temp.iter().filter(|&&t| t >= 6.0).count();
            rain_months[row] = rain.iter().filter(|&&r| r >= 40.0).count();
        }

        let xyz_all = bundle.f32s("xyz");
        let xyz: Vec<[f64; 3]> = rows.iter().map(|&c| std::array::from_fn(|k| xyz_all[c * 3 + k] as f64)).collect();
        let dry = pick(if bundle.has("land_km2") { "land_km2" } else { "area_km2" });
        let area_km2: Vec<f64> = dry.iter().map(|a| a.max(1.0)).collect();
        let slope = pick("slope_m_per_km");
        let elevation_m = pick("elevation_m");
        let ice_code = bundle.legend("koppen").iter().position(|&k| k == "EF");
        let koppen = bundle.u8s("koppen");
        let ice: Vec<bool> = rows.iter().map(|&c| Some(koppen[c] as usize) == ice_code).collect();
        let river_q_open = pick("river_q");
        let river_q: Vec<f64> = (0..size).map(|r| if ice[r] { 0.0 } else { river_q_open[r] }).collect();
        let (soil, flood, canal) = (pick("soil"), pick("flood"), pick("canal"));
        let (wetland, pasture, volcano) = (pick("wetland"), pick("pasture"), pick("volcano"));

        let base = bundle.manifest["base_case"].as_u64().ok_or("base_case is not a number")? as usize;
        let block = 16 * size;
        let table = bundle.f32s("capacity");
        if base.checked_add(1).and_then(|b| b.checked_mul(block)).is_none_or(|end| end > table.len()) {
            return Err("base_case out of range".into());
        }
        let capacity_open: Vec<f64> = table[base * block..(base + 1) * block].iter().map(|&v| v as f64).collect();
        let mut capacity = capacity_open.clone();
        for (i, v) in capacity.iter_mut().enumerate() {
            if ice[i % size] {
                *v = 0.0;
            }
        }

        // neighbours: the land edges, then short hops over the sea
        let terrain = bundle.u8s("terrain");
        let mut coast = vec![false; size];
        let mut ocean_near = vec![0.0f64; n]; // ocean neighbours of each cell
        let mut pairs: Vec<(u32, u32, bool)> = Vec::new();
        for cell in 0..n {
            for &other in bundle.neighbours(cell) {
                let other = other as usize;
                let wet = terrain[other] == 0;
                if wet {
                    ocean_near[cell] += 1.0;
                }
                let (a, b) = (bundle.land_row[cell], bundle.land_row[other]);
                if a >= 0 {
                    coast[a as usize] |= wet;
                    if b >= 0 {
                        pairs.push((a as u32, b as u32, false));
                    }
                }
            }
        }
        let mut taken: Vec<u64> = pairs.iter().map(|&(a, b, _)| a as u64 * size as u64 + b as u64).collect();
        taken.sort_unstable();
        pairs.extend(sea_hops(&xyz, &coast, &taken, None).into_iter().map(|(a, b)| (a, b, true)));
        pairs.sort_by_key(|&(a, b, _)| (a, b)); // (stable)

        let river_to = bundle.i32s("river_to");
        let edges: Vec<Edge> = pairs
            .iter()
            .map(|&(src, dst, sea)| {
                let (a, b) = (src as usize, dst as usize);
                let km = arc_km(xyz[a], xyz[b]);
                let river = (river_to[rows[a]] == rows[b] as i32 || river_to[rows[b]] == rows[a] as i32)
                    && river_q[a] > 0.0
                    && river_q[b] > 0.0;
                let steep = (slope[a] + slope[b]) / 2.0;
                let climb = (elevation_m[a] - elevation_m[b]).abs();
                let mut factor = 1.0 + steep / 12.0 + climb / 500.0 + if ice[a] || ice[b] { 2.0 } else { 0.0 };
                if river {
                    factor *= 0.5;
                }
                let nav = river && river_q[a].min(river_q[b]) >= NAV_Q && steep <= NAV_SLOPE && !sea;
                if nav {
                    factor = NAV_FACTOR;
                }
                if sea {
                    factor = 2.5;
                }
                Edge { src, dst, km, travel: km * factor, sea, nav }
            })
            .collect();
        let edge_start = starts(size, &edges);

        // what the land side adds (docs/reference/land-side.md), from the bundle's optional arrays or from proxies
        let optional = |key: &str| bundle.has(key).then(|| pick(key));
        let per_row = |key: &str| -> Vec<f64> { bundle.f32s(key).iter().map(|&v| v as f64).collect() };
        let offsets = bundle.i32s("neighbor_offsets");
        let degree = |cell: usize| ((offsets[cell + 1] - offsets[cell]).max(1)) as f64;
        let wild_from_bundle = bundle.has("wild_food");
        let (mut wild_food, mut fish_food) = if wild_from_bundle {
            let fish = if bundle.has("fish_food") { per_row("fish_food") } else { vec![0.0; size] };
            (per_row("wild_food"), fish)
        } else {
            let wild: Vec<f64> = (0..size)
                .map(|r| {
                    let grow = warm_months[r].min(rain_months[r]) as f64;
                    WILD_PEOPLE * ramp(grow, 0.5, 9.0) + GAME_PEOPLE * pasture[r]
                })
                .collect();
            let fish: Vec<f64> = (0..size)
                .map(|r| {
                    let coast_near = (2.0 * ocean_near[rows[r]] / degree(rows[r])).min(1.0);
                    let fresh = flood[r].max(0.5 * canal[r]);
                    (FISH_PEOPLE * FISH_SHARE * coast_near + FRESH_PEOPLE * fresh) * ramp(warm_months[r] as f64, 1.0, 4.0)
                })
                .collect();
            (wild, fish)
        };
        for r in 0..size {
            if ice[r] {
                wild_food[r] = 0.0;
                fish_food[r] = 0.0;
            }
        }
        let river_end: Vec<u8> = if bundle.has("river_end") {
            let all = bundle.u8s("river_end");
            rows.iter().map(|&c| all[c]).collect()
        } else {
            // a river that ends (no downstream cell) next to the sea is a mouth
            (0..size)
                .map(|r| match (river_q_open[r] > 0.0 && river_to[rows[r]] < 0, coast[r]) {
                    (false, _) => 0,
                    (true, true) => 1,
                    (true, false) => 2,
                })
                .collect()
        };

        // an optional array whose last axis is per cell or already per land row, as per land row
        let landward = |key: &str| -> Vec<f64> {
            let all = bundle.f32s(key);
            if *bundle.shape(key).last().unwrap() == n && n != size {
                all.chunks_exact(n).flat_map(|state| rows.iter().map(|&c| state[c] as f64)).collect()
            } else {
                all.iter().map(|&v| v as f64).collect()
            }
        };
        let has_states = bundle.has("temp_states") && bundle.has("rain_states") && bundle.has("state_dt");
        let states = has_states.then(|| ClimateStates {
            temp: landward("temp_states"),
            rain: landward("rain_states").into_iter().map(|v| v.min(RAIN_YEAR_MAX_MM)).collect(),
            dt: per_row("state_dt"),
        });
        let shelf_depth: Vec<f64> = if bundle.has("shelf_depth_m") {
            landward("shelf_depth_m").into_iter().map(f64::abs).collect()
        } else {
            let elevation = bundle.f32s("elevation_m");
            rows.iter()
                .map(|&cell| {
                    let (mut count, mut depth) = (0.0, 0.0);
                    for &o in bundle.neighbours(cell) {
                        if terrain[o as usize] == 0 {
                            count += 1.0;
                            depth += -(elevation[o as usize] as f64).min(0.0);
                        }
                    }
                    if count > 0.0 { depth / count } else { f64::INFINITY }
                })
                .collect()
        };
        let sea_share = rows.iter().map(|&c| ocean_near[c] / degree(c)).collect();
        let down = rows
            .iter()
            .map(|&c| if river_to[c] >= 0 { bundle.land_row[river_to[c] as usize] as i64 } else { -1 })
            .collect();
        let rock_age_myr = bundle.has("rock_age_myr").then(|| {
            let all = bundle.i16s("rock_age_myr");
            rows.iter().map(|&c| all[c] as f64).collect()
        });

        Ok(World {
            size,
            cells: rows.iter().map(|&c| c as u32).collect(),
            lat: pick("lat"),
            lon: pick("lon"),
            xyz,
            area_km2,
            cell_km2: pick("area_km2"),
            temp_year,
            temp_cold,
            temp_warm,
            rain_year,
            rain_driest,
            elevation_m,
            relief_m: pick("relief_m"),
            slope,
            rock: rows.iter().map(|&c| bundle.u8s("rock")[c]).collect(),
            coast,
            ice,
            drowned: vec![false; size],
            raised: Vec::new(),
            risen_cells: Vec::new(),
            river_q,
            river_q_open,
            soil,
            flood,
            canal,
            wetland,
            pasture,
            volcano,
            capacity,
            capacity_open,
            rock_age_myr,
            cover_km: optional("cover_km"),
            exhum_km: optional("exhum_km"),
            wild_food,
            fish_food,
            wild_from_bundle,
            river_end,
            states,
            shelf_depth,
            sea_share,
            down,
            edges,
            edge_start,
        })
    }

    /// The stage of ships an edge needs: 0 on land and over the shortest sea hops, else 1.
    #[inline]
    pub fn sea_need(&self, edge: usize) -> i8 {
        (self.edges[edge].sea && self.edges[edge].km > RAFT_KM) as i8
    }

    pub fn edges_from(&self, row: usize) -> &[Edge] {
        &self.edges[self.edge_start[row]..self.edge_start[row + 1]]
    }
}

/// Pairs of coastal rows within a short voyage of each other that are not neighbours: each coast's few nearest, then
/// made two-way. `taken`: the pairs already joined (a * size + b, sorted). With `only`, hops are sought only from
/// those rows. Sorted.
fn sea_hops(xyz: &[[f64; 3]], coast: &[bool], taken: &[u64], only: Option<&[bool]>) -> Vec<(u32, u32)> {
    let size = xyz.len() as u64;
    let coast: Vec<usize> = (0..coast.len()).filter(|&r| coast[r]).collect();
    if coast.len() < 2 {
        return Vec::new();
    }
    let chord = 2.0 * sin(SEA_HOP_MAX_KM / EARTH_KM / 2.0);
    let key = |row: usize| -> [i32; 3] { std::array::from_fn(|k| (xyz[row][k] / chord).floor() as i32) };
    let mut boxes: HashMap<[i32; 3], Vec<usize>> = HashMap::new();
    for &row in &coast {
        boxes.entry(key(row)).or_default().push(row);
    }
    let mut pairs: Vec<(u32, u32)> = Vec::new();
    let mut found: Vec<(f64, usize)> = Vec::new();
    for &row in coast.iter().filter(|&&row| only.is_none_or(|only| only[row])) {
        let [x, y, z] = key(row);
        found.clear();
        for dx in -1..=1 {
            for dy in -1..=1 {
                for dz in -1..=1 {
                    for &other in boxes.get(&[x + dx, y + dy, z + dz]).map_or(&[][..], Vec::as_slice) {
                        let d: [f64; 3] = std::array::from_fn(|k| xyz[other][k] - xyz[row][k]);
                        let distance = (d[0] * d[0] + d[1] * d[1] + d[2] * d[2]).sqrt();
                        if distance <= chord && other != row {
                            found.push((distance, other));
                        }
                    }
                }
            }
        }
        found.sort_by(|a, b| a.0.total_cmp(&b.0)); // (stable: ties stay in the order of the boxes)
        let free = found.iter().filter(|(_, other)| taken.binary_search(&(row as u64 * size + *other as u64)).is_err());
        for &(_, other) in free.take(SEA_HOPS_PER_CELL) {
            pairs.push((row as u32, other as u32));
            pairs.push((other as u32, row as u32));
        }
    }
    pairs.sort_unstable();
    pairs.dedup();
    pairs
}

/// What slow land change and hazards have made of the land (legacy/python/histsim/sim/world.py, `changed`). Ratios multiply a row's
/// dry land and what it feeds.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Shape {
    /// rows whose ice differs from the bundle's
    pub ice: Vec<usize>,
    pub delta: Vec<(usize, f64)>,
    pub coast: Vec<(usize, f64)>,
    /// (row, new downstream row)
    pub river: Vec<(usize, usize)>,
    /// (row, bundle sea cell a delta has filled)
    pub built: Vec<(usize, usize)>,
    /// the sea level against the bundle's
    pub sea_m: f64,
}

impl Shape {
    /// In a settled order, or None where it holds nothing.
    fn sorted(&self) -> Option<Shape> {
        let mut s = self.clone();
        s.ice.sort_unstable();
        s.delta.sort_by(|a, b| a.0.cmp(&b.0).then(a.1.total_cmp(&b.1)));
        s.coast.sort_by(|a, b| a.0.cmp(&b.0).then(a.1.total_cmp(&b.1)));
        s.river.sort_unstable();
        s.built.sort_unstable();
        let empty = s.ice.is_empty() && s.delta.is_empty() && s.coast.is_empty() && s.river.is_empty()
            && s.built.is_empty() && s.sea_m == 0.0;
        (!empty).then_some(s)
    }
}

/// The standard normal distribution function (Abramowitz and Stegun 7.1.26, to 1.5e-7).
fn phi(x: f64) -> f64 {
    let z = x.abs() / 2.0f64.sqrt();
    let t = 1.0 / (1.0 + 0.3275911 * z);
    let series = ((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592;
    let erf = 1.0 - series * t * exp(-z * z);
    let sign = if x > 0.0 { 1.0 } else if x < 0.0 { -1.0 } else { 0.0 };
    0.5 * (1.0 + sign * erf)
}

impl World {
    /// The share of a row's dry land left dry with the sea `level` m above the bundle's (above 1: shelf bared by a
    /// lower sea). Of the base world.
    pub fn sea_dry(&self, level: f64, row: usize) -> f64 {
        if level == 0.0 {
            return 1.0;
        }
        if level < 0.0 {
            let bare = (-level / self.shelf_depth[row].max(1.0)).clamp(0.0, 1.0);
            return 1.0 + SEA_GAIN_MAX * self.sea_share[row] * bare;
        }
        let sd = (0.5 * self.relief_m[row]).max(SEA_SPREAD_M);
        let e = self.elevation_m[row];
        let above0 = 1.0 - phi((0.0 - e) / sd);
        let above = 1.0 - phi((level - e) / sd);
        (above / above0.max(1e-6)).clamp(0.0, 1.0)
    }

    /// (rows lost to the sea, dry share per row): coasts worn away, and the sea level's drowning, ring by ring inland.
    fn sea(&self, shape: &Shape, sunk: &[bool]) -> (Vec<bool>, Vec<f64>) {
        let size = self.size;
        let mut lost = vec![false; size];
        for &(row, ratio) in &shape.coast {
            if ratio <= DROWN_AT {
                lost[row] = true;
            }
        }
        let mut dry = vec![1.0; size];
        let level = shape.sea_m;
        if level == 0.0 {
            return (lost, dry);
        }
        let mut gone: Vec<bool> = (0..size).map(|l| sunk[l] || lost[l]).collect();
        if level < 0.0 {
            for l in 0..size {
                if self.coast[l] && !gone[l] {
                    dry[l] = self.sea_dry(level, l);
                }
            }
            return (lost, dry);
        }
        let mut worn = vec![1.0; size]; // (a worn coast drowns sooner)
        for &(row, ratio) in &shape.coast {
            worn[row] = ratio;
        }
        let mut done = vec![false; size];
        let mut front = self.coast.clone();
        for e in self.edges.iter().filter(|e| !e.sea) {
            if gone[e.dst as usize] {
                front[e.src as usize] = true;
            }
        }
        for _ in 0..SEA_RINGS {
            let rows: Vec<usize> = (0..size).filter(|&l| front[l] && !gone[l] && !done[l]).collect();
            if rows.is_empty() {
                break;
            }
            let mut new = vec![false; size];
            let mut any = false;
            for l in rows {
                dry[l] = self.sea_dry(level, l);
                done[l] = true;
                if dry[l] * worn[l] < DROWN_AT {
                    new[l] = true;
                    lost[l] = true;
                    gone[l] = true;
                    any = true;
                }
            }
            if !any {
                break;
            }
            front = vec![false; size];
            for e in self.edges.iter().filter(|e| !e.sea) {
                if new[e.dst as usize] {
                    front[e.src as usize] = true;
                }
            }
        }
        (lost, dry)
    }

    /// The world with land changed: `drowned` rows lie under the sea (no edges, no harvest, not coast), `raised` pairs
    /// of rows are joined by new land, and `shape` is the slow change. Call it on the world as the bundle has it,
    /// which it never alters.
    pub fn changed(&self, bundle: &Bundle, drowned: &[usize], raised: &[(usize, usize)], shape: Option<&Shape>) -> World {
        let size = self.size;
        let mut sunk = vec![false; size];
        for &l in drowned {
            sunk[l] = true;
        }
        let shape = shape.and_then(Shape::sorted);
        let mut dry = Vec::new();
        if let Some(shape) = &shape {
            let (lost, share) = self.sea(shape, &sunk);
            dry = share;
            for l in 0..size {
                sunk[l] |= lost[l];
            }
        }
        let mut pairs: Vec<(usize, usize)> = raised
            .iter()
            .filter(|&&(a, b)| a != b && !sunk[a] && !sunk[b])
            .map(|&(a, b)| (a.min(b), a.max(b)))
            .collect();
        pairs.sort_unstable();
        pairs.dedup();
        let mut w = self.clone();
        if !sunk.contains(&true) && pairs.is_empty() && shape.is_none() {
            return w;
        }
        w.drowned = sunk;
        w.raised = pairs;
        let (mut iced_or_freed, mut rerivered) = (Vec::new(), Vec::new());
        if let Some(shape) = &shape {
            if !shape.ice.is_empty() {
                for &l in &shape.ice {
                    w.ice[l] = !self.ice[l];
                }
                for l in 0..size {
                    if w.ice[l] != self.ice[l] {
                        iced_or_freed.push(l);
                    }
                    for mask in 0..16 {
                        let i = mask * size + l;
                        if w.ice[l] && !self.ice[l] {
                            w.capacity[i] = 0.0;
                        } else if !w.ice[l] && self.ice[l] {
                            w.capacity[i] = self.capacity_open[i].max(THAW_FLOOR);
                        }
                    }
                    w.river_q[l] = if w.ice[l] { 0.0 } else { self.river_q_open[l] };
                    w.wild_food[l] = if w.ice[l] { 0.0 } else { self.wild_food[l] };
                    w.fish_food[l] = if w.ice[l] { 0.0 } else { self.fish_food[l] };
                    if self.ice[l] && !w.ice[l] {
                        w.wild_food[l] = w.wild_food[l].max(0.02); // (thawed ground feeds gatherers a little)
                    }
                }
            }
            if !shape.river.is_empty() {
                rerivered = w.redirect(self, &shape.river);
            }
            if !shape.delta.is_empty() || !shape.coast.is_empty() || shape.sea_m != 0.0 {
                let mut area = self.area_km2.clone();
                for &(row, ratio) in shape.delta.iter().chain(&shape.coast) {
                    area[row] = self.area_km2[row] * ratio;
                    for mask in 0..16 {
                        w.capacity[mask * size + row] *= ratio;
                    }
                }
                if shape.sea_m != 0.0 {
                    for l in (0..size).filter(|&l| dry[l] != 1.0) {
                        area[l] *= dry[l];
                        for mask in 0..16 {
                            w.capacity[mask * size + l] *= dry[l];
                        }
                    }
                }
                w.area_km2 = area.into_iter().map(|a| a.max(1e-3)).collect();
            }
        }
        for l in 0..size {
            if w.drowned[l] {
                for mask in 0..16 {
                    w.capacity[mask * size + l] = 0.0;
                }
                w.river_q[l] = 0.0;
            }
        }
        w.rebuild_edges(self);
        w.travel_again(&iced_or_freed, false);
        w.travel_again(&rerivered, true);
        w.risen_cells = w.cells_between(bundle);
        if let Some(shape) = &shape {
            if !shape.built.is_empty() {
                w.risen_cells.extend(shape.built.iter().map(|&(_, cell)| cell));
                w.risen_cells.sort_unstable();
                w.risen_cells.dedup();
            }
        }
        w
    }

    /// Rivers moved: each listed row flows into a new row; the flow it carries leaves its old course below it and
    /// joins the new one. Returns the rows touched.
    fn redirect(&mut self, base: &World, river: &[(usize, usize)]) -> Vec<usize> {
        let mut down = base.down.clone();
        let mut q = base.river_q_open.clone();
        let mut touched = BTreeSet::new();
        for &(row, new) in river {
            let flow = q[row];
            for (sign, start) in [(-1.0, down[row]), (1.0, new as i64)] {
                let (mut r, mut steps) = (start, 0);
                while r >= 0 && steps < self.size {
                    let at = r as usize;
                    q[at] = (q[at] + sign * flow).max(0.0);
                    touched.insert(at);
                    r = if at != row { down[at] } else { -1 };
                    steps += 1;
                }
            }
            down[row] = new as i64;
            touched.insert(row);
        }
        for v in &mut q {
            if *v < 1.0 {
                *v = 0.0;
            }
        }
        let mut end = base.river_end.clone();
        for &(_, new) in river {
            if down[new] < 0 && q[new] > 0.0 {
                end[new] = if base.coast[new] { 1 } else { 2 };
            }
        }
        self.river_q = (0..self.size).map(|l| if self.ice[l] { 0.0 } else { q[l] }).collect();
        self.river_q_open = q;
        self.down = down;
        self.river_end = end;
        touched.into_iter().collect()
    }

    /// The journey cost of land edges at rows where the ice came or went, or (`rivers`) where a river changed, which
    /// settles anew whether barges ply them.
    fn travel_again(&mut self, rows: &[usize], rivers: bool) {
        if rows.is_empty() {
            return;
        }
        let mut moved = vec![false; self.size];
        for &l in rows {
            moved[l] = true;
        }
        for i in 0..self.edges.len() {
            let e = self.edges[i];
            let (a, b) = (e.src as usize, e.dst as usize);
            if !(moved[a] || moved[b]) || e.sea || (!rivers && e.nav) {
                continue;
            }
            let river = (self.down[a] == b as i64 || self.down[b] == a as i64) && self.river_q[a] > 0.0 && self.river_q[b] > 0.0;
            let steep = (self.slope[a] + self.slope[b]) / 2.0;
            let climb = (self.elevation_m[a] - self.elevation_m[b]).abs();
            let mut factor = 1.0 + steep / 12.0 + climb / 500.0 + if self.ice[a] || self.ice[b] { 2.0 } else { 0.0 };
            if river {
                factor *= 0.5;
            }
            if rivers {
                let nav = river && self.river_q[a].min(self.river_q[b]) >= NAV_Q && steep <= NAV_SLOPE;
                if nav {
                    factor = NAV_FACTOR;
                }
                self.edges[i].nav = nav;
            }
            self.edges[i].travel = e.km * factor;
        }
    }

    /// Edges of the base without those of drowned rows; new short sea hops from rows the sea now reaches; raised pairs
    /// made land.
    fn rebuild_edges(&mut self, base: &World) {
        let size = self.size;
        let sunk = &self.drowned;
        // coast: the bundle's, and land beside drowned land
        let mut near_sunk = vec![false; size];
        for e in base.edges.iter().filter(|e| !e.sea) {
            if sunk[e.dst as usize] && !sunk[e.src as usize] {
                near_sunk[e.src as usize] = true;
            }
        }
        self.coast = (0..size).map(|l| (base.coast[l] || near_sunk[l]) && !sunk[l]).collect();
        let mut edges: Vec<Edge> =
            base.edges.iter().filter(|e| !sunk[e.src as usize] && !sunk[e.dst as usize]).copied().collect();
        if near_sunk.contains(&true) {
            // the shores the sea now reaches get their short crossings
            let taken: Vec<u64> = edges.iter().map(|e| e.src as u64 * size as u64 + e.dst as u64).collect();
            for (src, dst) in sea_hops(&self.xyz, &self.coast, &taken, Some(&near_sunk)) {
                let km = arc_km(self.xyz[src as usize], self.xyz[dst as usize]);
                edges.push(Edge { src, dst, km, travel: km * 2.5, sea: true, nav: false });
            }
        }
        if !self.raised.is_empty() {
            let both: Vec<(usize, usize)> =
                self.raised.iter().copied().chain(self.raised.iter().map(|&(a, b)| (b, a))).collect();
            let joined: BTreeSet<(usize, usize)> = both.iter().copied().collect();
            edges.retain(|e| !joined.contains(&(e.src as usize, e.dst as usize)));
            for (a, b) in both {
                let km = arc_km(self.xyz[a], self.xyz[b]);
                let steep = (self.slope[a] + self.slope[b]) / 2.0;
                let climb = (self.elevation_m[a] - self.elevation_m[b]).abs();
                let factor = 1.0 + steep / 12.0 + climb / 500.0 + if self.ice[a] || self.ice[b] { 2.0 } else { 0.0 };
                edges.push(Edge { src: a as u32, dst: b as u32, km, travel: km * factor, sea: false, nav: false });
            }
        }
        edges.sort_by_key(|e| (e.src, e.dst)); // (stable: of two, the first stays)
        edges.dedup_by_key(|e| (e.src, e.dst));
        self.edge_start = starts(size, &edges);
        self.edges = edges;
    }

    /// The bundle's ocean cells on the way between the rows of each raised pair (nearest the great circle).
    fn cells_between(&self, bundle: &Bundle) -> Vec<usize> {
        if self.raised.is_empty() {
            return Vec::new();
        }
        let terrain = bundle.u8s("terrain");
        let all = bundle.f32s("xyz");
        let xyz = |c: usize| -> [f64; 3] { std::array::from_fn(|k| all[c * 3 + k] as f64) };
        let dot = |a: [f64; 3], b: [f64; 3]| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
        let far = cos(2.0 * SEA_HOP_MAX_KM / EARTH_KM);
        let mut found = BTreeSet::new();
        for &(a, b) in &self.raised {
            let points = self.great_circle(a, b, 15.0);
            let middle = points[points.len() / 2];
            let near: Vec<usize> =
                (0..bundle.cells).filter(|&c| terrain[c] == 0 && dot(xyz(c), middle) >= far).collect();
            for p in points {
                let mut best = (f64::NEG_INFINITY, None);
                for &c in &near {
                    let d = dot(p, xyz(c));
                    if d > best.0 {
                        best = (d, Some(c));
                    }
                }
                // (the ends lie on land)
                if best.0 > dot(p, self.xyz[a]).max(dot(p, self.xyz[b])) {
                    found.extend(best.1);
                }
            }
        }
        found.into_iter().collect()
    }

    /// Points of the unit sphere every ~step_km along the great circle from row a to row b, ends included.
    pub fn great_circle(&self, a: usize, b: usize, step_km: f64) -> Vec<[f64; 3]> {
        let (p, q) = (self.xyz[a], self.xyz[b]);
        let theta = acos((p[0] * q[0] + p[1] * q[1] + p[2] * q[2]).clamp(-1.0, 1.0));
        if !(step_km > 0.0) || sin(theta).abs() < 1e-9 && theta > 1.0 {
            // no step to take, or straight across the globe (no one way is the shortest): just the two ends
            return vec![p, q];
        }
        let n = ((EARTH_KM * theta / step_km).ceil() as usize).max(1) + 1;
        (0..n)
            .map(|i| {
                if theta < 1e-9 {
                    return p;
                }
                let t = i as f64 / (n - 1) as f64;
                let (wa, wb) = (sin((1.0 - t) * theta) / sin(theta), sin(t * theta) / sin(theta));
                let v: [f64; 3] = std::array::from_fn(|k| wa * p[k] + wb * q[k]);
                let long = (v[0] * v[0] + v[1] * v[1] + v[2] * v[2]).sqrt();
                v.map(|x| x / long)
            })
            .collect()
    }
}

fn starts(size: usize, edges: &[Edge]) -> Vec<usize> {
    let mut start = vec![0usize; size + 1];
    for e in edges {
        start[e.src as usize + 1] += 1;
    }
    for r in 0..size {
        start[r + 1] += start[r];
    }
    start
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Edge { src, dst, km, travel, sea, nav });
crate::snap_struct!(ClimateStates { temp, rain, dt });
crate::snap_struct!(World { size, cells, lat, lon, xyz, area_km2, cell_km2, temp_year, temp_cold, temp_warm, rain_year, rain_driest, elevation_m, relief_m, slope, rock, coast, ice, drowned, raised, risen_cells, river_q, river_q_open, soil, flood, canal, wetland, pasture, volcano, capacity, capacity_open, rock_age_myr, cover_km, exhum_km, wild_food, fish_food, wild_from_bundle, river_end, states, shelf_depth, sea_share, down, edges, edge_start });
crate::snap_struct!(Shape { ice, delta, coast, river, built, sea_m });
