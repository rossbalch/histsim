//! Raids by folk who bow to no ruler on the towns of realms (legacy/python/histsim/sim/raids.py).

use std::collections::BTreeMap;

use crate::peoples::{Conditions, Peoples};
use crate::rng::Draws;
use crate::scenario::Scenario;
use crate::settlements::Town;
use crate::woods::Woods;
use crate::world::World;

const EVERY: i64 = 10;
const BAND: f64 = 500.0;
const RAID_REACH: usize = 2;
const RAIDER_SHARE: f64 = 0.12;
const CUSTOM: f64 = 0.06;
const HUNGER: f64 = 0.12;
const HUNGRY: f64 = 0.05;
const PECKISH: f64 = 0.01;
const WOODS: f64 = 0.10;
const FELLED: f64 = 0.4;
const WOODLAND: f64 = 0.5;
const TOWN_GAP: f64 = 60.0;
const BAND_GAP: f64 = 40.0;
const WALLS: f64 = 0.1;
const DEAD: f64 = 0.03;
const LOSS: f64 = 0.02;
const RAVAGE: f64 = 0.25;
const BURNT: i64 = 4;
pub const UNREST: f64 = 0.05;
const HUNGER_FADES: f64 = 0.9;

/// A raid still to strike or still burning.
#[derive(Debug, Clone)]
pub struct Burning {
    pub year: i64,
    pub rows: Vec<usize>,
    pub species: usize,
    pub dead: f64,
    pub camps: Vec<usize>,
    pub lost: f64,
}

/// A raid made this year, for the annals and the realm it troubles.
#[derive(Debug, Clone)]
pub struct Struck {
    pub species: usize,
    pub town: usize,
    pub realm: usize,
    pub community: i32,
    pub motive: &'static str,
    pub dead: i64,
    /// the first by these people on this realm: it begins their troubles (and adds UNREST)
    pub first: bool,
}

pub struct Raids {
    seed: i64,
    warlike: Vec<f64>,
    pub rate: f64,
    /// share of each row's people starved lately
    pub hunger: Vec<f32>,
    pub raids: Vec<Burning>,
    pub towns: BTreeMap<usize, i64>,
    pub bands: BTreeMap<i32, i64>,
    /// (realm, species) whose raids have begun
    pub begun: Vec<(usize, usize)>,
}

impl Raids {
    pub fn new(w: &World, scenario: &Scenario, seed: i64) -> Raids {
        Raids {
            seed,
            warlike: scenario.species.iter().map(|s| s.warlike).collect(),
            rate: scenario.raids,
            hunger: vec![0.0; w.size],
            raids: Vec::new(),
            towns: BTreeMap::new(),
            bands: BTreeMap::new(),
            begun: Vec::new(),
        }
    }

    /// This year's dead of the raids, and the fields they burned.
    pub fn apply(&mut self, year: i64, cond: &mut Conditions) {
        if self.raids.is_empty() {
            return;
        }
        let rows = self.hunger.len();
        let species = self.warlike.len();
        for raid in &self.raids {
            let mut burnt = raid.rows.clone();
            burnt.sort_unstable();
            burnt.dedup();
            for &l in &burnt {
                cond.farm_factor[l] *= 1.0 - RAVAGE;
            }
            if year == raid.year {
                let mut share = vec![0.0; species * rows];
                for s in 0..species {
                    for &l in &raid.rows {
                        share[s * rows + l] = raid.dead;
                    }
                }
                for &l in &raid.camps {
                    share[raid.species * rows + l] = raid.lost;
                }
                let before = cond.species_death.get_or_insert_with(|| vec![0.0; species * rows]);
                for (b, s) in before.iter_mut().zip(share) {
                    *b = 1.0 - (1.0 - s) * (1.0 - *b);
                }
            }
        }
        self.raids.retain(|r| year < r.year + BURNT - 1);
    }

    /// `owner`: each place's realm or -1, or None without kingdoms; `territory`: None without trade.
    #[allow(clippy::too_many_arguments)]
    pub fn step(&mut self, w: &World, year: i64, towns: &[Town], territory: Option<&[Option<usize>]>,
                owner: Option<&[i64]>, peoples: &Peoples, woods: &Woods, comm: &[i32]) -> Vec<Struck> {
        let (pop, rows) = (&peoples.people.pop, w.size);
        let species = self.warlike.len();
        for l in 0..rows {
            let total: f64 = (0..species).map(|s| pop[s * rows + l]).sum();
            let hungry: f64 = (0..species).map(|s| peoples.last_starved[s * rows + l]).sum();
            let starved = if total > 0.0 { hungry / total } else { 0.0 };
            self.hunger[l] = ((self.hunger[l] * HUNGER_FADES as f32) as f64 + starved) as f32;
        }
        match (owner, territory) {
            (Some(owner), Some(territory)) if year % EVERY == 0 && self.rate > 0.0 => {
                self.raid(w, year, towns, territory, owner, peoples, woods, comm)
            }
            _ => Vec::new(),
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn raid(&mut self, w: &World, year: i64, towns: &[Town], territory: &[Option<usize>], held: &[i64],
            peoples: &Peoples, woods: &Woods, comm: &[i32]) -> Vec<Struck> {
        let (count, rows) = (towns.len(), w.size);
        let owner: Vec<i64> = (0..count).map(|i| held.get(i).copied().unwrap_or(-1)).collect();
        // only a realm's towns are raided
        let targets: Vec<usize> = (0..count).filter(|&i| towns[i].abandoned < 0 && owner[i] >= 0).collect();
        let mut out = Vec::new();
        if targets.is_empty() {
            return out;
        }
        // places under no realm, and the raidable town each place is within reach of
        let free: Vec<bool> = territory.iter().map(|t| t.is_none_or(|i| owner[i] < 0)).collect();
        let mut near: Vec<Option<usize>> =
            territory.iter().zip(&free).map(|(&t, &free)| t.filter(|_| !free)).collect();
        for _ in 0..RAID_REACH {
            let claims: Vec<(usize, usize)> = w
                .edges
                .iter()
                .filter(|e| !e.sea)
                .filter_map(|e| {
                    let (a, b) = (e.src as usize, e.dst as usize);
                    near[a].filter(|_| near[b].is_none()).map(|t| (b, t))
                })
                .collect();
            for (b, t) in claims {
                near[b] = Some(t);
            }
        }
        let camps: Vec<usize> = (0..rows).filter(|&l| free[l] && near[l].is_some()).collect();
        if camps.is_empty() {
            return out;
        }
        let pop = &peoples.people.pop;
        let species = self.warlike.len();
        let rest = 1.0 / self.rate.max(1.0).sqrt(); // raided and raiding folk rest less when raids are common
        let (mut wood, mut cut) = (vec![0.0; count], vec![0.0; count]);
        let mut walls = vec![0.0; count];
        for l in 0..rows {
            if let Some(t) = near[l] {
                wood[t] += w.area_km2[l] * woods.wooded[l] as u8 as f64;
                cut[t] += w.area_km2[l] * woods.gone(l);
            }
            if let Some(t) = territory[l] {
                walls[t] += (0..species).map(|s| pop[s * rows + l]).sum::<f64>();
            }
        }
        let gone: Vec<f64> = (0..count).map(|i| if wood[i] > 0.0 { cut[i] / wood[i] } else { 0.0 }).collect();
        for s in 0..species {
            let there: Vec<usize> = camps.iter().copied().filter(|&l| pop[s * rows + l] > 0.0).collect();
            if there.is_empty() {
                continue;
            }
            let (mut band, mut starving) = (vec![0.0; count], vec![0.0; count]);
            // each band's community: that of its largest camp
            let mut largest: Vec<Option<usize>> = vec![None; count];
            for &l in &there {
                let t = near[l].expect("a camp is within reach");
                let p = pop[s * rows + l];
                band[t] += p;
                starving[t] += p * self.hunger[l] as f64;
                if largest[t].is_none_or(|b| p > pop[s * rows + b]) {
                    largest[t] = Some(l);
                }
            }
            let ready: Vec<usize> =
                targets.iter().copied().filter(|&t| band[t] >= BAND && walls[t] > 0.0).collect();
            let customs = Draws::new(self.seed, "raids.custom", 0, 0);
            let draws = Draws::new(self.seed, "raids.raid", year, 0);
            let mut hits = Vec::new();
            for t in ready {
                let Some(community) = largest[t].map(|l| comm[s * rows + l]).filter(|&c| c >= 0) else { continue };
                let custom = customs.uniform(community as u64) < RAIDER_SHARE * self.warlike[s];
                let hunger = starving[t] / band[t];
                let force = band[t] * self.warlike[s];
                let odds = force / (force + WALLS * walls[t]);
                let why = [
                    ("custom", CUSTOM * custom as u8 as f64),
                    ("hunger", HUNGER * if hunger >= PECKISH { (hunger / HUNGRY).min(1.0) } else { 0.0 }),
                    (
                        "felled woods",
                        WOODS * if woods.need[s] >= WOODLAND && gone[t] >= FELLED { gone[t] } else { 0.0 },
                    ),
                ];
                let motives: f64 = why[0].1 + why[1].1 + why[2].1;
                let chance = self.rate * motives * self.warlike[s] * (3.0 * odds).min(1.0);
                if draws.uniform((t * 16 + s) as u64) < chance {
                    let motive = why.iter().fold(why[0], |best, &x| if x.1 > best.1 { x } else { best }).0;
                    hits.push((t, community, motive, odds));
                }
            }
            for (t, community, motive, odds) in hits {
                let long_ago = |last: Option<&i64>, gap: f64| (year - last.copied().unwrap_or(-(gap as i64))) as f64;
                if long_ago(self.towns.get(&t), TOWN_GAP) < TOWN_GAP * rest
                    || long_ago(self.bands.get(&community), BAND_GAP) < BAND_GAP * rest
                {
                    continue;
                }
                let dead = DEAD * odds;
                self.towns.insert(t, year);
                self.bands.insert(community, year);
                let hit: Vec<usize> = (0..rows).filter(|&l| territory[l] == Some(t)).collect();
                let people: f64 =
                    (0..species).map(|x| hit.iter().map(|&l| pop[x * rows + l]).sum::<f64>()).sum();
                let realm = owner[t] as usize;
                let first = !self.begun.contains(&(realm, s));
                if first {
                    self.begun.push((realm, s));
                }
                out.push(Struck {
                    species: s,
                    town: t,
                    realm,
                    community,
                    motive,
                    dead: (people * dead).round_ties_even() as i64,
                    first,
                });
                self.raids.push(Burning {
                    year: year + 1,
                    rows: hit,
                    species: s,
                    dead,
                    camps: there.iter().copied().filter(|&l| near[l] == Some(t)).collect(),
                    lost: LOSS * (1.0 - odds),
                });
            }
        }
        out
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Burning { year, rows, species, dead, camps, lost });
crate::snap_struct!(Struck { species, town, realm, community, motive, dead, first });
crate::snap_struct!(Raids { seed, warlike, rate, hunger, raids, towns, bands, begun });
