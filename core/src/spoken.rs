//! The languages as the rest of the history asks for names (legacy/python/histsim/sim/realms.py, `Namer`).

use crate::names::Namer;
use crate::rng::Draws;
use crate::tongues::Tongues;

/// What a person's name may mean.
const PERSON_PARTS: [&str; 35] = ["fire", "stone", "wind", "sun", "moon", "star", "horn", "bird", "dog", "snake", "fish",
    "tree", "flower", "bone", "blood", "heart", "hand", "eye", "red", "white", "black", "big", "long", "old", "good",
    "sharp", "heavy", "night", "day", "river", "mountain", "salt", "ice", "rain", "seed"];

fn vowel(c: char) -> bool {
    "aeiouæöü".contains(c)
}

/// A word cut to at most `most` letters, ending just after a vowel if one is in reach.
fn clip(word: &str, most: usize) -> Vec<char> {
    let mut letters: Vec<char> = word.chars().filter(|&c| c != '\'').collect();
    if letters.len() > most {
        let cut = (0..most).filter(|&k| vowel(letters[k])).map(|k| k + 1).max().unwrap_or(most);
        letters.truncate(cut.max(2));
    }
    letters
}

fn capital(letters: &[char]) -> String {
    let mut rest = letters.iter();
    let first = rest.next().map(|c| c.to_uppercase().to_string()).unwrap_or_default();
    first + &rest.flat_map(|c| c.to_lowercase()).collect::<String>()
}

/// Where nobody lives to name a thing, the meanings themselves make the name: one word cut short.
fn bare(meaning: &str) -> String {
    capital(&clip(meaning, 7))
}

/// ... or two, each cut short after a vowel, no more than two consonants meeting.
fn joined(first: &str, second: &str) -> String {
    let (mut a, mut b) = (clip(first, 5), clip(second, 5));
    let ending = |x: &[char]| x.iter().rev().take_while(|&&c| !vowel(c)).count();
    let start = |x: &[char]| x.iter().take_while(|&&c| !vowel(c)).count();
    while ending(&a) + start(&b) > 2 {
        if ending(&a) > 0 && a.len() > 2 {
            a.pop();
        } else if start(&b) > 0 && b.len() > 2 {
            b.remove(0);
        } else {
            break;
        }
    }
    a.extend(b);
    capital(&a)
}

/// The languages as they are spoken now.
pub struct Spoken<'a, 't> {
    tongues: &'a Tongues<'t>,
    /// (species, rows) the speech community of each, -1 none; as it stood when the turn began
    comm: Vec<i32>,
    rows: usize,
    lang_of: Vec<i64>,
    seed: i64,
}

impl<'a, 't> Spoken<'a, 't> {
    pub fn new(tongues: &'a Tongues<'t>, comm: &[i32], rows: usize, seed: i64) -> Self {
        Spoken { tongues, comm: comm.to_vec(), rows, lang_of: tongues.language_of(), seed }
    }
}

impl Namer for Spoken<'_, '_> {
    fn language(&self, species: usize, row: usize) -> i64 {
        let mut c = self.comm[species * self.rows + row];
        if c < 0 {
            // anyone else who lives there
            c = (0..self.comm.len() / self.rows).map(|s| self.comm[s * self.rows + row]).find(|&c| c >= 0).unwrap_or(-1);
        }
        usize::try_from(c).ok().and_then(|c| self.lang_of.get(c)).copied().unwrap_or(-1)
    }

    fn short(&self, language: i64, meaning: &str) -> String {
        match usize::try_from(language) {
            Ok(l) => self.tongues.name_word(l, meaning),
            Err(_) => bare(meaning),
        }
    }

    fn compose(&self, language: i64, first: &str, second: &str) -> String {
        match usize::try_from(language) {
            Ok(l) => self.tongues.name_compound(l, first, second),
            Err(_) => joined(first, second),
        }
    }

    fn person(&self, language: i64, tag: &str, year: i64, key: u64) -> (String, String) {
        let draws = Draws::new(self.seed, tag, year, 0);
        let u: [f64; 4] = std::array::from_fn(|k| draws.uniform(key * 4 + k as u64));
        let first = (u[0] * PERSON_PARTS.len() as f64) as usize;
        let mut second = (u[1] * PERSON_PARTS.len() as f64) as usize;
        if second == first {
            second = (first + 7) % PERSON_PARTS.len();
        }
        let (first, second) = (PERSON_PARTS[first], PERSON_PARTS[second]);
        match usize::try_from(language) {
            Ok(l) => self.tongues.person_name(l, first, second, u[2], u[3]),
            Err(_) if u[2] < 0.35 => (bare(first), first.to_string()), // a short name: one word
            Err(_) => (joined(first, second), format!("{first} {second}")),
        }
    }

    fn language_name(&self, language: i64) -> String {
        usize::try_from(language).ok().and_then(|l| self.tongues.languages.get(l)).map_or_else(String::new, |l| {
            l.name.clone()
        })
    }

    fn family(&self, language: i64) -> i64 {
        usize::try_from(language).map_or(language, |l| self.tongues.family(l) as i64)
    }
}
