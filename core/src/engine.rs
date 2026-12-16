//! The whole history run in Rust, a year at a time (legacy/python/histsim/sim/engine.py). Built in layers (docs/rust-plan.md, stage 6):
//!
//! 1. the natural history: magic, events, climate, hazards, the peoples, their looks, the woods and the settlements;
//! 2. trade, the economy, seafaring, mining, disease and raids;
//! 3. realms, characters and the speech of the peoples, culture;
//! 4. commands, the land changing under people's feet, saving and branching.
//!
//! Each layer has the year's steps in Python's order. A part not yet joined is left out, as when a scenario
//! switches it off, so a layer can be held against Python run with the same parts off.

use std::collections::BTreeSet;

use serde_json::json;

use crate::annals::Record;
use crate::bundle::Bundle;
use crate::characters::{Characters, Minds};
use crate::climate::Climate;
use crate::culture::{Context, Culture, Place, Speech};
use crate::disease::{Disease, Rates, Realms as Holding};
use crate::economy::{Around, Economy, Orders};
use crate::events::{Command, Env, Events};
use crate::hazards::{Event as Hazard, Hazards, Kind as HazardKind};
use crate::lanes::Lanes;
use crate::looks::Looks;
use crate::magic::Magic;
use crate::mining::Mining;
use crate::names::Namer;
use crate::raids::{Raids, UNREST};
use crate::peoples::{Conditions, Peoples};
use crate::scenario::Scenario;
use crate::foundations::Library;
use crate::landchange::LandChange;
use crate::realms::{Command as RealmCommand, Felled, Folk as Rulers, Naming, Now, Realms, Sundering};
use crate::seafaring::{Seafaring, Shore};
use crate::spoken::Spoken;
use crate::rng::Draws;
use crate::settlements::{Cause, Folk, Settlements};
use crate::tongues::{Folk as Speakers, Tongues};
use crate::trade::{Aid, Trade};
use crate::woods::Woods;
use crate::world::{Shape, World};

const CONTACTS_EVERY: i64 = 25;

/// A change from outside the rules, for a year to come.
#[derive(Clone)]
pub enum Order {
    Event(Command),
    Realm(RealmCommand),
}

pub struct Engine<'a> {
    /// The scenario as run: made-up peoples carry the names their own languages gave them.
    pub scenario: std::borrow::Cow<'a, Scenario>,
    pub bundle: &'a Bundle,
    pub base: &'a World,
    pub world: World,
    /// counts every time the land is read anew, so frames know when their picture of it is stale
    pub land_version: u64,
    /// the teller's book as it last stood: made again only when the history has moved (see `book`)
    book_cache: std::cell::RefCell<Option<([i64; 7], std::sync::Arc<crate::chronicle::Book>)>>,
    pub seed: i64,
    pub year: i64,
    pub shape: Shape,
    /// land changed by sunderings, over the bundle's world
    pub drowned: BTreeSet<usize>,
    pub raised: BTreeSet<(usize, usize)>,
    pub landchange: Option<LandChange>,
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
    /// (year, order) in the order given
    pub orders: Vec<(i64, Order)>,
    pub disease: Option<Disease>,
    pub culture: Culture,
    /// the annals as values, as far as culture has been given them
    log_values: Vec<serde_json::Value>,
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
        let trade = scenario.trade.then(|| Trade::new(bundle, &world));
        let seafaring = scenario.seafaring.enabled.then(|| Seafaring::new(&world, Lanes::build(bundle, &world), scenario, seed));
        let economy = (scenario.economy.enabled && trade.is_some())
            .then(|| Economy::new(bundle, &world, scenario, seed, Some(&magic.strength)));
        let groups = peoples.found(&world);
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
        realms.confed = match (scenario.mechanisms.confederacies, scenario.mechanisms.realism) {
            (false, _) => 0,
            (true, crate::scenario::Realism::Fantastical) => 2,
            (true, _) => 1,
        };
        if k.enabled && scenario.politics.enabled {
            realms.politics = Some(scenario.politics.rate);
        }
        if k.enabled && scenario.characters.enabled {
            realms.characters = Some(Characters::new(seed, scenario.characters.rate,
                scenario.species.iter().map(|s| s.lifespan).collect(),
                scenario.species.iter().map(|s| s.magic_affinity).collect(), scenario.magic.enabled));
        }
        let landchange = scenario.landchange.enabled.then(|| LandChange::new(bundle, &world, scenario, seed));
        let disease = scenario.disease.get("enabled").and_then(|v| v.as_bool()).unwrap_or(false).then(|| {
            let rate = |key: &str| match scenario.disease.get(key) {
                Some(toml::Value::Boolean(b)) => f64::from(u8::from(*b)),
                Some(toml::Value::Integer(i)) => *i as f64,
                Some(toml::Value::Float(f)) => *f,
                _ => 1.0,
            };
            Disease::new(seed, Rates { plague: rate("plague"), famine: rate("famine"), shortage: rate("shortage"),
                                       migration: rate("migration") })
        });
        let culture = Culture::new(&world, bundle, seed, k.enabled);
        let raids = Raids::new(&world, scenario, seed);
        let mut tongues = Tongues::new(&world, &lake, library, seed, &scenario.languages, &folk)?;
        let mut comm = vec![-1; scenario.species.len() * world.size];
        let mut wide: Vec<i64> = comm.iter().map(|&c| c as i64).collect();
        tongues.found(&world, &groups, &mut wide);
        comm.iter_mut().zip(&wide).for_each(|(c, &w)| *c = w as i32);
        // made-up peoples take their names from their own languages, before anything is told of them
        let named = tongues.named_scenario(scenario);
        let mining = scenario.mining.enabled.then(|| Mining::new(bundle, &world, &named, seed));
        let mut engine = Engine { scenario: named, bundle, base, world, land_version: 0, book_cache: std::cell::RefCell::new(None), seed, year: 0, shape: Shape::default(), drowned: BTreeSet::new(), raised: BTreeSet::new(), landchange, magic, events, peoples, looks,
                 settlements, climate, hazards, woods, trade, seafaring, economy, mining, tongues, raids, orders: Vec::new(), disease, culture, log_values: Vec::new(), realms, town_names: Vec::new(), comm };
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

    /// Queue an order for a year still to come.
    /// A happening forced from outside, in a year to come: `command` as the screens send it (type, place, size...).
    pub fn command(&mut self, year: i64, command: &serde_json::Value) -> Result<(), String> {
        let obj = command.as_object().ok_or("a command must be an object")?;
        let kind = obj.get("type").and_then(|v| v.as_str()).unwrap_or("");
        let num = |k: &str| -> Result<Option<usize>, String> {
            match obj.get(k) {
                None => Ok(None),
                Some(v) => v.as_u64().map(|x| Some(x as usize)).ok_or(format!("{k} must be a whole number")),
            }
        };
        if matches!(kind, "unrest" | "war" | "prophet") {
            if !self.scenario.kingdoms.enabled {
                return Err("this scenario has no kingdoms".into());
            }
            let living = |r: usize| self.realms.realms.get(r).is_some_and(|x| x.ended.is_none());
            let cmd = match kind {
                "unrest" => {
                    let realm = num("realm")?.ok_or("say realm")?;
                    if !living(realm) {
                        return Err(format!("no living realm {realm}"));
                    }
                    let amount = obj.get("amount").map_or(Some(0.6), |v| v.as_f64()).filter(|a| *a > 0.0 && *a <= 2.0)
                        .ok_or("amount must be a number above 0, at most 2")?;
                    RealmCommand::Unrest { realm, amount }
                }
                "war" => {
                    let (realm, against) = (num("realm")?.ok_or("say realm and against")?, num("against")?.ok_or("say realm and against")?);
                    if !living(realm) {
                        return Err(format!("no living realm {realm}"));
                    }
                    if !living(against) || against == realm {
                        return Err(format!("no other living realm {against}"));
                    }
                    RealmCommand::War { realm, against }
                }
                _ => {
                    let settlement = num("settlement")?.ok_or("say settlement")?;
                    if settlement >= self.settlements.towns.len() {
                        return Err(format!("no town {settlement}"));
                    }
                    RealmCommand::Prophet { settlement }
                }
            };
            return self.order(year, Order::Realm(cmd));
        }
        let Some(k) = crate::events::TYPES.iter().position(|t| *t == kind) else {
            return Err(format!("command type must be one of {}", crate::events::TYPES.join(", ")));
        };
        let mut cmd = Command { kind: k, ..Command::default() };
        cmd.row = num("row")?;
        if let Some(cell) = num("cell")? {
            let row = self.bundle.land_row.get(cell).copied().ok_or("no such cell")?;
            if row >= 0 {
                cmd.row = Some(row as usize);
            } else {
                let (lat, lon) = (self.bundle.floats("lat")[cell] as f64, self.bundle.floats("lon")[cell] as f64);
                cmd.at = Some((lat, lon));
            }
        }
        if let Some(r) = cmd.row.filter(|&r| r >= self.world.size) {
            return Err(format!("row must be from 0 to {}", self.world.size - 1)).map_err(|e: String| e + &format!(" (got {r})"));
        }
        match (obj.get("lat").and_then(|v| v.as_f64()), obj.get("lon").and_then(|v| v.as_f64())) {
            (Some(a), Some(b)) if a.abs() <= 90.0 && b.abs() <= 180.0 => cmd.at = Some((a, b)),
            (None, None) => {}
            _ => return Err("lat and lon must both be numbers (lat to 90, lon to 180)".into()),
        }
        cmd.settlement = num("settlement")?;
        if cmd.settlement.is_some() && kind != "plague" {
            return Err("only a plague can be given a settlement".into());
        }
        if let Some(v) = obj.get("size") {
            cmd.size = Some(v.as_i64().filter(|x| (1..=4).contains(x)).ok_or("size must be from 1 to 4")?);
        }
        if let Some(v) = obj.get("month") {
            cmd.month = Some(v.as_i64().filter(|x| (0..=11).contains(x)).ok_or("month must be from 0 to 11")?);
        }
        if let Some(v) = obj.get("how") {
            if kind != "sundering" {
                return Err("only a sundering can be told how (sink or rise)".into());
            }
            cmd.rise = Some(match v.as_str() { Some("rise") => true, Some("sink") => false, _ => return Err("how must be sink or rise".into()) });
        }
        if cmd.row.is_none() && cmd.at.is_none() && cmd.settlement.is_none() {
            // no place named: the likeliest site
            let sites = self.sites(kind)?;
            let first = sites.as_array().and_then(|a| a.first()).ok_or("nowhere is likely for that on this world: pick a place")?;
            cmd.row = first["row"].as_u64().map(|x| x as usize);
        }
        let pop = self.peoples.people.pop.clone();
        let env = Env { bundle: self.bundle, w: &self.world, magic: &mut self.magic,
                        towns: Some(&mut self.settlements), routes: self.trade.as_ref().map(|t| t.routes.as_slice()), pop: &pop };
        let placed = self.events.validate(&cmd, &env)?;
        self.order(year, Order::Event(placed))
    }

    /// Orders waiting for their year, as the screens list them.
    pub fn queued(&self) -> Vec<serde_json::Value> {
        self.orders.iter().filter(|(y, _)| *y > self.year).map(|(y, o)| match o {
            Order::Event(c) => {
                let mut v = serde_json::json!({"type": crate::events::TYPES[c.kind], "year": y});
                if let Some(r) = c.row { v["row"] = r.into(); }
                if let Some(s) = c.size { v["size"] = s.into(); }
                if let Some(m) = c.month { v["month"] = m.into(); }
                if let Some(s) = c.settlement { v["settlement"] = s.into(); }
                if let Some(r) = c.rise { v["how"] = if r { "rise" } else { "sink" }.into(); }
                v
            }
            Order::Realm(RealmCommand::Unrest { realm, amount }) => serde_json::json!({"type": "unrest", "year": y, "realm": realm, "amount": amount}),
            Order::Realm(RealmCommand::War { realm, against }) => serde_json::json!({"type": "war", "year": y, "realm": realm, "against": against}),
            Order::Realm(RealmCommand::Prophet { settlement }) => serde_json::json!({"type": "prophet", "year": y, "settlement": settlement}),
        }).collect()
    }

    /// Plausible places for an event of a kind, likeliest first.
    pub fn sites(&mut self, kind: &str) -> Result<serde_json::Value, String> {
        let pop = self.peoples.people.pop.clone();
        let env = Env { bundle: self.bundle, w: &self.world, magic: &mut self.magic,
                        towns: Some(&mut self.settlements), routes: self.trade.as_ref().map(|t| t.routes.as_slice()), pop: &pop };
        let found = self.events.sites(kind, &env)?;
        let top = found.iter().map(|x| x.1).fold(0.0f64, f64::max);
        let top = if top > 0.0 { top } else { 1.0 };
        let w = &self.world;
        Ok(serde_json::Value::Array(found.into_iter().map(|(row, x, label, town)| {
            let label = town.and_then(|i| self.town_names.get(i).and_then(|n| n.as_ref()).map(|n| n.name.clone())).unwrap_or(label);
            let mut v = serde_json::json!({"row": row, "lat": (w.lat[row] * 1000.0).round() / 1000.0,
                "lon": (w.lon[row] * 1000.0).round() / 1000.0, "weight": (x / top * 10000.0).round() / 10000.0, "label": label});
            if let Some(i) = town {
                v["settlement"] = i.into();
            }
            v
        }).collect()))
    }

    pub fn order(&mut self, year: i64, order: Order) -> Result<(), String> {
        if year <= self.year {
            return Err(format!("an order's year must be after {}; to change the past, branch", self.year));
        }
        self.orders.push((year, order));
        Ok(())
    }

    /// One year, in the order of the Python engine's `step` (the parts not joined yet are left out).
    pub fn step(&mut self) {
        let year = self.year + 1;
        let size = self.world.size;
        self.magic.step(&self.world, year, &self.peoples.people.pop);
        let events_now: Vec<Command> = self.orders.iter().filter(|(y, _)| *y == year)
            .filter_map(|(_, o)| if let Order::Event(c) = o { Some(c.clone()) } else { None }).collect();
        let realms_now: Vec<RealmCommand> = self.orders.iter().filter(|(y, _)| *y == year)
            .filter_map(|(_, o)| if let Order::Realm(c) = o { Some(c.clone()) } else { None }).collect();
        let pop = self.peoples.people.pop.clone();
        let mut conditions = {
            let mut env = Env { bundle: self.bundle, w: &self.world, magic: &mut self.magic,
                                towns: Some(&mut self.settlements), routes: self.trade.as_ref().map(|t| t.routes.as_slice()), pop: &pop };
            self.events.step(year, &mut env, &events_now)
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
        self.disease_apply(year, &mut conditions);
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
        let sea = self.seafaring.as_ref().map(|s| s.level.as_slice());
        self.peoples.step(&self.world, year, &mut self.comm, Some(&conditions), sea);
        if let Some(m) = &mut self.mining {
            let strength = self.scenario.magic.enabled.then_some(self.magic.strength.as_slice());
            let (tongues, world) = (&self.tongues, &self.world);
            let named = |s: usize, row: usize| tongues.place_name(s, row).or_else(|| tongues.local_name(world, row));
            m.step(&self.world, year, &mut self.peoples, strength, &named);
        }
        let below = self.mining.as_ref().map(|m| m.under.as_slice());
        self.looks.step(year, &self.peoples.last_settled, &self.peoples.people.pop, &self.peoples.people.farming, below);
        {
            let env = Env { bundle: self.bundle, w: &self.world, magic: &mut self.magic, towns: None, routes: None,
                            pop: &pop };
            self.events.after(year, &env, Some(&self.peoples.last_killed), Some(&self.peoples.last_starved),
                              Some(&self.peoples.last_unborn));
        }
        self.change_land(year);
        self.slow_land(year);
        let below = self.mining.as_ref().map(|m| m.under.as_slice());
        let folk = Folk { pop: &self.peoples.people.pop, farming: &self.peoples.people.farming,
                          soil: Some(&self.peoples.people.soil), below };
        self.settlements.step(year, &folk, None);
        self.name_towns(year);
        if let Some(t) = &mut self.trade {
            // what trade is helped by is read only in the year its routes are drawn anew
            let drawn = year % crate::trade::EVERY == 0;
            let ships: Option<Vec<i32>> = self.seafaring.as_ref().filter(|_| drawn)
                .map(|s| s.row_level(&self.peoples.people.pop).iter().map(|&v| v as i32).collect());
            let open = self.seafaring.as_ref().filter(|_| drawn).map(|s| s.open_edges(&self.world, &self.peoples.people.pop));
            let (mobility, sea) = self.economy.as_ref().filter(|_| drawn)
                .map_or((None, None), |e| (Some(e.effect("mobility")), Some(e.effect("sea"))));
            let makes: Option<(Vec<f64>, Vec<f64>)> = self.economy.as_ref().filter(|_| drawn).map(|e| {
                (e.sup.iter().flat_map(|r| r.iter().map(|&v| v as f64)).collect(), e.worth().to_vec())
            });
            let tunnels = self.mining.as_ref().filter(|m| drawn && m.open.iter().any(|&o| o)).map(|m| m.tunnels(&self.world));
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
            let (happened, changed) = h.step(self.climate.as_ref(), year, &mut self.shape);
            self.hazard_news(year, &happened);
            if changed {
                self.adopt(year, "river_moved");
            }
        }
        self.fell_now(year);
        self.world_news(year);
        self.disease_step(year);
        self.woods.step(&self.world, &self.peoples.people.pop, &self.peoples.people.farming);
        if self.scenario.kingdoms.enabled {
            if let Some(t) = &self.trade {
                let names: Vec<String> = self.scenario.species.iter().map(|s| s.name.clone()).collect();
                self.woods.tell(&self.world, year, &mut self.realms, &t.territory, &self.peoples.people.pop, &names);
            }
        }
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
            let told_of = &self.woods.told;
            let told = |r: usize, s: usize| told_of.get(&format!("people:{r}:{s}")).copied();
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
            self.realms.step(&self.world, year, &mut now, &realms_now);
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
        self.culture_step(year);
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

    /// Culture reads the history as plain values: the realms, rulers, faiths and the annals as far as written.
    fn culture_step(&mut self, year: i64) {
        let r = &self.realms;
        for rec in &r.annals.log[self.log_values.len()..] {
            self.log_values.push(json!({"id": rec.id, "year": rec.year, "kind": rec.kind, "realms": rec.realms,
                "rulers": rec.rulers, "faiths": rec.faiths, "settlements": rec.settlements, "events": rec.events,
                "figures": rec.figures, "why": rec.why, "causes": rec.causes}));
        }
        let realms: Vec<serde_json::Value> = r.realms.iter().enumerate().map(|(i, x)| json!({"id": i,
            "ended": x.ended, "capital": x.capital, "species": x.species, "titles": x.titles, "parent": x.parent,
            "meaning": x.meaning, "lang_id": x.lang_id, "rulers": x.rulers, "first_capital": x.first_capital,
            "faith": x.faith})).collect();
        let rulers: Vec<serde_json::Value> = r.rulers.iter().enumerate()
            .map(|(i, x)| json!({"id": i, "meaning": x.meaning, "traits": {"zeal": x.traits[3]}})).collect();
        let faiths: Vec<serde_json::Value> = r.belief.faiths.iter()
            .map(|f| json!({"worships": f.worships, "parent": f.parent})).collect();
        let lang_of = self.tongues.language_of();
        let languages = &self.tongues.languages;
        let parent: Vec<i64> = languages.iter().map(|l| l.parent).collect();
        let died: Vec<i64> = languages.iter().map(|l| l.died).collect();
        let family: Vec<usize> = (0..languages.len()).map(|l| self.tongues.family(l)).collect();
        let towns = &self.settlements.towns;
        let places: Vec<Place> = towns.iter().enumerate().filter(|(_, t)| t.living())
            .map(|(i, t)| Place { id: i, row: t.row, species: t.species, size: t.size, trade: t.trade }).collect();
        let (town_rows, town_species): (Vec<usize>, Vec<usize>) = towns.iter().map(|t| (t.row, t.species)).unzip();
        let contacts = self.trade.as_ref().map(|t| t.contacts(&self.comm));
        let styles: Vec<usize> = self.scenario.species.iter().map(|sp| crate::scenario::STYLES.iter().position(|&x| x == sp.settlement_style()).unwrap_or(0)).collect();
        let cx = Context {
            year, speech: Speech { lang_of: &lang_of, parent: &parent, died: &died, family: &family },
            rows: self.world.size, pop: &self.peoples.people.pop,
            farming: &self.peoples.people.farming.iter().map(|&f| f as f64).collect::<Vec<_>>(),
            tech: &self.peoples.people.tech, comm: &self.comm, places: &places, town_rows: &town_rows,
            town_species: &town_species, styles: &styles, owner: &r.owner, realms: &realms, rulers: &rulers, faiths: &faiths,
            log: &self.log_values, trade: contacts.as_deref(),
        };
        self.culture.step(&cx);
    }

    fn holding(realms: &Realms, on: bool, year: i64) -> impl Fn(usize) -> bool + '_ {
        move |r: usize| on && !realms.at_war(r).is_empty() && year > i64::MIN
    }

    fn disease_apply(&mut self, year: i64, conditions: &mut Conditions) {
        let Some(d) = &mut self.disease else { return };
        let kingdoms = self.scenario.kingdoms.enabled;
        let records = {
        let names = |i: usize| self.town_names.get(i).and_then(|n| n.as_ref()).map(|n| n.name.clone());
        let realms = &self.realms;
        let at_war = Self::holding(realms, kingdoms, year);
        let burning = |y: i64, row: usize| {
            realms.pending.iter().any(|p| p.ravage > 0.0 && p.when <= y && y <= p.until && p.rows.contains(&row))
        };
        let holding = Holding { owner: kingdoms.then_some(realms.owner.as_slice()), at_war: Some(&at_war),
                                ravaged: Some(&burning) };
        let routes = self.trade.as_ref().map_or(&[][..], |t| t.routes.as_slice());
        d.apply(&self.world, year, &self.settlements.towns, &names, routes, self.economy.as_ref(), &self.peoples,
                conditions, &holding);
            std::mem::take(&mut d.records)
        };
        for r in records {
            self.realms.annals.add(r);
        }
    }

    fn disease_step(&mut self, year: i64) {
        let Some(d) = &mut self.disease else { return };
        let kingdoms = self.scenario.kingdoms.enabled;
        let records = {
        let realms = &self.realms;
        let at_war = Self::holding(realms, kingdoms, year);
        let burning = |y: i64, row: usize| {
            realms.pending.iter().any(|p| p.ravage > 0.0 && p.when <= y && y <= p.until && p.rows.contains(&row))
        };
        let holding = Holding { owner: kingdoms.then_some(realms.owner.as_slice()), at_war: Some(&at_war),
                                ravaged: Some(&burning) };
        let routes = self.trade.as_ref().map_or(&[][..], |t| t.routes.as_slice());
        let territory = self.trade.as_ref().map(|t| t.territory.as_slice());
        d.step(&self.world, year, &self.settlements, routes, territory, self.economy.as_ref(), self.climate.as_ref(),
               &mut self.peoples, &mut self.comm, &holding);
            std::mem::take(&mut d.records)
        };
        for r in records {
            self.realms.annals.add(r);
        }
    }

    /// What the year's quakes, eruptions, floods and moved rivers do to the towns, and the annals of them.
    fn hazard_news(&mut self, year: i64, happened: &[Hazard]) {
        for e in happened {
            let kind = match e.kind {
                HazardKind::Quake => "earthquake",
                HazardKind::Eruption => "eruption",
                HazardKind::Flood => "flood",
                HazardKind::RiverMoved => "river_moved",
            };
            let cause = Cause { kind: kind.to_string(), event: None, annal: None, realm: None, from: None };
            let (mut destroyed, mut struck) = (Vec::new(), 0);
            if !e.town.is_empty() {
                let draws = Draws::new(self.seed, &format!("hazards.town.{kind}"), year, 0);
                for (k, &row) in e.rows.iter().enumerate() {
                    let Some(i) = self.settlements.at_row[row] else { continue };
                    if draws.uniform(i as u64) < e.town[k] {
                        if self.settlements.destroy(i, year, &cause, "destroyed") {
                            destroyed.push(i);
                        }
                    } else {
                        self.settlements.strike(i, (3.0 * e.share[k]).min(1.0), year, &cause);
                        struck += 1;
                    }
                }
            }
            if matches!(e.kind, HazardKind::RiverMoved) {
                for &r in &e.old {
                    if let Some(i) = self.settlements.at_row[r] {
                        self.settlements.strike(i, 0.1, year, &cause);
                        struck += 1;
                    }
                }
            }
            let near = self.settlements.nearest(&self.world, e.row, Some(300.0));
            if self.scenario.kingdoms.enabled {
                let w = &self.world;
                let mut figures = json!({"lat": (w.lat[e.row] * 10.0).round() / 10.0, "lon": (w.lon[e.row] * 10.0).round() / 10.0,
                    "row": e.row, "killed": e.killed.round() as i64, "rows": e.rows.len(), "struck": struck,
                    "settlements_destroyed": destroyed.len()});
                match e.kind {
                    HazardKind::Quake => figures["magnitude"] = json!((e.size * 10.0).round() / 10.0),
                    HazardKind::Eruption => figures["vei"] = json!(e.size as i64),
                    HazardKind::Flood => {
                        figures["size"] = json!((e.size * 10.0).round() / 10.0);
                        figures["river_m3s"] = json!(w.river_q[e.row].round() as i64);
                    }
                    HazardKind::RiverMoved => {
                        figures["to_row"] = json!(e.to_row);
                        figures["from_row"] = json!(w.down[e.row]);
                    }
                }
                let mut towns = destroyed.clone();
                if let Some(n) = near {
                    figures["near"] = json!(n);
                    towns.push(n);
                    towns.sort_unstable();
                    towns.dedup();
                }
                self.realms.annals.add(Record { year, kind, settlements: towns, figures, ..Record::default() });
            }
        }
    }

    fn make_world(&self) -> World {
        let drowned: Vec<usize> = self.drowned.iter().copied().collect();
        let raised: Vec<(usize, usize)> = self.raised.iter().copied().collect();
        self.base.changed(self.bundle, &drowned, &raised, Some(&self.shape))
    }

    /// The land now differs from `self.world` (a shape changed): people of rows gone under flee to the dry land
    /// left them or are lost, places there sink, risen ruins come back, and every part reads the new land.
    fn adopt(&mut self, year: i64, cause: &'static str) -> (f64, f64, Vec<usize>) {
        let new = self.make_world();
        let down: Vec<usize> = (0..new.size).filter(|&r| new.drowned[r] && !self.world.drowned[r]).collect();
        let up: Vec<usize> = (0..new.size).filter(|&r| self.world.drowned[r] && !new.drowned[r]).collect();
        let (mut fled, mut lost, mut towns) = (0.0, 0.0, Vec::new());
        if !down.is_empty() {
            let moves = Events::flight(&self.world, &down);
            (fled, lost) = self.flee(&moves);
            let (living, _) = self.settlements.drown(&down, year, -1);
            let _ = cause;
            towns = living;
        }
        self.world = new;
        self.reland();
        if !up.is_empty() {
            self.settlements.risen(&up, year);
        }
        self.fell_now(year);
        if let Some(t) = &mut self.trade {
            t.prune(&self.world, &mut self.settlements);
        }
        self.cross();
        (fled, lost, towns)
    }

    fn cross(&mut self) {
        if let Some(sea) = &self.seafaring {
            let open = sea.open_edges(&self.world, &self.peoples.people.pop);
            self.tongues.set_crossable(Some(open));
        }
    }

    /// The slow changes of the land (glaciers, deltas, coasts), when due.
    fn slow_land(&mut self, year: i64) {
        let Some(lc) = &self.landchange else { return };
        if !lc.due(year) {
            return;
        }
        let next = lc.advance(self.base, self.climate.as_ref(), year, &self.shape, &self.world.drowned);
        if next == self.shape {
            return;
        }
        self.shape = next;
        self.adopt(year, "coast_lost");
    }

    /// People of each (row, destination) go there with their community, ships and farming; destination -1: lost.
    fn flee(&mut self, moves: &[(usize, i64)]) -> (f64, f64) {
        let size = self.world.size;
        let species = self.scenario.species.len();
        let (mut fled, mut lost) = (0.0, 0.0);
        for &(row, dst) in moves {
            for s in 0..species {
                let people = self.peoples.people.pop[s * size + row];
                if people <= 0.0 {
                    continue;
                }
                if dst < 0 {
                    self.peoples.people.pop[s * size + row] = 0.0;
                    lost += people;
                    continue;
                }
                let dst = dst as usize;
                let was_empty = self.peoples.people.pop[s * size + dst] <= 0.0;
                self.peoples.move_party(s, row, dst, people);
                self.peoples.people.pop[s * size + row] = 0.0;
                if was_empty || self.comm[s * size + dst] < 0 {
                    self.comm[s * size + dst] = self.comm[s * size + row];
                }
                if let Some(sea) = &mut self.seafaring {
                    if sea.level[s * size + row] > sea.level[s * size + dst] {
                        sea.level[s * size + dst] = sea.level[s * size + row];
                        sea.since[s * size + dst] = sea.since[s * size + row];
                    }
                }
                fled += people;
            }
            for s in 0..species {
                self.comm[s * size + row] = -1;
            }
        }
        (fled, lost)
    }

    /// This year's sunderings: land sinks or rises, with the people and places on it.
    fn change_land(&mut self, year: i64) {
        let changes = self.events.take_land();
        if changes.is_empty() {
            self.fell_now(year);
            return;
        }
        let mut notes: Vec<Sundering> = Vec::new();
        let old_world = self.world.clone();
        for change in &changes {
            let eid = change.event;
            if !change.rise {
                let moves: Vec<(usize, i64)> = change.flee.iter().copied().filter(|(r, _)| !self.drowned.contains(r)).collect();
                let (fled, lost) = self.flee(&moves);
                let sunk: Vec<usize> = change.sink.iter().copied().filter(|r| !self.drowned.contains(r)).collect();
                self.drowned.extend(sunk.iter().copied());
                let (living, ruins) = self.settlements.drown(&sunk, year, eid as i64);
                if lost > 0.0 {
                    if let Some(a) = self.events.active.iter_mut().find(|a| a.id == eid) {
                        a.killed += lost;
                    }
                }
                if let Some(ev) = self.events.log.get_mut(eid) {
                    let add = |m: &mut serde_json::Map<String, serde_json::Value>, k: &str, v: i64| {
                        let was = m.get(k).and_then(|x| x.as_i64()).unwrap_or(0);
                        m.insert(k.to_string(), json!(was + v));
                    };
                    add(&mut ev.effects, "fled", fled.round() as i64);
                    if lost > 0.0 {
                        for k in ["killed", "deaths", "lost_with_land"] {
                            add(&mut ev.effects, k, lost.round() as i64);
                        }
                    }
                    ev.effects.insert("towns_drowned".into(), json!(living.len()));
                    ev.effects.insert("ruins_drowned".into(), json!(ruins.len()));
                    notes.push(Sundering { event: eid, how: "sink".into(), rows: sunk, towns: living,
                                           name: ev.name.clone(), fled: json!(fled.round() as i64),
                                           deaths: json!(lost.round() as i64) });
                }
            } else {
                let up: Vec<usize> = change.up.iter().copied().filter(|r| self.drowned.contains(r)).collect();
                for r in &up {
                    self.drowned.remove(r);
                }
                self.raised.extend(change.raise.iter().map(|&(a, b)| (a.min(b), a.max(b))));
                let rose = self.settlements.risen(&up, year);
                if let Some(ev) = self.events.log.get_mut(eid) {
                    ev.effects.insert("ruins_risen".into(), json!(rose.len()));
                    notes.push(Sundering { event: eid, how: "rise".into(), rows: up, towns: rose, name: ev.name.clone(),
                                           fled: json!(0), deaths: json!(0) });
                }
            }
        }
        let drowned = &self.drowned;
        self.raised.retain(|p| !drowned.contains(&p.0) && !drowned.contains(&p.1));
        if self.scenario.kingdoms.enabled {
            let territory = self.trade.as_ref().map(|t| t.territory.as_slice());
            self.realms.sundered(&old_world, year, &notes, territory);
        }
        self.world = self.make_world();
        self.reland();
        if let Some(t) = &mut self.trade {
            t.prune(&self.world, &mut self.settlements);
        }
        self.cross();
        self.fell_now(year);
    }

    /// Towns destroyed or drowned this year leave their realms and routes at once.
    fn fell_now(&mut self, year: i64) {
        let gone = std::mem::take(&mut self.settlements.gone_now);
        if gone.is_empty() {
            return;
        }
        if self.scenario.kingdoms.enabled {
            let size = self.world.size;
            let spoken = Spoken::new(&self.tongues, &self.comm, size, self.seed);
            let events = &self.events;
            let event_name = |e: usize| events.log.get(e).map(|ev| ev.name.clone());
            let mining = &self.mining;
            let walls = |row: usize, pop: &[f64]| mining.as_ref().map_or(1.0, |m| m.defence(row, pop));
            let (need, wooded, cleared) = (&self.woods.need, &self.woods.wooded, &self.woods.cleared);
            let told_of = &self.woods.told;
            let told = |r: usize, s: usize| told_of.get(&format!("people:{r}:{s}")).copied();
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
                woods: Some(Felled { need, wooded, cleared, told: &told }),
                namer: &spoken,
            };
            self.realms.fell_now(&self.world, year, &gone, &mut now);
        }
        if let Some(t) = &mut self.trade {
            t.prune(&self.world, &mut self.settlements);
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
                if n >= 0 && self.tongues.names[n as usize].dormant < 0 {
                    let name = &self.tongues.names[n as usize];
                    let language: serde_json::Value = if name.lang >= 0 {
                        self.tongues.languages[name.lang as usize].name.clone().into()
                    } else {
                        serde_json::Value::Null
                    };
                    self.town_names[i] = Some(Naming { year, name: self.tongues.spell_name(&name.form, name.found),
                                                       meaning: name.meaning.clone().into(), language });
                    break;
                }
            }
        }
    }

    /// Every part reads the land as it is now (`self.world` already is).
    fn reland(&mut self) {
        self.land_version += 1;
        self.culture.reland(&self.world, self.bundle);
        self.events.reland(&self.world);
        self.peoples.reland(&self.world);
        self.looks.reland(&self.world);
        self.settlements.reland(self.bundle, &self.world);
        let all = self.bundle.f32s("lake_fraction");
        let lake: Vec<f64> = self.world.cells.iter().map(|&c| all[c as usize] as f64).collect();
        self.tongues.reland(&self.world, &lake);
        if let Some(t) = &mut self.trade {
            t.reland(&self.world);
        }
        if let Some(sea) = &mut self.seafaring {
            let lanes = sea.lanes.changed(&self.world);
            sea.reland(&self.world, lanes);
        }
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

    /// What the teller reads of the history as it stands (Teller in sim/chronicle.py).
    pub fn book(&self) -> std::sync::Arc<crate::chronicle::Book> {
        let rs = &self.realms;
        // the book is what a year's end leaves; until the history moves, one will do for every question
        let key = [self.year, self.log_values.len() as i64, rs.rulers.len() as i64, rs.realms.len() as i64,
                   self.settlements.towns.len() as i64, self.events.log.len() as i64, self.land_version as i64];
        if let Some((k, b)) = &*self.book_cache.borrow() {
            if *k == key {
                return b.clone();
            }
        }
        let made = std::sync::Arc::new(self.make_book());
        *self.book_cache.borrow_mut() = Some((key, made.clone()));
        made
    }

    fn make_book(&self) -> crate::chronicle::Book {
        let rs = &self.realms;
        let realms: Vec<serde_json::Value> = rs.realms.iter().enumerate().map(|(i, x)| {
            json!({"id": i, "name": x.name, "titles": x.titles.iter().map(|(y, k)| json!([y, k])).collect::<Vec<_>>(),
                "peak_towns": x.peak_towns, "rulers": x.rulers, "ended": x.ended,
                "regime_log": x.order.regime_log.iter().map(|(y, k)| json!([y, k])).collect::<Vec<_>>()})
        }).collect();
        let mut book = crate::chronicle::Book {
            seed: self.seed,
            log: self.log_values.clone(),
            realms,
            rulers: (0..rs.rulers.len()).map(|i| crate::snapshot::ruler_detail(rs, i)).collect(),
            faiths: crate::snapshot::faiths_list(rs),
            lifespan: self.scenario.species.iter().map(|s| s.lifespan).collect(),
            town_names: (0..self.settlements.towns.len())
                .map(|i| self.town_names.get(i).and_then(|n| n.as_ref()).map(|n| n.name.clone()).unwrap_or_default())
                .collect(),
            town_named: (0..self.settlements.towns.len())
                .map(|i| self.town_names.get(i).and_then(|n| n.as_ref()).map_or(-1, |n| n.year)).collect(),
            events: crate::views::events(self, None, usize::MAX).as_array().cloned().unwrap_or_default(),
            species: self.scenario.species.iter().map(|s| s.name.clone()).collect(),
            xyz: self.world.xyz.clone(),
            town_rows: self.settlements.towns.iter().map(|t| t.row).collect(),
            ..Default::default()
        };
        book.index();
        book
    }

    /// The land as it stands now, for frames to share.
    pub fn ground(&self) -> crate::frames::Ground {
        crate::frames::Ground {
            cells: self.world.cells.clone(),
            area_km2: self.world.area_km2.clone(),
            drowned: self.world.drowned.clone(),
            risen_cells: self.world.risen_cells.clone(),
            changed: !self.world.risen_cells.is_empty() || self.world.drowned != self.base.drowned,
            version: self.land_version,
            bundle_cells: self.bundle.cells,
        }
    }

    /// The present, as the viewer reads it (Simulation.frame in Python).
    pub fn frame(&self, ground: std::sync::Arc<crate::frames::Ground>) -> crate::frames::Frame {
        let p = &self.peoples.people;
        let rows = self.world.size;
        let species = p.pop.len() / rows.max(1);
        let byte = |x: f32| (x.clamp(0.0, 1.0) * 255.0).round_ties_even() as u8;
        let of = self.tongues.language_of();
        let people: Vec<f64> = (0..species).map(|s| p.pop[s * rows..(s + 1) * rows].iter().sum()).collect();
        let total: f64 = people.iter().sum();
        let farmers: f64 = p.pop.iter().zip(&p.farming).map(|(a, &f)| a * f64::from(f)).sum();
        crate::frames::Frame {
            year: self.year,
            ground,
            species,
            pop: p.pop.iter().map(|&v| v as f32).collect(),
            farming: p.farming.iter().map(|&f| byte(f)).collect(),
            language: self.comm.iter().map(|&c| if c >= 0 { of[c as usize] as i32 } else { -1 }).collect(),
            farmed_since: p.farmed_since.clone(),
            people,
            farming_share: farmers / total.max(1.0),
            econ: self.economy.as_ref().map(|eco| {
                let ids: Vec<usize> = self.settlements.towns.iter().enumerate().filter(|(_, t)| t.living()).map(|(i, _)| i).collect();
                let techs = crate::goods::tables().techs.len();
                let know: Vec<Vec<bool>> = ids.iter().map(|&i| eco.known.get(i).cloned().unwrap_or_else(|| vec![false; techs])).collect();
                let mut tech_places = vec![0u32; techs];
                for k in &know {
                    for (t, &b) in k.iter().enumerate() {
                        tech_places[t] += u32::from(b);
                    }
                }
                let mut hinterland = vec![65535u16; rows];
                if ids.len() < 65535 {
                    if let Some(t) = &self.trade {
                        let at: std::collections::BTreeMap<usize, usize> = ids.iter().enumerate().map(|(k, &i)| (i, k)).collect();
                        for (r, place) in t.territory.iter().enumerate().take(rows) {
                            if let Some(k) = place.and_then(|pl| at.get(&pl)) {
                                hinterland[r] = *k as u16;
                            }
                        }
                    }
                }
                crate::frames::EconFrame {
                    wealth: ids.iter().map(|&i| (eco.wealth.get(i).copied().unwrap_or(0.5).clamp(0.0, 1.0) * 255.0).round_ties_even() as u8).collect(),
                    hinterland, know, tech_places, counts: eco.counts.clone(), lost: eco.lost,
                }
            }),
            places: self.settlements.towns.iter().filter(|t| t.living()).count(),
            languages: {
                let langs = &self.tongues.languages;
                let mut count = vec![0.0f64; langs.len()];
                for (k, &c) in self.comm.iter().enumerate() {
                    if c >= 0 {
                        let l = of[c as usize];
                        if l >= 0 {
                            count[l as usize] += p.pop[k];
                        }
                    }
                }
                let mut communities = vec![0usize; langs.len()];
                for &c in self.tongues.living.keys() {
                    let l = self.tongues.comms[c].lang;
                    if l >= 0 {
                        communities[l as usize] += 1;
                    }
                }
                (0..langs.len()).filter(|&l| langs[l].died < 0).map(|l| {
                    json!({"id": l, "name": langs[l].name, "species": langs[l].species,
                        "speakers": count[l].round_ties_even() as i64, "family": self.tongues.family(l),
                        "communities": communities[l], "since": langs[l].born})
                }).collect()
            },
            towns: self.settlements.towns.iter().enumerate().filter(|(_, t)| t.living()).map(|(i, t)| {
                crate::frames::Place { id: i, row: t.row, size: t.size as f32,
                    name: self.town_names.get(i).and_then(|n| n.as_ref()).map(|n| n.name.clone()) }
            }).collect(),
            routes: self.trade.as_ref().map(|t| {
                let mut start = vec![0i32];
                let mut path = Vec::new();
                for r in &t.routes {
                    path.extend_from_slice(&r.path);
                    start.push(path.len() as i32);
                }
                crate::frames::Routes {
                    a: t.routes.iter().map(|r| r.a as i32).collect(),
                    b: t.routes.iter().map(|r| r.b as i32).collect(),
                    flow: t.routes.iter().map(|r| r.flow as f32).collect(),
                    sea: t.routes.iter().map(|r| r.sea).collect(),
                    lane: t.routes.iter().map(|r| r.lane).collect(),
                    path_start: start,
                    path,
                }
            }),
            magic: self.magic.strength.iter().map(|&v| byte(v as f32)).collect(),
            strain: self.magic.strain.iter().map(|&v| byte(v)).collect(),
            cleared: Some(self.woods.cleared.iter().map(|&v| (v * 255.0).round_ties_even() as u8).collect()),
            sea: self.seafaring.as_ref().map(|s| s.row_level(&p.pop)),
            sea_lanes: self.seafaring.as_ref().map_or(Vec::new(), |s| {
                s.lane_used.iter().enumerate().filter(|(_, &u)| u >= 0 && s.year - i64::from(u) <= 100).map(|(i, _)| i).collect()
            }),
            sea_summary: self.seafaring.as_ref().map(|s| {
                let rows = self.world.size;
                let stage: Vec<i64> = (0..self.scenario.species.len())
                    .map(|sp| s.level[sp * rows..][..rows].iter().map(|&x| i64::from(x)).max().unwrap_or(0).max(0))
                    .collect();
                let people: Vec<f64> = (0..4).map(|k| (0..self.scenario.species.len()).flat_map(|sp| (0..rows).map(move |l| (sp, l)))
                    .filter(|&(sp, l)| i64::from(s.level[sp * rows + l]) == k).map(|(sp, l)| p.pop[sp * rows + l]).sum()).collect();
                serde_json::json!({"stage": stage, "voyages": s.voyages, "people_by_stage": people})
            }),
            mining: self.mining.as_ref().map(|m| {
                (m.under.iter().map(|&v| byte(v as f32)).collect(), m.output.iter().map(|&v| byte(v as f32)).collect())
            }),
            standing: self.scenario.kingdoms.enabled.then(|| {
                (crate::snapshot::realms_list(&self.realms, None), crate::snapshot::faiths_living(&self.realms))
            }),
            realms: self.scenario.kingdoms.enabled.then(|| {
                let terr = self.trade.as_ref().map(|t| t.territory.as_slice()).unwrap_or(&[]);
                let (mut owner, mut faith) = (vec![-1i16; rows], vec![-1i16; rows]);
                for (k, t) in terr.iter().enumerate().take(rows) {
                    if let Some(place) = *t {
                        if place < self.realms.owner.len() {
                            owner[k] = self.realms.owner[place].clamp(-1, i16::MAX as i64) as i16;
                        }
                        if place < self.realms.belief.held.len() {
                            faith[k] = self.realms.belief.held[place].clamp(-1, i16::MAX as i32) as i16;
                        }
                    }
                }
                if self.scenario.mechanisms.claims {
                    self.claim(&mut owner);
                }
                (owner, faith)
            }),
        }
    }

    /// With `mechanisms.claims`, a realm claims the land round the places it holds: rows no town's market serves are taken
    /// by the nearest realm (up to `CLAIM_HOPS` rows away) whose people can live there. A reading of the year, not state:
    /// nothing in the history reads it. [DA]
    pub fn claim(&self, owner: &mut [i16]) {
        const CLAIM_HOPS: usize = 5;
        const CLAIM_HABITAT: f64 = 0.3;
        let (w, rows) = (&self.world, self.world.size);
        let mut front: Vec<usize> = (0..rows).filter(|&l| owner[l] >= 0).collect();
        for _ in 0..CLAIM_HOPS {
            let mut next = Vec::new();
            for &l in &front {
                let o = owner[l];
                let Some(realm) = self.realms.realms.get(o as usize) else { continue };
                for e in &w.edges[w.edge_start[l]..w.edge_start[l + 1]] {
                    let d = e.dst as usize;
                    if !e.sea && owner[d] < 0 && w.area_km2[d] > 0.0 && self.peoples.land.hab[realm.species * rows + d] >= CLAIM_HABITAT {
                        owner[d] = o;
                        next.push(d);
                    }
                }
            }
            front = next;
        }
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

// What of the engine a save holds as state (docs/snapshot-plan.md); everything `Engine::new` makes from the scenario and
// the bundle is made again on load and checked by `state_all`.
crate::snap_part!(Engine<'a> {
    save: land_version, year, shape, drowned, raised, landchange, magic, events, looks, settlements, climate, hazards, woods,
          seafaring, mining, raids, disease, realms, town_names, comm;
    part: peoples, tongues, culture;
    opt: economy, trade;
    land: ;
    keep: seed, world;
    skip: scenario, bundle, base, book_cache, orders, log_values
});

impl Engine<'_> {
    /// The state of the history as bytes, between two years.
    pub fn state_save(&self) -> Vec<u8> {
        use crate::snap::Restore;
        let mut w = crate::snap::W::default();
        // (the tables that depend on the land are written only once the land has changed from what `Engine::new` made)
        w.1 = self.land_version > 0;
        w.0.push(w.1 as u8);
        self.save(&mut w);
        w.0
    }

    /// Read a state saved by `state_save` into an engine made by `Engine::new` for the same scenario, seed and bundle.
    pub fn state_load(&mut self, bytes: &[u8]) -> Result<(), String> {
        use crate::snap::Restore;
        let mut r = crate::snap::R::new(bytes);
        r.land = r.take(1)?[0] != 0;
        self.load(&mut r)?;
        if r.land {
            // (the land is made again from the sundering and rising that made it, not saved)
            self.world = self.make_world();
        }
        self.culture.see(&self.world);
        if r.at != bytes.len() {
            return Err("the saved state has more in it than this engine reads".into());
        }
        self.log_values.clear();
        *self.book_cache.borrow_mut() = None;
        Ok(())
    }

    /// `state_all`, part by part (to find which part differs when two engines should be the same history).
    pub fn state_parts(&self) -> Vec<(&'static str, Vec<u8>)> {
        use crate::snap::{Restore, W};
        fn one<T: Restore>(name: &'static str, x: &T) -> (&'static str, Vec<u8>) {
            let mut w = W::default();
            x.all(&mut w);
            (name, w.0)
        }
        vec![one("world", &self.world), one("land_version", &self.land_version), one("year", &self.year), one("shape", &self.shape),
             one("drowned", &self.drowned), one("raised", &self.raised), one("landchange", &self.landchange), one("magic", &self.magic),
             one("events", &self.events), one("looks", &self.looks), one("settlements", &self.settlements), one("climate", &self.climate),
             one("hazards", &self.hazards), one("woods", &self.woods), one("seafaring", &self.seafaring), one("mining", &self.mining),
             one("raids", &self.raids), one("disease", &self.disease), one("realms", &self.realms), one("town_names", &self.town_names),
             one("comm", &self.comm), one("peoples", &self.peoples), one("tongues", &self.tongues), one("culture", &self.culture),
             { let mut w = W::default(); crate::snap::opt_all(&self.economy, &mut w); ("economy", w.0) },
             { let mut w = W::default(); crate::snap::opt_all(&self.trade, &mut w); ("trade", w.0) }]
    }

    /// Everything that makes the state, saved fields and the ones made by `Engine::new` both: two engines are the same
    /// history when these are the same bytes.
    pub fn state_all(&self) -> Vec<u8> {
        use crate::snap::Restore;
        let mut w = crate::snap::W::default();
        self.all(&mut w);
        w.0
    }
}
