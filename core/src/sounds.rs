//! Sounds, sound changes and word making (legacy/python/histsim/sim/tongues_sounds.py). A word is a run of bytes, one a sound:
//! the first 64 sounds from 0xC0, the rest from 0x80 (so words are the same bytes as in saved histories). A lexicon
//! is its words joined by `#`, with `#` at both ends.

use crate::maths::exp;
use crate::rng::Stream;

pub const MIN_WORD: usize = 2;
pub const MAX_WORD: usize = 11;
const LENGTH_PULL: f64 = 1.2;
const LENGTH_BAND: f64 = 0.6;
pub const SEP: u8 = b'#';
/// the common sounds (the first forty keep their numbers)
pub const NS: usize = 70;

/// (token, vowel, height or place, backness or manner, rounded or voiced, spelling, second articulation)
type Sound = (&'static str, bool, i32, i32, i32, &'static str, i32);

#[rustfmt::skip]
pub const TABLE: [Sound; NS] = [
    ("p", false, 0, 0, 0, "p", 0), ("b", false, 0, 0, 1, "b", 0), ("t", false, 2, 0, 0, "t", 0),
    ("d", false, 2, 0, 1, "d", 0), ("k", false, 4, 0, 0, "k", 0), ("g", false, 4, 0, 1, "g", 0),
    ("q", false, 5, 0, 0, "q", 0), ("ts", false, 2, 1, 0, "ts", 0), ("dz", false, 2, 1, 1, "dz", 0),
    ("ch", false, 3, 1, 0, "ch", 0), ("jh", false, 3, 1, 1, "j", 0), ("f", false, 0, 2, 0, "f", 0),
    ("v", false, 0, 2, 1, "v", 0), ("th", false, 1, 2, 0, "th", 0), ("dh", false, 1, 2, 1, "dh", 0),
    ("s", false, 2, 2, 0, "s", 0), ("z", false, 2, 2, 1, "z", 0), ("sh", false, 3, 2, 0, "sh", 0),
    ("zh", false, 3, 2, 1, "zh", 0), ("kh", false, 4, 2, 0, "kh", 0), ("gh", false, 4, 2, 1, "gh", 0),
    ("x", false, 5, 2, 0, "x", 0), ("h", false, 6, 2, 0, "h", 0), ("m", false, 0, 3, 1, "m", 0),
    ("n", false, 2, 3, 1, "n", 0), ("ny", false, 3, 3, 1, "ny", 0), ("ng", false, 4, 3, 1, "ng", 0),
    ("l", false, 2, 4, 1, "l", 0), ("ll", false, 2, 4, 0, "ll", 0), ("r", false, 2, 5, 1, "r", 0),
    ("w", false, 0, 6, 1, "w", 0), ("j", false, 3, 6, 1, "y", 0),
    ("i", true, 0, 0, 0, "i", 0), ("y", true, 0, 0, 1, "ü", 0), ("e", true, 1, 0, 0, "e", 0),
    ("oe", true, 1, 0, 1, "ö", 0), ("ae", true, 2, 0, 0, "æ", 0), ("a", true, 2, 1, 0, "a", 0),
    ("o", true, 1, 2, 1, "o", 0), ("u", true, 0, 2, 1, "u", 0),
    ("@", true, 1, 1, 0, "ë", 0), ("ih", true, 0, 1, 0, "ï", 0), ("an", true, 2, 1, 0, "ã", 1),
    ("on", true, 1, 2, 1, "õ", 1), ("en", true, 1, 0, 0, "ẽ", 1), ("tj", false, 2, 0, 0, "ť", 1),
    ("dj", false, 2, 0, 1, "ď", 1), ("sj", false, 2, 2, 0, "ś", 1), ("zj", false, 2, 2, 1, "ź", 1),
    ("lj", false, 2, 4, 1, "ľ", 1), ("rj", false, 2, 5, 1, "ř", 1), ("pj", false, 0, 0, 0, "ṗ", 1),
    ("bj", false, 0, 0, 1, "ḃ", 1), ("mj", false, 0, 3, 1, "ṁ", 1), ("vj", false, 0, 2, 1, "ṿ", 1),
    ("shch", false, 3, 2, 0, "šč", 1), ("pf", false, 0, 1, 0, "pf", 0), ("kw", false, 4, 0, 0, "qu", 2),
    ("mb", false, 0, 0, 1, "mb", 3), ("nd", false, 2, 0, 1, "nd", 3), ("ngg", false, 4, 0, 1, "ngg", 3),
    ("nj", false, 3, 1, 1, "nj", 3), ("nz", false, 2, 2, 1, "nz", 3), ("ʔ", false, 6, 0, 0, "ʻ", 0),
    ("p'", false, 0, 0, 0, "p'", 4), ("t'", false, 2, 0, 0, "t'", 4), ("k'", false, 4, 0, 0, "k'", 4),
    ("q'", false, 5, 0, 0, "q'", 4), ("ts'", false, 2, 1, 0, "ts'", 4), ("ch'", false, 3, 1, 0, "ch'", 4),
];

pub fn code(sound: usize) -> u8 {
    if sound < 64 { 0xC0 + sound as u8 } else { 0x80 + (sound - 64) as u8 }
}

/// The sound a byte stands for (None: a word's edge).
pub fn sound(byte: u8) -> Option<usize> {
    match byte {
        0xC0..=0xFF => Some((byte - 0xC0) as usize),
        0x80..=0xBF if (byte - 0x80) as usize + 64 < NS => Some((byte - 0x80) as usize + 64),
        _ => None,
    }
}

pub fn token(name: &str) -> usize {
    TABLE.iter().position(|s| s.0 == name).expect("a sound")
}

pub fn vowel(i: usize) -> bool {
    TABLE[i].1
}
fn a(i: usize) -> i32 {
    TABLE[i].2
}
fn b(i: usize) -> i32 {
    TABLE[i].3
}
fn c(i: usize) -> i32 {
    TABLE[i].4
}
fn d(i: usize) -> i32 {
    TABLE[i].6
}

fn vowels() -> Vec<usize> {
    (0..NS).filter(|&i| vowel(i)).collect()
}
fn cons() -> Vec<usize> {
    (0..NS).filter(|&i| !vowel(i)).collect()
}
fn cons_where(keep: impl Fn(usize) -> bool) -> Vec<usize> {
    (0..NS).filter(|&i| !vowel(i) && keep(i)).collect()
}
fn is_sibilant(i: usize) -> bool {
    ["s", "z", "sh", "zh", "sj", "zj", "shch"].contains(&TABLE[i].0)
}
fn nasal(i: usize) -> bool {
    !vowel(i) && b(i) == 3
}
fn liquid(i: usize) -> bool {
    !vowel(i) && (b(i) == 4 || b(i) == 5)
}

fn sonority(i: usize) -> i32 {
    if vowel(i) { 9 } else { b(i) + 1 }
}

/// How different two sounds sound, 0 … 1.
pub fn distance(i: usize, j: usize) -> f32 {
    if i == j {
        return 0.0;
    }
    if vowel(i) != vowel(j) {
        let (v, g) = if vowel(i) { (i, j) } else { (j, i) };
        let glide = TABLE[g].0 == "j" || TABLE[g].0 == "w";
        return if glide && a(v) == 0 { 0.6 } else { 1.0 };
    }
    let second = 0.25 * (d(i) != d(j)) as u8 as f64;
    let gap = |x: i32, y: i32| (x - y).abs() as f64;
    if vowel(i) {
        let v = 0.25 * gap(a(i), a(j)) + 0.2 * gap(b(i), b(j)) + 0.25 * (c(i) != c(j)) as u8 as f64 + 0.1 + second;
        return v.min(1.0) as f32;
    }
    let (mi, mj) = (b(i), b(j));
    let manner = if mi == mj {
        0.0
    } else if mi <= 2 && mj <= 2 {
        0.35 * gap(mi, mj)
    } else if mi >= 3 && mj >= 3 {
        0.5
    } else {
        0.8
    };
    let v = 0.1 + 0.15 * gap(a(i), a(j)).min(3.0) + manner + 0.2 * (c(i) != c(j)) as u8 as f64 + second;
    v.min(1.0) as f32
}

fn onset_ok(x: usize, y: usize) -> bool {
    x != y && (sonority(x) < sonority(y) || (is_sibilant(x) && !vowel(y) && b(y) == 0))
}

fn coda_ok(x: usize, y: usize) -> bool {
    x != y && (sonority(x) > sonority(y) || is_sibilant(y) || (sonority(x) == 1 && sonority(y) == 1))
}

/// What may not be said, tried at one place of a word: the rules every language keeps.
pub fn bad_here(word: &[u8], s: usize) -> Option<(usize, usize)> {
    let n = word.len();
    let of = |i: usize| word.get(i).and_then(|&x| sound(x));
    let con = |i: usize| of(i).is_some_and(|s| !vowel(s));
    let vow = |i: usize| of(i).is_some_and(vowel);
    let bad = |i: usize, ok: fn(usize, usize) -> bool| con(i) && con(i + 1) && !ok(of(i).unwrap(), of(i + 1).unwrap());
    if s == 0 && bad(0, onset_ok) {
        return Some((0, 2));
    }
    if s + 2 == n && bad(s, coda_ok) {
        return Some((s, n));
    }
    if con(s) && bad(s + 1, onset_ok) {
        return Some((s, s + 3));
    }
    if (0..4).all(|k| con(s + k)) {
        return Some((s, s + 4));
    }
    if (0..3).all(|k| vow(s + k)) {
        return Some((s, s + 3));
    }
    if s + 2 < n && word[s] == word[s + 1] && word[s] == word[s + 2] {
        return Some((s, s + 3));
    }
    if s == 0 && n >= 2 && con(0) && word[0] == word[1] {
        return Some((0, 2));
    }
    if s + 2 == n && con(s) && word[s] == word[s + 1] {
        return Some((s, n));
    }
    None
}

/// The first place a word breaks the rules, as (start, end).
pub fn bad_at(word: &[u8]) -> Option<(usize, usize)> {
    (0..word.len()).find_map(|s| bad_here(word, s))
}

/// A foundation's stricter rule of what may not be said, used instead of the common one.
pub type Bad<'a> = Option<&'a dyn Fn(&[u8]) -> Option<(usize, usize)>>;

fn find_bad(word: &[u8], bad: Bad) -> Option<(usize, usize)> {
    match bad {
        Some(f) => f(word),
        None => bad_at(word),
    }
}

/// Pronounceable: long enough, not too long, has a vowel, clusters that a mouth can manage.
pub fn ok(word: &[u8], longest: usize, bad: Bad) -> bool {
    (MIN_WORD..=longest).contains(&word.len())
        && word.iter().any(|&x| sound(x).is_some_and(vowel))
        && find_bad(word, bad).is_none()
}

/// Readable spelling; an apostrophe parts two letters that would otherwise read as one sound.
pub fn spell(word: &[u8]) -> String {
    let mut out = String::new();
    for s in word.iter().filter_map(|&x| sound(x)) {
        let letters = TABLE[s].5;
        if let (Some(before), Some(first)) = (out.chars().last(), letters.chars().next()) {
            let pair: String = [before, first].iter().collect();
            if pair.is_ascii() && TABLE.iter().any(|t| t.5 == pair) {
                out.push('\'');
            }
        }
        out.push_str(letters);
    }
    out
}

pub fn encode(tokens: &[&str]) -> Vec<u8> {
    tokens.iter().map(|t| code(token(t))).collect()
}

pub fn palette_of(tokens: &[&str]) -> Vec<usize> {
    sorted(tokens.iter().map(|t| token(t)).collect())
}

// ── sound changes ──
/// One thing in a rule's surroundings: a word's edge (None) or any of these sounds.
pub type Item = Option<Vec<usize>>;

#[derive(Debug, Clone, PartialEq)]
pub enum Change {
    /// each sound to another, or lost
    Sub(Vec<(usize, Option<usize>)>),
    Ins(usize),
    Seq(Vec<usize>, Vec<usize>),
    /// double consonants made single
    Degem(Vec<usize>),
}

#[derive(Debug, Clone, PartialEq)]
pub struct Rule {
    pub change: Change,
    pub left: Vec<Item>,
    pub right: Vec<Item>,
    /// the template it was drawn from
    pub template: &'static str,
}

fn fits(items: &[Item], text: &[u8]) -> bool {
    items.len() == text.len()
        && items.iter().zip(text).all(|(item, &x)| match item {
            None => x == SEP,
            Some(set) => sound(x).is_some_and(|s| set.contains(&s)),
        })
}

impl Rule {
    /// Whether the surroundings fit around `lex[from..to]`.
    fn around(&self, lex: &[u8], from: usize, to: usize) -> bool {
        let before = self.left.len();
        from >= before
            && to + self.right.len() <= lex.len()
            && fits(&self.left, &lex[from - before..from])
            && fits(&self.right, &lex[to..to + self.right.len()])
    }

    fn rewrite(&self, lex: &[u8]) -> Vec<u8> {
        let mut out = Vec::with_capacity(lex.len() + 8);
        let n = lex.len();
        let mut i = 0;
        while i <= n {
            let here = lex.get(i).and_then(|&x| sound(x));
            match &self.change {
                Change::Ins(s) => {
                    if self.around(lex, i, i) {
                        out.push(code(*s));
                    }
                }
                Change::Sub(map) => {
                    let found = here.and_then(|s| map.iter().find(|m| m.0 == s));
                    if let Some(&(_, to)) = found.filter(|_| self.around(lex, i, i + 1)) {
                        out.extend(to.map(code));
                        i += 1;
                        continue;
                    }
                }
                Change::Seq(from, to) => {
                    let m = from.len();
                    let same = i + m <= n && from.iter().zip(&lex[i..i + m]).all(|(&s, &x)| code(s) == x);
                    if same && self.around(lex, i, i + m) {
                        out.extend(to.iter().map(|&s| code(s)));
                        i += m;
                        continue;
                    }
                }
                Change::Degem(set) => {
                    if here.is_some_and(|s| set.contains(&s)) && lex.get(i + 1) == lex.get(i) {
                        out.push(lex[i]);
                        i += 2;
                        continue;
                    }
                }
            }
            if i < n {
                out.push(lex[i]);
            }
            i += 1;
        }
        out
    }

    /// Apply one change to every word of a lexicon. Where the result would be unpronounceable the word keeps its old
    /// form (the change is blocked there, which is itself regular: it depends only on the sounds).
    pub fn apply(&self, lex: &[u8], longest: usize, bad: Bad) -> Vec<u8> {
        let new = self.rewrite(lex);
        if new == lex {
            return new;
        }
        let words: Vec<&[u8]> = lex
            .split(|&x| x == SEP)
            .zip(new.split(|&x| x == SEP))
            .map(|(old, new)| if new != old && !ok(new, longest, bad) { old } else { new })
            .collect();
        words.join(&SEP)
    }

    /// In the usual notation, e.g. "p t k > b d g / V_V".
    pub fn describe(&self) -> String {
        let names = |v: &[usize], gap: &str| v.iter().map(|&i| TABLE[i].0).collect::<Vec<_>>().join(gap);
        let env = |items: &[Item]| -> String {
            items
                .iter()
                .map(|x| match x {
                    None => "#".to_string(),
                    Some(set) => {
                        let all = sorted(set.clone());
                        if all == vowels() {
                            "V".into()
                        } else if all == cons() {
                            "C".into()
                        } else if set.len() == 1 {
                            TABLE[set[0]].0.into()
                        } else {
                            format!("[{}]", names(set, " "))
                        }
                    }
                })
                .collect()
        };
        let (from, to) = match &self.change {
            Change::Sub(map) => (
                map.iter().map(|m| TABLE[m.0].0).collect::<Vec<_>>().join(" "),
                map.iter().map(|m| m.1.map_or("0", |i| TABLE[i].0)).collect::<Vec<_>>().join(" "),
            ),
            Change::Ins(s) => ("0".into(), TABLE[*s].0.into()),
            Change::Seq(f, t) => (names(f, ""), names(t, "")),
            Change::Degem(_) => return "CC > C (double consonants simplified)".into(),
        };
        let place = if self.left.is_empty() && self.right.is_empty() {
            String::new()
        } else {
            format!(" / {}_{}", env(&self.left), env(&self.right))
        };
        format!("{from} > {to}{place}")
    }
}

// ── sounds of a palette ──
/// The features in which a twin differs.
#[derive(Default, Clone, Copy)]
struct Twin {
    place: Option<i32>,
    manner: Option<i32>,
    voice: Option<i32>,
    height: Option<i32>,
    back: Option<i32>,
    rounded: Option<i32>,
    second: Option<i32>,
}

/// The sound of the palette that differs from i only in the features given (place may move by one).
fn twin(pal: &[usize], i: usize, t: Twin) -> Option<usize> {
    let want_d = t.second.unwrap_or(d(i));
    if vowel(i) {
        let want = (t.height.unwrap_or(a(i)), t.back.unwrap_or(b(i)), t.rounded.unwrap_or(c(i)));
        return pal.iter().copied().find(|&j| vowel(j) && (a(j), b(j), c(j)) == want && d(j) == want_d && j != i);
    }
    let place = t.place.unwrap_or(a(i));
    let (manner, voice) = (t.manner.unwrap_or(b(i)), t.voice.unwrap_or(c(i)));
    (0..2).find_map(|spread| {
        pal.iter().copied().find(|&j| {
            !vowel(j) && b(j) == manner && c(j) == voice && d(j) == want_d && (a(j) - place).abs() == spread && j != i
        })
    })
}

fn nearest(pal: &[usize], i: usize, same_kind: bool) -> Option<usize> {
    let mut best = None;
    let mut far = 9.0f32;
    for &j in pal {
        if j != i && (!same_kind || vowel(j) == vowel(i)) && distance(i, j) < far {
            (best, far) = (Some(j), distance(i, j));
        }
    }
    best
}

/// Replace every sound the hearer lacks by the nearest one they have.
pub fn adapt(word: &[u8], allowed: &[usize]) -> Vec<u8> {
    word.iter()
        .map(|&x| {
            let Some(i) = sound(x) else { return x };
            if allowed.contains(&i) {
                return x;
            }
            let same = allowed.iter().any(|&k| vowel(k) == vowel(i));
            code(nearest(allowed, i, same).unwrap_or(i))
        })
        .collect()
}

/// Make a word pronounceable by breaking clusters with a vowel and trimming; None if it cannot be done.
pub fn repair(word: &[u8], filler: usize, longest: usize, bad: Bad) -> Option<Vec<u8>> {
    let v = code(filler);
    let mut word = word.to_vec();
    let is_vowel = |x: u8| sound(x).is_some_and(vowel);
    for _ in 0..8 {
        word.truncate(longest);
        if ok(&word, longest, bad) {
            return Some(word);
        }
        if !word.iter().any(|&x| is_vowel(x)) || word.len() < MIN_WORD {
            word.push(v);
            continue;
        }
        let (s, e) = find_bad(&word, bad)?;
        let chunk = word[s..e].to_vec();
        if is_vowel(chunk[0]) && chunk.len() >= 3 && chunk[..3].iter().all(|&x| is_vowel(x)) {
            word.remove(s + 1); // three vowels: drop the middle one
        } else if chunk.len() >= 3 && chunk[0] == chunk[1] && chunk[1] == chunk[2] {
            word.remove(s);
        } else {
            let cut = if s == 0 || e == word.len() || chunk.len() <= 2 { s + 1 } else { s + 2 };
            word.insert(cut, v);
        }
    }
    ok(&word, longest, bad).then_some(word)
}

pub fn lexicon_sounds(lex: &[u8]) -> Vec<usize> {
    let mut seen = [false; NS];
    lex.iter().filter_map(|&x| sound(x)).for_each(|s| seen[s] = true);
    (0..NS).filter(|&s| seen[s]).collect()
}

pub fn mean_length(lex: &[u8]) -> f64 {
    let n = lex.iter().filter(|&&x| x == SEP).count() as i64 - 1;
    (lex.len() as i64 - n - 1) as f64 / n.max(1) as f64
}

fn count_of(lex: &[u8], s: usize) -> usize {
    lex.iter().filter(|&&x| x == code(s)).count()
}

pub fn commonest_vowel(lex: &[u8]) -> usize {
    let (count, best) = vowels()
        .into_iter()
        .map(|v| (count_of(lex, v), v))
        .fold((0, 0), |best, x| if x.0 > best.0 { x } else { best });
    if count > 0 { best } else { token("a") }
}

// ── templates of natural sound changes ──
const SHORTEN: [&str; 6] = ["apocope", "syncope", "final_c", "h_loss", "degem", "monophthong"];
const LENGTHEN: [&str; 4] = ["epenthesis", "paragoge", "prothesis", "hiatus"];
/// (name, base weight)
pub const TEMPLATES: [(&str, f64); 27] = [
    ("voicing", 1.0), ("spirant", 0.9), ("devoice", 0.7), ("palatal", 0.8), ("vowel", 2.6), ("apocope", 0.6),
    ("syncope", 0.6), ("final_c", 0.6), ("h_loss", 0.5), ("debuccal", 0.5), ("assimilate", 1.0), ("degem", 0.5),
    ("epenthesis", 0.5), ("paragoge", 0.35), ("prothesis", 0.2), ("glide", 0.4), ("monophthong", 0.6),
    ("hiatus", 0.3), ("fortition", 0.4), ("liquid", 0.6), ("rhotacism", 0.3), ("series", 0.35), ("nasal", 0.4),
    ("umlaut", 0.5), ("reintroduce", 0.0), ("nasalise", 0.0), ("soften", 0.0),
];

fn one<T: Clone>(rng: &mut Stream, items: &[T]) -> Option<T> {
    (!items.is_empty()).then(|| items[rng.below(items.len() as u64) as usize].clone())
}

fn weighed<T: Clone>(rng: &mut Stream, items: &[T], weights: &[f64]) -> Option<T> {
    let total: f64 = weights.iter().sum();
    if items.is_empty() || total <= 0.0 {
        return None;
    }
    let p: Vec<f64> = weights.iter().map(|w| w / total).collect();
    Some(items[rng.weighted(&p)].clone())
}

fn sorted(mut v: Vec<usize>) -> Vec<usize> {
    v.sort_unstable();
    v.dedup();
    v
}

/// A set of sounds as a rule's surroundings.
fn any(v: &[usize]) -> Item {
    Some(sorted(v.to_vec()))
}

/// A word's edge.
fn edge() -> Item {
    None
}

fn rule(change: Change, left: Vec<Item>, right: Vec<Item>) -> Option<Rule> {
    Some(Rule { change, left, right, template: "" })
}

/// (sound, what it becomes: None to be lost)
type Map = Vec<(usize, Option<usize>)>;

fn sub(map: Map, left: Vec<Item>, right: Vec<Item>) -> Option<Rule> {
    let mut kept: Map = map.into_iter().filter(|&(x, y)| y != Some(x)).collect();
    kept.sort_unstable_by_key(|m| m.0);
    if kept.is_empty() {
        return None;
    }
    rule(Change::Sub(kept), left, right)
}

fn lost(v: &[usize]) -> Map {
    v.iter().map(|&x| (x, None)).collect()
}

/// Each sound with a twin, to that twin.
fn twins(pal: &[usize], v: &[usize], t: Twin) -> Map {
    v.iter().filter_map(|&x| twin(pal, x, t).map(|y| (x, Some(y)))).collect()
}

/// Pairs of neighbouring sounds (the first from `first`, the second from `second`) with how often they come, in the
/// order of their bytes.
fn bigrams(lex: &[u8], first: &[usize], second: &[usize]) -> Vec<((u8, u8), usize)> {
    let mut counts = std::collections::BTreeMap::new();
    for w in lex.windows(2) {
        if let (Some(x), Some(y)) = (sound(w[0]), sound(w[1])) {
            if first.contains(&x) && second.contains(&y) {
                *counts.entry((w[0], w[1])).or_insert(0) += 1;
            }
        }
    }
    counts.into_iter().collect()
}

fn pick_pair(rng: &mut Stream, pairs: &[((u8, u8), usize)]) -> Option<(usize, usize)> {
    let keys: Vec<(u8, u8)> = pairs.iter().map(|p| p.0).collect();
    let weights: Vec<f64> = pairs.iter().map(|p| p.1 as f64).collect();
    weighed(rng, &keys, &weights).map(|(x, y)| (sound(x).unwrap(), sound(y).unwrap()))
}

fn template(name: &str, rng: &mut Stream, pal: &[usize], inv: &[usize], lex: &[u8]) -> Option<Rule> {
    let pick = |v: &[usize], keep: &dyn Fn(usize) -> bool| -> Vec<usize> {
        v.iter().copied().filter(|&i| keep(i)).collect()
    };
    let vi = pick(inv, &vowel);
    let ci = pick(inv, &|i| !vowel(i));
    let (vi, ci) = (&vi[..], &ci[..]);
    let v_all = vowels();
    let c_all = cons();
    let front = pick(&v_all, &|i| b(i) == 0);
    let high_front = pick(&front, &|i| a(i) == 0);
    let back_v = pick(&v_all, &|i| b(i) == 2);
    let nasals = cons_where(nasal);
    let liquids = cons_where(liquid);
    let stops = cons_where(|i| b(i) == 0);
    let obstruent = cons_where(|i| b(i) <= 2);
    let sonorant = cons_where(|i| b(i) >= 3);
    match name {
        "voicing" => {
            let mut src = pick(ci, &|x| b(x) <= 2 && c(x) == 0);
            if rng.random() < 0.5 {
                src.retain(|&x| b(x) == 0);
            }
            let map = twins(pal, &src, Twin { voice: Some(1), ..Twin::default() });
            let mut right = v_all.clone();
            if rng.random() >= 0.7 {
                right.extend(&sonorant);
            }
            sub(map, vec![any(&v_all)], vec![any(&right)])
        }
        "spirant" => {
            let mut src = Vec::new();
            for &x in ci {
                if b(x) == 0 && (rng.random() < 0.5 || c(x) == 1) {
                    src.push(x);
                }
            }
            let map = twins(pal, &src, Twin { manner: Some(2), ..Twin::default() });
            let r = rng.random();
            if r < 0.65 {
                sub(map, vec![any(&v_all)], vec![any(&v_all)])
            } else if r < 0.85 {
                sub(map, vec![any(&v_all)], vec![])
            } else {
                sub(map, vec![], vec![])
            }
        }
        "devoice" => {
            let src = pick(ci, &|x| b(x) <= 2 && c(x) == 1);
            let map = twins(pal, &src, Twin { voice: Some(0), ..Twin::default() });
            if rng.random() < 0.8 {
                sub(map, vec![], vec![edge()])
            } else {
                sub(map, vec![], vec![any(&pick(&obstruent, &|x| c(x) == 0))])
            }
        }
        "palatal" => {
            let mut m = Map::new();
            for &x in ci {
                if (a(x) == 2 || a(x) == 4) && (b(x) == 0 || b(x) == 2) {
                    let manner = Some(if b(x) == 0 { 1 } else { 2 });
                    let target = twin(pal, x, Twin { place: Some(3), manner, ..Twin::default() })
                        .or_else(|| twin(pal, x, Twin { place: Some(2), manner, ..Twin::default() }));
                    m.extend(target.map(|t| (x, Some(t))));
                }
            }
            if rng.random() < 0.5 {
                m.retain(|&(x, _)| a(x) == 4);
            }
            let ahead = if rng.random() < 0.5 { &high_front } else { &front };
            sub(m, vec![], vec![any(ahead)])
        }
        "vowel" => {
            if vi.is_empty() {
                return None;
            }
            let counts: Vec<f64> = vi.iter().map(|&v| (count_of(lex, v) + 1) as f64).collect();
            let v = weighed(rng, vi, &counts)?;
            let mut options = Vec::new();
            for step in [-1, 1] {
                if (0..=2).contains(&(a(v) + step)) {
                    options.extend(twin(pal, v, Twin { height: Some(a(v) + step), ..Twin::default() }));
                }
            }
            for step in [-1, 1] {
                if (0..=2).contains(&(b(v) + step)) {
                    options.extend(twin(pal, v, Twin { back: Some(b(v) + step), ..Twin::default() }));
                }
            }
            options.extend(twin(pal, v, Twin { rounded: Some(1 - c(v)), ..Twin::default() }));
            options.extend(nearest(pal, v, true));
            let target = one(rng, &sorted(options))?;
            let contexts: [(Vec<Item>, Vec<Item>); 8] = [
                (vec![], vec![]),
                (vec![], vec![edge()]),
                (vec![], vec![any(&c_all), edge()]),
                (vec![], vec![any(&nasals)]),
                (vec![edge()], vec![]),
                (vec![], vec![any(&c_all), any(&high_front)]),
                (vec![], vec![any(&liquids)]),
                (vec![any(&c_all)], vec![any(&c_all)]),
            ];
            let (left, right) = weighed(rng, &contexts, &[0.35, 0.15, 0.1, 0.08, 0.05, 0.1, 0.07, 0.1])?;
            sub(vec![(v, Some(target))], left, right)
        }
        "apocope" => {
            let mut src = if rng.random() < 0.4 { vi.to_vec() } else { pick(vi, &|v| a(v) < 2) };
            if rng.random() < 0.3 && !vi.is_empty() {
                src = one(rng, vi).into_iter().collect();
            }
            sub(lost(&src), vec![any(&v_all), any(&c_all)], vec![edge()])
        }
        "syncope" => {
            let src = if rng.random() < 0.6 { pick(vi, &|v| a(v) == 0) } else { pick(vi, &|v| a(v) < 2) };
            sub(lost(&src), vec![any(&v_all), any(&c_all)], vec![any(&c_all), any(&v_all)])
        }
        "final_c" => {
            let groups = [stops, nasals, cons_where(|i| b(i) == 2), liquids, c_all.clone()];
            let group = weighed(rng, &groups, &[3.0, 2.0, 2.0, 1.0, 1.0])?;
            sub(lost(&pick(ci, &|x| group.contains(&x))), vec![any(&v_all)], vec![edge()])
        }
        "h_loss" => {
            let mut src = pick(ci, &|x| a(x) >= 4 && b(x) == 2);
            if src.is_empty() {
                return None;
            }
            if rng.random() < 0.6 {
                src = one(rng, &src).into_iter().collect();
            }
            let around: [(Vec<Item>, Vec<Item>); 4] = [
                (vec![], vec![]),
                (vec![any(&v_all)], vec![any(&v_all)]),
                (vec![edge()], vec![]),
                (vec![], vec![any(&c_all)]),
            ];
            let (left, right) = one(rng, &around)?;
            sub(lost(&src), left, right)
        }
        "debuccal" => {
            let mut h = token("h");
            if !pal.contains(&h) {
                h = twin(pal, token("kh"), Twin { manner: Some(2), ..Twin::default() })?;
            }
            let src = one(rng, &pick(ci, &|x| b(x) == 2 && c(x) == 0 && x != h))?;
            let around: [(Vec<Item>, Vec<Item>); 4] = [
                (vec![edge()], vec![]),
                (vec![any(&v_all)], vec![any(&v_all)]),
                (vec![], vec![any(&c_all)]),
                (vec![], vec![edge()]),
            ];
            let (left, right) = one(rng, &around)?;
            sub(vec![(src, Some(h))], left, right)
        }
        "assimilate" => {
            let pairs: Vec<_> = bigrams(lex, ci, ci).into_iter().filter(|p| p.0 .0 != p.0 .1).collect();
            let (x, y) = pick_pair(rng, &pairs)?;
            let r = rng.random();
            let same = pick(ci, &|z| b(z) == b(x) && c(z) == c(x));
            let next = vec![any(&[y])];
            if b(x) == 3 {
                let moved = pick(&same, &|z| a(z) != a(y));
                return sub(twins(pal, &moved, Twin { place: Some(a(y)), ..Twin::default() }), vec![], next);
            }
            if r < 0.4 {
                sub(same.iter().map(|&z| (z, Some(y))).collect(), vec![], next) // kt > tt
            } else if r < 0.6 {
                sub(lost(&same), vec![], next) // kt > t
            } else if r < 0.8 && b(x) <= 2 && b(y) <= 2 {
                let moved = pick(&same, &|z| c(z) != c(y));
                sub(twins(pal, &moved, Twin { voice: Some(c(y)), ..Twin::default() }), vec![], next)
            } else if b(y) >= 4 {
                sub(lost(&[y]), vec![any(&[x])], vec![]) // kr > k
            } else {
                None
            }
        }
        "degem" => {
            let doubled = lex.windows(2).any(|w| w[0] == w[1] && sound(w[0]).is_some_and(|s| ci.contains(&s)));
            if !doubled {
                return None;
            }
            rule(Change::Degem(ci.to_vec()), vec![], vec![])
        }
        "epenthesis" | "paragoge" | "prothesis" => {
            let pairs = if name == "epenthesis" { bigrams(lex, ci, ci) } else { Vec::new() };
            // the vowel to put in
            let v = if vi.is_empty() {
                None
            } else if rng.random() < 0.6 {
                Some(commonest_vowel(lex))
            } else {
                one(rng, vi)
            };
            match name {
                "epenthesis" => {
                    let v = v.filter(|_| !pairs.is_empty())?;
                    let (x, y) = pick_pair(rng, &pairs)?;
                    let left = if rng.random() < 0.6 { cons_where(|z| b(z) == b(x)) } else { c_all.clone() };
                    rule(Change::Ins(v), vec![any(&left)], vec![any(&cons_where(|z| b(z) == b(y)))])
                }
                "paragoge" => {
                    let v = v?;
                    let left = if rng.random() < 0.5 {
                        c_all.clone()
                    } else {
                        one(rng, &[stops, obstruent, sonorant, c_all.clone()])?
                    };
                    rule(Change::Ins(v), vec![any(&left)], vec![edge()])
                }
                _ => rule(Change::Ins(v?), vec![edge()], vec![any(&pick(&c_all, &is_sibilant)), any(&c_all)]),
            }
        }
        "glide" => {
            let m = vi
                .iter()
                .filter(|&&v| a(v) == 0)
                .map(|&v| (v, token(if b(v) == 0 { "j" } else { "w" })))
                .filter(|&(_, g)| pal.contains(&g))
                .map(|(v, g)| (v, Some(g)))
                .collect();
            sub(m, vec![], vec![any(&v_all)])
        }
        "monophthong" => {
            let pairs: Vec<_> = bigrams(lex, vi, vi).into_iter().filter(|p| p.0 .0 != p.0 .1).collect();
            let (x, y) = pick_pair(rng, &pairs)?;
            let h = ((a(x) + a(y)) as f64 / 2.0).round_ties_even() as i32;
            let bk = ((b(x) + b(y)) as f64 / 2.0).round_ties_even() as i32;
            let best = pal
                .iter()
                .copied()
                .filter(|&j| vowel(j))
                .min_by_key(|&j| ((a(j) - h).abs() + (b(j) - bk).abs(), j))?;
            rule(Change::Seq(vec![x, y], vec![best]), vec![], vec![])
        }
        "hiatus" => {
            let glides: Vec<usize> = ["j", "w", "h"].iter().map(|t| token(t)).filter(|g| pal.contains(g)).collect();
            if glides.is_empty() || bigrams(lex, vi, vi).is_empty() {
                return None;
            }
            rule(Change::Ins(one(rng, &glides)?), vec![any(&v_all)], vec![any(&v_all)])
        }
        "fortition" => {
            let mut m: Vec<(usize, usize)> = Vec::new();
            for &x in ci {
                if b(x) == 6 {
                    let manner = one(rng, &[0, 1, 2]);
                    // (sound 0 counts as none here, as in Python)
                    let t = twin(pal, x, Twin { manner, ..Twin::default() })
                        .filter(|&t| t != 0)
                        .or_else(|| twin(pal, x, Twin { manner: Some(2), ..Twin::default() }));
                    m.extend(t.map(|t| (x, t)));
                }
            }
            let (x, t) = one(rng, &m)?;
            let left = if rng.random() < 0.5 { vec![edge()] } else { vec![] };
            sub(vec![(x, Some(t))], left, vec![])
        }
        "liquid" => {
            let x = one(rng, &pick(ci, &liquid))?;
            let mut others = pick(pal, &|z| liquid(z) && z != x);
            if others.is_empty() {
                others = pick(pal, &|z| (!vowel(z) && b(z) == 6) || nasal(z));
            }
            let target = one(rng, &others);
            let around: [(Vec<Item>, Vec<Item>); 4] = [
                (vec![], vec![]),
                (vec![], vec![edge()]),
                (vec![any(&c_all)], vec![]),
                (vec![any(&v_all)], vec![any(&v_all)]),
            ];
            let (left, right) = one(rng, &around)?;
            sub(target.map(|t| (x, Some(t))).into_iter().collect(), left, right)
        }
        "rhotacism" => {
            let r = if pal.contains(&token("r")) {
                Some(token("r"))
            } else {
                pal.iter().copied().find(|&x| liquid(x))
            };
            let src = pick(ci, &|x| is_sibilant(x) || (b(x) == 2 && c(x) == 1));
            let r = r.filter(|_| !src.is_empty())?;
            let x = one(rng, &src)?;
            sub(vec![(x, Some(r))], vec![any(&v_all)], vec![any(&v_all)])
        }
        "series" => {
            let r = rng.random();
            let map = if r < 0.4 {
                let src = pick(ci, &|x| b(x) == 0 && c(x) == 0); // p t k > f th x
                twins(pal, &src, Twin { manner: Some(2), ..Twin::default() })
            } else if r < 0.7 {
                let src = pick(ci, &|x| b(x) == 0 && c(x) == 1); // b d g > p t k
                twins(pal, &src, Twin { voice: Some(0), ..Twin::default() })
            } else {
                pick(ci, &|x| b(x) == 0 && (a(x) == 4 || a(x) == 5))
                    .iter()
                    .filter_map(|&x| {
                        let place = Some(if a(x) == 4 { 3 } else { 4 });
                        twin(pal, x, Twin { place, ..Twin::default() }).map(|t| (x, Some(t)))
                    })
                    .collect()
            };
            sub(map, vec![], vec![])
        }
        "nasal" => {
            let nas = pick(ci, &nasal);
            if nas.is_empty() {
                return None;
            }
            let n = if pal.contains(&token("n")) { token("n") } else { one(rng, &pick(pal, &nasal))? };
            sub(nas.iter().filter(|&&x| x != n).map(|&x| (x, Some(n))).collect(), vec![], vec![edge()])
        }
        "umlaut" => {
            let all = pick(vi, &|v| b(v) > 0);
            let mut m: Vec<(usize, Option<usize>)> = all
                .iter()
                .map(|&v| {
                    let t = twin(pal, v, Twin { back: Some(0), ..Twin::default() })
                        .filter(|&t| t != 0)
                        .or_else(|| twin(pal, v, Twin { back: Some(0), rounded: Some(0), ..Twin::default() }));
                    (v, t)
                })
                .collect();
            // (a vowel with no front partner can be the one chosen, and then nothing changes)
            if rng.random() < 0.5 && !m.is_empty() {
                let keep = one(rng, &all)?;
                m.retain(|p| p.0 == keep);
            }
            let map = m.into_iter().filter(|p| p.1.is_some()).collect();
            sub(map, vec![], vec![any(&c_all), any(&high_front)])
        }
        "reintroduce" => {
            let missing: Vec<usize> = pal.iter().copied().filter(|x| !inv.contains(x)).collect();
            let m = one(rng, &missing)?;
            let src = inv
                .iter()
                .copied()
                .filter(|&i| vowel(i) == vowel(m))
                .min_by(|&x, &y| distance(x, m).total_cmp(&distance(y, m)).then(x.cmp(&y)))?;
            let contexts: Vec<(Vec<Item>, Vec<Item>)> = if vowel(m) {
                vec![
                    (vec![], vec![edge()]),
                    (vec![], vec![any(&nasals)]),
                    (vec![], vec![any(&c_all), edge()]),
                    (vec![any(&c_all)], vec![any(&c_all)]),
                    (vec![], vec![any(&liquids)]),
                ]
            } else {
                vec![
                    (vec![any(&v_all)], vec![any(&v_all)]),
                    (vec![edge()], vec![]),
                    (vec![], vec![edge()]),
                    (vec![], vec![any(&front)]),
                    (vec![], vec![any(&back_v)]),
                    (vec![any(&nasals)], vec![]),
                    (vec![], vec![any(&c_all)]),
                ]
            };
            let (left, right) = one(rng, &contexts)?;
            sub(vec![(src, Some(m))], left, right)
        }
        // (these two only where a foundation leans to them)
        "nasalise" => {
            // V N > nasal V before a consonant or at the end (French)
            let nasal_v = pick(pal, &|v| vowel(v) && d(v) == 1);
            let nasals = pick(ci, &nasal);
            if nasal_v.is_empty() || nasals.is_empty() {
                return None;
            }
            let pairs: Vec<_> =
                bigrams(lex, vi, &nasals).into_iter().filter(|p| sound(p.0 .0).is_some_and(|x| d(x) == 0)).collect();
            let (v, n) = pick_pair(rng, &pairs)?;
            let target = nasal_v
                .into_iter()
                .min_by(|&x, &y| distance(v, x).total_cmp(&distance(v, y)).then(x.cmp(&y)))?;
            let right = if rng.random() < 0.6 { any(&c_all) } else { edge() };
            rule(Change::Seq(vec![v, n], vec![target]), vec![], vec![right])
        }
        "soften" => {
            // C > soft C before front vowels (Russian)
            let plain = pick(ci, &|x| d(x) == 0);
            let mut m = twins(pal, &plain, Twin { second: Some(1), ..Twin::default() });
            if m.is_empty() {
                return None;
            }
            if rng.random() < 0.5 {
                m = vec![one(rng, &m)?];
            }
            sub(m, vec![], vec![any(&front)])
        }
        _ => None,
    }
}

/// One candidate sound change for a speech community, drawn from natural templates (`drift`: a foundation's
/// leanings, multipliers on the template weights, or the weight itself for a template of weight 0).
pub fn propose(rng: &mut Stream, palette: &[usize], lex: &[u8], target_len: f64,
               drift: Option<&dyn Fn(&str) -> Option<f64>>) -> Option<Rule> {
    let inv = lexicon_sounds(lex);
    let names: Vec<&'static str> = TEMPLATES.iter().map(|t| t.0).collect();
    let mut weights: Vec<f64> = TEMPLATES
        .iter()
        .map(|&(name, base)| match drift {
            Some(lean) if base > 0.0 => base * lean(name).unwrap_or(1.0),
            Some(lean) => lean(name).unwrap_or(0.0),
            None => base,
        })
        .collect();
    let missing = palette.iter().filter(|x| !inv.contains(x)).count();
    weights[names.iter().position(|&n| n == "reintroduce").unwrap()] = 0.5 * missing as f64;
    let off = mean_length(lex) - target_len;
    if off.abs() > LENGTH_BAND {
        let lean = exp(LENGTH_PULL * (off.abs() - LENGTH_BAND));
        let (towards, away): (&[&str], &[&str]) =
            if off > 0.0 { (&SHORTEN, &LENGTHEN) } else { (&LENGTHEN, &SHORTEN) };
        for (w, name) in weights.iter_mut().zip(&names) {
            if towards.contains(name) {
                *w *= lean;
            } else if away.contains(name) {
                *w /= lean;
            }
        }
    }
    let name = weighed(rng, &names, &weights)?;
    template(name, rng, palette, &inv, lex).map(|r| Rule { template: name, ..r })
}

// ── making words ──
/// A fresh word from a community's sounds and syllable habits (not checked).
#[allow(clippy::too_many_arguments)]
pub fn make_word(rng: &mut Stream, consonants: &[usize], cw: &[f64], filling: &[usize], vw: &[f64], syllables: usize,
                 coda: f64, cluster: f64, clusters: bool) -> Vec<u8> {
    let mut out = Vec::new();
    for s in 0..syllables {
        if s > 0 || rng.random() < 0.85 {
            let first = consonants[rng.weighted(cw)];
            out.push(first);
            if rng.random() < cluster {
                let follow: Vec<usize> =
                    consonants.iter().copied().filter(|&x| clusters && onset_ok(first, x)).collect();
                out.extend(one(rng, &follow));
            }
        }
        out.push(filling[rng.weighted(vw)]);
        if rng.random() < coda {
            out.push(consonants[rng.weighted(cw)]);
        }
    }
    out.into_iter().map(code).collect()
}

/// A new word that sounds like the rest of the lexicon (sound frequencies taken from it).
pub fn coin(rng: &mut Stream, lex: &[u8], coda: f64, cluster: f64, syllables: usize, longest: usize) -> Vec<u8> {
    let inv = lexicon_sounds(lex);
    let consonants: Vec<usize> = inv.iter().copied().filter(|&i| !vowel(i)).collect();
    let filling: Vec<usize> = inv.iter().copied().filter(|&i| vowel(i)).collect();
    if consonants.is_empty() || filling.is_empty() {
        return vec![code(token("t")), code(token("a"))];
    }
    let share = |v: &[usize]| -> Vec<f64> {
        let counts: Vec<f64> = v.iter().map(|&s| count_of(lex, s) as f64).collect();
        let total: f64 = counts.iter().sum();
        counts.iter().map(|x| x / total).collect()
    };
    let (cw, vw) = (share(&consonants), share(&filling));
    let mut word = Vec::new();
    for _ in 0..20 {
        word = make_word(rng, &consonants, &cw, &filling, &vw, syllables, coda, cluster, true);
        if ok(&word, longest, None) {
            return word;
        }
    }
    let best = (0..vw.len()).fold(0, |best, i| if vw[i] > vw[best] { i } else { best });
    repair(&word, filling[best], longest, None).unwrap_or_else(|| vec![code(consonants[0]), code(filling[0])])
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Rule { change, left, right, template });
crate::snap_struct!(Twin { place, manner, voice, height, back, rounded, second });

impl crate::snap::Snap for Change {
    fn put(&self, w: &mut crate::snap::W) {
        match self {
            Change::Sub(a) => { w.0.push(0); a.put(w); }
            Change::Ins(a) => { w.0.push(1); a.put(w); }
            Change::Seq(a, b) => { w.0.push(2); a.put(w); b.put(w); }
            Change::Degem(a) => { w.0.push(3); a.put(w); }
        }
    }
    fn get(r: &mut crate::snap::R) -> crate::snap::Res<Self> {
        use crate::snap::Snap;
        match r.take(1)?[0] {
            0 => Ok(Change::Sub(Snap::get(r)?)),
            1 => Ok(Change::Ins(Snap::get(r)?)),
            2 => Ok(Change::Seq(Snap::get(r)?, Snap::get(r)?)),
            3 => Ok(Change::Degem(Snap::get(r)?)),
            _ => Err("a sound change in the saved state is of no known kind".into()),
        }
    }
}
