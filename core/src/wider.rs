//! Words for the wider meanings, worked out from the recorded history when they are asked for (legacy/python/histsim/sim/extended.py
//! and vocabulary.py, where the rules are told). Read only: nothing here changes a history, and the same history gives
//! the same words.

use std::collections::{BTreeMap, HashMap, HashSet};
use std::sync::OnceLock;

use serde_json::Value;

use crate::maths::log;
use crate::rng::{Draws, Stream};
use crate::sounds::{self, code};
use crate::spelling::spell;
use crate::tongues::{Taken, Tongues, M};
use crate::words::MEANINGS;

const DONOR_DEPTH: usize = 2;
const PLAIN_CODA: f64 = 0.3;
const PLAIN_CLUSTER: f64 = 0.1;
use crate::sounds::MAX_WORD;
const COMPOUND_MAX: usize = 7;
const REPLACE_PER_WORD_GENERATION: f64 = 0.004;
const LOAN_SHARE: f64 = 0.4;
const FOUND_REPLACE_BOOST: f64 = 2.5;
const WIDER_STAYS: f64 = 0.6;
const WIDER_TRAVELS: f64 = 1.0;
const WIDER_LOANS_TRAVELS: f64 = 0.7;
const WIDER_LENGTH: (usize, usize) = (5, 10);
const WIDER_COMPOUND: f64 = 0.5;

/// One wider meaning.
pub struct Concept {
    pub word: String,
    pub pos: String,
    /// goods, tools, crafts, faith, rule: borrowed readily
    pub travels: bool,
    /// two meanings it can be built from
    pub recipe: Vec<String>,
    /// the basic meaning that tells it apart from a word that sounds the same
    pub tell: String,
    /// its chances are its own: adding meanings moves none
    pub key: i64,
}

/// The wider meanings, in order (core/tools/tables.py writes them from vocabulary.py).
pub fn concepts() -> &'static [Concept] {
    static CONCEPTS: OnceLock<Vec<Concept>> = OnceLock::new();
    CONCEPTS.get_or_init(|| {
        let data: Value =
            serde_json::from_str(include_str!("../data/vocabulary.json")).expect("data/vocabulary.json");
        let text = |v: &Value| v.as_str().unwrap_or("").to_string();
        data.as_array()
            .into_iter()
            .flatten()
            .map(|c| Concept {
                word: text(&c["word"]),
                pos: text(&c["pos"]),
                travels: c["travels"].as_bool().unwrap_or(false),
                recipe: c["recipe"].as_array().into_iter().flatten().map(text).collect(),
                tell: text(&c["tell"]),
                key: c["key"].as_i64().unwrap_or(0),
            })
            .collect()
    })
}

/// Where a wider word came from.
#[derive(Clone, Debug, PartialEq)]
pub enum Origin {
    Old,
    New(i64),
    Compound(i64, Vec<String>),
    /// (year, the giving language)
    Loan(i64, usize),
    /// (how it came before, the basic meaning added)
    Apart(Box<Origin>, String),
}

/// What decides how words are made in a family.
struct Speech {
    f: Option<usize>,
    first: usize,
    proto: i64,
    head_first: bool,
}

/// The wider vocabulary of a history as it stands.
pub struct Wider<'a, 't> {
    t: &'a Tongues<'t>,
    /// into language → (year, from language, from community), in order
    loans: HashMap<usize, Vec<(i64, usize, i64)>>,
    chains: HashMap<usize, Vec<(i64, usize)>>,
    made: HashMap<(usize, i64, i64, usize, usize), (Vec<u8>, Origin)>,
    /// language → its wider words, in the concepts' order
    spoken: BTreeMap<usize, Vec<(Vec<u8>, Origin)>>,
}

pub(crate) fn basic_at(meaning: &str) -> usize {
    MEANINGS.iter().position(|&m| m == meaning).expect("a basic meaning")
}

pub(crate) fn word_of(lex: &[u8], at: usize) -> Vec<u8> {
    if lex.len() < 2 {
        return Vec::new();
    }
    lex[1..lex.len() - 1].split(|&b| b == b'#').nth(at).unwrap_or_default().to_vec()
}

pub(crate) fn concept(meaning: &str) -> Option<usize> {
    concepts().iter().position(|c| c.word == meaning)
}

impl<'a, 't> Wider<'a, 't> {
    pub fn new(t: &'a Tongues<'t>) -> Self {
        let mut loans: HashMap<usize, Vec<(i64, usize, i64)>> = HashMap::new();
        for row in &t.loan_log {
            let [year, _, source, into, donor, ..] = *row;
            loans.entry(into as usize).or_default().push((year, source as usize, donor));
        }
        for rows in loans.values_mut() {
            rows.sort_unstable();
        }
        Wider { t, loans, chains: HashMap::new(), made: HashMap::new(), spoken: BTreeMap::new() }
    }

    /// (sounds, where from) of a wider meaning in a language, as spoken now or last.
    pub fn word(&mut self, lid: usize, meaning: &str) -> Option<(Vec<u8>, Origin)> {
        let k = concept(meaning)?;
        Some(self.lexicon(lid)[k].clone())
    }

    /// Every wider meaning of a language, no two written alike (nor like a basic word) where that can be helped.
    pub fn lexicon(&mut self, lid: usize) -> &[(Vec<u8>, Origin)] {
        if !self.spoken.contains_key(&lid) {
            let l = &self.t.languages[lid];
            let until = if l.died >= 0 { l.died } else { self.t.year };
            let anchor = l.anchor;
            let (basic, f, _) = self.t.language_parts(lid);
            let speech = self.speech(&self.lineage(lid));
            let scheme = self.t.kit.scheme(f);
            let written = |w: &[u8]| spell(w, scheme, false);
            let mut taken: HashSet<String> =
                basic[1..basic.len() - 1].split(|&b| b == b'#').map(written).collect();
            let mut out = Vec::with_capacity(concepts().len());
            for k in 0..concepts().len() {
                let (mut word, mut how) = self.history(lid, anchor, until, k, 0);
                if taken.contains(&written(&word)) {
                    (word, how) = self.part_from(&speech, &basic, k, lid, word, how, &taken, scheme);
                }
                taken.insert(written(&word));
                out.push((word, how));
            }
            self.spoken.insert(lid, out);
        }
        &self.spoken[&lid]
    }

    /// Another way to say a word that sounds like one already there.
    #[allow(clippy::too_many_arguments)]
    fn part_from(&self, speech: &Speech, basic: &[u8], k: usize, lid: usize, word: Vec<u8>, how: Origin,
                 taken: &HashSet<String>, scheme: Option<&str>) -> (Vec<u8>, Origin) {
        let kit = &self.t.kit;
        let c = &concepts()[k];
        let mark = word_of(basic, basic_at(&c.tell));
        let vowel = kit.vowel_of(speech.f, basic);
        let free = |form: &[u8]| !taken.contains(&spell(form, scheme, false));
        for (a, b) in [(&mark, &word), (&word, &mark)] {
            let whole = [a.as_slice(), b].concat();
            let forms = [
                Some(whole.clone()),
                Some([a.as_slice(), &[code(vowel)], b].concat()),
                kit.repair(speech.f, &whole, vowel, MAX_WORD),
            ];
            for form in forms.into_iter().flatten() {
                if !form.is_empty() && kit.ok(speech.f, &form, MAX_WORD) && free(&form) {
                    return (form, Origin::Apart(Box::new(how), c.tell.clone()));
                }
            }
        }
        let mut g = Stream::new(self.t.seed, "tongues/wider/apart", c.key, speech.proto);
        for _ in 0..20 {
            if let Some(new) = self.coin(&mut g, speech, basic, &c.pos).filter(|x| !x.is_empty()) {
                if free(&new) {
                    return (new, Origin::New(self.t.languages[lid].born));
                }
            }
        }
        (word, how) // (left sounding alike, as some words are)
    }

    // ── the parts of a history ──
    fn lineage(&self, lid: usize) -> Vec<usize> {
        let mut out = vec![lid];
        while let Ok(parent) = usize::try_from(self.t.languages[*out.last().unwrap()].parent) {
            out.push(parent);
        }
        out.reverse();
        out
    }

    fn changes(&mut self, comm: i64, until: i64) -> Vec<(i64, usize)> {
        let Ok(comm) = usize::try_from(comm) else { return Vec::new() };
        let t = self.t;
        let chain = self.chains.entry(comm).or_insert_with(|| t.changes_of(comm, t.year));
        chain.iter().copied().take_while(|&x| x <= (until, usize::MAX)).collect()
    }

    fn apply(&self, x: usize, word: &[u8], f: Option<usize>) -> Vec<u8> {
        let Some(Taken::Sound(rule)) = self.t.rules.get(&x) else { return word.to_vec() };
        let kit = &self.t.kit;
        let wrapped = [b"#".as_slice(), word, b"#"].concat();
        let new = rule.apply(&wrapped, MAX_WORD, Some(&|w: &[u8]| kit.bad(f, w)));
        new[1..new.len() - 1].to_vec()
    }

    fn speech(&self, chain: &[usize]) -> Speech {
        let t = self.t;
        let first = chain.iter().copied().find(|x| t.born_roots.contains_key(x)).unwrap_or(*chain.last().unwrap());
        let f = t.languages[first].found;
        let proto = t.born_roots.get(&first).map_or(first as i64, |r| r[0].div_euclid(M as i64));
        let head_first = match f {
            Some(f) => t.kit.foundations[f].style.head_first,
            None => Draws::new(t.seed, "tongues/wider/order", 0, 0).uniform(proto as u64) < 0.5,
        };
        Speech { f, first, proto, head_first }
    }

    /// A new root that can be said with the sounds of `lex`.
    fn coin(&self, g: &mut Stream, speech: &Speech, lex: &[u8], pos: &str) -> Option<Vec<u8>> {
        let kit = &self.t.kit;
        let word = match speech.f {
            Some(f) => {
                kit.foundations[f].draw_tries(kit.library, g, pos, WIDER_LENGTH.0, WIDER_LENGTH.1, 30)
            }
            None => {
                let syllables = 2 + g.below(3) as usize;
                Some(sounds::coin(g, lex, PLAIN_CODA, PLAIN_CLUSTER, syllables, MAX_WORD))
            }
        };
        let word = word.unwrap_or_else(|| sounds::coin(g, lex, PLAIN_CODA, PLAIN_CLUSTER, 2, MAX_WORD));
        let adapted = sounds::adapt(&word, &sounds::lexicon_sounds(lex));
        kit.repair(speech.f, &adapted, kit.vowel_of(speech.f, lex), MAX_WORD)
    }

    fn join(&self, speech: &Speech, a: &[u8], b: &[u8], lex: &[u8]) -> Option<Vec<u8>> {
        let kit = &self.t.kit;
        let vowel = kit.vowel_of(speech.f, lex);
        let new = self.t.compose(speech.f, a, b, vowel, speech.head_first)?;
        if new.len() > COMPOUND_MAX + 1 {
            return kit.repair(speech.f, &new[..COMPOUND_MAX + 1], vowel, MAX_WORD);
        }
        Some(new)
    }

    /// The word for one part of a compound made in language `then` of the lineage of `lid`.
    fn part(&mut self, lid: usize, comm: i64, until: i64, meaning: &str, then: usize, depth: usize) -> Vec<u8> {
        match concept(meaning) {
            Some(k) => self.history(lid, comm, until, k, depth).0,
            // a basic word, as the language had it at its birth
            None => word_of(&self.t.born_words[&then], basic_at(meaning)),
        }
    }

    // ── one word through its history ──
    /// (year, language it happened in, four chances) of every replacement of a meaning along a lineage.
    fn turns(&self, chain: &[usize], until: i64, k: usize) -> Vec<(i64, usize, [f64; 4])> {
        let t = self.t;
        let c = &concepts()[k];
        let mut out = Vec::new();
        for (i, &lid) in chain.iter().enumerate() {
            let end = chain.get(i + 1).map_or(until + 1, |&next| t.languages[next].born);
            let l = &t.languages[lid];
            let boost = if l.found.is_some() { FOUND_REPLACE_BOOST } else { 1.0 };
            let rate = REPLACE_PER_WORD_GENERATION * boost * t.change_rate / t.generation[l.species].max(1e-9)
                * if c.travels { WIDER_TRAVELS } else { WIDER_STAYS };
            if rate <= 0.0 || end <= l.born {
                continue;
            }
            let mut g = Stream::new(t.seed, "tongues/wider/turn", c.key, lid as i64);
            let mut year = l.born as f64;
            loop {
                year += -log(1.0 - g.random()) * (1.0 / rate);
                let chances = std::array::from_fn(|_| g.random());
                if year >= end as f64 {
                    break;
                }
                out.push((year as i64, lid, chances));
            }
        }
        out
    }

    fn history(&mut self, lid: usize, comm: i64, until: i64, k: usize, depth: usize) -> (Vec<u8>, Origin) {
        let key = (lid, comm, until, k, depth);
        if let Some(made) = self.made.get(&key) {
            return made.clone();
        }
        let t = self.t;
        let c = &concepts()[k];
        let pos = if c.pos == "F" { "N" } else { c.pos.as_str() };
        let chain = self.lineage(lid);
        let speech = self.speech(&chain);
        let founding = t.born_words[&speech.first].clone();
        let mut g = Stream::new(t.seed, "tongues/wider/proto", c.key, speech.proto);
        let (mut word, mut how) = (None, Origin::Old);
        if !c.recipe.is_empty() && g.random() < WIDER_COMPOUND {
            let a = self.part(speech.first, -1, 0, &c.recipe[0], speech.first, depth);
            let b = self.part(speech.first, -1, 0, &c.recipe[1], speech.first, depth);
            word = self.join(&speech, &a, &b, &founding);
            how = Origin::Compound(0, c.recipe.clone());
        }
        let mut word = match word {
            Some(word) => word,
            None => {
                how = Origin::Old;
                let coined = self.coin(&mut g, &speech, &founding, pos).filter(|x| !x.is_empty());
                coined.unwrap_or_else(|| word_of(&founding, 0))
            }
        };

        let changes = self.changes(comm, until);
        let mut done = 0;
        for (year, here, u) in self.turns(&chain, until, k) {
            while done < changes.len() && changes[done].0 <= year {
                word = self.apply(changes[done].1, &word, speech.f);
                done += 1;
            }
            let lex = t.born_words[&here].clone();
            let (mut new, mut source) = (None, Origin::Old);
            let have = self.loans.get(&here).map_or(0, |x| x.partition_point(|l| l.0 <= year));
            if have > 0 && u[0] < if c.travels { WIDER_LOANS_TRAVELS } else { LOAN_SHARE } {
                let (when, giving, donor) = self.loans[&here][(u[1] * have as f64) as usize];
                if depth < DONOR_DEPTH {
                    let given = self.history(giving, donor, when, k, depth + 1).0;
                    let adapted = sounds::adapt(&given, &sounds::lexicon_sounds(&lex));
                    new = t.kit.repair(speech.f, &adapted, t.kit.vowel_of(speech.f, &lex), MAX_WORD);
                    source = Origin::Loan(year, giving);
                }
            }
            if new.is_none() {
                let thing = (u[3] * (1u64 << 52) as f64) as i64;
                let mut g = Stream::new(t.seed, "tongues/wider/new", k as i64, thing);
                if !c.recipe.is_empty() && u[2] < WIDER_COMPOUND {
                    let a = self.part(here, comm, year, &c.recipe[0], here, depth);
                    let b = self.part(here, comm, year, &c.recipe[1], here, depth);
                    new = self.join(&speech, &a, &b, &lex);
                    source = Origin::Compound(year, c.recipe.clone());
                }
                if new.as_ref().is_none_or(|x| *x == word) {
                    new = self.coin(&mut g, &speech, &lex, pos);
                    source = Origin::New(year);
                }
            }
            if let Some(new) = new {
                (word, how) = (new, source);
            }
        }
        for &(_, x) in &changes[done..] {
            word = self.apply(x, &word, speech.f);
        }
        self.made.insert(key, (word.clone(), how.clone()));
        (word, how)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The table the recipes are read from must name known parts and never loop: a bad entry would panic or run away
    /// when a word is made.
    #[test]
    fn every_recipe_names_two_known_parts_and_none_loops() {
        let all = concepts();
        for c in all {
            assert!(c.recipe.is_empty() || c.recipe.len() == 2, "{} has a recipe of {} parts", c.word, c.recipe.len());
            for part in &c.recipe {
                assert!(concept(part).is_some() || MEANINGS.contains(&part.as_str()), "{}: unknown part {part}", c.word);
            }
        }
        // no word is built, however far down, from itself
        fn reaches(from: usize, at: usize, seen: &mut Vec<usize>, all: &[Concept]) -> bool {
            for part in &all[at].recipe {
                if let Some(k) = concept(part) {
                    if k == from || (!seen.contains(&k) && { seen.push(k); reaches(from, k, seen, all) }) {
                        return true;
                    }
                }
            }
            false
        }
        for k in 0..all.len() {
            assert!(!reaches(k, k, &mut vec![k], all), "{} is built from itself", all[k].word);
        }
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Concept { word, pos, travels, recipe, tell, key });
crate::snap_struct!(Speech { f, first, proto, head_first });
