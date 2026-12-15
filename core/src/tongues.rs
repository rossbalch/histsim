//! The languages of a history (legacy/python/histsim/sim/tongues.py): the speech communities, their sound changes and borrowings,
//! the languages they make up as they part and join, and the names they give places.

use std::collections::{BTreeMap, BTreeSet, BinaryHeap, HashMap, HashSet};
use std::rc::Rc;

use crate::foundations::{Foundation, Library, MORE_LANGUAGES};
use crate::maths::{exp, expm1, log1p, pow};
use crate::rng::{Draws, Stream};
use crate::scenario::{Languages, FOUNDATIONS, RANDOM_FOUNDATION};
use crate::sounds::{self, code, sound, vowel, Rule, MAX_WORD};
use crate::wordcraft::{self, components, edit_distance, poisson, words_of, Kit, MAX_NAME};
use crate::words::{FEATURE_NOUNS, LANGUAGE_NOUNS, MEANINGS, PART_OF, SHORT, TRADE_WORDS};
use crate::world::World;

pub const M: usize = MEANINGS.len();
pub const HEAVY_EVERY: i64 = 25;
const GENERATION_SHARE: f64 = 1.0 / 3.0;
const INNOVATIONS_PER_GENERATION: f64 = 0.4;
const WAVE_YEARS: i64 = 200;
const DIFFUSE_MAX: f64 = 0.92;
const CONTACT_HALF: f64 = 0.6;
const CONTACT_UNIT_KM: f64 = 60.0;
const CONTACT_EXTRA_KM: f64 = 80.0;
const REACH_MEMORY: f64 = 0.7;
const HOMOPHONE_TOLERANCE: i64 = 1;
const TRIES_PER_CHANGE: usize = 12;
const REPLACE_PER_WORD_GENERATION: f64 = 0.004;
const HOMOPHONE_REPLACE_BOOST: f64 = 8.0;
const HOMOPHONE_PRESSURE: f64 = 0.1;
const STABLE_WEIGHT: f64 = 0.3;
const LOAN_SHARE: f64 = 0.4;
const OTHER_SPECIES_LOANS: f64 = 0.5;
const COMPOUND_MAX: usize = 7;
const COMPOUND_SHARE: f64 = 0.4;
const TRADE_RATE: f64 = 0.12;
const TRADE_BASIC: f64 = 0.0133;
const TRADE_OTHER_SPECIES: f64 = 0.7;
const TRADE_BASIC_OTHER_SPECIES: f64 = 0.2;
const TRADE_SATURATION: f64 = 0.25;
const BREAK_EXTRA_KM: f64 = 140.0;
const MAX_COMMUNITY_KM2: f64 = 120000.0;
const MERGE_MAX_KM2: f64 = 55000.0;
const MERGE_IDENTICAL: f64 = 0.985;
const ABSORB_MAX_KM2: f64 = 10000.0;
const ABSORB_RATIO: f64 = 8.0;
const ABSORB_SHARE: f64 = 0.35;
const SHIFT_RATIO: f64 = 4.0;
const SHIFT_CHANCE: f64 = 0.25;
const ABSORB_CHANCE: f64 = 0.15;
const INTELLIGIBLE: f64 = 0.68;
const HYSTERESIS: f64 = 0.04;
const SIMILARITY_SLOPE: f64 = 1.6;
const WORD_DISTANCE_CACHE: usize = 400_000;
const NAME_MEMORY_YEARS: i64 = 300;
const NAME_RINGS: usize = 5;
const NAME_TRIES: usize = 8;
const NAME_LETTERS_MIN: usize = 4;
const FOUND_DRIFT: f64 = 0.6;
const FOUND_REPLACE_BOOST: f64 = 2.5;
const FOUND_SHORT: (usize, usize) = (2, 5);
const FOUND_LONG: (usize, usize) = (3, 9);
const SYLLABLES_SHORT: (u64, u64) = (1, 2);
const SYLLABLES_LONG: (u64, u64) = (1, 3);

/// What the languages need to know of a species.
pub struct Folk {
    pub id: String,
    pub sounds: Vec<String>,
    pub foundations: Vec<String>,
    pub lifespan: f64,
}

#[derive(Clone, Debug)]
pub struct Traits {
    pub coda: f64,
    pub cluster: f64,
    pub head_first: bool,
    /// the foundation (index into the history's own) it was founded on
    pub f: Option<usize>,
    pub length: f64,
    /// how widely its older sound changes have spread
    pub reach: Option<f64>,
}

/// A living community's speech.
#[derive(Clone)]
pub struct Speech {
    pub lex: Vec<u8>,
    /// per meaning: which word it is (words of one root are one word, however changed)
    pub roots: Vec<i64>,
    /// per meaning: the borrowing it came by (0: never borrowed)
    pub loan: Vec<i64>,
    /// the active changes it has taken up
    pub adopted: BTreeSet<usize>,
    pub traits: Traits,
}

/// A change that neighbours can take up.
#[derive(Clone, Debug)]
pub enum Taken {
    Sound(Rule),
    Word { m: usize, root: i64 },
}

#[derive(Clone)]
pub struct Active {
    pub rule: Taken,
    pub born: i64,
    pub origin: usize,
}

/// Every community that has ever been (index: its permanent id).
#[derive(Clone, Default)]
pub struct Community {
    pub species: usize,
    pub parent: i64,
    pub born: i64,
    /// -1 while alive
    pub died: i64,
    pub lang: i64,
    /// its latest node of the sound changes it has been through (-1: none)
    pub head: i64,
    pub cells: i64,
    pub area: f64,
    pub speakers: f64,
}

#[derive(Clone)]
pub struct Language {
    pub name: String,
    pub parent: i64,
    pub born: i64,
    pub died: i64,
    pub species: usize,
    pub speakers: f64,
    /// the community at its core (-1: none)
    pub anchor: i64,
    /// the foundation it descends from: its spelling
    pub found: Option<usize>,
}

#[derive(Clone)]
pub struct Name {
    pub form: Vec<u8>,
    pub meaning: String,
    pub given: i64,
    pub lang: i64,
    pub original: Vec<u8>,
    /// the year it was left (-1: in use)
    pub dormant: i64,
    pub found: Option<usize>,
}

/// (words, roots, borrowings)
pub type Lexicon = (Vec<u8>, Vec<i64>, Vec<i64>);

struct Contact {
    a: Vec<usize>,
    b: Vec<usize>,
    w: Vec<f64>,
    same: Vec<bool>,
    inner: Vec<f64>,
    outer: Vec<f64>,
    /// at least one easy journey between them
    joined: Vec<bool>,
    start: Vec<usize>,
}

fn marks_of(w: &World, lake: &[f64]) -> Vec<u32> {
    (0..w.size)
        .map(|r| {
            let mountain = w.elevation_m[r] > 1600.0;
            let land = [
                ("river", w.river_q[r] > 150.0),
                ("coast", w.coast[r]),
                ("island", false),
                ("mountain", mountain),
                ("hill", w.slope[r] > 18.0 && !mountain),
                ("marsh", w.wetland[r] > 0.35),
                ("forest", w.rain_year[r] > 1100.0 && w.temp_year[r] > 0.0),
                ("snow", w.temp_year[r] < -3.0 || w.ice[r]),
                ("dry", w.rain_year[r] < 300.0),
                ("lake", lake.get(r).is_some_and(|&x| x > 0.2)),
                ("plain", true),
            ];
            FEATURE_NOUNS.iter().enumerate().fold(0, |marks, (bit, (key, _))| {
                marks | (land.iter().any(|l| l.0 == *key && l.1) as u32) << bit
            })
        })
        .collect()
}

pub struct Tongues<'a> {
    pub seed: i64,
    origin: String,
    pub(crate) change_rate: f64,
    pub kit: Kit<'a>,
    palettes: Vec<Vec<usize>>,
    species_found: Vec<Vec<usize>>,
    /// per species, the foundation each of its founding groups drew
    pub species_languages: Vec<Vec<String>>,
    pub(crate) generation: Vec<f64>,
    /// species
    s: usize,
    /// land rows
    l: usize,

    pub land_marks: Vec<u32>,
    weight_all: Vec<f64>,
    easy_all: Vec<bool>,
    weight: Vec<f64>,
    easy: Vec<bool>,
    /// which edges people can cross (None: all of them)
    pub crossable: Option<Vec<bool>>,

    pub year: i64,
    pub comms: Vec<Community>,
    pub living: BTreeMap<usize, Speech>,
    pub next_root: i64,
    pub changes: BTreeMap<usize, Active>,
    pub next_change: usize,
    /// (year, change, community, description)
    pub change_log: Vec<(i64, usize, usize, String)>,
    /// the sound changes each community has been through, as chains shared between kin: before, change, year
    pub history: Vec<(i64, usize, i64)>,
    /// every sound change ever taken up
    pub rules: BTreeMap<usize, Taken>,
    pub languages: Vec<Language>,
    /// a dead language as last spoken
    pub snapshot: BTreeMap<usize, Lexicon>,
    /// each language's words when it was born
    pub born_words: BTreeMap<usize, Vec<u8>>,
    pub born_roots: BTreeMap<usize, Vec<i64>>,
    /// per species and row: its name's index (-1: none)
    pub name_of: Vec<i64>,
    pub names: Vec<Name>,
    pub had: Vec<bool>,
    pub next_loan: i64,
    /// standing long-range contacts (from community, to community, strength)
    pub trade: Vec<(usize, usize, f64)>,
    /// every borrowing: year, meaning, from language, into language, from community, into community, kind, event
    pub loan_log: LoanLog,

    coined: HashMap<i64, HashSet<Vec<u8>>>,
    rows: Option<BTreeMap<usize, Vec<usize>>>,
    distances: HashMap<(Vec<u8>, Vec<u8>), u32>,
}

impl<'a> Tongues<'a> {
    pub fn new(w: &World, lake: &[f64], library: &'a Library, seed: i64, languages: &Languages, folk: &[Folk])
               -> Result<Self, String> {
        let s = folk.len();
        let mut tongues = Tongues {
            seed,
            origin: languages.origin.clone(),
            change_rate: languages.change_rate,
            kit: Kit { library, foundations: Vec::new() },
            palettes: Vec::new(),
            species_found: Vec::new(),
            species_languages: Vec::new(),
            generation: folk.iter().map(|f| f.lifespan * GENERATION_SHARE).collect(),
            s,
            l: w.size,
            land_marks: Vec::new(),
            weight_all: Vec::new(),
            easy_all: Vec::new(),
            weight: Vec::new(),
            easy: Vec::new(),
            crossable: None,
            year: 0,
            comms: Vec::new(),
            living: BTreeMap::new(),
            next_root: 0,
            changes: BTreeMap::new(),
            next_change: 0,
            change_log: Vec::new(),
            history: Vec::new(),
            rules: BTreeMap::new(),
            languages: Vec::new(),
            snapshot: BTreeMap::new(),
            born_words: BTreeMap::new(),
            born_roots: BTreeMap::new(),
            name_of: vec![-1; s * w.size],
            names: Vec::new(),
            had: vec![false; s * w.size],
            next_loan: 1,
            trade: Vec::new(),
            loan_log: LoanLog(Vec::new()),
            coined: HashMap::new(),
            rows: None,
            distances: HashMap::new(),
        };
        tongues.set_foundations(folk, &draw_foundations(seed, folk))?;
        tongues.land(w, lake);
        Ok(tongues)
    }

    fn land(&mut self, w: &World, lake: &[f64]) {
        self.land_marks = marks_of(w, lake);
        let extra = |travel: f64, km: f64| (travel - km).max(0.0);
        self.weight_all = w
            .edges
            .iter()
            .map(|e| e.km / CONTACT_UNIT_KM * exp(-extra(e.travel, e.km) / CONTACT_EXTRA_KM))
            .collect();
        self.easy_all = w.edges.iter().map(|e| extra(e.travel, e.km) <= BREAK_EXTRA_KM).collect();
        self.weight = self.weight_all.clone();
        self.easy = self.easy_all.clone();
    }

    /// The land has changed: its marks and who neighbours whom.
    pub fn reland(&mut self, w: &World, lake: &[f64]) {
        self.land(w, lake);
        self.set_crossable(None);
    }

    /// Which of the world's edges people can cross (None: all of them).
    pub fn set_crossable(&mut self, crossable: Option<Vec<bool>>) {
        match &crossable {
            Some(open) => {
                self.weight = self.weight_all.iter().zip(open).map(|(&w, &o)| if o { w } else { 0.0 }).collect();
                self.easy = self.easy_all.iter().zip(open).map(|(&e, &o)| e && o).collect();
            }
            None => {
                self.weight = self.weight_all.clone();
                self.easy = self.easy_all.clone();
            }
        }
        self.crossable = crossable;
    }

    /// Replace the standing long-range contacts (a pair given twice keeps its strongest).
    pub fn set_contacts(&mut self, contacts: &[(i64, i64, f64)]) {
        let mut kept = BTreeMap::new();
        for &(from, to, w) in contacts {
            if from >= 0 && to >= 0 && from != to && w.is_finite() && w > 0.0 {
                let held = kept.entry((from as usize, to as usize)).or_insert(0.0f64);
                *held = held.max(w.min(1.0));
            }
        }
        self.trade = kept.into_iter().map(|((f, t), w)| (f, t, w)).collect();
    }

    /// The foundations a history draws on and the sounds each species has.
    pub fn set_foundations(&mut self, folk: &[Folk], drawn: &[Vec<String>]) -> Result<(), String> {
        if folk.len() != drawn.len() {
            return Err(format!("{} peoples but {} lists of foundations", folk.len(), drawn.len()));
        }
        self.species_languages = drawn.to_vec();
        self.palettes.clear();
        self.species_found.clear();
        let mut used: Vec<String> = Vec::new();
        self.kit.foundations.clear();
        for (one, names) in folk.iter().zip(drawn) {
            let mut mine = Vec::new();
            for name in names {
                if !used.contains(name) {
                    let fd = Foundation::new(self.kit.library, name)
                        .ok_or_else(|| format!("{}.foundations: unknown foundation {name}", one.id))?;
                    self.kit.foundations.push(fd);
                    used.push(name.clone());
                }
                mine.push(used.iter().position(|n| n == name).unwrap());
            }
            let mut palette = Vec::new();
            for t in &one.sounds {
                let i = sounds::TABLE.iter().position(|row| row.0 == t.as_str());
                palette.push(i.ok_or_else(|| format!("{}.sounds: unknown sound {t}", one.id))?);
            }
            palette.extend(mine.iter().flat_map(|&f| self.kit.foundations[f].palette.iter().copied()));
            palette.sort_unstable();
            palette.dedup();
            let vowels = palette.iter().filter(|&&i| vowel(i)).count();
            if vowels < 2 || palette.len() - vowels < 3 {
                return Err(format!("{}.sounds needs at least two vowels and three consonants", one.id));
            }
            self.species_found.push(mine);
            self.palettes.push(palette);
        }
        Ok(())
    }

    // ── what a community's foundation decides ──
    fn f_of(&self, cid: usize) -> Option<usize> {
        self.living.get(&cid).and_then(|c| c.traits.f)
    }

    /// The sounds a community may have.
    fn palette(&self, cid: usize) -> &[usize] {
        match self.f_of(cid) {
            Some(f) => &self.kit.foundations[f].palette,
            None => &self.palettes[self.comms[cid].species],
        }
    }

    /// The sounds its words have that it may keep.
    fn heard_with(&self, cid: usize, lex: &[u8]) -> Vec<usize> {
        let mine = self.palette(cid);
        sounds::lexicon_sounds(lex).into_iter().filter(|i| mine.contains(i)).collect()
    }

    fn vowel_of(&self, cid: usize, lex: &[u8]) -> usize {
        self.kit.vowel_of(self.f_of(cid), lex)
    }

    /// A change catches on in a founded language unless it takes the language's sound far from its foundation's and
    /// further than it was.
    fn keeps_style(&self, f: usize, old: &[u8], new: &[u8]) -> bool {
        let fd = &self.kit.foundations[f];
        let after = fd.lex_score(self.kit.library, new);
        after >= fd.typical(self.kit.library) - FOUND_DRIFT || after >= fd.lex_score(self.kit.library, old)
    }

    // ── records ──
    fn new_comm(&mut self, parent: i64, year: i64, species: usize, speech: Speech) -> usize {
        let cid = self.comms.len();
        let (head, lang) = match usize::try_from(parent) {
            Ok(p) => (self.comms[p].head, self.comms[p].lang),
            Err(_) => (-1, -1),
        };
        self.comms.push(Community { species, parent, born: year, died: -1, lang, head, ..Default::default() });
        self.living.insert(cid, speech);
        cid
    }

    fn child(&mut self, parent: usize, year: i64) -> usize {
        let speech = self.living[&parent].clone();
        self.new_comm(parent as i64, year, self.comms[parent].species, speech)
    }

    fn as_spoken(&self, cid: usize) -> Lexicon {
        let c = &self.living[&cid];
        (c.lex.clone(), c.roots.clone(), c.loan.clone())
    }

    /// The community of `of` with the most speakers (ties: the oldest).
    fn largest(&self, of: &[usize]) -> Option<usize> {
        of.iter()
            .copied()
            .max_by(|&x, &y| self.comms[x].speakers.total_cmp(&self.comms[y].speakers).then(y.cmp(&x)))
    }

    fn kill(&mut self, cid: usize, year: i64) {
        self.comms[cid].died = year;
        let lid = self.comms[cid].lang;
        if lid >= 0 && self.languages[lid as usize].anchor == cid as i64 {
            let spoken = self.as_spoken(cid);
            self.snapshot.insert(lid as usize, spoken);
            let others: Vec<usize> =
                self.living.keys().copied().filter(|&c| c != cid && self.comms[c].lang == lid).collect();
            match self.largest(&others) {
                Some(c) => self.languages[lid as usize].anchor = c as i64,
                None => self.languages[lid as usize].died = year,
            }
        }
        self.living.remove(&cid);
    }

    fn new_language(&mut self, parent: i64, year: i64, species: usize, anchor: Option<usize>, lex: &[u8]) -> usize {
        let lid = self.languages.len();
        let found = match anchor {
            Some(c) => self.f_of(c),
            None => usize::try_from(parent).ok().and_then(|p| self.languages[p].found),
        };
        let name = self.language_name(lex, anchor, found);
        self.languages.push(Language {
            name,
            parent,
            born: year,
            died: -1,
            species,
            speakers: 0.0,
            anchor: anchor.map_or(-1, |c| c as i64),
            found,
        });
        self.born_words.insert(lid, lex.to_vec());
        if let Some(c) = anchor {
            self.born_roots.insert(lid, self.living[&c].roots.clone());
        }
        lid
    }

    /// A new language is named from its home, the name of a place where its core lives; else from its own words.
    fn language_name(&self, lex: &[u8], anchor: Option<usize>, f: Option<usize>) -> String {
        let words = words_of(lex);
        let person = &words[wordcraft::meaning("person")];
        let spelt = |w: &[u8]| self.kit.spell_name(&self.kit.fit_name(w, f, lex), f);
        let mut forms: Vec<Vec<u8>> = Vec::new();
        let mut marks = 0;
        if let (Some(c), Some(rows)) = (anchor, self.rows.as_ref().filter(|r| !r.is_empty())) {
            let s = self.comms[c].species;
            let mine = rows.get(&c).map_or(&[0usize][..], Vec::as_slice);
            marks = self.land_marks[mine[0]];
            if rows.contains_key(&c) {
                for &r in mine.iter().take(12) {
                    let n = self.name_of[s * self.l + r];
                    if n >= 0 && self.names[n as usize].dormant < 0 {
                        forms.push(self.names[n as usize].form.clone());
                    }
                }
            }
        }
        let mut nouns: Vec<&str> = FEATURE_NOUNS
            .iter()
            .enumerate()
            .filter(|(b, _)| marks >> b & 1 != 0)
            .flat_map(|(_, f)| f.1.iter().copied())
            .collect();
        for n in LANGUAGE_NOUNS {
            if !nouns.contains(&n) {
                nouns.push(n);
            }
        }
        let head_first = f.is_some_and(|f| self.kit.foundations[f].style.head_first);
        forms.push(person.clone());
        forms.extend(nouns.iter().map(|n| words[wordcraft::meaning(n)].clone()));
        let joined: Vec<Vec<u8>> = nouns
            .iter()
            .map(|n| self.kit.name_join(person, &words[wordcraft::meaning(n)], f, lex, head_first, 8))
            .collect();
        forms.extend(joined);
        let taken = |name: &str| self.languages.iter().any(|l| l.name == name);
        for form in &forms {
            let name = spelt(form);
            if name.chars().count() >= 4 && !taken(&name) {
                return name;
            }
        }
        let own = spelt(person);
        let n = (2..).find(|n| !taken(&format!("{own} {n}"))).unwrap();
        format!("{own} {n}")
    }

    // ── founding ──
    /// Founding languages for each group (species, rows). A group whose species names foundations speaks its own
    /// foundation's language; the others as languages.origin says.
    pub fn found(&mut self, w: &World, groups: &[(usize, Vec<usize>)], comm: &mut [i64]) {
        #[derive(PartialEq, Eq, Clone, Copy, PartialOrd, Ord)]
        enum Key {
            Group(usize),
            Foundation(usize, usize),
            One,
            Species(usize),
        }
        let mut seen: BTreeMap<usize, usize> = BTreeMap::new();
        let found_of: Vec<Option<usize>> = groups
            .iter()
            .map(|&(s, _)| {
                let mine = &self.species_found[s];
                let n = seen.entry(s).or_insert(0);
                let f = (!mine.is_empty()).then(|| mine[*n % mine.len()]);
                *n += 1;
                f
            })
            .collect();
        let plain: Vec<usize> = (0..groups.len()).filter(|&g| found_of[g].is_none()).collect();
        let mut protos: BTreeMap<Key, (Vec<u8>, Vec<i64>, Traits)> = BTreeMap::new();
        let mut one_proto = None;
        let kinds: BTreeSet<usize> = plain.iter().map(|&g| groups[g].0).collect();
        if self.origin == "one" && kinds.len() > 1 {
            let s0 = groups[plain[0]].0;
            let proto = self.proto(0, s0);
            let lang = self.new_language(-1, 0, s0, None, &proto.0);
            self.languages[lang].died = 0;
            self.snapshot.insert(lang, (proto.0.clone(), proto.1.clone(), vec![0; M]));
            one_proto = Some(proto);
        }
        // (the words each key's language of a species started with, and the language)
        let mut language_of: BTreeMap<(Key, usize), (Vec<u8>, Option<usize>)> = BTreeMap::new();
        for (g, (s, rows)) in groups.iter().enumerate() {
            let (s, f) = (*s, found_of[g]);
            let key = match f {
                Some(_) if self.origin == "per_founder" => Key::Group(g),
                Some(f) => Key::Foundation(f, s), // (two species: two languages)
                None if self.origin == "one" => Key::One,
                None if self.origin == "per_species" => Key::Species(s),
                None => Key::Group(g),
            };
            if !protos.contains_key(&key) {
                let number = protos.len();
                let proto = match (f, &one_proto) {
                    (Some(f), _) => self.proto_found(number, f),
                    (None, Some(p)) => p.clone(),
                    (None, None) => self.proto(number, s),
                };
                protos.insert(key, proto);
            }
            let (lex, roots, traits) = protos[&key].clone();
            if !language_of.contains_key(&(key, s)) {
                let lex = if one_proto.is_some() && f.is_none() {
                    wordcraft::adapt_lexicon(&lex, &self.palettes[s])
                } else {
                    lex
                };
                language_of.insert((key, s), (lex, None));
            }
            let (lex, lang) = language_of[&(key, s)].clone();
            let speech =
                Speech { lex: lex.clone(), roots, loan: vec![0; M], adopted: BTreeSet::new(), traits };
            let cid = self.new_comm(-1, 0, s, speech);
            let lid = match lang {
                Some(l) => l,
                None => {
                    let parent = if one_proto.is_some() && f.is_none() { 0 } else { -1 };
                    let lid = self.new_language(parent, 0, s, Some(cid), &lex);
                    language_of.insert((key, s), (lex, Some(lid)));
                    lid
                }
            };
            self.comms[cid].lang = lid as i64;
            for &r in rows {
                comm[s * self.l + r] = cid as i64;
            }
        }
        self.census(w, None, comm, 0);
        self.name_new_cells(w, 0, comm);
    }

    fn new_roots(&mut self) -> Vec<i64> {
        let from = self.next_root;
        self.next_root += M as i64;
        (from..self.next_root).collect()
    }

    fn founded(&mut self, p: wordcraft::Proto, f: Option<usize>) -> (Vec<u8>, Vec<i64>, Traits) {
        let traits = Traits {
            coda: p.coda,
            cluster: p.cluster,
            head_first: p.head_first,
            f,
            length: p.length,
            reach: None,
        };
        (p.lex, self.new_roots(), traits)
    }

    fn proto(&mut self, number: usize, species: usize) -> (Vec<u8>, Vec<i64>, Traits) {
        let rng = &mut Stream::new(self.seed, "tongues/proto", 0, number as i64);
        let p = wordcraft::proto(rng, &self.palettes[species]);
        self.founded(p, None)
    }

    fn proto_found(&mut self, number: usize, f: usize) -> (Vec<u8>, Vec<i64>, Traits) {
        let rng = &mut Stream::new(self.seed, "tongues/foundation", 0, number as i64);
        let p = self.kit.proto_found(rng, f);
        self.founded(p, Some(f))
    }

    // ── each year ──
    /// `pop` and `comm` are by species and row.
    pub fn step(&mut self, w: &World, year: i64, pop: &[f64], comm: &mut [i64]) {
        self.year = year;
        self.name_new_cells(w, year, comm);
        if year % HEAVY_EVERY == 0 {
            self.heavy(w, year, pop, comm);
        }
    }

    fn heavy(&mut self, w: &World, year: i64, pop: &[f64], comm: &mut [i64]) {
        self.census(w, Some(pop), comm, year);
        if self.shift(w, year, pop, comm) {
            self.census(w, Some(pop), comm, year);
        }
        self.split(w, year, pop, comm);
        self.census(w, Some(pop), comm, year);
        let mut contact = self.contacts(w, comm);
        if self.merge(year, comm, &contact) {
            self.census(w, Some(pop), comm, year);
            contact = self.contacts(w, comm);
        }
        let applied = self.change(year, &contact);
        self.rename(&applied);
        self.trade_loans(year);
        self.part_and_join(year, &contact);
        self.changes.retain(|_, c| c.born >= year - WAVE_YEARS);
        let live = &self.changes;
        for c in self.living.values_mut() {
            c.adopted.retain(|x| live.contains_key(x));
        }
    }

    fn census(&mut self, w: &World, pop: Option<&[f64]>, comm: &[i64], year: i64) {
        let n = self.comms.len();
        let (mut cells, mut area, mut speakers) = (vec![0i64; n], vec![0.0; n], vec![0.0; n]);
        let mut rows: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
        for s in 0..self.s {
            let mut mine: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
            for r in 0..self.l {
                let Ok(c) = usize::try_from(comm[s * self.l + r]) else { continue };
                cells[c] += 1;
                area[c] += w.area_km2[r];
                if let Some(pop) = pop {
                    speakers[c] += pop[s * self.l + r];
                }
                mine.entry(c).or_default().push(r);
            }
            rows.extend(mine);
        }
        for (c, record) in self.comms.iter_mut().enumerate() {
            record.cells = cells[c];
            record.area = area[c];
            if pop.is_some() {
                record.speakers = speakers[c];
            }
        }
        self.rows = Some(rows);
        let gone: Vec<usize> = self.living.keys().copied().filter(|&c| cells[c] == 0).collect();
        for c in gone {
            self.kill(c, year);
        }
    }

    // ── splitting and merging ──
    fn split(&mut self, w: &World, year: i64, pop: &[f64], comm: &mut [i64]) {
        for s in 0..self.s {
            let base = s * self.l;
            let joins = w.edges.iter().enumerate().filter_map(|(e, edge)| {
                let (a, b) = (edge.src as usize, edge.dst as usize);
                (self.easy[e] && comm[base + a] >= 0 && comm[base + a] == comm[base + b]).then_some((a, b))
            });
            let labels = components(self.l, joins);
            // the pieces each community is in
            let mut pieces: BTreeMap<usize, BTreeSet<usize>> = BTreeMap::new();
            for r in 0..self.l {
                if let Ok(c) = usize::try_from(comm[base + r]) {
                    pieces.entry(c).or_default().insert(labels[r]);
                }
            }
            for (cid, parts) in pieces.into_iter().filter(|p| p.1.len() > 1) {
                let mine: Vec<usize> = (0..self.l).filter(|&r| comm[base + r] == cid as i64).collect();
                let weigh = |part: usize| -> f64 {
                    mine.iter().filter(|&&r| labels[r] == part).map(|&r| pop[base + r]).sum()
                };
                let mut keeper = (usize::MAX, f64::NEG_INFINITY);
                for &part in &parts {
                    let weight = weigh(part);
                    if weight > keeper.1 {
                        keeper = (part, weight);
                    }
                }
                for &part in parts.iter().filter(|&&p| p != keeper.0) {
                    let new = self.child(cid, year) as i64;
                    for &r in mine.iter().filter(|&&r| labels[r] == part) {
                        comm[base + r] = new;
                    }
                }
            }
            for _ in 0..8 {
                let mut big: BTreeMap<usize, (f64, usize)> = BTreeMap::new();
                for r in 0..self.l {
                    if let Ok(c) = usize::try_from(comm[base + r]) {
                        let held = big.entry(c).or_default();
                        held.0 += w.area_km2[r];
                        held.1 += 1;
                    }
                }
                big.retain(|_, held| held.0 > MAX_COMMUNITY_KM2 && held.1 > 1);
                if big.is_empty() {
                    break;
                }
                for cid in big.into_keys() {
                    self.bisect(w, cid, s, comm, pop, year);
                }
            }
        }
    }

    /// Language shift at frontiers: a cell beside a much denser community of another language of its species takes up
    /// that language.
    fn shift(&mut self, w: &World, year: i64, pop: &[f64], comm: &mut [i64]) -> bool {
        let lang: Vec<i64> = self.comms.iter().map(|c| c.lang).collect();
        let mut changed = false;
        for s in 0..self.s {
            let base = s * self.l;
            let dense = |r: usize| pop[base + r] / w.area_km2[r];
            // each cell's densest neighbour among those that could win it over
            let mut over: BTreeMap<usize, (f64, usize)> = BTreeMap::new();
            for (e, edge) in w.edges.iter().enumerate() {
                let (a, b) = (edge.src as usize, edge.dst as usize);
                let (x, y) = (comm[base + a], comm[base + b]);
                if x < 0 || y < 0 || !self.easy[e] {
                    continue;
                }
                let d = dense(a);
                if lang[x as usize] == lang[y as usize] || !(d >= SHIFT_RATIO * dense(b)) {
                    continue;
                }
                let held = over.entry(b).or_insert((d, a));
                if d > held.0 || (d == held.0 && a < held.1) {
                    *held = (d, a);
                }
            }
            let draws = Draws::new(self.seed, "tongues/shift", year, s as i64);
            let won: Vec<(usize, usize)> = over
                .into_iter()
                .filter(|&(dst, _)| draws.uniform(dst as u64) < SHIFT_CHANCE)
                .map(|(dst, (_, src))| (dst, src))
                .collect();
            // what each won cell takes up, read before any is relabelled
            let taken: Vec<(usize, i64)> = won.iter().map(|&(dst, src)| (dst, comm[base + src])).collect();
            let targets: BTreeSet<i64> = taken.iter().map(|&(_, t)| t).collect();
            for target in targets {
                let rows: Vec<usize> = taken.iter().filter(|&&(_, t)| t == target).map(|&(dst, _)| dst).collect();
                self.relabel(s, &rows, target as usize, comm, true);
                changed = true;
            }
        }
        changed
    }

    /// Split one community that has grown too large into two halves.
    fn bisect(&mut self, w: &World, cid: usize, s: usize, comm: &mut [i64], pop: &[f64], year: i64) {
        let base = s * self.l;
        let mine: Vec<usize> = (0..self.l).filter(|&r| comm[base + r] == cid as i64).collect();
        let local: HashMap<usize, usize> = mine.iter().enumerate().map(|(i, &r)| (r, i)).collect();
        let adjacent: Vec<Vec<(usize, f64)>> = mine
            .iter()
            .map(|&r| {
                w.edges[w.edge_start[r]..w.edge_start[r + 1]]
                    .iter()
                    .filter_map(|e| local.get(&(e.dst as usize)).map(|&j| (j, e.travel)))
                    .collect()
            })
            .collect();
        // the farthest of the community from one of its cells, and how far every one is
        let far = |start: usize| -> (usize, Vec<f64>) {
            let mut dist = vec![f64::INFINITY; mine.len()];
            dist[start] = 0.0;
            // (travel is never negative, so its bits order as the numbers do)
            let mut heap = BinaryHeap::from([std::cmp::Reverse((0u64, start))]);
            while let Some(std::cmp::Reverse((bits, i))) = heap.pop() {
                let d = f64::from_bits(bits);
                if d > dist[i] {
                    continue;
                }
                for &(j, t) in &adjacent[i] {
                    if d + t < dist[j] {
                        dist[j] = d + t;
                        heap.push(std::cmp::Reverse(((d + t).to_bits(), j)));
                    }
                }
            }
            let mut best = (f64::NEG_INFINITY, 0);
            for (i, &d) in dist.iter().enumerate() {
                let d = if d < f64::INFINITY { d } else { -1.0 };
                if d > best.0 {
                    best = (d, i);
                }
            }
            (best.1, dist)
        };
        let (a, _) = far(0);
        let (b, from_a) = far(a);
        let (_, from_b) = far(b);
        let mut side: Vec<bool> = from_b.iter().zip(&from_a).map(|(y, x)| y < x).collect();
        if side.iter().all(|&x| x) || !side.iter().any(|&x| x) {
            side = (0..mine.len()).map(|i| i >= mine.len() / 2).collect();
        }
        let weigh = |which: bool| -> f64 {
            mine.iter().zip(&side).filter(|p| *p.1 == which).map(|p| pop[base + *p.0]).sum()
        };
        if weigh(true) > weigh(false) {
            side.iter_mut().for_each(|x| *x = !*x);
        }
        let new = self.child(cid, year) as i64;
        for (&r, _) in mine.iter().zip(&side).filter(|p| *p.1) {
            comm[base + r] = new;
        }
    }

    /// Who talks to whom: directed pairs of communities, and each one's inner contact.
    fn contacts(&self, w: &World, comm: &[i64]) -> Contact {
        let n = self.comms.len();
        let mut pairs: BTreeMap<(usize, usize), (f64, bool)> = BTreeMap::new();
        let mut inner = vec![0.0; n];
        for s in 0..self.s {
            for t in 0..self.s {
                let mut own = vec![0.0; n];
                for (e, edge) in w.edges.iter().enumerate() {
                    let a = comm[s * self.l + edge.src as usize];
                    let b = comm[t * self.l + edge.dst as usize];
                    if a < 0 || b < 0 || self.crossable.as_ref().is_some_and(|open| !open[e]) {
                        continue;
                    }
                    let (a, b) = (a as usize, b as usize);
                    if s == t && a == b {
                        own[a] += self.weight[e];
                        continue;
                    }
                    let held = pairs.entry((a, b)).or_default();
                    held.0 += if s == t { self.weight[e] } else { self.weight[e] * 0.5 };
                    held.1 |= s == t && self.easy[e];
                }
                if s == t {
                    inner.iter_mut().zip(own).for_each(|(i, x)| *i += x);
                } else {
                    // two species in one cell
                    for r in 0..self.l {
                        let (a, b) = (comm[s * self.l + r], comm[t * self.l + r]);
                        if a >= 0 && b >= 0 {
                            pairs.entry((a as usize, b as usize)).or_default().0 += 1.0;
                        }
                    }
                }
            }
        }
        let mut contact = Contact {
            a: Vec::new(),
            b: Vec::new(),
            w: Vec::new(),
            same: Vec::new(),
            inner,
            outer: vec![0.0; n],
            joined: Vec::new(),
            start: vec![0; n + 1],
        };
        for ((a, b), (total, joined)) in pairs {
            contact.a.push(a);
            contact.b.push(b);
            contact.w.push(total);
            contact.same.push(self.comms[a].species == self.comms[b].species);
            contact.joined.push(joined);
            contact.outer[a] += total;
            contact.start[a + 1] += 1;
        }
        for i in 0..n {
            contact.start[i + 1] += contact.start[i];
        }
        contact
    }

    fn relabel(&mut self, s: usize, rows: &[usize], cid: usize, comm: &mut [i64], adapt: bool) {
        for &r in rows {
            comm[s * self.l + r] = cid as i64;
        }
        if !adapt {
            return;
        }
        let lex = self.living[&cid].lex.clone();
        let allowed = sounds::lexicon_sounds(&lex);
        let v = self.vowel_of(cid, &lex);
        let f = self.f_of(cid);
        for &r in rows {
            let n = self.name_of[s * self.l + r];
            if n >= 0 {
                let name = &mut self.names[n as usize];
                if let Some(form) = self.kit.repair(f, &sounds::adapt(&name.form, &allowed), v, MAX_NAME) {
                    name.form = form;
                }
                name.found = f;
            }
        }
    }

    fn merge(&mut self, year: i64, comm: &mut [i64], contact: &Contact) -> bool {
        let area = |c: usize, comms: &[Community]| comms[c].area;
        let mut touched = BTreeSet::new();
        let mut changed = false;
        let mut pick: Vec<usize> = (0..contact.a.len())
            .filter(|&i| {
                let (a, b) = (contact.a[i], contact.b[i]);
                contact.same[i]
                    && contact.joined[i]
                    && a < b
                    && area(a, &self.comms) + area(b, &self.comms) <= MERGE_MAX_KM2
            })
            .collect();
        pick.sort_by(|&i, &j| {
            contact.w[j]
                .total_cmp(&contact.w[i])
                .then(contact.a[i].cmp(&contact.a[j]))
                .then(contact.b[i].cmp(&contact.b[j]))
        });
        for i in pick {
            let (x, y) = (contact.a[i], contact.b[i]);
            if touched.contains(&x) || touched.contains(&y) {
                continue;
            }
            let split = |c: usize| self.living[&c].lex.split(|&b| b == sounds::SEP);
            let alike = split(x).zip(split(y)).filter(|(p, q)| p == q).count() as f64;
            if alike - 2.0 < MERGE_IDENTICAL * M as f64 {
                continue;
            }
            let (px, py) = (self.comms[x].speakers, self.comms[y].speakers);
            let (keep, gone) = if px > py || (px == py && x <= y) { (x, y) } else { (y, x) };
            let s = self.comms[gone].species;
            let rows: Vec<usize> = (0..self.l).filter(|&r| comm[s * self.l + r] == gone as i64).collect();
            self.relabel(s, &rows, keep, comm, false);
            touched.extend([x, y]);
            changed = true;
        }
        let small: Vec<usize> = self
            .living
            .keys()
            .copied()
            .filter(|&c| self.comms[c].area <= ABSORB_MAX_KM2 && !touched.contains(&c))
            .collect();
        let draws = Draws::new(self.seed, "tongues/absorb", year, 0);
        for c in small {
            let mut best: Option<(f64, usize)> = None;
            for i in contact.start[c]..contact.start[c + 1] {
                let b = contact.b[i];
                let better = best.is_none_or(|(w, o)| contact.w[i] > w || (contact.w[i] == w && b < o));
                if contact.same[i] && contact.joined[i] && !touched.contains(&b) && better {
                    best = Some((contact.w[i], b));
                }
            }
            let Some((most, other)) = best else { continue };
            let share = most / (contact.inner[c] + contact.outer[c] + 1e-9);
            if self.comms[other].speakers >= ABSORB_RATIO * self.comms[c].speakers.max(1.0)
                && share >= ABSORB_SHARE
                && draws.uniform(c as u64) < ABSORB_CHANCE
            {
                let s = self.comms[c].species;
                let rows: Vec<usize> = (0..self.l).filter(|&r| comm[s * self.l + r] == c as i64).collect();
                let differs = self.comms[other].lang != self.comms[c].lang;
                self.relabel(s, &rows, other, comm, differs);
                touched.extend([c, other]);
                changed = true;
            }
        }
        changed
    }

    // ── change ──
    /// Record that a community has been through sound change x.
    fn heard(&mut self, cid: usize, x: usize, year: i64) {
        if !self.rules.contains_key(&x) {
            self.rules.insert(x, self.changes[&x].rule.clone());
        }
        self.history.push((self.comms[cid].head, x, year));
        self.comms[cid].head = self.history.len() as i64 - 1;
    }

    /// (year, change) of every sound change a community has been through up to a year, oldest first.
    pub fn changes_of(&self, cid: usize, until: i64) -> Vec<(i64, usize)> {
        let mut out = Vec::new();
        let mut node = self.comms[cid].head;
        while node >= 0 {
            let (before, x, year) = self.history[node as usize];
            if year <= until {
                out.push((year, x));
            }
            node = before;
        }
        out.reverse();
        out
    }

    fn distinct(lex: &[u8]) -> usize {
        words_of(lex).iter().collect::<HashSet<_>>().len()
    }

    /// Returns the sound changes each community went through.
    fn change(&mut self, year: i64, contact: &Contact) -> Vec<(usize, Vec<Rc<Rule>>)> {
        let living: Vec<usize> = self.living.keys().copied().collect();
        if living.is_empty() {
            return Vec::new();
        }
        let adoptions = self.spread(year, contact);
        let draws = Draws::new(self.seed, "tongues/innovations", year, 0);
        let replaced = Draws::new(self.seed, "tongues/replacements", year, 0);
        let counts: Vec<(u32, u32)> = living
            .iter()
            .map(|&c| {
                let speech = &self.living[&c];
                let steps =
                    HEAVY_EVERY as f64 * self.change_rate / self.generation[self.comms[c].species];
                let reach = speech.traits.reach.unwrap_or(1.0);
                let homophones = (M - Self::distinct(&speech.lex)) as f64;
                // a founded language's sound can drift only so far from its foundation's, so it parts from its kin
                // more by new words, coined in its style
                let boost = if speech.traits.f.is_some() { FOUND_REPLACE_BOOST } else { 1.0 };
                let new = poisson(draws.uniform(c as u64), steps * INNOVATIONS_PER_GENERATION / reach);
                let words = poisson(
                    replaced.uniform(c as u64),
                    steps * (REPLACE_PER_WORD_GENERATION * M as f64 * boost + HOMOPHONE_PRESSURE * homophones) / reach,
                );
                (new, words)
            })
            .collect();
        let mut cache: HashMap<(usize, Vec<u8>, Option<usize>), (Vec<u8>, bool)> = HashMap::new();
        let mut compiled: HashMap<usize, Rc<Rule>> = HashMap::new();
        let mut applied = Vec::new();
        for (k, &cid) in living.iter().enumerate() {
            let mut rules = Vec::new();
            let mut lex = self.living[&cid].lex.clone();
            let taken = adoptions.get(&cid).cloned().unwrap_or_default();
            self.living.get_mut(&cid).unwrap().adopted.extend(&taken);
            let words: Vec<(usize, i64)> = taken
                .iter()
                .filter_map(|x| match self.changes[x].rule {
                    Taken::Word { m, root } => Some((m, root)),
                    Taken::Sound(_) => None,
                })
                .collect();
            if !words.is_empty() {
                lex = self.take_words(cid, &words, &lex, contact, year);
            }
            let f = self.f_of(cid);
            for &x in &taken {
                let Taken::Sound(rule) = &self.changes[&x].rule else { continue };
                let rule = compiled.entry(x).or_insert_with(|| Rc::new(rule.clone())).clone();
                let key = (x, lex.clone(), f);
                if !cache.contains_key(&key) {
                    let new = rule.apply(&lex, MAX_WORD, Some(&|w: &[u8]| self.kit.bad(f, w)));
                    let kept = f.is_none_or(|f| self.keeps_style(f, &lex, &new));
                    cache.insert(key.clone(), (if kept { new } else { lex.clone() }, kept));
                }
                let (new, kept) = &cache[&key];
                let kept = *kept;
                lex = new.clone();
                if kept {
                    self.heard(cid, x, year);
                }
                rules.push(rule);
            }
            for j in 0..counts[k].0 {
                let rng = &mut Stream::new(self.seed, "tongues/innovate", year, (cid * 64) as i64 + j as i64);
                if let Some((x, rule, new)) = self.innovate(rng, cid, &lex, year) {
                    lex = new;
                    rules.push(Rc::new(rule));
                    self.heard(cid, x, year);
                }
            }
            self.living.get_mut(&cid).unwrap().lex = lex;
            for j in 0..counts[k].1 {
                let rng = &mut Stream::new(self.seed, "tongues/replace", year, (cid * 64) as i64 + j as i64);
                self.replace(rng, cid, contact, year);
            }
            if !rules.is_empty() {
                applied.push((cid, rules));
            }
        }
        applied
    }

    fn innovate(&mut self, rng: &mut Stream, cid: usize, lex: &[u8], year: i64) -> Option<(usize, Rule, Vec<u8>)> {
        let homophones = |lex: &[u8]| words_of(lex).len() as i64 - Self::distinct(lex) as i64;
        let before = homophones(lex);
        let f = self.f_of(cid);
        let palette: Vec<usize> = match f {
            Some(f) => self.kit.foundations[f].palette.clone(),
            None => self.palettes[self.comms[cid].species].clone(),
        };
        let style = f.map(|f| self.kit.foundations[f].style);
        let lean = |name: &str| style.and_then(|s| s.drift.iter().find(|d| d.0 == name).map(|d| d.1));
        let lean: Option<&dyn Fn(&str) -> Option<f64>> = if style.is_some() { Some(&lean) } else { None };
        let length = self.living[&cid].traits.length;
        for _ in 0..TRIES_PER_CHANGE {
            let Some(rule) = sounds::propose(rng, &palette, lex, length, lean) else { continue };
            let new = rule.apply(lex, MAX_WORD, Some(&|w: &[u8]| self.kit.bad(f, w)));
            if new == lex || f.is_some_and(|f| !self.keeps_style(f, lex, &new)) {
                continue;
            }
            if homophones(&new) - before > HOMOPHONE_TOLERANCE {
                continue;
            }
            let x = self.next_change;
            self.next_change += 1;
            self.changes.insert(x, Active { rule: Taken::Sound(rule.clone()), born: year, origin: cid });
            self.living.get_mut(&cid).unwrap().adopted.insert(x);
            self.change_log.push((year, x, cid, rule.describe()));
            return Some((x, rule, new));
        }
        None
    }

    /// Which communities take up which of their neighbours' recent changes this step.
    fn spread(&mut self, year: i64, contact: &Contact) -> BTreeMap<usize, Vec<usize>> {
        let n = self.comms.len();
        let held: Vec<(usize, Vec<usize>)> = self
            .living
            .iter()
            .map(|(&c, speech)| {
                (c, speech.adopted.iter().copied().filter(|x| self.changes.contains_key(x)).collect())
            })
            .collect();
        let mut out = BTreeMap::new();
        if held.iter().all(|h| h.1.is_empty()) {
            return out;
        }
        let mut offers: Vec<&[usize]> = vec![&[]; n];
        let mut holders: HashMap<usize, usize> = HashMap::new();
        for (c, xs) in &held {
            offers[*c] = xs;
            xs.iter().for_each(|&x| *holders.entry(x).or_insert(0) += 1);
        }
        // reach: how many communities the older changes a community holds have spread to
        for (c, xs) in &held {
            let old: Vec<usize> = xs
                .iter()
                .copied()
                .filter(|x| self.changes[x].born <= year - WAVE_YEARS / 2)
                .collect();
            if !old.is_empty() {
                let total: f64 = old.iter().map(|x| holders[x] as f64).sum();
                let traits = &mut self.living.get_mut(c).unwrap().traits;
                traits.reach = Some(
                    REACH_MEMORY * traits.reach.unwrap_or(1.0) + (1.0 - REACH_MEMORY) * total / old.len() as f64,
                );
            }
        }
        // (receiver, change) → the log of the chance it does not catch
        let mut missed: BTreeMap<(usize, usize), f64> = BTreeMap::new();
        for i in 0..contact.a.len() {
            if !contact.same[i] {
                continue;
            }
            let (a, b, w) = (contact.a[i], contact.b[i], contact.w[i]);
            if offers[b].is_empty() {
                continue;
            }
            let speakers = |c: usize| self.comms[c].speakers.max(1.0);
            let prestige = pow(speakers(b) / speakers(a), 0.25).clamp(0.5, 2.0);
            let p = (DIFFUSE_MAX * w / (w + CONTACT_HALF) * prestige).clamp(0.0, 0.98);
            for &x in offers[b] {
                if offers[a].binary_search(&x).is_err() {
                    *missed.entry((a, x)).or_insert(0.0) += log1p(-p);
                }
            }
        }
        let draws = Draws::new(self.seed, "tongues/spread", year, 0);
        for ((a, x), miss) in missed {
            if draws.uniform(((a as u64) << 26) + x as u64) < 1.0 - exp(miss) {
                out.entry(a).or_insert_with(Vec::new).push(x);
            }
        }
        out
    }

    /// Take up neighbours' new words: each in the form of the closest neighbour that has it, in our own sounds.
    fn take_words(&mut self, cid: usize, words_new: &[(usize, i64)], lex: &[u8], contact: &Contact, year: i64)
                  -> Vec<u8> {
        let mut partners: Vec<(f64, usize)> = (contact.start[cid]..contact.start[cid + 1])
            .filter(|&i| contact.same[i] && self.living.contains_key(&contact.b[i]))
            .map(|i| (contact.w[i], contact.b[i]))
            .collect();
        partners.sort_by(|x, y| y.0.total_cmp(&x.0).then(x.1.cmp(&y.1)));
        let mut words = words_of(lex);
        let allowed = self.heard_with(cid, lex);
        let v = self.vowel_of(cid, lex);
        let f = self.f_of(cid);
        for &(m, root) in words_new {
            if self.living[&cid].roots[m] == root {
                continue;
            }
            let Some(donor) = partners.iter().map(|p| p.1).find(|c| self.living[c].roots[m] == root) else {
                continue;
            };
            let word = words_of(&self.living[&donor].lex).swap_remove(m);
            let Some(form) = self.kit.repair(f, &sounds::adapt(&word, &allowed), v, MAX_WORD) else { continue };
            words[m] = form;
            let within = self.comms[donor].lang == self.comms[cid].lang;
            let loan = if within { self.living[&donor].loan[m] } else { self.next_loan };
            let speech = self.living.get_mut(&cid).unwrap();
            speech.roots[m] = root;
            speech.loan[m] = loan; // (spread within a language is shared, not borrowed)
            if !within {
                self.log_loan(year, m, donor, cid, 1, self.next_loan);
                self.next_loan += 1;
            }
        }
        joined(&words)
    }

    fn replace(&mut self, rng: &mut Stream, cid: usize, contact: &Contact, year: i64) {
        let lex = self.living[&cid].lex.clone();
        let mut words = words_of(&lex);
        let mut seen: HashMap<Vec<u8>, usize> = HashMap::new();
        words.iter().for_each(|w| *seen.entry(w.clone()).or_insert(0) += 1);
        let weight: Vec<f64> = (0..M)
            .map(|m| {
                let stability = if SHORT.contains(&MEANINGS[m]) { STABLE_WEIGHT } else { 1.0 };
                let twin = if seen[&words[m]] > 1 { 1.0 } else { 0.0 };
                stability * (1.0 + HOMOPHONE_REPLACE_BOOST * twin)
            })
            .collect();
        let total: f64 = weight.iter().sum();
        let p: Vec<f64> = weight.iter().map(|w| w / total).collect();
        let m = rng.weighted(&p);
        let traits = self.living[&cid].traits.clone();
        let v = self.vowel_of(cid, &lex);
        let f = self.f_of(cid);
        let (mut new, mut root, mut loan, mut donor) = (None, 0, 0, 0);
        if rng.random() < LOAN_SHARE {
            let mut from = Vec::new();
            let mut shares = Vec::new();
            for i in contact.start[cid]..contact.start[cid + 1] {
                let c = contact.b[i];
                if self.living.get(&c).is_some_and(|x| x.roots[m] != self.living[&cid].roots[m]) {
                    from.push(c);
                    let near = if self.comms[c].species == self.comms[cid].species {
                        1.0
                    } else {
                        OTHER_SPECIES_LOANS
                    };
                    shares.push(contact.w[i] * self.comms[c].speakers.max(1.0) * near);
                }
            }
            let total: f64 = shares.iter().sum();
            if !from.is_empty() && total > 0.0 {
                let p: Vec<f64> = shares.iter().map(|w| w / total).collect();
                donor = from[rng.weighted(&p)];
                let allowed = self.heard_with(cid, &lex);
                let word = words_of(&self.living[&donor].lex).swap_remove(m);
                new = self.kit.repair(f, &sounds::adapt(&word, &allowed), v, MAX_WORD);
                root = self.living[&donor].roots[m];
                loan = self.next_loan;
                self.next_loan += 1;
            }
        }
        if new.is_none() {
            // a borrowing that could not be made is not a loan, whatever is coined instead
            (loan, donor) = (0, 0);
            if rng.random() < COMPOUND_SHARE && !SHORT.contains(&MEANINGS[m]) {
                let i = rng.below(M as u64) as usize;
                let mut j = rng.below(M as u64 - 1) as usize;
                j += (j >= i) as usize;
                new = self.compose(f, &words[i], &words[j], v, traits.head_first);
                if new.as_ref().is_some_and(|w| w.len() > COMPOUND_MAX) {
                    // worn down at once, as compounds are
                    new = self.kit.repair(f, &new.unwrap()[..COMPOUND_MAX], v, MAX_WORD);
                }
            }
            if new.as_ref().is_none_or(|w| seen.contains_key(w)) {
                let short = SHORT.contains(&MEANINGS[m]);
                new = match f {
                    // coined in the foundation's style, from the sounds the language has now
                    Some(f) => {
                        let (lo, hi) = if short { FOUND_SHORT } else { FOUND_LONG };
                        let fd = &self.kit.foundations[f];
                        fd.draw_tries(self.kit.library, rng, &PART_OF[m..m + 1], lo, hi, 30).and_then(|w| {
                            let allowed = self.heard_with(cid, &lex);
                            self.kit.repair(Some(f), &sounds::adapt(&w, &allowed), v, MAX_WORD)
                        })
                    }
                    None => {
                        let (low, high) = if short { SYLLABLES_SHORT } else { SYLLABLES_LONG };
                        let n = (low + rng.below(high + 1 - low)) as usize;
                        Some(sounds::coin(rng, &lex, traits.coda, traits.cluster, n, MAX_WORD))
                    }
                };
            }
            root = self.next_root;
            self.next_root += 1;
        }
        let Some(new) = new.filter(|w| self.kit.ok(f, w, MAX_WORD)) else { return };
        words[m] = new;
        let speech = self.living.get_mut(&cid).unwrap();
        speech.lex = joined(&words);
        speech.roots[m] = root;
        speech.loan[m] = loan;
        if loan != 0 {
            self.log_loan(year, m, donor, cid, 0, loan);
        }
        self.word_change(year, cid, m, root);
    }

    pub(crate) fn compose(&self, f: Option<usize>, a: &[u8], b: &[u8], v: usize, head_first: bool) -> Option<Vec<u8>> {
        let (first, second) = if head_first { (b, a) } else { (a, b) };
        [[first, second].concat(), [first, &[code(v)], second].concat()]
            .into_iter()
            .find(|form| self.kit.ok(f, form, MAX_WORD))
            .or_else(|| self.kit.repair(f, &[first, second].concat(), v, MAX_WORD))
    }

    /// The new word may spread to neighbours like a sound change.
    fn word_change(&mut self, year: i64, cid: usize, m: usize, root: i64) {
        let x = self.next_change;
        self.next_change += 1;
        self.changes.insert(x, Active { rule: Taken::Word { m, root }, born: year, origin: cid });
        self.living.get_mut(&cid).unwrap().adopted.insert(x);
    }

    fn log_loan(&mut self, year: i64, m: usize, donor: usize, cid: usize, kind: i64, event: i64) {
        self.loan_log.push([
            year,
            m as i64,
            self.comms[donor].lang,
            self.comms[cid].lang,
            donor as i64,
            cid as i64,
            kind,
            event,
        ]);
    }

    /// Borrowing along the long-range contacts.
    fn trade_loans(&mut self, year: i64) {
        for (from, to, strength) in self.trade.clone() {
            if !self.living.contains_key(&from) || !self.living.contains_key(&to) {
                continue; // dead, not yet born, or never a community
            }
            if self.comms[from].lang == self.comms[to].lang {
                continue; // one language: ordinary spread does this
            }
            let other = self.comms[from].species != self.comms[to].species;
            let rate = TRADE_RATE * strength * if other { TRADE_OTHER_SPECIES } else { 1.0 };
            // a tongue already full of loans takes fewer
            let loans = self.living[&to].loan.iter().filter(|&&x| x != 0).count() as f64;
            let room = 1.0 - TRADE_SATURATION * loans / M as f64;
            let draws = Draws::new(self.seed, "tongues/trade", year, ((from as i64) << 24) + to as i64);
            let wanted: Vec<usize> = (0..M)
                .filter(|&m| {
                    let stability = if SHORT.contains(&MEANINGS[m]) { STABLE_WEIGHT } else { 1.0 };
                    let basic = if other { TRADE_BASIC_OTHER_SPECIES * TRADE_BASIC } else { TRADE_BASIC };
                    let weight = if TRADE_WORDS.contains(&MEANINGS[m]) { 1.0 } else { basic * stability };
                    let differs = self.living[&from].roots[m] != self.living[&to].roots[m];
                    let chance = -expm1(-rate * room.max(0.0) * weight * differs as u8 as f64);
                    draws.uniform(m as u64) < chance
                })
                .collect();
            if wanted.is_empty() {
                continue;
            }
            let lex = self.living[&to].lex.clone();
            let mut words = words_of(&lex);
            let given = words_of(&self.living[&from].lex);
            let allowed = self.heard_with(to, &lex);
            let v = self.vowel_of(to, &lex);
            let f = self.f_of(to);
            for m in wanted {
                let form = self.kit.repair(f, &sounds::adapt(&given[m], &allowed), v, MAX_WORD);
                let Some(form) = form.filter(|w| self.kit.ok(f, w, MAX_WORD)) else { continue };
                words[m] = form;
                let root = self.living[&from].roots[m];
                let loan = self.next_loan;
                let speech = self.living.get_mut(&to).unwrap();
                speech.roots[m] = root;
                speech.loan[m] = loan;
                self.log_loan(year, m, from, to, 2, loan);
                self.next_loan += 1;
                self.word_change(year, to, m, root);
            }
            self.living.get_mut(&to).unwrap().lex = joined(&words);
        }
    }

    // ── languages ──
    /// How well two (words, roots) understand each other, 0 … 1: the mean over meanings of the likeness of words of
    /// one root, nothing for words of different roots.
    pub fn intelligibility(&mut self, x: (&[u8], &[i64]), y: (&[u8], &[i64])) -> f64 {
        let (xs, ys) = (words_of(x.0), words_of(y.0));
        let (mut same, mut alike) = (0usize, 0.0);
        for (m, (a, b)) in xs.iter().zip(&ys).enumerate() {
            if x.1[m] != y.1[m] {
                continue;
            }
            if a == b {
                same += 1;
                continue;
            }
            let key = (a.clone(), b.clone());
            let d = match self.distances.get(&key) {
                Some(&d) => d,
                None => {
                    let d = edit_distance(a, b);
                    if self.distances.len() > WORD_DISTANCE_CACHE {
                        self.distances.clear();
                    }
                    self.distances.insert(key, d);
                    d
                }
            };
            let longest = a.len().max(b.len()) as f64;
            alike += (1.0 - SIMILARITY_SLOPE * (d as f64 / 20.0) / longest).max(0.0);
        }
        (same as f64 + alike) / M as f64
    }

    fn understands(&mut self, a: usize, b: usize) -> f64 {
        let (x, y) = (self.as_spoken(a), self.as_spoken(b));
        self.intelligibility((&x.0, &x.1), (&y.0, &y.1))
    }

    /// Languages part from and join one another as their communities can or cannot understand them.
    fn part_and_join(&mut self, year: i64, contact: &Contact) {
        let living: Vec<usize> = self.living.keys().copied().collect();
        let mut members: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
        for &c in &living {
            members.entry(self.comms[c].lang as usize).or_default().push(c);
        }
        for (&lid, cs) in &members {
            let anchor = self.languages[lid].anchor;
            let holds = usize::try_from(anchor)
                .is_ok_and(|a| self.living.contains_key(&a) && self.comms[a].lang == lid as i64);
            if !holds {
                self.languages[lid].anchor = self.largest(cs).map_or(-1, |c| c as i64);
            }
        }
        // succession: a language whose core no longer understands the language as it was at its birth has become a new
        // language; the old one ends, the new one is its child
        let olds: Vec<usize> = members.keys().copied().filter(|l| self.born_roots.contains_key(l)).collect();
        let values: Vec<f64> = olds
            .iter()
            .map(|&lid| {
                let now = self.as_spoken(self.languages[lid].anchor as usize);
                let (then, roots) = (self.born_words[&lid].clone(), self.born_roots[&lid].clone());
                self.intelligibility((&now.0, &now.1), (&then, &roots))
            })
            .collect();
        for (lid, value) in olds.into_iter().zip(values) {
            if value < INTELLIGIBLE - HYSTERESIS {
                let anchor = self.languages[lid].anchor as usize;
                let spoken = self.as_spoken(anchor);
                let new =
                    self.new_language(lid as i64, year, self.languages[lid].species, Some(anchor), &spoken.0);
                let moved = members.remove(&lid).unwrap_or_default();
                for &c in &moved {
                    self.comms[c].lang = new as i64;
                }
                members.insert(new, moved);
                self.snapshot.insert(lid, spoken);
                self.languages[lid].died = year;
            }
        }
        let pairs: Vec<(usize, usize)> = members
            .iter()
            .flat_map(|(&lid, cs)| {
                let anchor = self.languages[lid].anchor as usize;
                cs.iter().copied().filter(move |&c| c != anchor).map(move |c| (anchor, c))
            })
            .collect();
        let mut leavers: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
        for (anchor, c) in pairs {
            if self.understands(anchor, c) < INTELLIGIBLE - HYSTERESIS {
                leavers.entry(self.comms[c].lang as usize).or_default().push(c);
            }
        }
        for (lid, mut rest) in leavers {
            rest.sort_by(|&x, &y| self.comms[y].speakers.total_cmp(&self.comms[x].speakers).then(x.cmp(&y)));
            // first, a neighbouring language the leaver understands
            let mut tries = Vec::new();
            for &c in &rest {
                let langs: BTreeSet<i64> = (contact.start[c]..contact.start[c + 1])
                    .filter(|&i| contact.same[i] && self.living.contains_key(&contact.b[i]))
                    .map(|i| self.comms[contact.b[i]].lang)
                    .filter(|&l| l != lid as i64 && l != -1)
                    .collect();
                tries.extend(
                    langs.into_iter().filter(|&l| self.languages[l as usize].died < 0).map(|l| (c, l as usize)),
                );
            }
            if !tries.is_empty() {
                let mut best: BTreeMap<usize, (f64, usize)> = BTreeMap::new();
                for (c, other) in tries {
                    let v = self.understands(c, self.languages[other].anchor as usize);
                    if v >= INTELLIGIBLE && best.get(&c).is_none_or(|b| v > b.0) {
                        best.insert(c, (v, other));
                    }
                }
                for (&c, &(_, other)) in &best {
                    self.comms[c].lang = other as i64;
                }
                rest.retain(|c| !best.contains_key(c));
            }
            while !rest.is_empty() {
                let anchor = rest.remove(0);
                let words = self.living[&anchor].lex.clone();
                let new =
                    self.new_language(lid as i64, year, self.comms[anchor].species, Some(anchor), &words);
                self.comms[anchor].lang = new as i64;
                let join: Vec<usize> =
                    rest.iter().copied().filter(|&c| self.understands(anchor, c) >= INTELLIGIBLE).collect();
                for &c in &join {
                    self.comms[c].lang = new as i64;
                }
                rest.retain(|c| !join.contains(c));
            }
        }
        let mut speakers: BTreeMap<i64, f64> = BTreeMap::new();
        for &c in &living {
            *speakers.entry(self.comms[c].lang).or_insert(0.0) += self.comms[c].speakers;
        }
        for lid in 0..self.languages.len() {
            if self.languages[lid].died >= 0 {
                continue;
            }
            match speakers.get(&(lid as i64)) {
                Some(&n) => self.languages[lid].speakers = n,
                None => {
                    // its last communities now speak another language
                    let anchor = self.languages[lid].anchor;
                    if usize::try_from(anchor).is_ok_and(|a| self.living.contains_key(&a)) {
                        let spoken = self.as_spoken(anchor as usize);
                        self.snapshot.insert(lid, spoken);
                    }
                    self.languages[lid].died = year;
                }
            }
        }
    }

    // ── place names ──
    pub fn name_new_cells(&mut self, w: &World, year: i64, comm: &[i64]) {
        if self.coined.is_empty() {
            for n in &self.names {
                self.coined.entry(n.lang).or_default().insert(n.original.clone());
            }
        }
        let cells = self.s * self.l;
        for i in 0..cells {
            let n = self.name_of[i];
            if self.had[i] && comm[i] < 0 && n >= 0 {
                self.names[n as usize].dormant = year;
            }
        }
        for i in 0..cells {
            if comm[i] >= 0 && !self.had[i] {
                self.name_cell(w, i / self.l, i % self.l, comm[i] as usize, year, comm);
            }
        }
        self.had = comm.iter().map(|&c| c >= 0).collect();
    }

    fn name_cell(&mut self, w: &World, s: usize, r: usize, cid: usize, year: i64, comm: &[i64]) {
        let lex = self.living[&cid].lex.clone();
        let allowed = sounds::lexicon_sounds(&lex);
        let v = self.vowel_of(cid, &lex);
        let f = self.f_of(cid);
        let here = s * self.l + r;
        let n = self.name_of[here];
        if n >= 0 {
            let name = &mut self.names[n as usize];
            if name.dormant >= 0 && year - name.dormant <= NAME_MEMORY_YEARS {
                if let Some(form) = self.kit.repair(f, &sounds::adapt(&name.form, &allowed), v, MAX_NAME) {
                    name.form = form;
                }
                name.dormant = -1;
                name.found = f;
                return;
            }
        }
        for t in 0..self.s {
            let m = self.name_of[t * self.l + r];
            if t != s && comm[t * self.l + r] >= 0 && m >= 0 && self.names[m as usize].dormant < 0 {
                let old = &self.names[m as usize];
                if let Some(form) = self.kit.repair(f, &sounds::adapt(&old.form, &allowed), v, MAX_NAME) {
                    let name = Name { form, dormant: -1, found: f, ..old.clone() };
                    self.add_name(here, name);
                    return;
                }
            }
        }
        let rng = &mut Stream::new(self.seed, "tongues/name", year, here as i64);
        let near = self.names_near(w, r);
        let lang = self.comms[cid].lang;
        let words = words_of(&lex);
        let head_first = self.living[&cid].traits.head_first;
        let mut chosen = (Vec::new(), String::new());
        for _ in 0..NAME_TRIES {
            // not the name of a place nearby, or one its language gave elsewhere, if it can be helped
            let (form, meaning) =
                self.kit.coin_place(rng, &words, self.land_marks[r], f, head_first, &lex, true);
            chosen = (self.kit.fit_name(&form, f, &lex), meaning);
            let form = &chosen.0;
            let taken = near.contains(form) || self.coined.get(&lang).is_some_and(|set| set.contains(form));
            let stutters = form.windows(4).any(|x| x[0] == x[2] && x[1] == x[3]);
            if !taken && !stutters && self.kit.spell_name(form, f).chars().count() >= NAME_LETTERS_MIN {
                break;
            }
        }
        let (form, meaning) = chosen;
        let name = Name { form: form.clone(), meaning, given: year, lang, original: form, dormant: -1, found: f };
        self.add_name(here, name);
    }

    fn add_name(&mut self, here: usize, name: Name) {
        self.name_of[here] = self.names.len() as i64;
        self.coined.entry(name.lang).or_default().insert(name.original.clone());
        self.names.push(name);
    }

    /// The names of the places within a few neighbours of a row.
    fn names_near(&self, w: &World, r: usize) -> HashSet<Vec<u8>> {
        let mut seen = BTreeSet::from([r]);
        let mut edge = vec![r];
        for _ in 0..NAME_RINGS {
            let mut next = Vec::new();
            for x in edge {
                for e in &w.edges[w.edge_start[x]..w.edge_start[x + 1]] {
                    if seen.insert(e.dst as usize) {
                        next.push(e.dst as usize);
                    }
                }
            }
            edge = next;
        }
        let mut out = HashSet::new();
        for s in 0..self.s {
            for &r in &seen {
                let n = self.name_of[s * self.l + r];
                if n >= 0 {
                    out.insert(self.names[n as usize].form.clone());
                }
            }
        }
        out
    }

    /// Place names follow the sound changes of whoever lives there.
    fn rename(&mut self, applied: &[(usize, Vec<Rc<Rule>>)]) {
        for (cid, rules) in applied {
            let cid = *cid;
            if !self.living.contains_key(&cid) {
                continue;
            }
            let s = self.comms[cid].species;
            let Some(rows) = self.rows.as_ref().and_then(|x| x.get(&cid)) else { continue };
            let ids: Vec<usize> =
                rows.iter().filter_map(|&r| usize::try_from(self.name_of[s * self.l + r]).ok()).collect();
            if ids.is_empty() {
                continue;
            }
            let forms: Vec<Vec<u8>> = ids.iter().map(|&n| self.names[n].form.clone()).collect();
            let mut lex = joined(&forms);
            let f = self.f_of(cid);
            for rule in rules {
                lex = rule.apply(&lex, MAX_NAME, Some(&|w: &[u8]| self.kit.bad(f, w)));
            }
            for (n, form) in ids.into_iter().zip(words_of(&lex)) {
                let name = &self.names[n];
                let worn = form.len() < 3
                    || (form.len() < 5 && self.kit.spell_name(&form, name.found).chars().count() < 3);
                // a name worn down to two letters keeps its old form
                if form != name.form && !worn {
                    self.names[n].form = form;
                }
            }
        }
    }

    // ── questions ──
    /// The first language a language descends from.
    pub fn family(&self, mut lid: usize) -> usize {
        while let Ok(parent) = usize::try_from(self.languages[lid].parent) {
            lid = parent;
        }
        lid
    }

    /// The language each community speaks (-1: the dead ones).
    pub fn language_of(&self) -> Vec<i64> {
        self.comms.iter().map(|c| if c.died >= 0 { -1 } else { c.lang }).collect()
    }

    /// A language as spoken now, or as last spoken.
    pub fn lexicon_of(&self, lid: usize) -> Lexicon {
        let anchor = self.languages[lid].anchor;
        match usize::try_from(anchor) {
            Ok(a) if self.languages[lid].died < 0 && self.living.contains_key(&a) => self.as_spoken(a),
            _ => self.snapshot.get(&lid).cloned().unwrap_or_default(),
        }
    }

    /// What a species calls a row, as spelt by those who say it now; None where it has no living name.
    pub fn place_name(&self, species: usize, row: usize) -> Option<String> {
        let n = *self.name_of.get(species * self.l + row)?;
        let name = self.names.get(usize::try_from(n).ok()?)?;
        (name.dormant < 0).then(|| self.spell_name(&name.form, name.found))
    }

    /// What the people living at a row call it; where nobody lives, the name of the nearest named place within a few
    /// neighbours (an eruption is named for the land around the mountain); None on empty land.
    pub fn local_name(&self, w: &World, row: usize) -> Option<String> {
        const RINGS: usize = 2;
        if row >= self.l {
            return None;
        }
        let species = self.name_of.len() / self.l.max(1);
        let mut seen = BTreeSet::from([row]);
        let mut edge = vec![row];
        for _ in 0..=RINGS {
            let mut here = edge.clone();
            here.sort_unstable();
            for r in here {
                if let Some(name) = (0..species).find_map(|s| self.place_name(s, r)) {
                    return Some(name);
                }
            }
            let mut next = Vec::new();
            for &x in &edge {
                for e in &w.edges[w.edge_start[x]..w.edge_start[x + 1]] {
                    if seen.insert(e.dst as usize) {
                        next.push(e.dst as usize);
                    }
                }
            }
            edge = next;
        }
        None
    }

    pub fn spell_name(&self, form: &[u8], f: Option<usize>) -> String {
        self.kit.spell_name(form, f)
    }

    /// Whether a language is one of the foundations whose spellings are folded before being compared.
    pub fn folds(&self, f: Option<usize>) -> bool {
        self.kit.scheme(f).is_some_and(|name| MORE_LANGUAGES.contains(&name))
    }

    /// (words, spelling, whether its compounds put the head first)
    pub(crate) fn language_parts(&self, lid: usize) -> (Vec<u8>, Option<usize>, bool) {
        let lex = self.lexicon_of(lid).0;
        let f = self.languages[lid].found;
        let head_first = match f {
            Some(f) => self.kit.foundations[f].style.head_first,
            None => usize::try_from(self.languages[lid].anchor)
                .ok()
                .and_then(|a| self.living.get(&a))
                .is_some_and(|c| c.traits.head_first),
        };
        (lex, f, head_first)
    }

    /// A fresh place name in a language for land with these marks, as the history coins them: (name, meaning). For
    /// exports; nothing is recorded.
    pub fn coin_place_for(&self, lid: usize, marks: u32, rng: &mut Stream, coast: bool) -> (String, String) {
        let (lex, f, head_first) = self.language_parts(lid);
        let words = words_of(&lex);
        let (form, meaning) = self.kit.coin_place(rng, &words, marks, f, head_first, &lex, coast);
        (self.kit.spell_name(&self.kit.fit_name(&form, f, &lex), f), meaning)
    }

    /// How well speakers of one language understand another, as the words of each are now (nothing kept).
    pub fn intelligibility_ro(&self, a: usize, b: usize) -> f64 {
        let (x, y) = (self.lexicon_of(a), self.lexicon_of(b));
        let (xs, ys) = (words_of(&x.0), words_of(&y.0));
        let (mut same, mut alike) = (0usize, 0.0);
        for (m, (p, q)) in xs.iter().zip(&ys).enumerate() {
            if x.1[m] != y.1[m] {
                continue;
            }
            if p == q {
                same += 1;
                continue;
            }
            let d = edit_distance(p, q);
            let longest = p.len().max(q.len()) as f64;
            alike += (1.0 - SIMILARITY_SLOPE * (d as f64 / 20.0) / longest).max(0.0);
        }
        (same as f64 + alike) / M as f64
    }

    /// One word of a language as a name.
    pub fn name_word(&self, lid: usize, meaning: &str) -> String {
        let (lex, f, _) = self.language_parts(lid);
        self.kit.name_word(&lex, f, meaning)
    }

    /// A name of two meanings, `first` marking `second`.
    pub fn name_compound(&self, lid: usize, first: &str, second: &str) -> String {
        let (lex, f, head_first) = self.language_parts(lid);
        self.kit.name_compound(&lex, f, head_first, first, second)
    }

    /// A personal name in a language: (name, gloss).
    pub fn person_name(&self, lid: usize, first: &str, second: &str, roll: f64, u: f64) -> (String, String) {
        let (lex, f, _) = self.language_parts(lid);
        let (form, gloss) = self.kit.person_form(&words_of(&lex), f, first, second, roll, u, &lex);
        (self.kit.spell_name(&form, f), gloss)
    }

    /// What a people calls itself: its own word for a person in the language its first group spoke, made longer with
    /// another of its words where that is very short or another people's name (the rule of the Python reference's
    /// `people_name`). None where the people has no language.
    pub fn people_name(&self, species: usize, taken: &BTreeSet<String>) -> Option<String> {
        let lid = (0..self.languages.len()).find(|&l| self.languages[l].species == species && self.born_words.contains_key(&l))?;
        let (lex, f) = (&self.born_words[&lid], self.languages[lid].found);
        let words = words_of(lex);
        let head_first = f.is_some_and(|f| self.kit.foundations[f].style.head_first);
        let spelt = |form: &[u8]| self.kit.spell_name(&self.kit.fit_name(form, f, lex), f);
        let person = &words[wordcraft::meaning("person")];
        let mut forms = vec![spelt(person)];
        for noun in ["earth", "mountain", "river", "sea"] {
            let joined = self.kit.name_join(person, &words[wordcraft::meaning(noun)], f, lex, head_first, wordcraft::NAME_COINED_MAX);
            forms.push(spelt(&joined));
        }
        let fallback = forms[0].clone();
        Some(forms.into_iter().find(|n| n.chars().count() >= 4 && !taken.contains(n)).unwrap_or(fallback))
    }

    /// The scenario with its made-up peoples (`unique`) named from their own languages, as they stand when the history
    /// begins (the same on every replay); the scenario itself where there are none.
    pub fn named_scenario<'s>(&self, scenario: &'s crate::scenario::Scenario) -> std::borrow::Cow<'s, crate::scenario::Scenario> {
        if !scenario.species.iter().any(|s| s.unique) {
            return std::borrow::Cow::Borrowed(scenario);
        }
        let mut named = scenario.clone();
        let mut taken: BTreeSet<String> = scenario.species.iter().filter(|s| !s.unique).map(|s| s.name.clone()).collect();
        for (k, s) in named.species.iter_mut().enumerate() {
            if !s.unique {
                continue;
            }
            if let Some(name) = self.people_name(k, &taken) {
                taken.insert(name.clone());
                s.name = name;
            }
        }
        std::borrow::Cow::Owned(named)
    }

    /// The letters of a word of the history as plainly written.
    pub fn plain(&self, form: &[u8]) -> Vec<&'static str> {
        form.iter().filter_map(|&x| sound(x)).map(|i| sounds::TABLE[i].0).collect()
    }
}

/// The words of a lexicon joined, with `#` at both ends.
fn joined(words: &[Vec<u8>]) -> Vec<u8> {
    let mut lex = vec![sounds::SEP];
    for w in words {
        lex.extend(w);
        lex.push(sounds::SEP);
    }
    lex
}

/// Per species, the foundation of each founding group, every "random" one drawn from the history's seed.
pub fn draw_foundations(seed: i64, folk: &[Folk]) -> Vec<Vec<String>> {
    let chosen: BTreeSet<&str> = folk.iter().flat_map(|f| f.foundations.iter().map(String::as_str)).collect();
    let mut pool: Vec<&str> = FOUNDATIONS.iter().copied().filter(|n| !chosen.contains(n)).collect();
    if pool.is_empty() {
        pool = FOUNDATIONS.to_vec();
    }
    let mut rng = Stream::new(seed, "tongues/foundations", 0, 0);
    let mut bag: Vec<&str> = Vec::new();
    folk.iter()
        .map(|one| {
            one.foundations
                .iter()
                .map(|name| {
                    if name != RANDOM_FOUNDATION {
                        return name.clone();
                    }
                    if bag.is_empty() {
                        bag = pool.clone();
                        for i in (1..bag.len()).rev() {
                            let j = rng.below(i as u64 + 1) as usize;
                            bag.swap(i, j);
                        }
                    }
                    bag.pop().unwrap().to_string()
                })
                .collect()
        })
        .collect()
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Folk { id, sounds, foundations, lifespan });
crate::snap_struct!(Traits { coda, cluster, head_first, f, length, reach });
crate::snap_struct!(Speech { lex, roots, loan, adopted, traits });
crate::snap_struct!(Active { rule, born, origin });
crate::snap_struct!(Community { species, parent, born, died, lang, head, cells, area, speakers });
crate::snap_struct!(Language { name, parent, born, died, species, speakers, anchor, found });
crate::snap_struct!(Name { form, meaning, given, lang, original, dormant, found });
crate::snap_struct!(Contact { a, b, w, same, inner, outer, joined, start });

impl crate::snap::Snap for Taken {
    fn put(&self, w: &mut crate::snap::W) {
        match self {
            Taken::Sound(r) => { w.0.push(0); r.put(w); }
            Taken::Word { m, root } => { w.0.push(1); m.put(w); root.put(w); }
        }
    }
    fn get(r: &mut crate::snap::R) -> crate::snap::Res<Self> {
        match r.take(1)?[0] {
            0 => Ok(Taken::Sound(crate::snap::Snap::get(r)?)),
            1 => Ok(Taken::Word { m: crate::snap::Snap::get(r)?, root: crate::snap::Snap::get(r)? }),
            _ => Err("a change in the saved state is of no known kind".into()),
        }
    }
}

// (the foundations, palettes and tables `Tongues::new` made from the scenario stay; the speech as it has become is saved;
// `distances` is a cache)
crate::snap_part!(Tongues<'a> {
    save: weight, easy, crossable, year, comms, living, next_root, changes, next_change, change_log, history, rules, languages,
          snapshot, born_words, born_roots, name_of, names, had, next_loan, trade, loan_log, coined, rows;
    part: ;
    opt: ;
    land: land_marks, weight_all, easy_all;
    keep: seed, origin, change_rate, palettes, species_found, species_languages, generation, s, l;
    skip: kit, distances
});

/// The borrowings log: the longest list in a history (millions of rows by year 6000), so it is saved column by column, each
/// as the differences from the row before, which are mostly small.
#[derive(Default)]
pub struct LoanLog(pub Vec<[i64; 8]>);

impl std::ops::Deref for LoanLog {
    type Target = Vec<[i64; 8]>;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}

impl std::ops::DerefMut for LoanLog {
    fn deref_mut(&mut self) -> &mut Self::Target {
        &mut self.0
    }
}

impl<'a> IntoIterator for &'a LoanLog {
    type Item = &'a [i64; 8];
    type IntoIter = std::slice::Iter<'a, [i64; 8]>;
    fn into_iter(self) -> Self::IntoIter {
        self.0.iter()
    }
}

impl crate::snap::Snap for LoanLog {
    fn put(&self, w: &mut crate::snap::W) {
        w.var(self.0.len() as u64);
        for col in 0..8 {
            let mut before = 0i64;
            for row in &self.0 {
                w.zig(row[col].wrapping_sub(before));
                before = row[col];
            }
        }
    }
    fn get(r: &mut crate::snap::R) -> crate::snap::Res<Self> {
        let n = r.count()?;
        let mut rows = vec![[0i64; 8]; n];
        for col in 0..8 {
            let mut before = 0i64;
            for row in rows.iter_mut() {
                before = before.wrapping_add(r.zig()?);
                row[col] = before;
            }
        }
        Ok(LoanLog(rows))
    }
}

impl Tongues<'_> {
    /// The state field by field, to find which differs when two engines should be the same history.
    pub fn state_fields(&self) -> Vec<(&'static str, Vec<u8>)> {
        use crate::snap::{Snap, W};
        fn one<T: Snap>(n: &'static str, x: &T) -> (&'static str, Vec<u8>) {
            let mut w = W::default();
            x.put(&mut w);
            (n, w.0)
        }
        vec![one("weight", &self.weight), one("easy", &self.easy), one("crossable", &self.crossable), one("year", &self.year),
             one("comms", &self.comms), one("living", &self.living), one("next_root", &self.next_root), one("changes", &self.changes),
             one("next_change", &self.next_change), one("change_log", &self.change_log), one("history", &self.history),
             one("rules", &self.rules), one("languages", &self.languages), one("snapshot", &self.snapshot),
             one("born_words", &self.born_words), one("born_roots", &self.born_roots), one("name_of", &self.name_of),
             one("names", &self.names), one("had", &self.had), one("next_loan", &self.next_loan), one("trade", &self.trade),
             one("loan_log", &self.loan_log), one("coined", &self.coined), one("rows", &self.rows)]
    }
}
