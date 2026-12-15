//! Founding languages and making names (the parts of legacy/python/histsim/sim/tongues.py that need no history): what a lineage may
//! say, a first lexicon, place and personal names, and the measures the yearly changes use.

use crate::foundations::{rude, Foundation, Library, NAME_STEM};
use crate::rng::Stream;
use crate::sounds::{self, code, sound, vowel, MAX_WORD, MIN_WORD, NS, SEP};
use crate::spelling::{spell, tidy_name};
use crate::words::{ADJECTIVES, FEATURE_NOUNS, MEANINGS, NAME_NOUNS, NOUN_MODIFIERS, PART_OF, PERSON_PARTS, SEA_NOUNS,
                   SHORT};

/// sounds in a place name
pub const MAX_NAME: usize = MAX_WORD + 3;
/// sounds: a longer new place name is clipped
pub const NAME_COINED_MAX: usize = 8;
const NAME_PLAIN: f64 = 0.04; // new place names: the land word alone
const NAME_ADJECTIVE: f64 = 0.34; // with a colour or quality (White-ford)
const NAME_NOUN: f64 = 0.32; // with a thing (Stone-ford); the rest with a founder's name
const PROTO_KEEP: (f64, f64) = (0.75, 1.0);
const SYLLABLES_SHORT: (u64, u64) = (1, 2);
const SYLLABLES_LONG: (u64, u64) = (1, 3);
const CODA_CHANCE: (f64, f64) = (0.15, 0.6);
const CLUSTER_CHANCE: (f64, f64) = (0.0, 0.25);
const FOUND_SHORT: (usize, usize) = (2, 5); // sounds in a founding word of the commonest meanings
const FOUND_NAME: (usize, usize) = (2, 6); // of the words names are made of
const FOUND_LONG: (usize, usize) = (3, 9); // of the rest

const _: () = assert!(MIN_WORD == 2 && NAME_STEM == 5);

pub fn meaning(name: &str) -> usize {
    MEANINGS.iter().position(|&m| m == name).expect("a meaning")
}

/// A first language: its words, joined, and its syllable habits.
#[derive(Clone, Debug, PartialEq)]
pub struct Proto {
    pub lex: Vec<u8>,
    pub coda: f64,
    pub cluster: f64,
    pub head_first: bool,
    /// the length its words should keep to
    pub length: f64,
}

fn join(words: &[Vec<u8>]) -> Vec<u8> {
    let mut lex = vec![SEP];
    for w in words {
        lex.extend(w);
        lex.push(SEP);
    }
    lex
}

pub fn words_of(lex: &[u8]) -> Vec<Vec<u8>> {
    lex.get(1..lex.len().saturating_sub(1)).unwrap_or(&[]).split(|&x| x == SEP).map(<[u8]>::to_vec).collect()
}

fn permuted<T: Clone>(rng: &mut Stream, items: &[T]) -> Vec<T> {
    let mut out = items.to_vec();
    for i in (1..out.len()).rev() {
        let j = rng.below(i as u64 + 1) as usize;
        out.swap(i, j);
    }
    out
}

/// A founding language invented from a species' sounds.
pub fn proto(rng: &mut Stream, palette: &[usize]) -> Proto {
    let between = |rng: &mut Stream, range: (f64, f64)| range.0 + (range.1 - range.0) * rng.random();
    let mut filling: Vec<usize> = palette.iter().copied().filter(|&i| vowel(i)).collect();
    let mut cons: Vec<usize> = palette.iter().copied().filter(|&i| !vowel(i)).collect();
    let keep = between(rng, PROTO_KEEP);
    let some = |rng: &mut Stream, from: &[usize], least: usize| {
        let n = least.max((from.len() as f64 * keep).round_ties_even() as usize);
        let mut out = permuted(rng, from);
        out.truncate(n);
        out.sort_unstable();
        out
    };
    cons = some(rng, &cons, 4);
    filling = some(rng, &filling, 2);
    // how common each sound is: a random order, falling off
    let shares = |rng: &mut Stream, n: usize, fall: f64| -> Vec<f64> {
        let order = permuted(rng, &(0..n).collect::<Vec<_>>());
        let w: Vec<f64> = order.iter().map(|&r| 1.0 / (1.0 + r as f64).powf(fall)).collect();
        let total: f64 = w.iter().sum();
        w.iter().map(|x| x / total).collect()
    };
    let cw = shares(rng, cons.len(), 0.7);
    let vw = shares(rng, filling.len(), 0.5);
    let coda = between(rng, CODA_CHANCE);
    let cluster = between(rng, CLUSTER_CHANCE);
    let head_first = rng.random() < 0.5;
    let mut words: Vec<Vec<u8>> = Vec::new();
    for m in MEANINGS {
        let (low, high) = if SHORT.contains(&m) { SYLLABLES_SHORT } else { SYLLABLES_LONG };
        let mut w = Vec::new();
        for _ in 0..200 {
            let n = (low + rng.below(high + 1 - low)) as usize;
            w = sounds::make_word(rng, &cons, &cw, &filling, &vw, n, coda, cluster, true);
            if sounds::ok(&w, MAX_WORD, None) && !words.contains(&w) {
                break;
            }
        }
        words.push(w);
    }
    let lex = join(&words);
    let length = sounds::mean_length(&lex);
    Proto { lex, coda, cluster, head_first, length }
}

/// Words made into another palette's sounds (a founding tongue taken up by another species).
pub fn adapt_lexicon(lex: &[u8], palette: &[usize]) -> Vec<u8> {
    let mut v = sounds::commonest_vowel(lex);
    if !palette.contains(&v) {
        v = palette.iter().copied().filter(|&i| vowel(i)).min().expect("a vowel");
    }
    let words: Vec<Vec<u8>> = words_of(lex)
        .iter()
        .map(|w| {
            let heard = sounds::adapt(w, palette);
            sounds::repair(&heard, v, MAX_WORD, None).unwrap_or(heard)
        })
        .collect();
    join(&words)
}

/// The foundations a history uses, with what naming and coining need of them. A language's foundation is an index
/// into them (None: invented).
pub struct Kit<'a> {
    pub library: &'a Library,
    pub foundations: Vec<Foundation>,
}

pub(crate) fn is_vowel(x: u8) -> bool {
    sound(x).is_some_and(vowel)
}

impl Kit<'_> {
    fn fd(&self, f: Option<usize>) -> Option<&Foundation> {
        f.map(|f| &self.foundations[f])
    }

    pub fn scheme(&self, f: Option<usize>) -> Option<&'static str> {
        self.fd(f).map(Foundation::name)
    }

    // ── what a word may not be ──
    /// Written as the language writes it, a real word of a source (for foundations) or rude.
    pub fn unfit(&self, f: Option<usize>, word: &[u8]) -> bool {
        match self.fd(f) {
            Some(fd) => fd.unfit(self.library, word),
            None => rude(&spell(word, None, false)),
        }
    }

    /// The first place a word breaks its language's rules (stands in for the common rule).
    pub fn bad(&self, f: Option<usize>, word: &[u8]) -> Option<(usize, usize)> {
        match self.fd(f) {
            Some(fd) => fd.bad(self.library, word, false),
            None => sounds::bad_at(word)
                .or_else(|| (!word.is_empty() && self.unfit(None, word)).then(|| (word.len() - 1, word.len()))),
        }
    }

    pub fn ok(&self, f: Option<usize>, word: &[u8], longest: usize) -> bool {
        sounds::ok(word, longest, Some(&|w: &[u8]| self.bad(f, w)))
    }

    pub fn repair(&self, f: Option<usize>, word: &[u8], filler: usize, longest: usize) -> Option<Vec<u8>> {
        sounds::repair(word, filler, longest, Some(&|w: &[u8]| self.bad(f, w)))
    }

    /// The vowel that breaks clusters: the foundation's, while the language still has it; else its commonest.
    pub fn vowel_of(&self, f: Option<usize>, lex: &[u8]) -> usize {
        match self.fd(f) {
            Some(fd) if lex.contains(&code(fd.epenthetic)) => fd.epenthetic,
            _ => sounds::commonest_vowel(lex),
        }
    }

    pub fn spell_name(&self, form: &[u8], f: Option<usize>) -> String {
        tidy_name(&spell(form, self.scheme(f), true))
    }

    /// A founding language coined from a foundation: each word from the sounds of its part of speech.
    pub fn proto_found(&self, rng: &mut Stream, f: usize) -> Proto {
        let fd = &self.foundations[f];
        let mut words: Vec<Vec<u8>> = Vec::new();
        for (i, m) in MEANINGS.iter().enumerate() {
            let pos = &PART_OF[i..i + 1];
            let (lo, hi) = if SHORT.contains(m) {
                FOUND_SHORT
            } else if NAME_NOUNS.contains(m) {
                FOUND_NAME
            } else {
                FOUND_LONG
            };
            let mut w = None;
            for _ in 0..20 {
                w = fd.draw(self.library, rng, pos, lo, hi);
                if w.as_ref().is_some_and(|w| !words.contains(w)) {
                    break;
                }
            }
            let w = match w.filter(|w| !words.contains(w)) {
                Some(w) => w,
                None => fd.draw(self.library, rng, "all", lo, hi + 2).unwrap_or_else(|| {
                    let ta = vec![code(sounds::token("t")), code(sounds::token("a"))];
                    let lex = join(if words.is_empty() { std::slice::from_ref(&ta) } else { &words });
                    sounds::coin(rng, &lex, 0.3, 0.1, 2, MAX_WORD)
                }),
            };
            words.push(w);
        }
        let lex = join(&words);
        let length = sounds::mean_length(&lex);
        Proto { lex, coda: 0.3, cluster: 0.1, head_first: fd.style.head_first, length }
    }

    // ── names ──
    /// A name that is written as a real word of a source, reads as something rude, or is under three letters, gets one
    /// of its language's endings (or a vowel) until it is none of these.
    pub fn fit_name(&self, form: &[u8], f: Option<usize>, lex: &[u8]) -> Vec<u8> {
        let fits = |w: &[u8]| !self.unfit(f, w) && self.spell_name(w, f).chars().count() >= 3;
        if fits(form) {
            return form.to_vec();
        }
        let mut tails = vec![vec![code(self.vowel_of(f, lex))]];
        tails.extend(self.fd(f).into_iter().flat_map(|fd| fd.endings.iter().cloned()));
        tails.extend((0..NS).filter(|&v| vowel(v)).map(|v| vec![code(v)]));
        let meet = |a: &[u8], b: &[u8]| a.last().is_some_and(|&x| is_vowel(x)) && is_vowel(b[0]);
        for base in [form, &form[..form.len().saturating_sub(1)]] {
            for tail in &tails {
                if meet(base, tail) {
                    continue;
                }
                let longer = [base, tail].concat();
                if fits(&longer) && longer.len() <= MAX_NAME + 2 {
                    return longer;
                }
            }
        }
        for tail in &tails {
            // a short word all of whose lengthenings are taken
            for more in &tails {
                if !form.is_empty() && !meet(form, tail) && !meet(tail, more) {
                    let longer = [form, tail, more].concat();
                    if fits(&longer) {
                        return longer;
                    }
                }
            }
        }
        form.to_vec()
    }

    /// Ways to cut a word short for the front of a name: the whole word if short enough, else its first sounds, ending
    /// where a word of the language may end; longest first.
    pub fn stems(&self, word: &[u8], most: usize, f: Option<usize>) -> Vec<Vec<u8>> {
        if word.len() <= most && self.ok(f, word, MAX_NAME) {
            return vec![word.to_vec()];
        }
        let out: Vec<Vec<u8>> = (2..=most.min(word.len()))
            .rev()
            .filter(|&k| self.ok(f, &word[..k], MAX_NAME))
            .take(3)
            .map(|k| word[..k].to_vec())
            .collect();
        if out.is_empty() { vec![word[..most.min(word.len())].to_vec()] } else { out }
    }

    /// Two words made one name in the language's order, the front one cut short at a good place, joined directly, by
    /// the foundation's linking sound or by a vowel, whichever the language can say.
    #[allow(clippy::too_many_arguments)]
    pub fn name_join(&self, mark: &[u8], head: &[u8], f: Option<usize>, lex: &[u8], head_first: bool,
                     limit: usize) -> Vec<u8> {
        let v = self.vowel_of(f, lex);
        let (first, mut second) =
            if head_first { (head, mark.to_vec()) } else { (mark, head.to_vec()) };
        if second.len() > limit - 2 {
            second = self.stems(&second, 3.max(limit - 3), f).swap_remove(0);
        }
        let room = 2.max(4.min(limit.saturating_sub(second.len()))); // 4: sounds at most of the first part
        let mut joints = vec![Vec::new()];
        joints.extend(self.fd(f).map(|fd| fd.link.clone()).filter(|l| !l.is_empty()));
        joints.push(vec![code(v)]);
        let opens = second.first().is_some_and(|&x| is_vowel(x));
        for a in self.stems(first, room, f) {
            let ends = |a: &[u8]| a.last().is_some_and(|&x| is_vowel(x));
            // two vowels meeting: the first gives way
            let options = if ends(&a) && opens && a.len() > 2 {
                vec![a[..a.len() - 1].to_vec(), a]
            } else {
                vec![a]
            };
            for a2 in &options {
                for joint in &joints {
                    // no linking vowel beside a vowel (it would only make a hiatus)
                    if joint.first().is_some_and(|&x| is_vowel(x)) && (ends(a2) || opens) {
                        continue;
                    }
                    let form = [a2.as_slice(), joint, &second].concat();
                    if form.len() <= limit + 1 && self.ok(f, &form, MAX_NAME) {
                        return form;
                    }
                }
            }
        }
        let mut both = [&first[..room.min(first.len())], &second].concat();
        both.truncate(limit);
        self.repair(f, &both, v, MAX_NAME).unwrap_or_else(|| head.to_vec())
    }

    fn join_parts(&self, a: &[u8], b: &[u8], f: Option<usize>, v: usize) -> Option<Vec<u8>> {
        let link = self.fd(f).map(|fd| fd.link.clone()).unwrap_or_default();
        [Vec::new(), link, vec![code(v)]]
            .iter()
            .map(|joint| [a, joint, b].concat())
            .find(|form| self.ok(f, form, MAX_NAME))
            .or_else(|| self.repair(f, &[a, b].concat(), v, MAX_NAME))
    }

    /// A personal name from two meanings: two stems (Ed-win), a stem and one of the language's common endings
    /// (Marc-us), or one word cut short, in the shares the foundation gives. (form, gloss)
    #[allow(clippy::too_many_arguments)]
    pub fn person_form(&self, words: &[Vec<u8>], f: Option<usize>, first: &str, second: &str, roll: f64, u: f64,
                       lex: &[u8]) -> (Vec<u8>, String) {
        let fd = self.fd(f);
        let (two, ending, _) = fd.map_or((0.65, 0.0, 0.35), |fd| fd.style.person);
        let (a_full, b_full) = (&words[meaning(first)], &words[meaning(second)]);
        let v = self.vowel_of(f, lex);
        let mut form = None;
        let mut gloss = first.to_string();
        if roll < two {
            let a = self.stems(a_full, 3, f).swap_remove(0);
            let b = self.stems(b_full, 4, f).swap_remove(0);
            form = self.join_parts(&a, &b, f, v);
            gloss = format!("{first} {second}");
        } else if let Some(fd) = fd.filter(|fd| roll < two + ending && !fd.endings.is_empty()) {
            let mark = u * fd.ending_weights.iter().sum::<f64>();
            let mut run = 0.0;
            let i = fd.ending_weights.iter().position(|w| {
                run += w;
                run >= mark
            });
            let e = &fd.endings[i.unwrap_or(fd.ending_weights.len()) % fd.endings.len()];
            let mut a = self.stems(a_full, 4, f).swap_remove(0);
            let ends = |a: &[u8]| a.last().is_some_and(|&x| is_vowel(x));
            if !ends(&a) && a.len() > 2 && !self.ok(f, &[a.as_slice(), e].concat(), MAX_NAME) {
                a.pop();
            }
            if ends(&a) && e.first().is_some_and(|&x| is_vowel(x)) && a.len() > 2 {
                a.pop();
            }
            form = self.join_parts(&a, e, f, v);
        }
        let mut form = form.unwrap_or_else(|| self.stems(a_full, 6, f).swap_remove(0));
        if form.len() < 3 {
            let more = if b_full.len() > 1 { b_full[..2].to_vec() } else { vec![code(v)] };
            if let Some(longer) = self.repair(f, &[form.as_slice(), &more].concat(), v, MAX_NAME) {
                form = longer;
            }
        }
        (self.fit_name(&form, f, lex), gloss)
    }

    /// One word of a language as a name (a faith's, say), cut short where a word of it may end; a word too slight for
    /// a name takes one of the language's endings.
    pub fn name_word(&self, lex: &[u8], f: Option<usize>, m: &str) -> String {
        let words = words_of(lex);
        let at = meaning(m);
        let mut form = self.stems(&words[at], 7, f).swap_remove(0);
        if form.len() < 3 || form.iter().take(2).all(|&x| is_vowel(x)) {
            let ending = match self.fd(f).filter(|fd| !fd.endings.is_empty()) {
                Some(fd) => fd.endings[(form.len() + at) % fd.endings.len()].clone(),
                None => form[form.len().saturating_sub(2)..].to_vec(),
            };
            let v = self.vowel_of(f, lex);
            if let Some(longer) = self.join_parts(&form, &ending, f, v) {
                form = longer;
            }
        }
        self.spell_name(&self.fit_name(&form, f, lex), f)
    }

    /// A name of two meanings, `first` marking `second` (big + home), joined in the language's order.
    pub fn name_compound(&self, lex: &[u8], f: Option<usize>, head_first: bool, first: &str, second: &str) -> String {
        let words = words_of(lex);
        let form = self.name_join(&words[meaning(first)], &words[meaning(second)], f, lex, head_first,
                                  NAME_COINED_MAX + 1);
        self.spell_name(&self.fit_name(&form, f, lex), f)
    }

    /// A new place name from a language's words: a word for the kind of land, alone or with a word that marks it (a
    /// colour, a thing, or the name of a founder), joined in the language's order. (form, meaning)
    #[allow(clippy::too_many_arguments)]
    pub fn coin_place(&self, rng: &mut Stream, words: &[Vec<u8>], marks: u32, f: Option<usize>, head_first: bool,
                      lex: &[u8], coast: bool) -> (Vec<u8>, String) {
        let mut offered: Vec<usize> = (0..FEATURE_NOUNS.len()).filter(|&b| marks >> b & 1 != 0).collect();
        if offered.is_empty() {
            offered.push(FEATURE_NOUNS.iter().position(|f| f.0 == "plain").unwrap());
        }
        let weights: Vec<f64> =
            offered.iter().map(|&k| if FEATURE_NOUNS[k].0 == "plain" { 0.3 } else { 1.0 }).collect();
        let total: f64 = weights.iter().sum();
        let p: Vec<f64> = weights.iter().map(|w| w / total).collect();
        let all = FEATURE_NOUNS[offered[rng.weighted(&p)]].1;
        let mut nouns: Vec<&str> = all.iter().copied().filter(|n| coast || !SEA_NOUNS.contains(n)).collect();
        if nouns.is_empty() {
            nouns = all.to_vec();
        }
        let noun = nouns[rng.below(nouns.len() as u64) as usize];
        let head = &words[meaning(noun)];
        let roll = rng.random();
        if roll < NAME_PLAIN {
            return (head.clone(), noun.to_string());
        }
        let (part, said) = if roll < NAME_PLAIN + NAME_ADJECTIVE {
            let mark = ADJECTIVES[rng.below(ADJECTIVES.len() as u64) as usize];
            (words[meaning(mark)].clone(), format!("{mark} {noun}"))
        } else if roll < NAME_PLAIN + NAME_ADJECTIVE + NAME_NOUN {
            let mut i = rng.below(NOUN_MODIFIERS.len() as u64) as usize;
            if NOUN_MODIFIERS[i] == noun {
                i = (i + 1) % NOUN_MODIFIERS.len();
            }
            (words[meaning(NOUN_MODIFIERS[i])].clone(), format!("{} {noun}", NOUN_MODIFIERS[i]))
        } else {
            // a founder's name: Edwin's ford
            let u = [rng.random(), rng.random(), rng.random()];
            let n = PERSON_PARTS.len() as f64;
            let (a, b) = (PERSON_PARTS[(u[0] * n) as usize], PERSON_PARTS[(u[1] * n) as usize]);
            let later = rng.random();
            let (part, _) = self.person_form(words, f, a, b, u[2], later, lex);
            let said = format!("{noun} of {}", self.spell_name(&part, f));
            (part, said)
        };
        (self.name_join(&part, head, f, lex, head_first, NAME_COINED_MAX), said)
    }
}

// ── measures ──
/// Poisson counts from a uniform draw (inverse distribution, enough for small means).
pub fn poisson(u: f64, mean: f64) -> u32 {
    let mut term = crate::maths::exp(-mean);
    let mut below = term;
    let mut count = 0;
    for k in 1..40 {
        if u <= below {
            break;
        }
        count += 1;
        term = term * mean / k as f64;
        below += term;
    }
    count
}

/// Connected components of n nodes over edges: the smallest node of each node's component.
pub fn components(n: usize, edges: impl Iterator<Item = (usize, usize)>) -> Vec<usize> {
    let mut up: Vec<usize> = (0..n).collect();
    fn root(up: &mut [usize], mut x: usize) -> usize {
        while up[x] != x {
            up[x] = up[up[x]];
            x = up[x];
        }
        x
    }
    for (a, b) in edges {
        let (a, b) = (root(&mut up, a), root(&mut up, b));
        up[a.max(b)] = a.min(b);
    }
    (0..n).map(|x| root(&mut up, x)).collect()
}

/// Edit distance between two words, substitutions weighted by how different the sounds are, in 1/20ths of a sound (a
/// gap costs 20).
pub fn edit_distance(a: &[u8], b: &[u8]) -> u32 {
    const GAP: u32 = 20;
    let mut row: Vec<u32> = (0..=b.len() as u32).map(|j| j * GAP).collect();
    for (i, &x) in a.iter().enumerate() {
        let mut corner = row[0];
        row[0] = (i as u32 + 1) * GAP;
        for (j, &y) in b.iter().enumerate() {
            let swap = match (sound(x), sound(y)) {
                (Some(x), Some(y)) => (sounds::distance(x, y) as f64 * 20.0).round_ties_even() as u32,
                _ => GAP,
            };
            let best = (corner + swap).min(row[j + 1] + GAP).min(row[j] + GAP);
            corner = row[j + 1];
            row[j + 1] = best;
        }
    }
    row[b.len()]
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Proto { lex, coda, cluster, head_first, length });
