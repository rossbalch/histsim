//! The whole history run in Rust, a year at a time (histsim/sim/engine.py). Built in layers (docs/rust-plan.md, stage 6):
//!
//! 1. the natural history: magic, events, climate, hazards, the peoples, their looks, the woods and the settlements;
//! 2. trade, the economy, seafaring, mining, disease and raids;
//! 3. realms, characters and the speech of the peoples, culture;
//! 4. commands, the land changing under people's feet, saving and branching.
//!
//! Each layer has the year's steps in Python's order. A part not yet joined is left out, as when a scenario
//! switches it off, so a layer can be held against Python run with the same parts off.

use serde_json::json;

use crate::annals::Record;
use crate::bundle::Bundle;
use crate::characters::{Characters, Minds};
use crate::climate::Climate;
use crate::economy::{Around, Economy, Orders};
use crate::events::{Env, Events};
use crate::hazards::Hazards;
use crate::lanes::Lanes;
use crate::looks::Looks;
use crate::magic::Magic;
use crate::mining::Mining;
use crate::names::Namer;
use crate::raids::{Raids, UNREST};
use crate::peoples::{Conditions, Peoples};
use crate::scenario::Scenario;
use crate::foundations::Library;
use crate::realms::{Felled, Folk as Rulers, Naming, Now, Realms};
use crate::seafaring::{Seafaring, Shore};
use crate::spoken::Spoken;
use crate::settlements::{Folk, Settlements};
use crate::tongues::{Folk as Speakers, Tongues};
use crate::trade::{Aid, Trade};
use crate::woods::Woods;
use crate::world::{Shape, World};

const CONTACTS_EVERY: i64 = 25;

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
    pub tongues: Tongues<'a>,
    pub raids: Raids,
    pub realms: Realms,
    /// the name each place was given, by place
    pub town_names: Vec<Option<Naming>>,
    /// (species, rows) the speech community of each, -1 none
    pub comm: Vec<i32>,
}

impl<'a> Engine<'a> {
    pub fn new(scenario: &'a Scenario, bundle: &'a Bundle, base: &'a World, library: &'a Library) -> Result<Self, String> {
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
        let folk: Vec<Speakers> = scenario
            .species
            .iter()
            .map(|s| Speakers { id: s.id.clone(), sounds: s.sounds.clone(), foundations: s.foundations.clone(), lifespan: s.lifespan })
            .collect();
        let all = bundle.f32s("lake_fraction");
        let lake: Vec<f64> = world.cells.iter().map(|&c| all[c as usize] as f64).collect();
        let rulers: Vec<Rulers> = scenario
            .species
            .iter()
            .map(|s| Rulers { warlike: s.warlike, found_size: s.found_size, found_farming: s.found_farming,
                              unity: s.unity, span: s.span, lifespan: s.lifespan, affinity: s.magic_affinity })
            .collect();
        let k = &scenario.kingdoms;
        let mut realms = Realms::new(&world, seed, k.enabled, k.rate, k.war, scenario.magic.enabled, k.enabled && k.faiths, rulers);
        if k.enabled && scenario.politics.enabled {
            realms.politics = Some(scenario.politics.rate);
        }
        if k.enabled && scenario.characters.enabled {
            realms.characters = Some(Characters::new(seed, scenario.characters.rate,
                scenario.species.iter().map(|s| s.lifespan).collect(),
                scenario.species.iter().map(|s| s.magic_affinity).collect(), scenario.magic.enabled));
        }
        let raids = Raids::new(&world, scenario, seed);
        let mut tongues = Tongues::new(&world, &lake, library, seed, &scenario.languages, &folk)?;
        let mut comm = vec![-1; scenario.species.len() * world.size];
        let mut wide: Vec<i64> = comm.iter().map(|&c| c as i64).collect();
        tongues.found(&world, &groups, &mut wide);
        comm.iter_mut().zip(&wide).for_each(|(c, &w)| *c = w as i32);
        let mut engine = Engine { scenario, bundle, base, world, seed, year: 0, shape: Shape::default(), magic, events, peoples, looks,
                 settlements, climate, hazards, woods, trade, seafaring, economy, mining, tongues, raids, realms, town_names: Vec::new(), comm };
        if let Some(sea) = &engine.seafaring {
            let open = sea.open_edges(&engine.world, &engine.peoples.people.pop);
            engine.tongues.set_crossable(Some(open));
        }
        Ok(engine)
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
        if let Some(c) = &self.realms.characters {
            let rows: Vec<usize> = self.settlements.towns.iter().map(|t| t.row).collect();
            c.protect(&mut conditions, &rows);
        }
        let people = self.everyone();
        if let Some(h) = &mut self.hazards {
            h.apply(&self.world, self.climate.as_ref(), year, &people, &mut conditions);
        }
        self.woods.apply(&mut conditions);
        self.raids.apply(year, &mut conditions);
        {
            let env = Env { bundle: self.bundle, w: &self.world, magic: &mut self.magic, towns: None, routes: None,
                            pop: &pop };
            let reaches = self.events.reaches(&env);
            let (kill, harm) = self.realms.pressures(year, &mut conditions, &pop, &self.settlements, &reaches);
            self.events.other_kill = kill;
            self.events.other_harm = harm;
        }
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
        self.name_towns(year);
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
        self.world_news(year);
        self.woods.step(&self.world, &self.peoples.people.pop, &self.peoples.people.farming);
        self.raid(year);
        if let Some(sea) = &mut self.seafaring {
            let places: Vec<(usize, f64, f64)> =
                self.settlements.towns.iter().filter(|t| t.living()).map(|t| (t.row, t.size, t.trade)).collect();
            let routes: Vec<(usize, usize, f64)> =
                self.trade.as_ref().map_or(Vec::new(), |t| t.routes.iter().map(|r| (r.a, r.b, r.flow)).collect());
            let shore = Shore { places: &places, routes: &routes, cleared: Some(&self.woods.cleared) };
            sea.step(&self.world, year, &mut self.peoples, &mut self.comm, &shore);
            if year % CONTACTS_EVERY == 0 {
                let open = sea.open_edges(&self.world, &self.peoples.people.pop);
                self.tongues.set_crossable(Some(open));
            }
        }
        let _ = size;
        self.realms.grow(self.settlements.towns.len());
        let (mut ferment, mut patron) = self
            .economy
            .as_ref()
            .map_or((Vec::new(), Default::default()), |e| (e.ferment.clone(), e.patron.clone()));
        {
            let spoken = Spoken::new(&self.tongues, &self.comm, size, self.seed);
            let events = &self.events;
            let event_name = |e: usize| events.log.get(e).map(|ev| ev.name.clone());
            let mining = &self.mining;
            let walls = |row: usize, pop: &[f64]| mining.as_ref().map_or(1.0, |m| m.defence(row, pop));
            let (felled_need, wooded, cleared) = (&self.woods.need, &self.woods.wooded, &self.woods.cleared);
            let told = |_: usize, _: usize| None;
            let routes_territory = self.trade.as_ref().map(|t| (t.routes.as_slice(), t.territory.as_slice()));
            let mut now = Now {
                peoples: &mut self.peoples,
                comm: &mut self.comm,
                below: self.mining.as_ref().map(|m| m.under.as_slice()),
                towns: &mut self.settlements,
                trade: routes_territory,
                names: &self.town_names,
                event_name: &event_name,
                magic: self.scenario.magic.enabled.then_some(self.magic.strength.as_slice()),
                coin: self.economy.as_ref().map(|e| e as &dyn crate::realms::Coin),
                walls: self.mining.is_some().then_some(&walls as &dyn Fn(usize, &[f64]) -> f64),
                woods: Some(Felled { need: felled_need, wooded, cleared, told: &told }),
                namer: &spoken,
            };
            self.realms.step(&self.world, year, &mut now, &[]);
            if self.realms.characters.is_some() {
                let econ = self.economy.as_ref();
                let tech_name = |t: usize| econ.map_or(String::new(), |e| e.tech_id(t));
                let minds = econ.map(|e| Minds { wealth: &e.wealth, ferment: &mut ferment, recent: &e.recent,
                                                 since: &e.since, tech_name: &tech_name, patron: &mut patron });
                self.realms.characters_turn(&self.world, year, &mut now, minds);
            }
        }
        if let Some(e) = &mut self.economy {
            e.ferment = ferment;
            e.patron = patron;
        }
        if let (Some(t), true) = (&self.trade, year % CONTACTS_EVERY == 0) {
            let contacts: Vec<(i64, i64, f64)> =
                t.contacts(&self.comm).into_iter().chain(self.realms.contacts(&self.comm, &self.settlements))
                    .map(|(a, b, w)| (a as i64, b as i64, w)).collect();
            self.tongues.set_contacts(&contacts);
        }
        let mut wide: Vec<i64> = self.comm.iter().map(|&c| c as i64).collect();
        self.tongues.step(&self.world, year, &self.peoples.people.pop, &mut wide);
        self.comm.iter_mut().zip(&wide).for_each(|(c, &w)| *c = w as i32);
        self.year = year;
    }

    /// Into the annals: a spell of the climate beginning, and the first time anywhere a technology is found.
    fn world_news(&mut self, year: i64) {
        if !self.scenario.kingdoms.enabled {
            return;
        }
        let note = |kind: &'static str, realms: Vec<usize>, settlements: Vec<usize>, figures: serde_json::Value| Record {
            year, kind, realms, settlements, figures, ..Record::default()
        };
        let mut records = Vec::new();
        if let Some(c) = &self.climate {
            for s in c.spells(year).iter().filter(|s| s.start == year) {
                let kind = format!("{:?}", s.kind).to_lowercase();
                records.push(note("climate_spell", vec![], vec![], json!({"spell": kind, "years": s.end - s.start,
                                                                          "degrees": s.degrees})));
            }
        }
        if let Some(e) = &mut self.economy {
            for (tech, f) in e.first.iter().filter(|(_, f)| f.year == year) {
                records.push(note("discovery", vec![], vec![f.place],
                                  json!({"tech": tech, "how": Economy::how_name(f.how)})));
            }
            let realms = &self.realms.realms;
            let capital = |r: usize| realms.get(r).map(|x| x.capital);
            let (firsts, institutions) = e.realm_firsts(year, &self.realms.owner, &capital);
            for (kind, list) in [("discovery_realm", firsts), ("institution", institutions)] {
                for (r, t, how, place) in list {
                    records.push(note(kind, vec![r], vec![place],
                                      json!({"tech": e.tech_id(t), "how": Economy::how_name(how)})));
                }
            }
        }
        for r in records {
            self.realms.annals.add(r);
        }
    }

    /// The year's raids on realms, told in the annals.
    fn raid(&mut self, year: i64) {
        let kingdoms = self.scenario.kingdoms.enabled;
        let territory = self.trade.as_ref().map(|t| t.territory.as_slice());
        let owner = kingdoms.then_some(self.realms.owner.as_slice());
        let struck = self.raids.step(&self.world, year, &self.settlements.towns, territory, owner, &self.peoples,
                                     &self.woods, &self.comm);
        if struck.is_empty() {
            return;
        }
        let spoken = Spoken::new(&self.tongues, &self.comm, self.world.size, self.seed);
        let lang_of = self.tongues.language_of();
        let mut told = Vec::new();
        for x in &struck {
            let tongue = lang_of.get(x.community as usize).map_or(String::new(), |&l| spoken.language_name(l));
            told.push((x.realm, x.first, Record {
                year, kind: if x.first { "raids_began" } else { "raid" }, realms: vec![x.realm],
                settlements: vec![x.town],
                figures: json!({"people": self.scenario.species[x.species].name, "species": x.species,
                                "motive": x.motive, "tongue": tongue, "dead": x.dead}),
                why: vec![x.motive.to_string()], ..Record::default()
            }));
        }
        for (realm, first, record) in told {
            let id = self.realms.annals.add(record);
            if first {
                self.realms.unrest(realm, UNREST, Some(id), year);
            }
        }
    }

    /// Places not yet named take the name their people give them (the dominant species there first).
    fn name_towns(&mut self, year: i64) {
        let rows = self.world.size;
        let count = self.settlements.towns.len();
        self.town_names.resize(count, None);
        for i in 0..count {
            let t = &self.settlements.towns[i];
            if self.town_names[i].is_some() || !t.living() {
                continue;
            }
            let mut order = vec![t.species];
            let mut rest: Vec<usize> = (0..self.scenario.species.len())
                .filter(|&s| s != t.species && self.peoples.people.pop[s * rows + t.row] > 0.0)
                .collect();
            rest.sort_by(|&a, &b| {
                self.peoples.people.pop[b * rows + t.row].total_cmp(&self.peoples.people.pop[a * rows + t.row])
            });
            order.extend(rest);
            for s in order {
                let n = self.tongues.name_of[s * rows + t.row];
                if n >= 0 {
                    let name = &self.tongues.names[n as usize];
                    self.town_names[i] = Some(Naming { year, name: self.tongues.spell_name(&name.form, name.found),
                                                       meaning: name.meaning.clone().into(), language: name.lang.into() });
                    break;
                }
            }
        }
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

    /// (realms ever, realms standing, rulers, annals written)
    pub fn realm_counts(&self) -> (usize, usize, usize, usize) {
        let r = &self.realms;
        (r.realms.len(), r.realms.iter().filter(|x| x.ended.is_none()).count(), r.rulers.len(), r.annals.log.len())
    }
}

/// Conditions of a quiet year (kept public for checks).
pub fn quiet(scenario: &Scenario, world: &World) -> Conditions {
    Conditions::usual(scenario.species.len(), world.size)
}
