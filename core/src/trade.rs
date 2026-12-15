//! Routes between settlements, how much passes along them, and the contacts they make between speech communities
//! (legacy/python/histsim/sim/trade.py, where the rules are told). What mining, the economy and ships add is handed in.

use std::cmp::Reverse;
use std::collections::{BTreeMap, BinaryHeap, HashMap, HashSet};

use crate::bundle::Bundle;
use crate::maths::{acos, exp, log};
use crate::settlements::Settlements;
use crate::world::World;

pub const EVERY: i64 = 10;
const REACH: f64 = 250.0;
const HEAD_KM: f64 = 50.0;
const HEAD_FROM: f64 = 1500.0;
const HEAD_MAX: f64 = 300.0;
const COAST_FACTOR: f64 = 0.75;
const FLOW_SIZE: f64 = 20000.0;
const FLOW_KM: f64 = 300.0;
const MINED: f64 = 2.0;
const MINOR_SPECIES: f64 = 0.3;
const TUNNEL: f64 = 0.3;
const COMPLEMENT: f64 = 3.0; // (economy.py)
const LANE_COST: f64 = 0.2;
const LANE_PORT: f64 = 2000.0;
const LANE_ROUTES: u32 = 3;
const LANE_MIN_KM: f64 = 300.0;
const SHIP_KM: f64 = 900.0;
const OCEAN_KM: f64 = 2500.0;
const NOWHERE: u32 = u32::MAX;

fn resource_weight(name: &str) -> f64 {
    match name {
        "Iron" | "Copper" | "Tin" | "Salt" => 1.0,
        "Gold" | "Silver" => 0.7,
        "Lead and zinc" => 0.5,
        "Wood" | "Diamonds" => 0.3,
        "Peat" => 0.2,
        _ => 0.1,
    }
}

/// What the other systems add to a rebuild. Everything is optional.
#[derive(Default)]
pub struct Aid<'a> {
    /// by place: what the roads and carts it knows take off a journey over land, and what its ships take off one by sea
    pub mobility: Option<&'a [f64]>,
    pub sea: Option<&'a [f64]>,
    /// what each place makes, (place, good), and the worth of each good
    pub makes: Option<(&'a [f64], &'a [f64])>,
    /// edges that run through halls beneath a mountain
    pub tunnels: Option<&'a [bool]>,
    /// by row: how worked its deposits are
    pub mined: Option<&'a [f64]>,
    /// edges somebody near can cross (None: all)
    pub open: Option<&'a [bool]>,
    /// by row: the stage of ships its people have (None: no seafaring)
    pub ships: Option<&'a [i32]>,
}

#[derive(Debug, Clone, Default)]
pub struct Route {
    /// settlement ids, a < b
    pub a: usize,
    pub b: usize,
    pub flow: f64,
    pub cost: f64,
    pub sea: bool,
    /// sizes and main species at the ends when the flow was worked out
    pub size_a: f64,
    pub size_b: f64,
    pub species_a: usize,
    pub species_b: usize,
    pub row_a: usize,
    pub row_b: usize,
    /// stage of ships an open-sea lane needs (2, 3); 0 for others
    pub lane: i8,
    /// rows from a to b
    pub path: Vec<u32>,
}

/// The shortest ways by sea through the bundle's ocean cells.
struct SeaWays {
    start: Vec<usize>,
    dst: Vec<usize>,
    km: Vec<f64>,
    /// (land row, ocean cell, km) for each shore
    shore: Vec<(usize, usize, f64)>,
    shore_of: Vec<Vec<(usize, f64)>>,
    found: HashMap<usize, Vec<(usize, f64)>>,
}

impl SeaWays {
    fn new(bundle: &Bundle, w: &World) -> SeaWays {
        let cells = bundle.cells;
        let offsets = bundle.i32s("neighbor_offsets");
        let index = bundle.i32s("neighbor_index");
        let mut ocean: Vec<bool> = bundle.u8s("terrain").iter().map(|&t| t == 0).collect();
        for (l, &c) in w.cells.iter().enumerate() {
            if w.drowned[l] {
                ocean[c as usize] = true;
            }
        }
        for &c in &w.risen_cells {
            ocean[c] = false;
        }
        let all = bundle.f32s("xyz");
        let km = |a: usize, b: usize| {
            let at = |c: usize, k: usize| all[c * 3 + k] as f64;
            let dot = (at(a, 0) * at(b, 0) + at(a, 2) * at(b, 2)) + at(a, 1) * at(b, 1);
            6371.0 * acos(dot.clamp(-1.0, 1.0))
        };
        let land_row = &bundle.land_row;
        let mut ways = SeaWays {
            start: Vec::with_capacity(cells + 1),
            dst: Vec::new(),
            km: Vec::new(),
            shore: Vec::new(),
            shore_of: vec![Vec::new(); w.size],
            found: HashMap::new(),
        };
        ways.start.push(0);
        for c in 0..cells {
            let row = land_row[c];
            let dry = row >= 0 && !w.drowned[row as usize];
            for &n in &index[offsets[c] as usize..offsets[c + 1] as usize] {
                let n = n as usize;
                if ocean[c] && ocean[n] {
                    ways.dst.push(n);
                    ways.km.push(km(c, n));
                }
                if dry && ocean[n] {
                    let d = km(c, n);
                    ways.shore.push((row as usize, n, d));
                    ways.shore_of[row as usize].push((n, d));
                }
            }
            ways.start.push(ways.dst.len());
        }
        ways
    }

    /// Coastal rows a ship from `row` reaches within OCEAN_KM, rows ascending, and how far.
    fn reach(&mut self, rows: usize, row: usize) -> &[(usize, f64)] {
        if !self.found.contains_key(&row) {
            let mut dist = vec![f64::INFINITY; self.start.len() - 1];
            let mut queue = BinaryHeap::new();
            for &(cell, km) in &self.shore_of[row] {
                if km < dist[cell] {
                    dist[cell] = km;
                    queue.push(Reverse((km.to_bits(), cell)));
                }
            }
            while let Some(Reverse((bits, cell))) = queue.pop() {
                let d = f64::from_bits(bits);
                if d > dist[cell] {
                    continue;
                }
                for e in self.start[cell]..self.start[cell + 1] {
                    let (n, far) = (self.dst[e], d + self.km[e]);
                    if far < dist[n] && far <= OCEAN_KM {
                        dist[n] = far;
                        queue.push(Reverse((far.to_bits(), n)));
                    }
                }
            }
            let mut best = vec![f64::INFINITY; rows];
            if !self.shore_of[row].is_empty() {
                for &(land, cell, km) in &self.shore {
                    let far = dist[cell] + km;
                    if far <= OCEAN_KM && land != row && far < best[land] {
                        best[land] = far;
                    }
                }
            }
            let reached = (0..rows).filter(|&l| best[l].is_finite()).map(|l| (l, best[l])).collect();
            self.found.insert(row, reached);
        }
        &self.found[&row]
    }
}

pub struct Trade {
    rows: usize,
    /// by edge: easy km, cheaper along coasts
    cost: Vec<f64>,
    /// (rows, deposit kinds): the richness of each, weighted by what it is worth
    resource: Vec<f64>,
    kinds: usize,
    pub routes: Vec<Route>,
    /// settlement whose hinterland each row is, at the rebuild
    pub territory: Vec<Option<usize>>,
    /// places at the rebuild and the people of their hinterlands
    pub market: Vec<(usize, f64)>,
    pub year: i64,
    ways: Option<SeaWays>,
}

impl Trade {
    pub fn new(bundle: &Bundle, w: &World) -> Trade {
        let rows = w.size;
        let (mut resource, mut kinds) = (Vec::new(), 0);
        if bundle.has("resource") {
            let legend = bundle.manifest["legends"]["resource"].as_array().cloned().unwrap_or_default();
            kinds = bundle.shape("resource")[0];
            let all = bundle.f32s("resource");
            let weight: Vec<f64> =
                (0..kinds).map(|k| resource_weight(legend.get(k).and_then(|v| v.as_str()).unwrap_or(""))).collect();
            for &c in &w.cells {
                for k in 0..kinds {
                    resource.push((all[k * bundle.cells + c as usize] as f64).clamp(0.0, 1.0) * weight[k]);
                }
            }
        }
        let mut trade = Trade {
            rows,
            cost: Vec::new(),
            resource,
            kinds,
            routes: Vec::new(),
            territory: vec![None; rows],
            market: Vec::new(),
            year: 0,
            ways: None,
        };
        trade.reland(w);
        trade
    }

    /// Journeys over `w` from now on (see `prune`).
    pub fn reland(&mut self, w: &World) {
        self.cost = w
            .edges
            .iter()
            .map(|e| {
                let both = !e.sea && w.coast[e.src as usize] && w.coast[e.dst as usize];
                e.travel * if both { COAST_FACTOR } else { 1.0 }
            })
            .collect();
        self.ways = None;
    }

    /// After the land changed: routes over drowned land or a lost crossing are dropped at once.
    pub fn prune(&mut self, w: &World, towns: &mut Settlements) {
        self.routes.retain(|r| {
            let wet = r.path.iter().any(|&p| w.drowned[p as usize]);
            let gone = r.lane == 0
                && r.path.windows(2).any(|s| !w.edges_from(s[0] as usize).iter().any(|e| e.dst == s[1]));
            let dead = !towns.towns[r.a].living() || !towns.towns[r.b].living();
            !(wet || gone || dead)
        });
        for (l, held) in self.territory.iter_mut().enumerate() {
            if held.is_some_and(|i| w.drowned[l] || !towns.towns[i].living()) {
                *held = None;
            }
        }
        self.hand_over(towns);
    }

    /// A year: the network is rebuilt every EVERY years; between, routes to abandoned places are dropped.
    pub fn step(&mut self, bundle: &Bundle, w: &World, year: i64, towns: &mut Settlements, pop: &[f64], aid: &Aid) {
        self.year = year;
        if year % EVERY == 0 {
            self.rebuild(bundle, w, towns, pop, aid);
        } else if !self.routes.is_empty() {
            let before = self.routes.len();
            self.routes.retain(|r| towns.towns[r.a].living() && towns.towns[r.b].living());
            if self.routes.len() < before {
                for held in &mut self.territory {
                    if held.is_some_and(|i| !towns.towns[i].living()) {
                        *held = None;
                    }
                }
                self.hand_over(towns);
            }
        }
    }

    fn hand_over(&self, towns: &mut Settlements) {
        let n = towns.towns.len();
        let (mut as_a, mut as_b, mut market) = (vec![0.0; n], vec![0.0; n], vec![0.0; n]);
        for r in &self.routes {
            as_a[r.a] += r.flow;
            as_b[r.b] += r.flow;
        }
        for &(i, people) in &self.market {
            if i < n {
                market[i] = people;
            }
        }
        for (i, t) in towns.towns.iter_mut().enumerate() {
            let living = t.living();
            t.trade = if living { as_a[i] + as_b[i] } else { 0.0 };
            t.market = if living { market[i] } else { 0.0 };
        }
    }

    fn rebuild(&mut self, bundle: &Bundle, w: &World, towns: &mut Settlements, pop: &[f64], aid: &Aid) {
        let rows = self.rows;
        let before = std::mem::replace(&mut self.territory, vec![None; rows]);
        let ids: Vec<usize> = (0..towns.towns.len()).filter(|&i| towns.towns[i].living()).collect();
        let n = ids.len();
        self.routes.clear();
        self.market.clear();
        if n == 0 {
            self.hand_over(towns);
            return;
        }
        let at: Vec<usize> = ids.iter().map(|&i| towns.towns[i].row).collect();
        let sizes: Vec<f64> = ids.iter().map(|&i| towns.towns[i].size).collect();
        let head: Vec<f64> = sizes
            .iter()
            .map(|&s| (HEAD_KM * (log((s / HEAD_FROM).max(1.0)) / std::f64::consts::LN_2)).min(HEAD_MAX))
            .collect();

        let mut cost = self.cost.clone();
        // the roads and ships of the places that held the land
        if (aid.mobility.is_some() || aid.sea.is_some()) && before.iter().any(Option::is_some) {
            let effect = |of: Option<&[f64]>, row: usize| {
                before[row].and_then(|i| of.and_then(|v| v.get(i).copied())).unwrap_or(0.0)
            };
            for (c, e) in cost.iter_mut().zip(&w.edges) {
                let of = if e.sea { aid.sea } else { aid.mobility };
                *c *= 1.0 - 0.5 * (effect(of, e.src as usize) + effect(of, e.dst as usize));
            }
        }
        for (k, c) in cost.iter_mut().enumerate() {
            if aid.tunnels.is_some_and(|t| t[k]) {
                *c *= TUNNEL;
            }
            if aid.open.is_some_and(|o| !o[k]) {
                *c = f64::INFINITY; // sea hops nobody near can cross are closed
            }
        }

        // hinterlands: a multi-source search, relaxing only the rows that improved last round
        let mut dist = vec![f64::INFINITY; rows];
        let mut owner = vec![NOWHERE; rows];
        let mut pred = vec![NOWHERE; rows];
        let mut source = vec![false; rows];
        for (k, &r) in at.iter().enumerate() {
            (dist[r], owner[r], pred[r], source[r]) = (-head[k], k as u32, r as u32, true);
        }
        let mut front = at.clone();
        front.sort_unstable();
        let mut best = vec![(f64::INFINITY, 0usize, 0u32); rows]; // (cost, edge, from) of this round
        while !front.is_empty() {
            let mut reached = Vec::new();
            for &s in &front {
                for (e, edge) in (w.edge_start[s]..).zip(w.edges_from(s)) {
                    let d = edge.dst as usize;
                    let cand = dist[s] + cost[e];
                    if !(cand < dist[d] && cand <= REACH) || source[d] {
                        continue;
                    }
                    if best[d].0 == f64::INFINITY {
                        reached.push(d);
                    }
                    if (cand, e) < (best[d].0, best[d].1) {
                        best[d] = (cand, e, s as u32);
                    }
                }
            }
            reached.sort_unstable();
            // (the owners of a round's sources are taken as they stood before it)
            let updates: Vec<(usize, f64, u32, u32)> = reached
                .iter()
                .map(|&d| (d, best[d].0, owner[best[d].2 as usize], best[d].2))
                .collect();
            for (d, c, o, p) in updates {
                (dist[d], owner[d], pred[d]) = (c, o, p);
                best[d] = (f64::INFINITY, 0, 0);
            }
            front = reached;
        }
        let mut people = vec![0.0; rows];
        for part in pop.chunks(rows) {
            for (t, p) in people.iter_mut().zip(part) {
                *t += p;
            }
        }
        let mut market = vec![0.0; n];
        for l in 0..rows {
            if owner[l] != NOWHERE {
                self.territory[l] = Some(ids[owner[l] as usize]);
                market[owner[l] as usize] += people[l];
            }
        }
        self.market = ids.iter().copied().zip(market).collect();

        // routes: through the cheapest edge where two hinterlands touch
        let mut touch: BTreeMap<(u32, u32), (f64, usize)> = BTreeMap::new();
        for (e, edge) in w.edges.iter().enumerate() {
            let (u, v) = (edge.src as usize, edge.dst as usize);
            let (a, b) = (owner[u], owner[v]);
            if a == NOWHERE || b == NOWHERE || a >= b {
                continue;
            }
            let real = dist[u] + head[a as usize] + cost[e] + dist[v] + head[b as usize];
            let kept = touch.entry((a, b)).or_insert((real, e));
            if real < kept.0 {
                *kept = (real, e);
            }
        }
        if touch.is_empty() && aid.ships.is_none() {
            self.hand_over(towns);
            return;
        }
        let back = |mut row: usize| {
            let mut out = vec![row as u32];
            while pred[row] as usize != row {
                row = pred[row] as usize;
                out.push(row as u32);
            }
            out
        };
        for (&(a, b), &(real, e)) in &touch {
            let (a, b) = (a as usize, b as usize);
            let mut path = back(w.edges[e].src as usize);
            path.reverse();
            path.extend(back(w.edges[e].dst as usize));
            let sea = path.windows(2).any(|s| {
                w.edges_from(s[0] as usize).iter().any(|e| e.dst == s[1] && e.sea)
            });
            self.routes.push(Route {
                a: ids[a],
                b: ids[b],
                flow: 0.0,
                cost: real,
                sea,
                size_a: sizes[a],
                size_b: sizes[b],
                species_a: towns.towns[ids[a]].species,
                species_b: towns.towns[ids[b]].species,
                row_a: at[a],
                row_b: at[b],
                lane: 0,
                path,
            });
        }

        // the richest deposit of each kind in each hinterland
        let kinds = self.kinds;
        let mut goods = vec![0.0f64; n * kinds];
        for l in 0..rows {
            if owner[l] == NOWHERE {
                continue;
            }
            let more = aid.mined.map_or(1.0, |m| 1.0 + MINED * m[l]);
            let o = owner[l] as usize;
            for k in 0..kinds {
                goods[o * kinds + k] = goods[o * kinds + k].max(self.resource[l * kinds + k] * more);
            }
        }
        let position: HashMap<usize, usize> = ids.iter().enumerate().map(|(k, &i)| (i, k)).collect();
        let flow = |a: usize, b: usize, cost: f64| -> f64 {
            let (ra, rb) = (at[a], at[b]);
            let dt = (w.temp_year[ra] - w.temp_year[rb]).abs() / 15.0;
            let dr = log(w.rain_year[ra].max(1.0) / w.rain_year[rb].max(1.0)).abs() / 1.5;
            let climate = (0.5 * dt.min(1.0) + 0.5 * dr.min(1.0)).clamp(0.0, 1.0);
            let mut unlike = if kinds > 0 {
                let sum: f64 = (0..kinds).map(|k| (goods[a * kinds + k] - goods[b * kinds + k]).abs()).sum();
                (sum / 1.5).clamp(0.0, 1.0)
            } else {
                0.0
            };
            if let Some((makes, worth)) = aid.makes {
                // what the two make (all goods, by worth) as well as what lies there
                let (g, x, y) = (worth.len(), ids[a], ids[b]);
                let mut differ = 0.0;
                if (x + 1) * g <= makes.len() && (y + 1) * g <= makes.len() {
                    let sum: f64 = (0..g).map(|k| (makes[x * g + k] - makes[y * g + k]).abs() * worth[k]).sum();
                    differ = (COMPLEMENT * (sum / worth.iter().sum::<f64>())).clamp(0.0, 1.0);
                }
                unlike = 0.5 * unlike + 0.5 * differ;
            }
            let diff = 0.5 * climate + 0.5 * unlike;
            let g = (sizes[a] * sizes[b]).sqrt() / FLOW_SIZE * exp(-cost / FLOW_KM) * (1.0 + diff);
            g / (1.0 + g)
        };
        for r in &mut self.routes {
            r.flow = flow(position[&r.a], position[&r.b], r.cost);
        }

        // sea lanes between ports
        if let Some(ships) = aid.ships {
            let able: Vec<bool> = (0..n).map(|k| w.coast[at[k]] && sizes[k] >= LANE_PORT).collect();
            let mut port_at = vec![None; rows];
            for k in (0..n).filter(|&k| able[k]) {
                port_at[at[k]] = Some(k);
            }
            let ways = self.ways.get_or_insert_with(|| SeaWays::new(bundle, w));
            let mut pairs: BTreeMap<(usize, usize), (usize, usize, f64)> = BTreeMap::new();
            for i in (0..n).filter(|&i| able[i] && ships[at[i]] >= 2) {
                let most = if ships[at[i]] >= 3 { OCEAN_KM } else { SHIP_KM };
                for &(row, km) in ways.reach(rows, at[i]) {
                    let Some(j) = port_at[row] else { continue };
                    if j == i || km < LANE_MIN_KM || km > most {
                        continue;
                    }
                    let (a, b) = if ids[i] > ids[j] { (j, i) } else { (i, j) };
                    pairs.entry((ids[a], ids[b])).or_insert((a, b, km));
                }
            }
            let have: HashSet<(usize, usize)> = self.routes.iter().map(|r| (r.a, r.b)).collect();
            let sea_effect = |i: usize| aid.sea.and_then(|v| v.get(i).copied()).unwrap_or(0.0);
            let mut lanes: Vec<(usize, usize, f64, f64, i8)> = pairs
                .into_iter()
                .filter(|(pair, _)| !have.contains(pair))
                .map(|(_, (a, b, km))| {
                    let mut cost = km * LANE_COST;
                    if aid.makes.is_some() || aid.sea.is_some() {
                        cost *= 1.0 - 0.5 * (sea_effect(ids[a]) + sea_effect(ids[b]));
                    }
                    (a, b, cost, flow(a, b, cost), if km <= SHIP_KM { 2 } else { 3 })
                })
                .collect();
            // the best of each port by flow
            lanes.sort_by(|x, y| y.3.total_cmp(&x.3).then((ids[x.0], ids[x.1]).cmp(&(ids[y.0], ids[y.1]))));
            let mut count = vec![0u32; n];
            lanes.retain(|&(a, b, ..)| {
                let keep = count[a] < LANE_ROUTES && count[b] < LANE_ROUTES;
                if keep {
                    count[a] += 1;
                    count[b] += 1;
                }
                keep
            });
            lanes.sort_by_key(|l| (ids[l.0], ids[l.1]));
            for (a, b, cost, flow, need) in lanes {
                self.routes.push(Route {
                    a: ids[a],
                    b: ids[b],
                    flow,
                    cost,
                    sea: true,
                    size_a: sizes[a],
                    size_b: sizes[b],
                    species_a: towns.towns[ids[a]].species,
                    species_b: towns.towns[ids[b]].species,
                    row_a: at[a],
                    row_b: at[b],
                    lane: need,
                    path: vec![at[a] as u32, at[b] as u32],
                });
            }
        }
        self.hand_over(towns);
    }

    /// (from community, to community, strength) along the routes, stronger from the larger place to the smaller;
    /// summed per ordered pair, at most 1, sorted. `comm`: (species, rows), below 0 for none.
    pub fn contacts(&self, comm: &[i32]) -> Vec<(i32, i32, f64)> {
        let species = comm.len() / self.rows;
        let mut all: Vec<(i32, i32, f64)> = Vec::new();
        for s in 0..species {
            for t in 0..species {
                // (all the larger-to-smaller of a pair of species, then all the others: the order they are summed in)
                let mut back = Vec::new();
                for r in &self.routes {
                    let (x, y) = (comm[s * self.rows + r.row_a], comm[t * self.rows + r.row_b]);
                    if x < 0 || y < 0 || x == y {
                        continue;
                    }
                    let wa = if r.species_a == s { 1.0 } else { MINOR_SPECIES };
                    let wb = if r.species_b == t { 1.0 } else { MINOR_SPECIES };
                    let strong = r.flow * wa * wb;
                    let ratio = (r.size_a.min(r.size_b) / r.size_a.max(r.size_b).max(1e-9)).sqrt();
                    let (big, small) = if r.size_a >= r.size_b { (x, y) } else { (y, x) };
                    all.push((big, small, strong));
                    back.push((small, big, strong * ratio));
                }
                all.extend(back);
            }
        }
        all.sort_by_key(|c| (c.0, c.1));
        all.dedup_by(|next, kept| {
            let same = (next.0, next.1) == (kept.0, kept.1);
            if same {
                kept.2 += next.2;
            }
            same
        });
        for c in &mut all {
            c.2 = c.2.min(1.0);
        }
        all
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Route { a, b, flow, cost, sea, size_a, size_b, species_a, species_b, row_a, row_b, lane, path });
crate::snap_struct!(SeaWays { start, dst, km, shore, shore_of, found });
crate::snap_part!(Trade { save: rows, cost, kinds, routes, territory, market, year, ways; part: ; opt: ; land: resource; keep: ; skip: });
