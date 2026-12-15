//! Characters: people who rise out of the history, with bonds and deeds (legacy/python/histsim/sim/characters.py, where the rules
//! are told; docs/reference/characters-design.md). Not here yet: their cards (rarity, epithets, how a bond is told),
//! which only show what is here.

use std::collections::BTreeMap;

use serde_json::json;

use crate::annals::Record;
use crate::maths::{log, pow};
use crate::peoples::Conditions;
use crate::realms::{round_to, Now, Realms};
use crate::rng::{Draws, Stream};
use crate::world::World;

const EVERY: i64 = 5;
const SPAWN: f64 = 0.0025;
const SPAWN_MIN_SIZE: f64 = 150.0;
const ADULT: f64 = 22.0;
const PRIME_END: f64 = 0.85;
const WORKS: f64 = 0.05;
const HERO_MIGHT: f64 = 0.06;
const MAGE_MIGHT: f64 = 0.04;
const REVOLT: f64 = 0.012;
const LAW: f64 = 0.02;
const HEAL: f64 = 0.3;
const WEALTH_PATRON: f64 = 0.04;
const MARRY_PEACE: f64 = 0.25;
const MARRY_FRIENDS: f64 = 0.03;
const KIN_MAX: usize = 6;
const PLOT_AT: f64 = 0.45;
const COUP_CHAR: f64 = 0.03;
const PLOTTERS: [&str; 3] = ["treacherous", "restless", "proud"];
const DEFECT: f64 = 0.04;
const BOND_DECAY: f64 = 0.03;
const GRUDGE_WAR: f64 = 0.2;
const GRUDGE_TAKEN: f64 = 0.22;
const GRUDGE_PEACE: f64 = 0.75;
const GRUDGE_MARRIAGE: f64 = 0.5;
const GRUDGE_DECAY: f64 = 0.025;
const GRUDGE_MAX: f64 = 1.5;
const BOND_MAX: f64 = 2.0;
const HEIR_NAME: f64 = 0.35;
const HEIR_GAP: (f64, f64) = (0.2, 0.45);
const HEIR_FROM: f64 = 0.35;
const SKILL_TURN: f64 = 0.03;
const SKILL_DEED: f64 = 0.06;
const SKILL_MAX: f64 = 1.0;
const SKILL_FORCE: f64 = 0.4;

/// (the names of `Person::attrs`, in order)
pub const ATTRIBUTES: [&str; 8] = ["might", "cunning", "ambition", "mercy", "zeal", "curiosity", "charm", "wisdom"];
const MIGHT: usize = 0;
const AMBITION: usize = 2;
const MERCY: usize = 3;
const ZEAL: usize = 4;
const CURIOSITY: usize = 5;
const WISDOM: usize = 7;

pub const CALLINGS: [&str; 11] = ["scientist", "inventor", "revolutionary", "hero", "explorer", "mage", "prophet",
    "merchant", "healer", "maker", "lawgiver"];

fn leans(calling: &str) -> &'static [usize] {
    match calling {
        "scientist" => &[CURIOSITY, WISDOM],
        "inventor" => &[CURIOSITY, 1],
        "revolutionary" => &[AMBITION, 6],
        "hero" => &[MIGHT, AMBITION],
        "explorer" => &[CURIOSITY, MIGHT],
        "mage" => &[WISDOM, ZEAL],
        "prophet" => &[ZEAL, 6],
        "merchant" => &[1, 6],
        "healer" => &[MERCY, WISDOM],
        "maker" => &[6, CURIOSITY],
        "lawgiver" => &[WISDOM, MERCY],
        _ => &[],
    }
}

fn skill_area(calling: &str) -> &'static str {
    match calling {
        "scientist" | "inventor" => "learning",
        "hero" => "war",
        "mage" => "magic",
        "revolutionary" => "intrigue",
        "lawgiver" => "law",
        "merchant" => "trade",
        "maker" => "craft",
        "healer" => "healing",
        "prophet" => "faith",
        "explorer" => "sea",
        "heir" | "ruler" => "rule",
        _ => "",
    }
}

fn works_text(calling: &str, place: &str) -> String {
    match calling {
        "scientist" => format!("kept a school at {place}"),
        "inventor" => format!("made a device that spread from {place}"),
        "revolutionary" => format!("stirred the people of {place}"),
        "hero" => format!("defended {place}"),
        "explorer" => format!("went beyond the known lands from {place}"),
        "mage" => format!("worked a great spell at {place}"),
        "prophet" => format!("preached at {place}"),
        "merchant" => format!("opened a trading house at {place}"),
        "healer" => format!("nursed {place} through a bad year"),
        "maker" => format!("raised a monument at {place}"),
        "lawgiver" => format!("gave {place} its laws"),
        _ => format!("learned statecraft at the court of {place}"),
    }
}

/// The lines of traits: one option from each line chosen, never two from the same line.
const LINES: [&[&str]; 16] = [&["brave", "craven"], &["merciful", "cruel", "vengeful"], &["forgiving", "vengeful"],
    &["honest", "deceitful"], &["generous", "greedy"], &["humble", "proud"], &["patient", "rash"],
    &["devout", "sceptic"], &["trusting", "suspicious"], &["gregarious", "solitary"],
    &["content", "restless", "envious"], &["diligent", "idle"], &["calm", "wrathful"], &["loyal", "treacherous"],
    &["traditional", "inventive"], &["frail", "hardy"]];

fn force_of(calling: &str, trait_: &str) -> f64 {
    let all = match trait_ {
        "diligent" => 0.2,
        "idle" => -0.3,
        "hardy" => 0.1,
        "frail" => -0.1,
        _ => 0.0,
    };
    let own = match (calling, trait_) {
        ("hero", "brave") => 0.25,
        ("hero", "craven") => -0.3,
        ("hero", "rash" | "wrathful") => 0.1,
        ("scientist", "inventive") => 0.3,
        ("scientist", "traditional") => -0.15,
        ("scientist", "sceptic") => 0.1,
        ("scientist", "patient") => 0.15,
        ("scientist", "rash") => -0.1,
        ("inventor", "inventive") => 0.35,
        ("inventor", "traditional") => -0.2,
        ("inventor", "patient") => 0.1,
        ("merchant", "greedy" | "gregarious") => 0.15,
        ("merchant", "generous" | "honest") => 0.1,
        ("merchant", "deceitful") => 0.05,
        ("maker", "generous") => 0.15,
        ("maker", "gregarious") => 0.1,
        ("revolutionary", "restless" | "treacherous") => 0.2,
        ("revolutionary", "envious") => 0.15,
        ("revolutionary", "calm") => -0.15,
        ("lawgiver", "patient") => 0.2,
        ("lawgiver", "honest") => 0.15,
        ("lawgiver", "merciful" | "traditional") => 0.1,
        ("healer", "merciful") => 0.25,
        ("healer", "generous" | "patient") => 0.1,
        ("prophet", "devout") => 0.3,
        ("prophet", "gregarious") => 0.1,
        ("prophet", "sceptic") => -0.2,
        ("mage", "patient" | "devout") => 0.1,
        ("explorer", "restless") => 0.3,
        ("explorer", "brave") => 0.15,
        ("explorer", "content") => -0.2,
        _ => 0.0,
    };
    all + own
}

fn enmity(t: &str) -> f64 {
    match t {
        "merciful" => 0.7,
        "forgiving" => 0.8,
        "cruel" | "wrathful" => 1.3,
        "vengeful" => 1.4,
        "proud" => 1.15,
        "envious" => 1.2,
        "calm" => 0.85,
        "suspicious" => 1.1,
        _ => 1.0,
    }
}

fn trust(t: &str) -> f64 {
    match t {
        "trusting" => 1.2,
        "suspicious" | "deceitful" => 0.8,
        "loyal" => 1.3,
        "treacherous" => 0.7,
        "honest" | "gregarious" | "generous" => 1.1,
        "solitary" => 0.85,
        "greedy" => 0.9,
        _ => 1.0,
    }
}

fn fading(t: &str) -> f64 {
    match t {
        "vengeful" => 0.0,
        "forgiving" => 2.0,
        "patient" => 0.8,
        "wrathful" => 1.2,
        _ => 1.0,
    }
}

fn deed_weight(kind: &str) -> f64 {
    match kind {
        "battle won" | "marriage" | "law" | "conquered" => 1.5,
        "town taken" | "faith" | "sacked" | "crushed" => 2.0,
        "realm founded" | "coup" => 4.0,
        "rising" | "discovery" | "razed" | "defection" => 2.5,
        "joined" => 1.2,
        "war" | "heir" => 0.5,
        _ => 1.0,
    }
}

#[derive(Debug, Clone)]
pub struct Deed {
    pub year: i64,
    pub kind: String,
    pub text: String,
    pub annal: Option<usize>,
    pub weight: f64,
}

#[derive(Debug, Clone)]
pub struct Person {
    pub name: String,
    pub meaning: String,
    pub species: usize,
    pub calling: String,
    pub place: usize,
    pub row: usize,
    pub realm: Option<usize>,
    pub born: i64,
    pub died: Option<i64>,
    pub death_age: f64,
    /// might, cunning, ambition, mercy, zeal, curiosity, charm, wisdom
    pub attrs: [i64; 8],
    pub traits: Vec<String>,
    pub deeds: Vec<Deed>,
    pub score: f64,
    pub ruler: Option<usize>,
    pub male: bool,
    pub home: String,
    pub skill: BTreeMap<String, f64>,
    /// the realm whose throne this person is heir to
    pub heir_of: Option<usize>,
    /// (heirs) the ruling house
    pub house: String,
    /// the calling before the throne
    pub was: Option<String>,
}

impl Person {
    fn has(&self, t: &str) -> bool {
        self.traits.iter().any(|x| x == t)
    }

    /// How well this person does the work of a calling.
    fn force(&self, calling: &str) -> f64 {
        let mut x = 1.0 + self.traits.iter().map(|t| force_of(calling, t)).sum::<f64>();
        x *= 1.0 + SKILL_FORCE * self.skill.get(skill_area(calling)).copied().unwrap_or(0.0);
        x.max(0.1)
    }

    fn practise(&mut self, area: &str, amount: f64) {
        let sk = self.skill.entry(area.to_string()).or_insert(0.0);
        *sk = round_to((*sk + amount).min(SKILL_MAX), 3);
    }

    fn deed(&mut self, year: i64, kind: &str, text: String, annal: Option<usize>) {
        if self.deeds.iter().any(|d| d.text == text) {
            return;
        }
        let same = self.deeds.iter().filter(|d| d.kind == kind).count();
        // the tenth of a kind counts for less than the first
        let weight = deed_weight(kind) / (1.0 + 0.6 * same as f64);
        self.deeds.push(Deed { year, kind: kind.to_string(), text, annal, weight });
        self.score = round_to(self.score + weight, 2);
    }

    fn active(&self, year: i64) -> bool {
        let age = (year - self.born) as f64;
        self.died.is_none() && age >= ADULT && age <= PRIME_END * self.death_age
    }
}

#[derive(Debug, Clone, Default)]
pub struct Bond {
    pub v: f64,
    pub why: Vec<String>,
    /// the year their houses married
    pub kin: Option<i64>,
}

/// What the characters read and move of the economy.
pub struct Minds<'a> {
    pub wealth: &'a [f64],
    pub ferment: &'a mut [i32],
    /// (technology, place, how) discovered of late
    pub recent: &'a [(usize, usize, u8)],
    /// (technology, place) the year each was learned
    pub since: &'a [Vec<i32>],
    pub tech_name: &'a dyn Fn(usize) -> String,
    pub patron: &'a mut BTreeMap<usize, f64>,
}

#[derive(Debug, Clone)]
pub struct Characters {
    seed: i64,
    rate: f64,
    lifespan: Vec<f64>,
    affinity: Vec<f64>,
    magic_on: bool,
    pub people: Vec<Person>,
    /// ruler → the first of the people who is that ruler
    rulers: BTreeMap<usize, usize>,
    /// (the lower, the higher) of two people
    pub bonds: BTreeMap<(usize, usize), Bond>,
    /// ill will between the houses of two realms, lasting beyond one ruler
    pub grudge: BTreeMap<(usize, usize), f64>,
    /// annals read so far, for deeds and for marriages
    pub cursor: usize,
    pub marry_cursor: usize,
    pub hero_power: BTreeMap<usize, f64>,
    pub healers: BTreeMap<usize, f64>,
    year: i64,
}

fn pair(a: usize, b: usize) -> (usize, usize) {
    (a.min(b), a.max(b))
}

fn place_name(now: &Now, place: usize) -> String {
    now.names.get(place).and_then(|n| n.as_ref()).map_or_else(|| "a town".to_string(), |n| n.name.clone())
}

impl Characters {
    pub fn new(seed: i64, rate: f64, lifespan: Vec<f64>, affinity: Vec<f64>, magic_on: bool) -> Characters {
        Characters {
            seed,
            rate,
            lifespan,
            affinity,
            magic_on,
            people: Vec::new(),
            rulers: BTreeMap::new(),
            bonds: BTreeMap::new(),
            grudge: BTreeMap::new(),
            cursor: 0,
            marry_cursor: 0,
            hero_power: BTreeMap::new(),
            healers: BTreeMap::new(),
            year: 0,
        }
    }

    /// Say that a person is now a ruler (a character taken from a saved state is entered here too).
    pub fn enthroned(&mut self, cid: usize) {
        if let Some(rid) = self.people[cid].ruler {
            let first = self.rulers.entry(rid).or_insert(cid);
            *first = (*first).min(cid);
        }
    }

    // ── rolling ──
    fn roll(&self, year: i64, key: usize, calling: &str) -> ([i64; 8], Vec<String>) {
        let draws = Draws::new(self.seed, "characters.attr", year, 0);
        let mut attrs: [i64; 8] = std::array::from_fn(|i| {
            let u = draws.uniform((key * 16 + i) as u64);
            ((5.5 + 3.2 * (u - 0.5) * 1.6 + 0.0).round_ties_even() as i64).clamp(1, 10)
        });
        for &a in leans(calling) {
            attrs[a] = (attrs[a] + 2).clamp(1, 10);
        }
        let mut g = Stream::new(self.seed, "characters.traits", year, key as i64);
        let mut lines: Vec<usize> = (0..LINES.len()).collect();
        g.shuffle(&mut lines);
        let mut traits: Vec<String> = Vec::new();
        for li in lines {
            if traits.len() >= 3 + (g.random() < 0.4) as usize {
                break;
            }
            let options: Vec<&str> = LINES[li].iter().copied().filter(|o| !traits.iter().any(|t| t == o)).collect();
            let w: Vec<f64> = options
                .iter()
                .map(|&o| {
                    let (might, mercy) = (attrs[MIGHT], attrs[MERCY]);
                    let no = (o == "craven" && might >= 9)
                        || (o == "brave" && might <= 2)
                        || (o == "idle" && attrs[AMBITION] >= 8)
                        || ((o == "cruel" || o == "vengeful") && mercy >= 8);
                    match o {
                        "merciful" => mercy as f64 / 5.0,
                        "cruel" => (11 - mercy) as f64 / 5.0,
                        "inventive" => 0.4 + attrs[CURIOSITY] as f64 / 5.0,
                        "devout" => 0.4 + attrs[ZEAL] as f64 / 5.0,
                        "wrathful" => {
                            if mercy > 4 {
                                1.0
                            } else {
                                1.6
                            }
                        }
                        _ => {
                            if no {
                                0.0
                            } else {
                                1.0
                            }
                        }
                    }
                })
                .collect();
            if w.iter().sum::<f64>() <= 0.0 {
                continue;
            }
            traits.push(options[g.weighted(&w)].to_string());
        }
        (attrs, traits)
    }

    // ── the people ──
    /// `given`: the attributes, traits and birth year of one who is already someone (a ruler, an heir).
    #[allow(clippy::too_many_arguments)]
    fn make(&mut self, year: i64, species: usize, calling: &str, row: usize, place: usize, realm: Option<usize>,
            ruler: Option<usize>, given: Option<([i64; 8], Vec<String>)>, born: Option<i64>, home: String, now: &Now)
            -> usize {
        let cid = self.people.len();
        let (attrs, traits) = given.unwrap_or_else(|| self.roll(year, cid, calling));
        let draws = Draws::new(self.seed, "characters.life", year, 0);
        let u: [f64; 3] = std::array::from_fn(|k| draws.uniform((cid * 8 + k) as u64));
        let span = self.lifespan[species];
        let age = born.map_or_else(
            || ADULT * pow(span / 60.0, 0.5) + u[0] * 0.25 * span,
            |b| (year - b) as f64,
        );
        let mut life = span * (0.55 + 0.6 * u[1]);
        if traits.iter().any(|t| t == "hardy") {
            life *= 1.2;
        }
        if traits.iter().any(|t| t == "frail") {
            life *= 0.8;
        }
        let language = now.namer.language(species, row);
        let (name, meaning) = now.namer.person(language, "characters.name", year, cid as u64);
        self.people.push(Person {
            name,
            meaning,
            species,
            calling: calling.to_string(),
            place,
            row,
            realm,
            born: born.unwrap_or_else(|| (year as f64 - age).round_ties_even() as i64),
            died: None,
            death_age: round_to(life.max(age + 3.0), 1),
            attrs,
            traits,
            deeds: Vec::new(),
            score: 0.0,
            ruler,
            male: u[2] < 0.5,
            home,
            skill: BTreeMap::new(),
            heir_of: None,
            house: String::new(),
            was: None,
        });
        self.enthroned(cid);
        cid
    }

    // ── a turn ──
    pub fn step(&mut self, w: &World, year: i64, realms: &mut Realms, now: &mut Now, mut minds: Option<Minds>) {
        self.year = year;
        if year.rem_euclid(EVERY) != 0 {
            return;
        }
        for c in &mut self.people {
            if c.died.is_none() && (year - c.born) as f64 >= c.death_age {
                c.died = Some(year);
            }
        }
        self.sync_rulers(year, realms, now);
        self.spawn(w, year, realms, now, minds.as_ref().map(|m| m.wealth));
        self.read_annals(year, realms, now);
        self.act(year, realms, now, minds.as_mut());
        if realms.politics.is_some() {
            self.marriages(year, realms, now);
            self.heirs(year, realms, now);
            self.plots(w, year, realms, now);
        }
        self.cool();
    }

    fn sync_rulers(&mut self, year: i64, realms: &Realms, now: &Now) {
        for rid in 0..realms.rulers.len() {
            let ruler = &realms.rulers[rid];
            // (a personal union: one person, one character)
            if self.rulers.contains_key(&rid) || ruler.twin.is_some_and(|t| self.rulers.contains_key(&t)) {
                continue;
            }
            let reign = ruler.died.unwrap_or(year) - ruler.crowned;
            let d = &ruler.deeds;
            let done = d.won + d.sacked + d.razed + d.crushed + d.joined + d.converted;
            if (done == 0 && reign < 25) || (ruler.died.is_none() && reign < 10) {
                continue;
            }
            let [martial, ambition, justice, zeal, cruelty, ability] = ruler.traits;
            let attrs = [
                1.0 + 9.0 * martial,
                1.0 + 9.0 * ((ambition + ability) / 2.0),
                1.0 + 9.0 * ambition,
                1.0 + 9.0 * (1.0 - cruelty),
                1.0 + 9.0 * zeal,
                5.0,
                1.0 + 9.0 * justice,
                1.0 + 9.0 * ability,
            ]
            .map(|v: f64| (v.round_ties_even() as i64).clamp(1, 10));
            let mut traits: Vec<String> = [
                (martial > 0.7, "brave"),
                (martial < 0.25, "craven"),
                (cruelty > 0.7, "cruel"),
                (cruelty < 0.25, "merciful"),
                (zeal > 0.7, "devout"),
                (justice > 0.7, "honest"),
                (ambition > 0.75, "proud"),
                (ability > 0.75, "diligent"),
            ]
            .iter()
            .filter(|x| x.0)
            .map(|x| x.1.to_string())
            .collect();
            if traits.is_empty() {
                traits.push("patient".to_string());
            }
            traits.truncate(4);
            let realm = &realms.realms[ruler.realm];
            let capital = realm.capital;
            let row = now.towns.towns[capital].row;
            let (species, born, crowned) = (ruler.species, ruler.born, ruler.crowned);
            let home = place_name(now, capital);
            let cid = self.make(year, species, "ruler", row, capital, Some(ruler.realm), Some(rid),
                                Some((attrs, traits)), Some(born), home, now);
            let c = &mut self.people[cid];
            c.death_age = ruler.death_age;
            (c.name, c.meaning, c.died) = (ruler.name.clone(), ruler.meaning.clone(), ruler.died);
            c.deed(crowned, "reign", format!("ruled {} for {} years", realm.name, reign.max(1)), None);
            for (kind, n, one, many) in [
                ("battle won", d.won, "won a battle", "won {n} battles"),
                ("sacked", d.sacked, "sacked a town", "sacked {n} towns"),
                ("razed", d.razed, "razed a town", "razed {n} towns"),
                ("crushed", d.crushed, "crushed a rising", "crushed {n} risings"),
                ("joined", d.joined, "brought a town into the realm", "brought {n} towns into the realm"),
            ] {
                if n == 0 {
                    continue;
                }
                let text = if n == 1 { one.to_string() } else { many.replace("{n}", &n.to_string()) };
                c.deed(year, kind, text, None);
                let weight = deed_weight(kind) * n.min(5) as f64 / 2.0;
                if let Some(last) = c.deeds.last_mut() {
                    last.weight = weight;
                }
                c.score = round_to(c.score + weight - deed_weight(kind), 2);
            }
        }
    }

    /// How readily a town's circumstances bring forth each calling.
    #[allow(clippy::too_many_arguments)]
    fn weights(&self, w: &World, i: usize, realms: &Realms, now: &Now, wealth: f64, trade: f64) -> [f64; 11] {
        let town = &now.towns.towns[i];
        let (size, row) = (town.size, town.row);
        let owner = usize::try_from(realms.owner.get(i).copied().unwrap_or(-1)).ok();
        let unrest = owner.map_or(0.0, |o| realms.realms[o].unrest);
        let war = owner.is_some_and(|o| !realms.at_war(o).is_empty()) as u8 as f64;
        let coast = w.coast[row] as u8 as f64;
        let big = (log(size.max(10.0) / 100.0) / std::f64::consts::LN_10).clamp(0.0, 2.0);
        let magic = now.magic.filter(|_| self.magic_on);
        let field = magic.map_or(0.0, |m| m[row]);
        let aff = self.affinity[town.species];
        let over = |x: bool| x as u8 as f64;
        [
            (0.3 + big) * (1.2 - war) * (0.5 + trade) * (0.5 + wealth),
            (0.3 + big) * (0.5 + wealth) * (0.5 + trade * 0.5) + 0.3 * over(unrest > 0.3),
            0.1 + 4.0 * unrest.clamp(0.0, 1.5),
            0.2 + 5.0 * war,
            0.1 + 1.5 * coast + 0.5 * over(size < 800.0),
            0.02 + 6.0 * field * aff * over(self.magic_on),
            0.2 + 1.0 * unrest.clamp(0.0, 1.2) + 0.5 * war,
            0.2 + trade * 1.5 + wealth,
            0.4 + 0.3 * big,
            0.1 + 1.8 * (wealth - 0.4).clamp(0.0, 1.0) + 0.3 * big,
            0.1 + 1.5 * (unrest - 0.2).clamp(0.0, 1.0) * over(size > 600.0),
        ]
    }

    fn spawn(&mut self, w: &World, year: i64, realms: &Realms, now: &Now, wealth: Option<&[f64]>) {
        let draws = Draws::new(self.seed, "characters.spawn", year, 0);
        let hits: Vec<usize> = (0..now.towns.towns.len())
            .filter(|&i| {
                let t = &now.towns.towns[i];
                t.abandoned < 0
                    && t.size >= SPAWN_MIN_SIZE
                    && draws.uniform(i as u64) < SPAWN * self.rate * (t.size / 500.0).sqrt() * EVERY as f64
            })
            .collect();
        let Some(&highest) = hits.iter().max() else { return };
        let wealth = wealth.filter(|x| x.len() > highest);
        let mut degree = vec![0usize; now.towns.towns.len()];
        for route in now.trade.map_or(&[][..], |t| t.0) {
            degree[route.a] += 1;
            degree[route.b] += 1;
        }
        let draws = Draws::new(self.seed, "characters.calling", year, 0);
        for i in hits {
            let trade = (degree[i] as f64 / 6.0).clamp(0.0, 2.0);
            let weights = self.weights(w, i, realms, now, wealth.map_or(0.5, |x| x[i]), trade);
            let total: f64 = weights.iter().sum();
            let mut run = 0.0;
            let cum = weights.map(|x| {
                run += x / total;
                run
            });
            let mark = draws.uniform(i as u64) * cum[10];
            let calling = CALLINGS[cum.iter().position(|&c| c >= mark).unwrap_or(10)];
            let (species, row) = (now.towns.towns[i].species, now.towns.towns[i].row);
            let owner = usize::try_from(realms.owner.get(i).copied().unwrap_or(-1)).ok();
            let home = place_name(now, i);
            self.make(year, species, calling, row, i, owner, None, None, None, home, now);
        }
    }

    // ── the annals ──
    fn grudge(&mut self, a: usize, b: usize, add: f64, keep: f64) {
        let key = pair(a, b);
        let v = (self.grudge.get(&key).copied().unwrap_or(0.0) * keep + add).min(GRUDGE_MAX);
        if v >= 0.03 {
            self.grudge.insert(key, round_to(v, 3));
        } else {
            self.grudge.remove(&key);
        }
    }

    fn bond(&mut self, a: usize, b: usize, delta: f64, why: &str, hurts: bool, year: i64) {
        if a == b {
            return;
        }
        let scale_of = |c: &Person| c.traits.iter().map(|t| if hurts { enmity(t) } else { trust(t) }).product::<f64>();
        let scale = (scale_of(&self.people[a]) * scale_of(&self.people[b])).sqrt();
        let rec = self.bonds.entry(pair(a, b)).or_default();
        rec.v = round_to((rec.v + delta * scale).clamp(-BOND_MAX, BOND_MAX), 3);
        let lead = format!("{why} (");
        if !rec.why.iter().any(|x| x.starts_with(&lead)) && rec.why.len() < 6 {
            rec.why.push(format!("{why} ({year})"));
        }
    }

    /// The living people of a realm: its ruler, and those of a calling active in it.
    fn of_realm(&self, realms: &Realms, r: usize, calling: Option<&str>) -> Vec<usize> {
        (0..self.people.len())
            .filter(|&i| {
                let c = &self.people[i];
                if c.died.is_some() || c.realm != Some(r) {
                    return false;
                }
                if c.calling == "ruler" {
                    realms.realms[r].ruler == c.ruler && calling.is_none_or(|x| x == "ruler")
                } else {
                    calling.is_none_or(|x| x == c.calling) && c.active(self.year)
                }
            })
            .collect()
    }

    fn read_annals(&mut self, year: i64, realms: &Realms, now: &Now) {
        let _ = year;
        let end = realms.annals.log.len();
        for rec in &realms.annals.log[self.cursor.min(end)..] {
            let of = &rec.realms;
            let two = of.len() == 2;
            match rec.kind {
                "war" if two => {
                    let (att, dfn) = (of[0], of[1]);
                    self.grudge(att, dfn, GRUDGE_WAR, 1.0);
                    let (ra, rd) = (self.of_realm(realms, att, None), self.of_realm(realms, dfn, None));
                    for &a in &ra {
                        for &b in &rd {
                            let both = self.people[a].calling == "ruler" && self.people[b].calling == "ruler";
                            let delta = if both { -0.35 } else { -0.12 };
                            self.bond(a, b, delta, "on opposite sides of a war", true, rec.year);
                        }
                    }
                    for group in [&ra, &rd] {
                        for &a in group {
                            for &b in group {
                                if a < b && self.people[a].calling != "ruler" && self.people[b].calling != "ruler" {
                                    self.bond(a, b, 0.1, "fought in the same war", false, rec.year);
                                }
                            }
                        }
                    }
                }
                "battle" if two => {
                    let winner = rec.figures["winner"].as_u64().map(|x| x as usize);
                    let draws = Draws::new(self.seed, "characters.credit", rec.year, 0);
                    for &r in of {
                        for cid in self.of_realm(realms, r, Some("hero")).into_iter().take(2) {
                            let u = draws.uniform((rec.id * 8 + cid % 8) as u64);
                            let c = &mut self.people[cid];
                            c.practise("war", SKILL_DEED);
                            let won = Some(r) == winner;
                            if won && u < 0.5 {
                                c.deed(rec.year, "battle won", "won a battle".into(), Some(rec.id));
                            } else if !won && u < 0.15 * (c.force("hero") > 1.0) as u8 as f64 {
                                c.deed(rec.year, "battle won", "held the line in a lost battle".into(), Some(rec.id));
                            }
                        }
                    }
                }
                "taken" if two => {
                    let (att, dfn) = (of[0], of[1]);
                    self.grudge(att, dfn, GRUDGE_TAKEN, 1.0);
                    let name = rec.settlements.first().map_or_else(|| "a town".to_string(), |&i| place_name(now, i));
                    for cid in self.of_realm(realms, att, Some("hero")).into_iter().take(2) {
                        self.people[cid].deed(rec.year, "town taken", format!("took {name}"), Some(rec.id));
                    }
                    for a in self.of_realm(realms, att, Some("ruler")) {
                        for b in self.of_realm(realms, dfn, Some("ruler")) {
                            self.bond(a, b, -0.3, &format!("{name} was taken"), true, rec.year);
                        }
                    }
                }
                "peace" if two => {
                    self.grudge(of[0], of[1], 0.0, GRUDGE_PEACE);
                    for a in self.of_realm(realms, of[0], Some("ruler")) {
                        for b in self.of_realm(realms, of[1], Some("ruler")) {
                            self.bond(a, b, 0.2, "made peace", false, rec.year);
                            if let Some(x) = self.bonds.get_mut(&pair(a, b)).filter(|x| x.v < 0.0) {
                                x.v = round_to(x.v * 0.8, 3);
                            }
                        }
                    }
                }
                "realm_founded" if !of.is_empty() => {
                    for cid in self.of_realm(realms, of[0], Some("revolutionary")).into_iter().take(1) {
                        let text = "stood at the founding of a realm".to_string();
                        self.people[cid].deed(rec.year, "realm founded", text, Some(rec.id));
                    }
                }
                "rising" if !of.is_empty() => {
                    for cid in self.of_realm(realms, of[0], Some("revolutionary")).into_iter().take(1) {
                        self.people[cid].deed(rec.year, "rising", "led a rising".into(), Some(rec.id));
                        for r in self.of_realm(realms, of[0], Some("ruler")) {
                            self.bond(cid, r, -0.4, "rose against the ruler", true, rec.year);
                        }
                    }
                }
                "converted" | "faith_split" => {
                    if let Some(&r) = of.first() {
                        for cid in self.of_realm(realms, r, Some("prophet")).into_iter().take(1) {
                            let text = "was heard when the faith turned".to_string();
                            self.people[cid].deed(rec.year, "faith", text, Some(rec.id));
                        }
                    }
                }
                _ => {}
            }
        }
        self.cursor = end;
    }

    // ── what they do ──
    fn act(&mut self, year: i64, realms: &mut Realms, now: &Now, mut minds: Option<&mut Minds>) {
        self.hero_power.clear();
        self.healers.clear();
        let mut patron: BTreeMap<usize, f64> = BTreeMap::new();
        for cid in 0..self.people.len() {
            let c = &mut self.people[cid];
            let ruler = c.calling == "ruler";
            if !c.active(year) && !ruler {
                continue;
            }
            let place = c.place;
            if now.towns.towns.get(place).is_none_or(|t| t.abandoned >= 0) {
                continue;
            }
            if !ruler {
                c.realm = usize::try_from(realms.owner.get(place).copied().unwrap_or(-1)).ok(); // the realm they live in now
            }
            let realm = c.realm;
            if ruler {
                // a ruler's skill is kept on the throne
                if let Some(x) = c.ruler.and_then(|r| realms.rulers.get(r)) {
                    c.skill.insert("rule".to_string(), x.skill.0);
                    c.skill.insert("war".to_string(), x.skill.1);
                }
            } else if c.active(year) {
                let area = skill_area(&c.calling);
                c.practise(area, SKILL_TURN);
            }
            let f = c.force(&c.calling);
            if !ruler {
                // the ordinary work of a calling, now and then
                if Draws::new(self.seed, "characters.works", year, 0).uniform(cid as u64) < WORKS * f {
                    let text = works_text(&c.calling, &place_name(now, place));
                    c.deed(year, "work", text, None);
                }
            }
            let live = realm.filter(|&r| realms.realms[r].ended.is_none());
            match c.calling.as_str() {
                "scientist" | "inventor" => {
                    if let Some(x) = minds.as_deref_mut().and_then(|m| m.ferment.get_mut(place)) {
                        if f > 0.9 {
                            *x = (*x).max((year + (30.0 * f) as i64) as i32);
                        }
                    }
                }
                "merchant" | "maker" => *patron.entry(place).or_insert(0.0) += WEALTH_PATRON * f,
                "hero" => {
                    if let Some(r) = realm {
                        *self.hero_power.entry(r).or_insert(0.0) += HERO_MIGHT * c.attrs[MIGHT] as f64 / 10.0 * f;
                    }
                }
                "mage" => {
                    if let Some(r) = realm {
                        *self.hero_power.entry(r).or_insert(0.0) += MAGE_MIGHT * c.attrs[WISDOM] as f64 / 10.0 * f;
                    }
                }
                "revolutionary" => {
                    if let Some(r) = live {
                        realms.realms[r].unrest += REVOLT * c.attrs[AMBITION] as f64 / 10.0 * f;
                    }
                }
                "lawgiver" => {
                    if let Some(r) = live {
                        let u = realms.realms[r].unrest;
                        realms.realms[r].unrest = u * (1.0 - LAW * f);
                        if u > 0.5 && year.div_euclid(EVERY) % 8 == (cid % 8) as i64 {
                            let text = format!("calmed {} in unrest", realms.realms[r].name);
                            c.deed(year, "law", text, None);
                        }
                    }
                }
                "healer" => {
                    let share = self.healers.entry(place).or_insert(0.0);
                    *share = share.max(HEAL * f.min(1.5));
                }
                _ => {}
            }
        }
        let Some(m) = minds else { return };
        let mut at: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
        for (cid, c) in self.people.iter().enumerate() {
            if (c.calling == "scientist" || c.calling == "inventor") && c.active(year) {
                at.entry(c.place).or_default().push(cid);
            }
        }
        let draws = Draws::new(self.seed, "characters.discovery", year, 0);
        for &(t, p, _) in m.recent {
            // credit it once, in the turn it was made
            if m.since.get(t).and_then(|x| x.get(p)).is_some_and(|&s| year - i64::from(s) >= EVERY) {
                continue;
            }
            for &cid in at.get(&p).map_or(&[][..], Vec::as_slice) {
                let u = draws.uniform((cid * 977 + t % 977) as u64);
                let c = &mut self.people[cid];
                if u < 0.5 * c.force(&c.calling).min(1.6) {
                    let tech = (m.tech_name)(t).replace('-', " ");
                    c.deed(year, "discovery", format!("had a hand in {tech}"), None);
                    c.practise("learning", SKILL_DEED);
                }
            }
        }
        *m.patron = patron;
    }

    // ── marriages, coups and defections (with politics) ──
    /// Houses marry after a peace, or when neighbouring rulers are friends.
    fn marriages(&mut self, year: i64, realms: &mut Realms, now: &Now) {
        let mut asked: Vec<(usize, usize, &str, Option<usize>)> = Vec::new();
        let end = realms.annals.log.len();
        for rec in &realms.annals.log[self.marry_cursor.min(end)..] {
            let how = rec.figures["how"].as_str();
            if rec.kind == "peace" && rec.realms.len() == 2 && matches!(how, Some("peace" | "bought" | "broke")) {
                let u = Draws::new(self.seed, "characters.marry", rec.year, 0).uniform(rec.id as u64);
                if u < MARRY_PEACE {
                    asked.push((rec.realms[0], rec.realms[1], "peace", Some(rec.id)));
                }
            }
        }
        self.marry_cursor = end;
        let mut across: Vec<(usize, usize)> = now
            .trade
            .map_or(&[][..], |t| t.0)
            .iter()
            .filter_map(|route| {
                let a = usize::try_from(realms.owner.get(route.a).copied().unwrap_or(-1)).ok()?;
                let b = usize::try_from(realms.owner.get(route.b).copied().unwrap_or(-1)).ok()?;
                (a != b).then(|| pair(a, b))
            })
            .collect();
        across.sort_unstable();
        across.dedup();
        let draws = Draws::new(self.seed, "characters.marry_friends", year, 0);
        for (a, b) in across {
            let bond = self.feud(realms, a, b);
            if bond >= 0.5
                && draws.uniform((a * 100003 + b) as u64)
                    < MARRY_FRIENDS * if bond >= 1.0 { 1.5 } else { 1.0 } * EVERY as f64 / 5.0
            {
                asked.push((a, b, if bond < 1.0 { "friendship" } else { "alliance" }, None));
            }
        }
        for (a, b, how, cause) in asked {
            self.marry(year, realms, a, b, how, cause);
        }
    }

    fn marry(&mut self, year: i64, realms: &mut Realms, a: usize, b: usize, how: &str, cause: Option<usize>) {
        let (ra, rb) = (&realms.realms[a], &realms.realms[b]);
        let (Some(x), Some(y), None, None) = (ra.ruler, rb.ruler, ra.ended, rb.ended) else { return };
        if realms.married(a, b, year) {
            return;
        }
        let (ha, hb) = (realms.rulers[x].house.clone(), realms.rulers[y].house.clone());
        for (here, there, house, rid) in [(a, b, &hb, y), (b, a, &ha, x)] {
            let kin = &mut realms.realms[here].order.kin;
            kin.push((there, house.clone(), year, rid));
            let spare = kin.len().saturating_sub(KIN_MAX);
            kin.drain(..spare);
        }
        let aid = realms.note(Record {
            year,
            kind: "marriage",
            realms: vec![a, b],
            rulers: vec![x, y],
            figures: json!({"houses": [ha, hb], "how": how}),
            causes: cause.into_iter().collect(),
            why: vec![how.to_string()],
            ..Default::default()
        });
        self.grudge(a, b, 0.0, GRUDGE_MARRIAGE);
        let (Some(&ca), Some(&cb)) = (self.rulers.get(&x), self.rulers.get(&y)) else { return };
        self.bond(ca, cb, 0.6, "the houses were married", false, year);
        if let Some(bond) = self.bonds.get_mut(&pair(ca, cb)) {
            bond.kin = Some(year);
        }
        let their = format!("married into the house of {hb} of {}", realms.realms[b].name);
        self.people[ca].deed(year, "marriage", their, Some(aid));
        let ours = format!("married into the house of {ha} of {}", realms.realms[a].name);
        self.people[cb].deed(year, "marriage", ours, Some(aid));
    }

    fn bond_of(&self, a: usize, b: Option<usize>) -> f64 {
        b.and_then(|b| self.bonds.get(&pair(a, b))).map_or(0.0, |x| x.v)
    }

    /// A hero, lawgiver or revolutionary of high ambition may seize a throne in unrest; a hero may defect with a town.
    fn plots(&mut self, w: &World, year: i64, realms: &mut Realms, now: &mut Now) {
        let pressed: Vec<usize> = (0..realms.realms.len())
            .filter(|&r| {
                let x = &realms.realms[r];
                x.ended.is_none()
                    && x.ruler.is_some_and(|rid| {
                        x.unrest > PLOT_AT || realms.rulers[rid].traits[5] < 0.3 || !realms.at_war(r).is_empty()
                    })
            })
            .collect();
        if pressed.is_empty() {
            return;
        }
        let mut by: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
        for (cid, c) in self.people.iter().enumerate() {
            let at = match c.calling.as_str() {
                "hero" | "lawgiver" | "revolutionary" => c.realm,
                "heir" => c.heir_of, // an heir who will not wait
                _ => None,
            };
            if let Some(r) = at.filter(|r| pressed.contains(r) && c.active(year)) {
                by.entry(r).or_default().push(cid);
            }
        }
        for r in pressed {
            let (Some(rid), None) = (realms.realms[r].ruler, realms.realms[r].ended) else { continue };
            let weak = realms.rulers[rid].traits[5] < 0.3;
            let held = self.rulers.get(&rid).copied();
            for cid in by.get(&r).cloned().unwrap_or_default() {
                let c = &self.people[cid];
                if c.died.is_some() || c.calling == "ruler" {
                    continue;
                }
                let proud = PLOTTERS.iter().any(|t| c.has(t));
                let ambition = c.attrs[AMBITION];
                let (might, hero) = (c.attrs[MIGHT], c.calling == "hero");
                let unrest = realms.realms[r].unrest;
                if (unrest > PLOT_AT || weak) && proud && ambition >= 7 {
                    let bond = self.bond_of(cid, held);
                    let p = COUP_CHAR * (0.5 + (unrest - PLOT_AT).max(0.0) + if weak { 0.5 } else { 0.0 })
                        * ambition as f64
                        / 10.0
                        * if bond <= -0.5 { 2.0 } else { 1.0 }
                        * EVERY as f64
                        / 5.0;
                    if Draws::new(self.seed, "characters.coup", year, 0).uniform(cid as u64) < p {
                        self.seize(w, year, realms, now, r, cid, held);
                        break;
                    }
                }
                if hero && might >= 6 && (unrest > 0.3 || !realms.at_war(r).is_empty()) {
                    self.defect(year, realms, now, r, cid, held);
                }
            }
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn seize(&mut self, w: &World, year: i64, realms: &mut Realms, now: &mut Now, r: usize, cid: usize,
             held: Option<usize>) {
        let Some(rid) = realms.coup_by(w, year, r, &self.people[cid], now) else { return };
        let grudge = held.is_some() && self.bond_of(cid, held) <= -0.4;
        let c = &mut self.people[cid];
        let motive = if grudge {
            "grudge"
        } else {
            [("envious", "envy"), ("treacherous", "treachery"), ("greedy", "greed"), ("proud", "pride")]
                .iter()
                .find(|x| c.has(x.0))
                .map_or("ambition", |x| x.1)
        };
        c.was = Some(std::mem::replace(&mut c.calling, "ruler".to_string()));
        (c.ruler, c.realm, c.place, c.heir_of) = (Some(rid), Some(r), realms.realms[r].capital, None);
        self.enthroned(cid);
        let n = realms.annals.log.len();
        let coup = realms.annals.log[n.saturating_sub(4)..].iter().rev().find(|a| a.kind == "coup").map(|a| a.id);
        if let Some(coup) = coup {
            realms.annals.log[coup].figures["motive"] = json!(motive);
        }
        let name = realms.realms[r].name.clone();
        self.people[cid].deed(year, "coup", format!("seized the throne of {name}"), coup);
        if let Some(held) = held {
            self.bond(cid, held, -0.8, &format!("overthrew the ruler of {name}"), true, year);
        }
    }

    fn defect(&mut self, year: i64, realms: &mut Realms, now: &Now, r: usize, cid: usize, held: Option<usize>) {
        let c = &self.people[cid];
        let town = c.place;
        let capital = realms.realms[r].capital;
        if town >= realms.owner.len() || realms.owner[town] != r as i64 || town == capital || now.trade.is_none() {
            return;
        }
        let loyal = realms.loyal[town];
        if loyal >= 0.7 {
            return;
        }
        if !["treacherous", "restless", "proud", "greedy", "envious"].iter().any(|t| c.has(t)) && c.attrs[AMBITION] < 7 {
            return;
        }
        let mut near = realms.near.get(town).cloned().unwrap_or_default();
        near.sort_unstable();
        let (mut best, mut rank) = (None, 0.0);
        for j in near {
            let Ok(to) = usize::try_from(realms.owner.get(j).copied().unwrap_or(-1)) else { continue };
            if to == r || realms.realms[to].ended.is_some() {
                continue;
            }
            let mut score: f64 = if realms.warring(r, to) { 1.0 } else { 0.3 };
            let standing = self.feud(realms, r, to);
            if standing >= 0.5 {
                score = score.max(1.5 + standing);
            }
            if score > rank {
                (best, rank) = (Some(to), score);
            }
        }
        let Some(best) = best else { return };
        let p = DEFECT * (0.5 + 2.0 * (0.7 - loyal)) * EVERY as f64 / 5.0;
        if Draws::new(self.seed, "characters.defect", year, 0).uniform(cid as u64) >= p {
            return;
        }
        let Some(aid) = realms.defect(year, r, town, best, c) else { return };
        let name = realms.realms[best].name.clone();
        let from = realms.realms[r].name.clone();
        let c = &mut self.people[cid];
        c.realm = Some(best);
        c.deed(year, "defection", format!("took {} over to {name}", place_name(now, town)), Some(aid));
        if let Some(held) = held {
            self.bond(cid, held, -0.5, &format!("left {from} with a town"), true, year);
        }
        if let Some(&new) = realms.realms[best].ruler.and_then(|x| self.rulers.get(&x)) {
            self.bond(cid, new, 0.4, &format!("came over to {name}"), false, year);
        }
    }

    // ── heirs ──
    /// A ruler whose throne passes to an heir names one, if none is living; an heir whose house no longer holds the
    /// throne is passed over.
    fn heirs(&mut self, year: i64, realms: &mut Realms, now: &Now) {
        let mut named = vec![false; realms.realms.len()];
        for c in &mut self.people {
            let (Some(r), None) = (c.heir_of, c.died) else { continue };
            let realm = &realms.realms[r];
            let house = realm.ruler.map(|x| &realms.rulers[x].house);
            if realm.ended.is_some() || house != Some(&c.house) {
                c.heir_of = None; // passed over: the throne went elsewhere
                continue;
            }
            named[r] = true;
        }
        let draws = Draws::new(self.seed, "characters.heir", year, 0);
        for r in 0..realms.realms.len() {
            let realm = &realms.realms[r];
            let (Some(rid), None, false) = (realm.ruler, realm.ended, named[r]) else { continue };
            if realms.succession(r) != "heir" {
                continue;
            }
            let ruler = &realms.rulers[rid];
            let span = self.lifespan[ruler.species];
            let age = (year - ruler.born) as f64;
            if age < HEIR_FROM * span {
                continue;
            }
            if draws.uniform((r * 2) as u64) >= HEIR_NAME {
                continue;
            }
            let heir_age =
                age - (HEIR_GAP.0 + (HEIR_GAP.1 - HEIR_GAP.0) * draws.uniform((r * 2 + 1) as u64)) * span;
            if heir_age < 1.0 {
                continue;
            }
            let capital = realm.capital;
            let (species, house) = (ruler.species, ruler.house.clone());
            let row = now.towns.towns[capital].row;
            let born = (year as f64 - heir_age).round_ties_even() as i64;
            let home = place_name(now, capital);
            let cid = self.make(year, species, "heir", row, capital, Some(r), None, None, Some(born), home, now);
            let c = &mut self.people[cid];
            (c.heir_of, c.house) = (Some(r), house.clone());
            let figures = json!({"who": c.name, "age": heir_age.round_ties_even() as i64, "house": house,
                                 "traits": c.traits});
            let aid = realms.note(Record {
                year,
                kind: "heir_named",
                realms: vec![r],
                rulers: vec![rid],
                figures,
                ..Default::default()
            });
            let text = format!("was named heir to {}", realms.realms[r].name);
            self.people[cid].deed(year, "heir", text, Some(aid));
        }
    }

    /// The living heir named to realm r's throne, if any.
    pub fn named_heir(&self, r: usize, year: i64) -> Option<usize> {
        self.people.iter().position(|c| c.heir_of == Some(r) && c.died.is_none() && c.born <= year)
    }

    /// The named heir takes the throne: the character is now the ruler.
    pub(crate) fn crowned(&mut self, cid: usize, rid: usize, r: usize, capital: usize, realm: &str, year: i64) {
        let c = &mut self.people[cid];
        c.was = Some(std::mem::replace(&mut c.calling, "ruler".to_string()));
        (c.ruler, c.realm, c.heir_of, c.place) = (Some(rid), Some(r), None, capital);
        c.deed(year, "reign", format!("took the throne of {realm}"), None);
        self.enthroned(cid);
    }

    fn cool(&mut self) {
        let people = &self.people;
        let scale = |c: usize| people[c].traits.iter().map(|t| fading(t)).product::<f64>();
        self.bonds.retain(|&(a, b), rec| {
            rec.v = round_to(rec.v * (1.0 - BOND_DECAY * scale(a).min(scale(b))), 3);
            rec.v.abs() >= 0.04
        });
        self.grudge.retain(|_, v| {
            let faded = *v * (1.0 - GRUDGE_DECAY);
            if faded < 0.03 {
                return false;
            }
            *v = round_to(faded, 3);
            true
        });
    }

    // ── what the rest of the history asks ──
    /// Share added to a realm's might by its heroes and mages.
    pub fn power(&self, realm: usize) -> f64 {
        self.hero_power.get(&realm).copied().unwrap_or(0.0)
    }

    /// The standing between two realms: their rulers' bond (if both are characters) less the houses' grudge.
    pub fn feud(&self, realms: &Realms, a: usize, b: usize) -> f64 {
        let grudge = self.grudge.get(&pair(a, b)).copied().unwrap_or(0.0);
        let of = |r: usize| realms.realms[r].ruler.and_then(|x| self.rulers.get(&x)).copied();
        match (of(a), of(b)) {
            (Some(x), Some(y)) => self.bonds.get(&pair(x, y)).map_or(0.0, |b| b.v) - grudge,
            _ => -grudge,
        }
    }

    /// Healers spare their towns some of a bad year's deaths. `rows`: the land row of each place.
    pub fn protect(&self, conditions: &mut Conditions, rows: &[usize]) {
        for (&place, &share) in &self.healers {
            if let Some(&row) = rows.get(place) {
                conditions.death[row] *= 1.0 - share;
            }
        }
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Deed { year, kind, text, annal, weight });
crate::snap_struct!(Person { name, meaning, species, calling, place, row, realm, born, died, death_age, attrs, traits, deeds, score, ruler, male, home, skill, heir_of, house, was });
crate::snap_struct!(Bond { v, why, kin });
crate::snap_struct!(Characters { seed, rate, lifespan, affinity, magic_on, people, rulers, bonds, grudge, cursor, marry_cursor, hero_power, healers, year });
