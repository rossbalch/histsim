//! The shortest way by sea between two coastal rows, through the bundle's ocean cells (World.sea_path in Python).
//! For drawing only: the simulation never asks. One graph is built per view and reused for every lane in it.

use std::cell::RefCell;
use std::cmp::Reverse;
use std::collections::{BinaryHeap, HashMap};
use std::rc::Rc;

use crate::bundle::Bundle;
use crate::frames::Ground;

use crate::maths::EARTH_KM;
const OCEAN_KM: f64 = 2500.0;

pub struct SeaGraph<'a> {
    offsets: &'a [i32],
    index: &'a [i32],
    xyz: &'a [f32],
    ocean: Vec<bool>,
    /// (land row, ocean cell beside it, km)
    shore: Vec<(usize, usize, f64)>,
    /// the reach of each harbour already worked out: (km to every cell, the cell before it), by row
    reached: RefCell<HashMap<usize, Rc<(Vec<f64>, Vec<usize>)>>>,
}

impl<'a> SeaGraph<'a> {
    /// The sea as the frame's land lay: `ground` is the picture of the land the frame was taken with.
    pub fn new(bundle: &'a Bundle, ground: &Ground) -> SeaGraph<'a> {
        let offsets = bundle.i32s("neighbor_offsets");
        let index = bundle.i32s("neighbor_index");
        let xyz = bundle.f32s("xyz");
        let terrain = bundle.u8s("terrain");
        let cells = offsets.len().saturating_sub(1);
        let mut ocean: Vec<bool> = terrain.iter().map(|&t| t == 0).collect();
        let mut dry: Vec<bool> = (0..cells).map(|c| bundle.land_row[c] >= 0).collect();
        for l in (0..ground.cells.len()).filter(|&l| ground.drowned[l]) {
            ocean[ground.cells[l] as usize] = true;
            dry[ground.cells[l] as usize] = false;
        }
        ground.risen_cells.iter().for_each(|&c| ocean[c] = false);
        let mut g = SeaGraph { offsets, index, xyz, ocean, shore: Vec::new(), reached: RefCell::new(HashMap::new()) };
        for c in (0..cells).filter(|&c| dry[c]) {
            for e in offsets[c] as usize..offsets[c + 1] as usize {
                let n = index[e] as usize;
                if g.ocean[n] {
                    let km = g.km(c, n);
                    g.shore.push((bundle.land_row[c] as usize, n, km));
                }
            }
        }
        g
    }

    fn at(&self, c: usize) -> [f64; 3] {
        [self.xyz[c * 3] as f64, self.xyz[c * 3 + 1] as f64, self.xyz[c * 3 + 2] as f64]
    }

    fn km(&self, a: usize, b: usize) -> f64 {
        let (p, q) = (self.at(a), self.at(b));
        EARTH_KM * (p[0] * q[0] + p[1] * q[1] + p[2] * q[2]).clamp(-1.0, 1.0).acos()
    }

    /// (lat, lon) in degrees of a bundle cell.
    pub fn lat_lon(&self, c: usize) -> (f64, f64) {
        let p = self.at(c);
        (p[2].clamp(-1.0, 1.0).asin().to_degrees(), p[1].atan2(p[0]).to_degrees())
    }

    /// The ocean cells, from row `ra`'s coast to row `rb`'s, along the shortest way by sea within OCEAN_KM; empty if none.
    pub fn path(&self, ra: usize, rb: usize) -> Vec<usize> {
        let reach = self.reach_from(ra);
        let (dist, prev) = (&reach.0, &reach.1);
        let mut best: Option<(f64, usize)> = None;
        for &(r, c, km) in &self.shore {
            let reach = dist[c] + km;
            if r == rb && reach.is_finite() && best.map_or(true, |(b, _)| reach < b) {
                best = Some((reach, c));
            }
        }
        let Some((_, mut cell)) = best else { return Vec::new() };
        let mut path = vec![cell];
        while prev[cell] != usize::MAX {
            cell = prev[cell];
            path.push(cell);
        }
        path.reverse();
        path
    }

    /// The shortest ways by sea from row `ra`'s coast to every ocean cell within OCEAN_KM (worked out once per harbour).
    fn reach_from(&self, ra: usize) -> Rc<(Vec<f64>, Vec<usize>)> {
        if let Some(done) = self.reached.borrow().get(&ra) {
            return done.clone();
        }
        let cells = self.offsets.len().saturating_sub(1);
        let mut dist = vec![f64::INFINITY; cells];
        let mut prev = vec![usize::MAX; cells];
        let mut any = false;
        for &(r, c, km) in &self.shore {
            if r == ra && km < dist[c] {
                dist[c] = km;
                any = true;
            }
        }
        if !any {
            let none = Rc::new((dist, prev));
            self.reached.borrow_mut().insert(ra, none.clone());
            return none;
        }
        let key = |d: f64| d.to_bits();
        let mut queue: BinaryHeap<Reverse<(u64, usize)>> =
            (0..cells).filter(|&c| dist[c].is_finite()).map(|c| Reverse((key(dist[c]), c))).collect();
        while let Some(Reverse((d, c))) = queue.pop() {
            if d > key(dist[c]) {
                continue;
            }
            for e in self.offsets[c] as usize..self.offsets[c + 1] as usize {
                let n = self.index[e] as usize;
                if !(self.ocean[c] && self.ocean[n]) {
                    continue;
                }
                let cand = dist[c] + self.km(c, n);
                if cand < dist[n] && cand <= OCEAN_KM {
                    dist[n] = cand;
                    prev[n] = c;
                    queue.push(Reverse((key(cand), n)));
                }
            }
        }
        let done = Rc::new((dist, prev));
        self.reached.borrow_mut().insert(ra, done.clone());
        done
    }
}
