//! Language foundations (legacy/python/histsim/sim/tongues_found.py): the sounds and word shapes of real languages as models to draw
//! new words from, what each lineage cannot say, and what no word may be (a real word of a source, or rude). The data
//! is core/data/foundations.json, read by the caller.

use std::cell::{OnceCell, RefCell};
use std::collections::{BTreeMap, HashMap};

use serde_json::Value;

use crate::blake2b::digest;
use crate::maths::log;
use crate::rng::Stream;
use crate::sounds::{self, code, sound, token, vowel, MAX_WORD, NS};
use crate::spelling::spell;

/// Foundations added after the first eight; their real words are in a second filter only their own lineages consult.
pub const LATER: [&str; 3] = ["mayan", "elvish", "sylvan"];
/// Added after those; their words have a third filter.
pub const MORE_LANGUAGES: [&str; 7] = ["arabic", "norse", "greek", "turkish", "hindi", "mandarin", "spanish"];
/// sounds at most in one part of a personal name
pub const NAME_STEM: usize = 5;
const BACKOFF: f64 = 1.5;
const START: u8 = b'^';
const END: u8 = b'$';

/// What is decided by hand.
pub struct Style {
    pub name: &'static str,
    /// in a compound name the head word (field, river …) comes first
    pub head_first: bool,
    /// sounds put between the parts of a compound where they would otherwise meet badly
    pub link: &'static str,
    /// the vowel that breaks clusters it cannot say
    pub epenthetic: &'static str,
    /// shares of personal-name shapes: two stems, stem and ending, one word clipped
    pub person: (f64, f64, f64),
    /// noun endings from the data that do not make names
    pub not_endings: &'static [&'static str],
    /// weights of sound-change templates (multipliers; for the two only foundations use, the weight itself)
    pub drift: &'static [(&'static str, f64)],
}

macro_rules! style {
    ($name:literal, $head:literal, $link:literal, $ep:literal, $person:expr, $not:expr, $drift:expr) => {
        Style { name: $name, head_first: $head, link: $link, epenthetic: $ep, person: $person, not_endings: $not,
                drift: $drift }
    };
}

#[rustfmt::skip]
pub const STYLES: [Style; 18] = [
    style!("english", false, "", "@", (0.5, 0.3, 0.2), &["@ u"],
           &[("vowel", 1.4), ("spirant", 0.6), ("palatal", 0.7), ("umlaut", 0.4)]),
    style!("german", false, "@", "@", (0.6, 0.25, 0.15), &["t @", "d @", "k @"],
           &[("devoice", 2.0), ("umlaut", 0.5), ("voicing", 0.6), ("nasalise", 0.0)]),
    style!("french", true, "", "@", (0.15, 0.55, 0.3), &[],
           &[("nasalise", 1.0), ("apocope", 1.6), ("final_c", 1.6), ("syncope", 1.3), ("palatal", 1.3)]),
    style!("latin", true, "i", "i", (0.15, 0.8, 0.05),
           &["u m", "l u m", "i u m", "t u m", "o o", "k s", "e e s", "l a"],
           &[("rhotacism", 2.0), ("vowel", 0.7), ("monophthong", 1.5)]),
    style!("russian", false, "o", "o", (0.45, 0.45, 0.1),
           &["s tj", "i j @", "j @", "@", "ts @", "t @", "n @", "v @"],
           &[("soften", 1.2), ("palatal", 1.4), ("devoice", 1.5), ("vowel", 0.8), ("apocope", 0.6)]),
    style!("swahili", true, "a", "i", (0.2, 0.5, 0.3), &[],
           &[("glide", 1.5), ("final_c", 0.0), ("apocope", 0.3), ("syncope", 0.4), ("voicing", 0.8)]),
    style!("japanese", false, "", "u", (0.55, 0.45, 0.0), &["o o", "a n"],
           &[("palatal", 1.8), ("voicing", 1.3), ("syncope", 0.3), ("apocope", 0.2), ("final_c", 0.0)]),
    style!("polynesian", true, "", "a", (0.4, 0.2, 0.4), &[],
           &[("debuccal", 1.6), ("voicing", 0.3), ("palatal", 0.4), ("syncope", 0.2), ("apocope", 0.2),
             ("final_c", 0.0)]),
    // Q'eqchi' (checked against Tzotzil): closed syllables kept, vowels between consonants lost, h for older sounds
    style!("mayan", true, "", "a", (0.35, 0.35, 0.3), &[],
           &[("final_c", 0.1), ("apocope", 0.2), ("syncope", 1.3), ("voicing", 0.2), ("debuccal", 1.3),
             ("palatal", 0.8)]),
    // elvish: Finnish and Latin together, the way an invented high tongue of the forests might sound
    style!("elvish", false, "e", "e", (0.5, 0.4, 0.1), &[],
           &[("voicing", 1.3), ("h_loss", 1.3), ("devoice", 0.3), ("final_c", 0.7), ("palatal", 0.5)]),
    // sylvan: Welsh, its consonants softening between vowels (lenition) and its endings worn away
    style!("sylvan", true, "", "@", (0.4, 0.4, 0.2), &[],
           &[("voicing", 2.0), ("spirant", 1.8), ("apocope", 1.4), ("umlaut", 1.3), ("devoice", 0.3)]),
    style!("arabic", true, "a", "a", (0.2, 0.5, 0.3), &[],
           &[("vowel", 1.3), ("syncope", 1.3), ("umlaut", 0.5), ("devoice", 0.4)]),
    // norse: from Icelandic, the closest living tongue to Old Norse
    style!("norse", false, "a", "u", (0.55, 0.4, 0.05), &[],
           &[("umlaut", 1.8), ("spirant", 1.2), ("syncope", 1.3), ("devoice", 1.2)]),
    style!("greek", false, "o", "o", (0.4, 0.55, 0.05), &[],
           &[("palatal", 1.3), ("spirant", 1.4), ("vowel", 0.8), ("voicing", 0.8)]),
    style!("turkish", false, "", "ih", (0.55, 0.35, 0.1), &[],
           &[("umlaut", 1.5), ("voicing", 1.2), ("syncope", 0.7), ("debuccal", 0.7)]),
    style!("hindi", false, "a", "@", (0.35, 0.45, 0.2), &[], &[("apocope", 1.3), ("voicing", 1.2)]),
    // mandarin: without its tones, which the sound model has no place for
    style!("mandarin", false, "", "@", (0.8, 0.0, 0.2), &[],
           &[("palatal", 1.5), ("final_c", 1.4), ("syncope", 0.1), ("apocope", 0.4), ("voicing", 0.3)]),
    style!("spanish", true, "a", "e", (0.15, 0.75, 0.1), &[],
           &[("spirant", 1.5), ("voicing", 1.3), ("palatal", 1.2), ("h_loss", 1.3)]),
];

// ── what no word or name may be ──
// The real words are kept lossily: Bloom filters of a rough key of each real word as written.

pub struct Bloom {
    m: u64,
    k: u64,
    bits: Vec<u8>,
}

fn base64(text: &str) -> Vec<u8> {
    let mut out = Vec::with_capacity(text.len() * 3 / 4);
    let (mut held, mut n) = (0u32, 0);
    for c in text.bytes() {
        let v = match c {
            b'A'..=b'Z' => c - b'A',
            b'a'..=b'z' => c - b'a' + 26,
            b'0'..=b'9' => c - b'0' + 52,
            b'+' => 62,
            b'/' => 63,
            _ => continue,
        };
        held = (held << 6) | v as u32;
        n += 6;
        if n >= 8 {
            n -= 8;
            out.push((held >> n) as u8);
        }
    }
    out
}

impl Bloom {
    fn new(data: &Value, what: &str) -> Result<Self, String> {
        let whole = |key: &str| data[key].as_u64().unwrap_or(0);
        let b = Bloom { m: whole("m"), k: whole("k"), bits: base64(data["bits"].as_str().unwrap_or("")) };
        // (a filter with no hashes would call every word real, one with no size would divide by nothing)
        if b.m == 0 || b.k == 0 || (b.bits.len() as u64) * 8 < b.m {
            return Err(format!("the filter of {what} is missing or damaged"));
        }
        Ok(b)
    }

    pub fn contains(&self, key: &str) -> bool {
        let mut person = [0u8; 16];
        person[..13].copy_from_slice(b"histsim-bloom");
        let h = digest(key.as_bytes(), 16, person);
        let (a, b) = (h[0] as u128, (h[1] | 1) as u128);
        (0..self.k as u128).all(|i| {
            let p = ((a + i * b) % self.m as u128) as usize;
            (self.bits[p >> 3] >> (p & 7)) & 1 != 0
        })
    }
}

/// The letters of the added languages that taking accents off leaves as they are, made plain (before `norm`).
pub fn fold(text: &str) -> String {
    text.to_lowercase().replace('ı', "i").replace('ð', "d").replace('þ', "th").replace('æ', "ae")
}

/// A letter without its accent (the ones any fashion of spelling writes).
pub(crate) fn unaccented(c: char) -> char {
    match c {
        'á' | 'à' | 'â' | 'ä' | 'ã' | 'å' | 'ā' => 'a',
        'é' | 'è' | 'ê' | 'ë' | 'ē' | 'ẽ' => 'e',
        'í' | 'î' | 'ï' | 'ī' => 'i',
        'ó' | 'ô' | 'ö' | 'õ' | 'ō' => 'o',
        'ú' | 'û' | 'ü' | 'ū' => 'u',
        'ŵ' => 'w',
        'ŷ' => 'y',
        'ç' | 'č' => 'c',
        'ş' | 'š' | 'ś' => 's',
        'ğ' => 'g',
        'ñ' => 'n',
        'ť' => 't',
        'ď' => 'd',
        'ź' => 'z',
        'ľ' => 'l',
        'ř' => 'r',
        'ṗ' => 'p',
        'ḃ' => 'b',
        'ṁ' => 'm',
        'ṿ' => 'v',
        _ => c,
    }
}

/// A spelling made plain for comparing: lower case, accents and marks gone, ß as ss, letters a-z only.
pub fn norm(text: &str) -> String {
    text.to_lowercase().replace('ß', "ss").chars().map(unaccented).filter(char::is_ascii_lowercase).collect()
}

/// The rough key of a plain spelling: voicing, c/k/q, w/v/f, y/i/j, digraphs, h, doubled letters and a final e all
/// ignored.
pub fn rough(plain: &str) -> String {
    let mut text = plain.to_string();
    for (a, b) in [("sch", "s"), ("sh", "s"), ("ch", "s"), ("zh", "s"), ("th", "t"), ("ph", "f"), ("kh", "k"),
                   ("gh", "k"), ("ck", "k"), ("tz", "s"), ("ts", "s"), ("dz", "s"), ("qu", "k"), ("x", "ks")] {
        text = text.replace(a, b);
    }
    let mut out: Vec<char> = Vec::new();
    for c in text.chars() {
        let c = match c {
            'b' => 'p',
            'd' => 't',
            'g' | 'c' | 'q' => 'k',
            'v' | 'w' => 'f',
            'z' => 's',
            'y' | 'j' => 'i',
            'h' | ' ' => continue,
            _ => c,
        };
        if out.last() != Some(&c) {
            out.push(c);
        }
    }
    if out.len() > 3 && out.last() == Some(&'e') {
        out.pop();
    }
    out.into_iter().collect()
}

/// The one key a plain spelling is looked up by (None for spellings under three letters).
pub fn spelt_key(plain: &str) -> Option<String> {
    let key = rough(plain);
    if key.len() >= 3 {
        Some(key)
    } else {
        (plain.len() >= 3).then(|| format!("={plain}"))
    }
}

/// Rude, slurring or comic strings, as written: PARTS may not appear anywhere in a word or name, WHOLE may not be one.
const RUDE_PARTS: [&str; 62] = [
    "fuck", "shit", "cunt", "fart", "twat", "wank", "piss", "cock", "dick", "boob", "tits", "nigg", "nigr", "faggot",
    "rape", "slut", "whore", "penis", "vagin", "porn", "jizz", "spunk", "turd", "crap", "poop", "dildo", "bitch",
    "bastard", "nazi", "hitler", "semit", "merde", "putain", "scheis", "fotze", "arsch", "fick", "titte", "kacke",
    "khuy", "khui", "pizd", "blyad", "blyat", "zhopa", "chinko", "manko", "mentula", "cunnus", "mboo", "fap",
    "jerkoff", "boner", "sperm", "arse", "retard", "sushi", "spaz", "pedo", "nokia", "", "",
];

const RUDE_WHOLE: &str = "ass bum tit tits poo pee wee cum fag homo dork nerd twit git prat knob nob willy wang dong
shag bonk hump loo bog puke barf snot leet lol omg wtf sex sexy paki pakis jew jews negro coon chink gook spic kike wop
dago dyke retard moron idiot dumb pooh kaka caca pipi doodoo dookie wiener weenie pecker kuma mavi kuso baka unko suka
cul con bite pute cona futuo futue banana pizza taco sushi burger bacon moo oink quack honk boop beep yum yummy tummy poof
puff bra panties pants nappy diaper toilet potty cola coca nike sony lego ikea google yahoo mario sonic shrek yoda elmo
frodo satan devil hell damn jesus allah tent fanny booty nut nuts balls dung anus butt semen";

pub fn rude(spelt: &str) -> bool {
    let n = norm(spelt);
    RUDE_WHOLE.split_ascii_whitespace().any(|w| w == n) || RUDE_PARTS.iter().any(|p| !p.is_empty() && n.contains(p))
}

/// The filters of real words, and the foundations' data.
pub struct Library {
    data: Value,
    spelt: Bloom,
    later: Bloom,
    more: Bloom,
}

impl Library {
    pub fn new(data: Value) -> Result<Self, String> {
        let (spelt, later, more) = (Bloom::new(&data["spelt"], "real words")?, Bloom::new(&data["spelt_later"], "the later sources")?,
            Bloom::new(&data["spelt_more"], "the added languages")?);
        Ok(Library { data, spelt, later, more })
    }

    /// Is this (a word or name as written) a real word of one of the sources, or too like one? `lineage`: for the
    /// lineages of the later foundations, the words of their sources too.
    pub fn spelt_real(&self, spelt: &str, lineage: Option<&str>) -> bool {
        let among = |set: &[&str]| lineage.is_some_and(|l| set.contains(&l));
        let folded;
        let spelt = if among(&MORE_LANGUAGES) {
            folded = fold(spelt);
            &folded
        } else {
            spelt
        };
        let Some(n) = spelt_key(&norm(spelt)) else { return false };
        self.spelt.contains(&n)
            || (among(&LATER) && self.later.contains(&n))
            || (among(&MORE_LANGUAGES) && self.more.contains(&n))
    }

    /// A written form no word or name may have: a real word of a source as written, or rude.
    pub fn unfit_spelling(&self, spelt: &str) -> bool {
        rude(spelt) || self.spelt_real(spelt, None)
    }
}

type Pairs = Vec<bool>; // NS × NS

fn pairs(data: &Value) -> Pairs {
    let mut out = vec![false; NS * NS];
    for p in data.as_array().into_iter().flatten().filter_map(Value::as_str) {
        if let Some((a, b)) = p.split_once(' ') {
            out[token(a) * NS + token(b)] = true;
        }
    }
    out
}

fn tokens(data: &Value) -> Vec<bool> {
    let mut out = vec![false; NS];
    data.as_array().into_iter().flatten().filter_map(Value::as_str).for_each(|t| out[token(t)] = true);
    out
}

/// Chances of each next sound by what came before.
type Table = BTreeMap<Vec<u8>, f64>;

fn table(data: &Value) -> Table {
    data.as_object()
        .into_iter()
        .flatten()
        .map(|(k, v)| (k.chars().map(|c| c as u32 as u8).collect(), v.as_f64().unwrap_or(0.0)))
        .collect()
}

pub struct Foundation {
    pub style: &'static Style,
    /// sounds, ascending, with how common each is
    pub palette: Vec<usize>,
    share: Vec<f64>,
    /// the palette's bytes and the word's end
    alphabet: Vec<u8>,
    index: [usize; 256],
    /// all, N, V, A, F
    counts: [Table; 5],
    pub lengths: [BTreeMap<usize, f64>; 5],
    vectors: RefCell<HashMap<(usize, Vec<u8>), Vec<f64>>>,
    first: Pairs,
    inner: Pairs,
    finals: Vec<bool>,
    initials: Vec<bool>,
    cluster: usize,
    pub epenthetic: usize,
    pub link: Vec<u8>,
    pub endings: Vec<Vec<u8>>,
    pub ending_weights: Vec<f64>,
    memo: RefCell<HashMap<Vec<u8>, bool>>,
    whole: OnceCell<Whole>,
}

/// One table of every three-sound chance, to tell how like the foundation a whole lexicon sounds.
struct Whole {
    chances: Vec<f32>,
    typical: f64,
    scores: RefCell<HashMap<Vec<u8>, f64>>,
}

const PARTS: [&str; 5] = ["all", "N", "V", "A", "F"];
const SIDE: usize = NS + 2; // every sound, then the start and the end of a word

impl Foundation {
    pub fn new(library: &Library, name: &str) -> Option<Self> {
        let style = STYLES.iter().find(|s| s.name == name)?;
        let data = &library.data["foundations"][name];
        let shares: Vec<(usize, f64)> = {
            let mut all: Vec<(usize, f64)> = data["sounds"]
                .as_object()?
                .iter()
                .map(|(t, v)| (token(t), v.as_f64().unwrap_or(0.0)))
                .collect();
            all.sort_by_key(|p| p.0);
            all
        };
        let palette: Vec<usize> = shares.iter().map(|p| p.0).collect();
        let mut alphabet: Vec<u8> = palette.iter().map(|&i| code(i)).collect();
        alphabet.push(END);
        let mut index = [usize::MAX; 256];
        alphabet.iter().enumerate().for_each(|(k, &c)| index[c as usize] = k);
        let counts = std::array::from_fn(|p| table(&data["next"][PARTS[p]]));
        let lengths = std::array::from_fn(|p| {
            data["lengths"][PARTS[p]]
                .as_object()
                .into_iter()
                .flatten()
                .map(|(k, v)| (k.parse().unwrap_or(0), v.as_f64().unwrap_or(0.0)))
                .collect()
        });
        let spelled = |text: &str| sounds::encode(&text.split_whitespace().collect::<Vec<_>>());
        let endings: Vec<(Vec<u8>, f64)> = data["noun_endings"]
            .as_array()
            .into_iter()
            .flatten()
            .filter(|e| !style.not_endings.contains(&e[0].as_str().unwrap_or("")))
            .map(|e| (spelled(e[0].as_str().unwrap_or("")), e[1].as_f64().unwrap_or(0.0).sqrt()))
            .collect();
        let total: f64 = endings.iter().map(|e| e.1).sum();
        Some(Foundation {
            style,
            share: shares.iter().map(|p| p.1).collect(),
            palette,
            alphabet,
            index,
            counts,
            lengths,
            vectors: Default::default(),
            first: pairs(&data["initial_pairs"]),
            inner: pairs(&data["inner_pairs"]),
            finals: tokens(&data["finals"]),
            initials: tokens(&data["initials"]),
            cluster: data["longest_cluster"].as_u64().unwrap_or(0) as usize,
            epenthetic: token(style.epenthetic),
            link: spelled(style.link),
            ending_weights: endings.iter().map(|e| e.1 / total).collect(),
            endings: endings.into_iter().map(|e| e.0).collect(),
            memo: Default::default(),
            whole: OnceCell::new(),
        })
    }

    pub fn name(&self) -> &'static str {
        self.style.name
    }

    // ── what a word of its lineage may not be ──
    /// The first place a word is unsayable to this lineage (`coining`: the stricter rule for a new word).
    pub(crate) fn unsayable(&self, word: &[u8], coining: bool) -> Option<(usize, usize)> {
        let n = word.len();
        let of = |i: usize| word.get(i).and_then(|&x| sound(x));
        let con = |i: usize| of(i).filter(|&s| !vowel(s));
        let pair = |i: usize| Some((con(i)?, con(i + 1)?));
        (0..n).find_map(|s| {
            if let Some(found) = sounds::bad_here(word, s) {
                return Some(found);
            }
            if s == 0 && pair(0).is_some_and(|(a, b)| !self.first[a * NS + b]) {
                return Some((0, 2));
            }
            if s >= 1 && pair(s).is_some_and(|(a, b)| !self.inner[a * NS + b]) {
                return Some((s, s + 2));
            }
            if (0..=self.cluster).all(|k| con(s + k).is_some()) {
                return Some((s, s + self.cluster + 1));
            }
            if s + 1 == n && con(s).is_some_and(|c| !self.finals[c]) {
                return Some((s, n));
            }
            if coining && s == 0 {
                // a cluster of three at the start is two good starts overlapping
                if con(0).is_some() && pair(1).is_some_and(|(a, b)| !self.first[a * NS + b]) {
                    return Some((0, 3));
                }
                if of(0).is_some_and(|c| !self.initials[c]) {
                    return Some((0, 1));
                }
            }
            None
        })
    }

    /// Written in the lineage's fashion, a real word of a source or rude.
    pub fn unfit(&self, library: &Library, word: &[u8]) -> bool {
        if let Some(&bad) = self.memo.borrow().get(word) {
            return bad;
        }
        let mut written = spell(word, Some(self.name()), false);
        if MORE_LANGUAGES.contains(&self.name()) {
            written = fold(&written);
        }
        let bad = rude(&written) || library.spelt_real(&written, Some(self.name()));
        let mut memo = self.memo.borrow_mut();
        if memo.len() > 200_000 {
            memo.clear();
        }
        memo.insert(word.to_vec(), bad);
        bad
    }

    /// What a word may not be (stands in for the common rule in `sounds::ok` and `repair`): unsayable, or else unfit
    /// as a whole, marked at its end so that repairing changes its end.
    pub fn bad(&self, library: &Library, word: &[u8], coining: bool) -> Option<(usize, usize)> {
        self.unsayable(word, coining)
            .or_else(|| (!word.is_empty() && self.unfit(library, word)).then(|| (word.len() - 1, word.len())))
    }

    pub fn ok(&self, library: &Library, word: &[u8], longest: usize) -> bool {
        sounds::ok(word, longest, Some(&|w: &[u8]| self.bad(library, w, false)))
    }

    /// Written in this lineage's fashion, a real word of one of the sources, or too like one.
    pub fn is_real(&self, library: &Library, word: &[u8]) -> bool {
        library.spelt_real(&spell(word, Some(self.name()), false), Some(self.name()))
    }

    // ── the model ──
    /// Chances of each next sound (and of the word ending) after two sounds, for a part of speech: that part's counts,
    /// backed off to all words, then to one sound of context, then to the sounds' shares.
    fn vector(&self, part: usize, context: &[u8]) -> Vec<f64> {
        if let Some(v) = self.vectors.borrow().get(&(part, context.to_vec())) {
            return v.clone();
        }
        let v = if part == 0 && context.is_empty() {
            let mut v: Vec<f64> = self.share.clone();
            v.push(0.15);
            let total: f64 = v.iter().sum();
            v.iter().map(|x| x / total).collect()
        } else if part == 0 && context.len() == 1 {
            let mut counts = vec![0.0; self.alphabet.len()];
            for (key, n) in &self.counts[0] {
                if key.len() >= 3 && key[1] == context[0] && self.index[key[2] as usize] != usize::MAX {
                    counts[self.index[key[2] as usize]] += n;
                }
            }
            mix(counts, &self.vector(0, &[]))
        } else {
            let lower = if part == 0 { self.vector(0, &context[1..]) } else { self.vector(0, context) };
            let counts = self
                .alphabet
                .iter()
                .map(|&c| {
                    let mut key = context.to_vec();
                    key.push(c);
                    self.counts[part].get(&key).copied().unwrap_or(0.0)
                })
                .collect();
            mix(counts, &lower)
        };
        self.vectors.borrow_mut().insert((part, context.to_vec()), v.clone());
        v
    }

    /// The part of speech whose counts are drawn from (too few small words: all).
    fn part(&self, pos: &str) -> usize {
        PARTS.iter().position(|&p| p == pos).filter(|&p| p != 4 && !self.counts[p].is_empty()).unwrap_or(0)
    }

    /// A new word of lo … hi sounds in this foundation's style, never one of its real words.
    pub fn draw(&self, library: &Library, rng: &mut Stream, pos: &str, lo: usize, hi: usize) -> Option<Vec<u8>> {
        self.draw_tries(library, rng, pos, lo, hi, 60)
    }

    pub fn draw_tries(&self, library: &Library, rng: &mut Stream, pos: &str, lo: usize, hi: usize, tries: usize)
                      -> Option<Vec<u8>> {
        let part = self.part(pos);
        let mut best: Option<Vec<u8>> = None;
        for _ in 0..tries {
            let mut context = [START, START];
            let mut word = Vec::new();
            while word.len() <= hi {
                let v = self.vector(part, &context);
                let mark = rng.random() * v.iter().sum::<f64>();
                let mut run = 0.0;
                let k = v.iter().position(|x| {
                    run += x;
                    mark < run
                });
                let c = self.alphabet[k.unwrap_or(self.alphabet.len() - 1)];
                if c == END {
                    break;
                }
                word.push(c);
                context = [context[1], c];
            }
            let guard = |w: &[u8]| self.bad(library, w, true);
            if (lo..=hi).contains(&word.len()) && sounds::ok(&word, MAX_WORD, Some(&guard)) {
                return Some(word);
            }
            if best.is_none() && word.len() >= lo && self.ok(library, &word[..word.len().min(hi)], MAX_WORD) {
                best = Some(word[..word.len().min(hi)].to_vec());
            }
        }
        best
    }

    /// Mean log chance per sound of a word under this foundation's model (for telling foundations apart).
    pub fn score(&self, word: &[u8]) -> f64 {
        let mut context = [START, START];
        let mut total = 0.0;
        for &c in word.iter().chain([&END]) {
            let v = self.vector(0, &context);
            let k = self.index[c as usize];
            total += log(if k == usize::MAX { 1e-4 } else { v[k] });
            context = [context[1], c];
        }
        total / (word.len() + 1) as f64
    }

    // ── how like this foundation a whole lexicon sounds ──
    fn build_whole(&self, library: &Library, rng: &mut Stream) -> Whole {
        let (start, end) = (NS, NS + 1);
        let at = |c: u8| match c {
            START => start,
            END => end,
            _ => sound(c).unwrap(),
        };
        let mut chances = vec![log(1e-4) as f32; SIDE * SIDE * SIDE];
        let unigram = self.vector(0, &[]);
        let mut known = vec![START];
        known.extend(&self.alphabet[..self.alphabet.len() - 1]);
        let put = |chances: &mut Vec<f32>, a: usize, b: usize, v: &[f64]| {
            for (&c, &p) in self.alphabet.iter().zip(v) {
                chances[(a * SIDE + b) * SIDE + at(c)] = log(p.max(1e-6)) as f32;
            }
        };
        for &a in &known {
            for &b in &known {
                if !(b == START && a != START) {
                    let v = self.vector(0, &[a, b]);
                    put(&mut chances, at(a), at(b), &v);
                }
            }
        }
        for &b in &known {
            if b != START {
                // contexts with a sound the foundation lacks: one sound back
                let v = self.vector(0, &[b]);
                for a in (0..NS).filter(|&a| self.index[code(a) as usize] == usize::MAX) {
                    put(&mut chances, a, at(b), &v);
                }
            }
        }
        for a in 0..SIDE {
            for b in (0..NS).filter(|&b| self.index[code(b) as usize] == usize::MAX) {
                put(&mut chances, a, b, &unigram);
            }
        }
        let mut whole = Whole { chances, typical: 0.0, scores: Default::default() };
        let sample: Vec<Vec<u8>> = (0..300).filter_map(|_| self.draw(library, rng, "all", 2, 9)).collect();
        let mut lex = vec![sounds::SEP];
        lex.extend(sample.join(&sounds::SEP));
        lex.push(sounds::SEP);
        whole.typical = lexicon_score(&whole.chances, &lex);
        whole
    }

    fn whole(&self, library: &Library) -> &Whole {
        self.whole.get_or_init(|| self.build_whole(library, &mut Stream::new(0, "typical", 0, 0)))
    }

    /// Mean log chance per sound (and word end) of a joined lexicon under this foundation's model.
    pub fn lex_score(&self, library: &Library, lex: &[u8]) -> f64 {
        let whole = self.whole(library);
        if let Some(&got) = whole.scores.borrow().get(lex) {
            return got;
        }
        let got = lexicon_score(&whole.chances, lex);
        let mut scores = whole.scores.borrow_mut();
        if scores.len() > 50_000 {
            scores.clear();
        }
        scores.insert(lex.to_vec(), got);
        got
    }

    /// The score of words drawn from the model itself.
    pub fn typical(&self, library: &Library) -> f64 {
        self.whole(library).typical
    }

    pub fn lengths_for(&self, pos: &str) -> (Vec<usize>, Vec<f64>) {
        let table = PARTS.iter().position(|&p| p == pos).map(|p| &self.lengths[p]).filter(|t| !t.is_empty());
        let table = table.unwrap_or(&self.lengths[0]);
        (table.keys().copied().collect(), table.values().copied().collect())
    }
}

fn mix(counts: Vec<f64>, lower: &[f64]) -> Vec<f64> {
    let total: f64 = counts.iter().sum();
    counts.iter().zip(lower).map(|(c, l)| (c + BACKOFF * l) / (total + BACKOFF)).collect()
}

/// The mean of the chances of every sound and word end of a joined lexicon (`#w1#w2#`), each after the two before it.
fn lexicon_score(chances: &[f32], lex: &[u8]) -> f64 {
    let (start, end) = (NS, NS + 1);
    // every word between two starts (as in the words drawn from the model) and its end
    let mut ids = Vec::with_capacity(lex.len() * 2);
    for word in lex.split(|&x| x == sounds::SEP).filter(|w| !w.is_empty()) {
        ids.extend([start, start]);
        ids.extend(word.iter().filter_map(|&x| sound(x)));
        ids.push(end);
    }
    let (mut total, mut n) = (0.0f64, 0usize);
    for w in ids.windows(3).filter(|w| w[2] != start) {
        total += chances[(w[0] * SIDE + w[1]) * SIDE + w[2]] as f64;
        n += 1;
    }
    total / n as f64
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Bloom { m, k, bits });
crate::snap_struct!(Library { data, spelt, later, more });
