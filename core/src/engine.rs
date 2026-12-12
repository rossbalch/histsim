//! The whole history run in Rust, a year at a time (histsim/sim/engine.py). Built in layers (docs/rust-plan.md, stage 6):
//!
//! 1. the natural history: magic, events, climate, hazards, the peoples, their looks, the woods and the settlements;
//! 2. trade, the economy, seafaring, mining, disease and raids;
//! 3. realms, characters and the speech of the peoples, culture;
//! 4. commands, the land changing under people's feet, saving and branching.
//!
//! Each layer has the year's steps in Python's order. A part not yet joined is left out, as when a scenario
//! switches it off, so a layer can be held against Python run with the same parts off.

use crate::bundle::Bundle;
use crate::climate::Climate;
use crate::events::{Env, Events};
use crate::hazards::Hazards;
use crate::looks::Looks;
use crate::magic::Magic;
use crate::peoples::{Conditions, Peoples};
use crate::scenario::Scenario;
use crate::settlements::{Folk, Settlements};
use crate::woods::Woods;
use crate::world::{Shape, World};

pub struct Engine<'a> {
    pub scenario: &'a Scenario,
    pub bundle: &'a Bundle,
    pub base: &'a World,
    pub world: World,
    pub seed: i64,
    pub year: i64,
    pub shape: Shape,
    pub magic: Magic,
    pub events: Events,
    pub peoples: Peoples,
    pub looks: Looks,
    pub settlements: Settlements,
    pub climate: Option<Climate>,
    pub hazards: Option<Hazards>,
    pub woods: Woods,
    /// (species, rows) the speech community of each, -1 none
    pub comm: Vec<i32>,
}

impl<'a> Engine<'a> {
    pub fn new(scenario: &'a Scenario, bundle: &'a Bundle, base: &'a World) -> Self {
        let seed = scenario.time.seed;
        let world = base.changed(bundle, &[], &[], None);
        let magic = Magic::new(bundle, &world, scenario);
        let events = Events::new(&world, scenario, seed);
        let mut peoples = Peoples::new(&world, scenario, seed);
        let mut looks = Looks::new(&world, scenario, seed);
        let settlements = Settlements::new(bundle, &world, scenario, seed);
        let climate = scenario.climate.enabled.then(|| Climate::new(&world, scenario, seed));
        let hazards = scenario.hazards.enabled.then(|| Hazards::new(bundle, &world, scenario, seed));
        let woods = Woods::new(bundle, &world, scenario);
        if std::env::var("HISTSIM_DEBUG").is_ok() {
            let sums: Vec<f64> = peoples.land.hab.chunks(world.size).map(|c| c.iter().sum()).collect();
            let mut g = crate::rng::Stream::new(seed, "peoples.found", 0, 0);
            let draws: Vec<u64> = (0..4).map(|_| g.below(1000)).collect();
            eprintln!("hab sums {sums:?} draws {draws:?}");
        }
        let groups = peoples.found(&world);
        if std::env::var("HISTSIM_DEBUG").is_ok() {
            let g: Vec<(usize, usize, f64)> = groups.iter().map(|(s, rows)| {
                (*s, rows.len(), rows.iter().map(|&r| peoples.people.pop[s * world.size + r]).sum())
            }).collect();
            eprintln!("groups {g:?}");
        }
        looks.found(&groups);
        let comm = vec![-1; scenario.species.len() * world.size];
        Engine { scenario, bundle, base, world, seed, year: 0, shape: Shape::default(), magic, events, peoples, looks,
                 settlements, climate, hazards, woods, comm }
    }

    /// The people of each species, by row.
    fn everyone(&self) -> Vec<f64> {
        let size = self.world.size;
        let mut total = vec![0.0; size];
        for plane in self.peoples.people.pop.chunks(size) {
            total.iter_mut().zip(plane).for_each(|(t, &p)| *t += p);
        }
        total
    }

    /// One year, in the order of the Python engine's `step` (the parts not joined yet are left out).
    pub fn step(&mut self) {
        let year = self.year + 1;
        let size = self.world.size;
        if std::env::var("HISTSIM_DEBUG").is_ok() && year <= 2 {
            let per: Vec<f64> = self.peoples.people.pop.chunks(size).map(|c| c.iter().sum()).collect();
            let farming: f64 = self.peoples.people.farming.iter().map(|&f| f as f64).sum();
            eprintln!("before year {year}: species {per:?} farming {farming}");
        }
        self.magic.step(&self.world, year, &self.peoples.people.pop);
        let pop = self.peoples.people.pop.clone();
        let mut conditions = {
            let mut env = Env { bundle: self.bundle, w: &self.world, magic: &mut self.magic,
                                towns: Some(&mut self.settlements), routes: None, pop: &pop };
            self.events.step(year, &mut env, &[])
        };
        conditions.standing = Some(self.magic.species_factor());
        if let Some(c) = &self.climate {
            c.apply(&self.world, year, &mut conditions);
        }
        let people = self.everyone();
        if let Some(h) = &mut self.hazards {
            h.apply(&self.world, self.climate.as_ref(), year, &people, &mut conditions);
        }
        self.woods.apply(&mut conditions);
        if std::env::var("HISTSIM_DEBUG").is_ok() && year <= 2 {
            let sum = |v: &[f64]| v.iter().sum::<f64>();
            eprintln!("year {year} farm {} wild {} species {} death {} standing {:?} sdeath {:?} sforage {:?}",
                      sum(&conditions.farm_factor), sum(&conditions.wild_factor), sum(&conditions.species_factor),
                      sum(&conditions.death), conditions.standing.as_deref().map(sum),
                      conditions.species_death.as_deref().map(sum), conditions.standing_forage.as_deref().map(sum));
        }
        self.peoples.step(&self.world, year, &mut self.comm, Some(&conditions), None);
        let below = None;
        self.looks.step(year, &self.peoples.last_settled, &self.peoples.people.pop, &self.peoples.people.farming, below);
        {
            let env = Env { bundle: self.bundle, w: &self.world, magic: &mut self.magic, towns: None, routes: None,
                            pop: &pop };
            self.events.after(year, &env, Some(&self.peoples.last_killed), Some(&self.peoples.last_starved),
                              Some(&self.peoples.last_unborn));
        }
        let folk = Folk { pop: &self.peoples.people.pop, farming: &self.peoples.people.farming,
                          soil: Some(&self.peoples.people.soil), below };
        self.settlements.step(year, &folk, None);
        if let Some(h) = &mut self.hazards {
            let (_, changed) = h.step(self.climate.as_ref(), year, &mut self.shape);
            if changed {
                self.reland();
            }
        }
        self.woods.step(&self.world, &self.peoples.people.pop, &self.peoples.people.farming);
        let _ = size;
        self.year = year;
    }

    /// Every part reads the land as it is now.
    fn reland(&mut self) {
        self.world = self.base.changed(self.bundle, &[], &[], Some(&self.shape));
        self.events.reland(&self.world);
        self.peoples.reland(&self.world);
        self.looks.reland(&self.world);
        self.settlements.reland(self.bundle, &self.world);
        if let Some(c) = &mut self.climate {
            c.reland(&self.world);
        }
        if let Some(h) = &mut self.hazards {
            h.reland(self.bundle, &self.world);
        }
    }

    pub fn run(&mut self, years: i64) {
        for _ in 0..years {
            self.step();
        }
    }

    /// Everyone alive, and the places lived in (what a history is held to).
    pub fn totals(&self) -> (f64, usize) {
        (self.peoples.people.pop.iter().sum(), self.settlements.towns.iter().filter(|t| t.living()).count())
    }
}

/// Conditions of a quiet year (kept public for checks).
pub fn quiet(scenario: &Scenario, world: &World) -> Conditions {
    Conditions::usual(scenario.species.len(), world.size)
}
