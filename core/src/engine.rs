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
use crate::economy::{Around, Economy, Orders};
use crate::events::{Env, Events};
use crate::hazards::Hazards;
use crate::lanes::Lanes;
use crate::looks::Looks;
use crate::magic::Magic;
use crate::mining::Mining;
use crate::peoples::{Conditions, Peoples};
use crate::scenario::Scenario;
use crate::seafaring::{Seafaring, Shore};
use crate::settlements::{Folk, Settlements};
use crate::trade::{Aid, Trade};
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
    pub trade: Option<Trade>,
    pub seafaring: Option<Seafaring>,
    pub economy: Option<Economy>,
    pub mining: Option<Mining>,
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
        let trade = scenario.trade.then(|| Trade::new(bundle, &world));
        let seafaring = scenario.seafaring.enabled.then(|| Seafaring::new(&world, Lanes::build(bundle, &world), scenario, seed));
        let economy = (scenario.economy.enabled && trade.is_some())
            .then(|| Economy::new(bundle, &world, scenario, seed, Some(&magic.strength)));
        let mining = scenario.mining.enabled.then(|| Mining::new(bundle, &world, scenario, seed));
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
                 settlements, climate, hazards, woods, trade, seafaring, economy, mining, comm }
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
                                towns: Some(&mut self.settlements), routes: self.trade.as_ref().map(|t| t.routes.as_slice()), pop: &pop };
            self.events.step(year, &mut env, &[])
        };
        conditions.standing = Some(self.magic.species_factor());
        if let Some(c) = &self.climate {
            c.apply(&self.world, year, &mut conditions);
        }
        if let (Some(e), Some(t)) = (&self.economy, &self.trade) {
            e.apply(&mut conditions, &t.territory, &Orders { hop: None, learn: None, wealth: None, farm: None });
        }
        let people = self.everyone();
        if let Some(h) = &mut self.hazards {
            h.apply(&self.world, self.climate.as_ref(), year, &people, &mut conditions);
        }
        self.woods.apply(&mut conditions);
        if let Some(m) = &self.mining {
            m.shelter(&mut conditions);
        }
        if std::env::var("HISTSIM_DEBUG").is_ok() && year <= 2 {
            let sum = |v: &[f64]| v.iter().sum::<f64>();
            eprintln!("year {year} farm {} wild {} species {} death {} standing {:?} sdeath {:?} sforage {:?}",
                      sum(&conditions.farm_factor), sum(&conditions.wild_factor), sum(&conditions.species_factor),
                      sum(&conditions.death), conditions.standing.as_deref().map(sum),
                      conditions.species_death.as_deref().map(sum), conditions.standing_forage.as_deref().map(sum));
        }
        let sea = self.seafaring.as_ref().map(|s| s.level.as_slice());
        self.peoples.step(&self.world, year, &mut self.comm, Some(&conditions), sea);
        if let Some(m) = &mut self.mining {
            let strength = self.scenario.magic.enabled.then_some(self.magic.strength.as_slice());
            m.step(&self.world, year, &mut self.peoples, strength, &|_, _| None);
        }
        let below = self.mining.as_ref().map(|m| m.under.as_slice());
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
        if let Some(t) = &mut self.trade {
            let ships: Option<Vec<i32>> =
                self.seafaring.as_ref().map(|s| s.row_level(&self.peoples.people.pop).iter().map(|&v| v as i32).collect());
            let open = self.seafaring.as_ref().map(|s| s.open_edges(&self.world, &self.peoples.people.pop));
            let (mobility, sea) = self.economy.as_ref().map_or((None, None), |e| (Some(e.effect("mobility")), Some(e.effect("sea"))));
            let makes: Option<(Vec<f64>, Vec<f64>)> = self.economy.as_ref().map(|e| {
                (e.sup.iter().flat_map(|r| r.iter().map(|&v| v as f64)).collect(), e.worth().to_vec())
            });
            let tunnels = self.mining.as_ref().filter(|m| m.open.iter().any(|&o| o)).map(|m| m.tunnels(&self.world));
            let aid = Aid { tunnels: tunnels.as_deref(), mined: self.mining.as_ref().map(|m| m.output.as_slice()),
                            ships: ships.as_deref(), open: open.as_deref(), mobility: mobility.as_deref(),
                            sea: sea.as_deref(), makes: makes.as_ref().map(|(a, b)| (a.as_slice(), b.as_slice())),
                            ..Aid::default() };
            t.step(self.bundle, &self.world, year, &mut self.settlements, &self.peoples.people.pop, &aid);
            if let Some(e) = &mut self.economy {
                let ships: Option<Vec<i8>> = self.seafaring.as_ref().map(|s| s.row_level(&self.peoples.people.pop));
                let around = Around { ships: ships.as_deref(), cleared: Some(&self.woods.cleared),
                                      magic: Some(&self.magic.strength),
                                      miners: self.mining.as_ref().map(|m| m.knows.as_slice()), ..Around::default() };
                e.step(&self.world, year, &mut self.settlements.towns, &t.territory, &t.routes, &self.peoples, &around);
            }
        }
        if let Some(h) = &mut self.hazards {
            let (_, changed) = h.step(self.climate.as_ref(), year, &mut self.shape);
            if changed {
                self.reland();
            }
        }
        self.woods.step(&self.world, &self.peoples.people.pop, &self.peoples.people.farming);
        if let Some(sea) = &mut self.seafaring {
            let places: Vec<(usize, f64, f64)> =
                self.settlements.towns.iter().filter(|t| t.living()).map(|t| (t.row, t.size, t.trade)).collect();
            let routes: Vec<(usize, usize, f64)> =
                self.trade.as_ref().map_or(Vec::new(), |t| t.routes.iter().map(|r| (r.a, r.b, r.flow)).collect());
            let shore = Shore { places: &places, routes: &routes, cleared: Some(&self.woods.cleared) };
            sea.step(&self.world, year, &mut self.peoples, &mut self.comm, &shore);
        }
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
        if let Some(m) = &mut self.mining {
            m.reland(&self.world, &mut self.peoples);
        }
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
