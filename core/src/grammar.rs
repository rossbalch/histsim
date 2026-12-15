//! A small grammar for every language, read from its history and never part of it (legacy/python/histsim/sim/grammar.py, where the
//! rules are told): nothing here changes a word or a history. `parse` reads a narrow kind of English into a clause,
//! and `Grammar::say` puts a clause into a language.

use crate::foundations::rude;
use crate::rng::Draws;
use crate::sounds::{self, code, token};
use crate::spelling::spell;
use crate::tongues::Tongues;
use crate::wider::{basic_at, concept, concepts, word_of, Wider};
use crate::words::{MEANINGS, PART_OF};
use crate::wordcraft::is_vowel;

const MAX_WORD: usize = sounds::MAX_WORD;
const MOST_TEXT: usize = 200;
const ORDERS: [&str; 3] = ["SOV", "SVO", "VSO"];
pub const ROLES: [&str; 4] = ["plural", "past", "future", "question"];
pub const FIELDS: [&str; 7] = ["order", "owner", "plural", "past", "future", "negation", "question"];
/// chance that a daughter language differs from its mother in each field
const CHANGE: [f64; 7] = [0.05, 0.04, 0.06, 0.05, 0.07, 0.04, 0.05];
const ORDER: usize = 0;
const OWNER: usize = 1;
const NEGATION: usize = 5;
const QUESTION: usize = 6;

fn sources(role: &str) -> [&'static str; 3] {
    match role {
        "plural" => ["many", "all", "some"],
        "past" => ["old", "far", "die"],
        "future" => ["come", "walk", "near"],
        _ => ["what", "how", "who"],
    }
}

fn style(foundation: &str) -> Option<[&'static str; 7]> {
    Some(match foundation {
        "english" => ["SVO", "first", "suffix", "suffix", "before", "after", "none"],
        "german" => ["SOV", "last", "suffix", "suffix", "before", "after", "none"],
        "french" => ["SVO", "last", "suffix", "suffix", "suffix", "after", "before"],
        "latin" => ["SOV", "last", "suffix", "suffix", "suffix", "before", "after"],
        "russian" => ["SVO", "last", "suffix", "suffix", "before", "before", "none"],
        "swahili" => ["SVO", "last", "prefix", "prefix", "prefix", "before", "none"],
        "japanese" => ["SOV", "first", "none", "suffix", "none", "after", "after"],
        "polynesian" => ["VSO", "last", "before", "before", "before", "before", "before"],
        _ => return None,
    })
}

fn options(field: usize) -> &'static [&'static str] {
    match field {
        0 => &ORDERS,
        1 => &["first", "last"],
        2 => &["suffix", "prefix", "after", "none"],
        3 => &["suffix", "prefix", "before", "after"],
        4 => &["suffix", "before", "after", "none"],
        5 => &["before", "after"],
        _ => &["before", "after", "none"],
    }
}

fn drift(how: &str) -> &'static [&'static str] {
    match how {
        "suffix" => &["after", "none"],
        "prefix" => &["before", "none"],
        "after" => &["suffix"],
        "before" => &["prefix"],
        _ => &["after", "before"],
    }
}

fn chance(t: &Tongues, what: &str, lid: usize, salt: i64) -> f64 {
    Draws::new(t.seed, &format!("grammar/{what}"), 0, salt).uniform(lid as u64)
}

fn pick<'a>(t: &Tongues, what: &str, lid: usize, options: &[&'a str]) -> &'a str {
    options[(chance(t, what, lid, 1) * options.len() as f64) as usize]
}

/// The language and its forebears, the founding one first.
pub(crate) fn lineage(t: &Tongues, lid: usize) -> Vec<usize> {
    let mut out = vec![lid];
    while let Ok(parent) = usize::try_from(t.languages[*out.last().unwrap()].parent) {
        out.push(parent);
    }
    out.reverse();
    out
}

/// How the language puts words together (see FIELDS).
pub fn traits(t: &Tongues, lid: usize) -> [&'static str; 7] {
    let chain = lineage(t, lid);
    let root = chain[0];
    let mut have = t.kit.scheme(t.languages[root].found).and_then(style).unwrap_or_else(|| {
        std::array::from_fn(|k| pick(t, FIELDS[k], root, options(k)))
    });
    for &child in &chain[1..] {
        for (k, &field) in FIELDS.iter().enumerate() {
            if chance(t, field, child, 0) >= CHANGE[k] {
                continue;
            }
            have[k] = match k {
                ORDER if have[k] != ORDERS[1] => ORDERS[1],
                ORDER => pick(t, field, child, &[ORDERS[0], ORDERS[2]]),
                OWNER | NEGATION => {
                    let [a, b] = if k == OWNER { ["first", "last"] } else { ["before", "after"] };
                    if have[k] == a { b } else { a }
                }
                _ => pick(t, field, child, drift(have[k])),
            };
        }
    }
    have
}

// ── the endings and little words ──

/// The first syllable: what a beginning or a little word is worn down to.
fn head(word: &[u8]) -> &[u8] {
    let two = &word[..word.len().min(2)];
    match word.iter().position(|&c| is_vowel(c)) {
        None | Some(0) => two,
        Some(k) => &word[..k + 1],
    }
}

/// The last syllable: what an ending is worn down to.
fn tail(word: &[u8]) -> &[u8] {
    let Some(k) = word.iter().rposition(|&c| is_vowel(c)) else { return &word[word.len().saturating_sub(2)..] };
    if k + 1 < word.len() {
        return &word[k..word.len().min(k + 3)]; // ends in consonants: the vowel and what follows
    }
    let mut j = k;
    while j > 0 && is_vowel(word[j - 1]) {
        j -= 1;
    }
    &word[j.saturating_sub(1)..]
}

/// What a little word may not be: only what cannot be said, a foundation's rule or the common one.
fn unsayable(t: &Tongues, f: Option<usize>, word: &[u8]) -> Option<(usize, usize)> {
    match f {
        Some(f) => t.kit.foundations[f].unsayable(word, false),
        None => sounds::bad_at(word),
    }
}

/// The sounds of a marker in a language, empty when it marks nothing.
fn marker(t: &Tongues, lid: usize, role: &str, strategy: &str) -> Vec<u8> {
    if strategy == "none" {
        return Vec::new();
    }
    let chain = lineage(t, lid);
    let at = basic_at(pick(t, &format!("source/{role}"), chain[0], &sources(role)));
    let wear = if strategy == "suffix" { tail } else { head };
    let (words, roots, _) = t.lexicon_of(lid);
    let mut steps: Vec<(&[u8], Option<&[i64]>)> = chain
        .iter()
        .filter_map(|x| t.born_words.get(x).map(|w| (w.as_slice(), t.born_roots.get(x).map(Vec::as_slice))))
        .collect();
    steps.push((&words, Some(&roots))); // as it is now
    let (mut form, mut source) = (Vec::new(), None);
    for (lex, ids) in steps {
        let word = word_of(lex, at);
        let root = ids.map(|ids| ids[at]);
        if form.is_empty() || root == source {
            (form, source) = (wear(&word).to_vec(), root);
        }
    }
    let adapted = sounds::adapt(&form, &sounds::lexicon_sounds(&words));
    if !adapted.is_empty() {
        form = adapted;
    }
    let f = t.languages[lid].found;
    let bad = |w: &[u8]| unsayable(t, f, w).is_some();
    if matches!(strategy, "before" | "after") && bad(&form) {
        // a little word must be sayable on its own: what cannot end a word is dropped, or said on
        let vowel = code(f.map_or_else(|| token("a"), |f| t.kit.foundations[f].epenthetic));
        let mut short = form.clone();
        while short.last().is_some_and(|&c| !is_vowel(c)) {
            short.pop();
        }
        let last = short[short.len().saturating_sub(1)..].to_vec();
        let on = [form.as_slice(), &[vowel]].concat();
        if let Some(better) = [short, on, last].into_iter().find(|w| !w.is_empty() && !bad(w)) {
            form = better;
        }
    }
    form
}

/// A noun with what stands about it.
#[derive(Clone, Default, Debug)]
pub struct Phrase {
    pub head: String,
    pub plural: bool,
    pub adjectives: Vec<String>,
    pub count: Option<String>,
    pub owner: Option<Box<Phrase>>,
}

#[derive(Clone, Default, Debug)]
pub struct Clause {
    /// "present", "past" or "future"
    pub tense: &'static str,
    pub negated: bool,
    pub question: bool,
    pub wh: bool,
    pub adverbs: Vec<String>,
    pub subject: Option<Phrase>,
    pub object: Option<Phrase>,
    pub verb: Option<String>,
    pub quality: Option<String>,
}

/// A sentence in a language: its text, and word by word what each says.
#[derive(Clone, Debug)]
pub struct Said {
    pub text: String,
    pub words: Vec<String>,
    pub gloss: Vec<String>,
}

#[derive(Clone)]
struct Item {
    word: String,
    gloss: String,
    sounds: Vec<u8>,
}

/// One language: its words as spoken now (or last), its grammar and how it writes.
pub struct Grammar {
    words: Vec<u8>,
    wider: Vec<Vec<u8>>,
    scheme: Option<&'static str>,
    pub traits: [&'static str; 7],
    pub adjective_last: bool,
    pub markers: [Vec<u8>; 4],
    vowel: u8,
    f: Option<usize>,
}

impl Grammar {
    pub fn new(t: &Tongues, wider: &mut Wider, lid: usize) -> Result<Self, String> {
        if lid >= t.languages.len() {
            return Err("no such language".into());
        }
        let (words, f, adjective_last) = t.language_parts(lid);
        let vowel = match f {
            Some(f) => code(t.kit.foundations[f].epenthetic),
            None => word_of(&words, basic_at("water")).into_iter().find(|&c| is_vowel(c)).unwrap_or(code(token("a"))),
        };
        let traits = traits(t, lid);
        let strategy = |role: &str| traits[FIELDS.iter().position(|&x| x == role).unwrap()];
        let markers = std::array::from_fn(|k| marker(t, lid, ROLES[k], strategy(ROLES[k])));
        Ok(Grammar {
            wider: wider.lexicon(lid).iter().map(|(w, _)| w.clone()).collect(),
            scheme: t.kit.scheme(f),
            traits,
            adjective_last,
            markers,
            vowel,
            words,
            f,
        })
    }

    fn word(&self, meaning: &str) -> Vec<u8> {
        match MEANINGS.iter().position(|&m| m == meaning) {
            Some(at) => word_of(&self.words, at),
            None => concept(meaning).map_or_else(Vec::new, |k| self.wider[k].clone()),
        }
    }

    pub fn write(&self, sounds: &[u8]) -> String {
        spell(sounds, self.scheme, false)
    }

    /// The written form of a word with an ending ("suffix") or a beginning. Where the two cannot be said together, a
    /// vowel is put between or one dropped; failing that they are written apart.
    fn attach(&self, t: &Tongues, stem: &[u8], affix: &[u8], side: &str) -> String {
        let suffix = side == "suffix";
        let (a, b) = if suffix { (stem, affix) } else { (affix, stem) };
        let mut tries = vec![[a, b].concat()];
        if a.last().is_some_and(|&c| is_vowel(c)) && b.first().is_some_and(|&c| is_vowel(c)) {
            let drop_b = [a, &b[1..]].concat();
            let drop_a = [&a[..a.len() - 1], b].concat();
            tries.extend(if suffix { [drop_b, drop_a] } else { [drop_a, drop_b] });
        } else {
            tries.push([a, &[self.vowel], b].concat());
        }
        let bad = |w: &[u8]| unsayable(t, self.f, w);
        for form in tries {
            if form != stem && sounds::ok(&form, MAX_WORD + 4, Some(&bad)) && !rude(&self.write(&form)) {
                return self.write(&form);
            }
        }
        format!("{}-{}", self.write(a), self.write(b))
    }

    /// A meaning's word and the forms the grammar gives it: (word, plural, past, future), empty where there is none.
    pub fn entry(&self, t: &Tongues, meaning: &str, kind: &str) -> [String; 4] {
        let join = |role: &str, tag: &str| {
            self.marked(t, self.one(meaning), role, tag).into_iter().map(|i| i.word).collect::<Vec<_>>().join(" ")
        };
        let has = |field: &str| self.strategy(field) != "none";
        [
            self.write(&self.word(meaning)),
            if kind == "N" && has("plural") { join("plural", "PL") } else { String::new() },
            if kind == "V" && has("past") { join("past", "PAST") } else { String::new() },
            if kind == "V" && has("future") { join("future", "FUT") } else { String::new() },
        ]
    }

    fn strategy(&self, field: &str) -> &'static str {
        self.traits[FIELDS.iter().position(|&x| x == field).unwrap()]
    }

    fn little(&self, role: &str, gloss: &str) -> Item {
        let mark = &self.markers[ROLES.iter().position(|&x| x == role).unwrap()];
        Item { word: self.write(mark), gloss: gloss.to_string(), sounds: mark.clone() }
    }

    /// A one-word phrase with a role's mark on it.
    fn marked(&self, t: &Tongues, item: Item, role: &str, tag: &str) -> Vec<Item> {
        match self.strategy(role) {
            how @ ("suffix" | "prefix") => {
                let mark = &self.markers[ROLES.iter().position(|&x| x == role).unwrap()];
                let word = self.attach(t, &item.sounds, mark, how);
                let gloss =
                    if how == "suffix" { format!("{}-{tag}", item.gloss) } else { format!("{tag}-{}", item.gloss) };
                vec![Item { word, gloss, sounds: item.sounds }]
            }
            "before" => vec![self.little(role, tag), item],
            "after" => vec![item, self.little(role, tag)],
            _ => vec![item],
        }
    }

    fn one(&self, meaning: &str) -> Item {
        let sounds = self.word(meaning);
        Item { word: self.write(&sounds), gloss: meaning.to_string(), sounds }
    }

    fn noun_phrase(&self, t: &Tongues, np: &Phrase) -> Vec<Item> {
        let mut noun = vec![self.one(&np.head)];
        if np.plural {
            noun = self.marked(t, noun.remove(0), "plural", "PL");
        }
        let last = self.adjective_last;
        let join = |a: Vec<Item>, b: Vec<Item>, first: bool| if first { [a, b].concat() } else { [b, a].concat() };
        let adjectives: Vec<Item> = np.adjectives.iter().map(|a| self.one(a)).collect();
        noun = join(noun, adjectives, last);
        if let Some(count) = &np.count {
            noun = join(noun, vec![self.one(count)], last);
        }
        if let Some(owner) = &np.owner {
            let owner = self.noun_phrase(t, owner);
            noun = join(owner, noun, self.strategy("owner") == "first");
        }
        noun
    }

    /// A verb or a quality with its tense and "not".
    fn verb_phrase(&self, t: &Tongues, clause: &Clause, meaning: &str) -> Vec<Item> {
        let mut verb = vec![self.one(meaning)];
        match clause.tense {
            "past" => verb = self.marked(t, verb.remove(0), "past", "PAST"),
            "future" => verb = self.marked(t, verb.remove(0), "future", "FUT"),
            _ => {}
        }
        if clause.negated {
            let no = self.one("not");
            if self.strategy("negation") == "before" {
                verb.insert(0, no);
            } else {
                verb.push(no);
            }
        }
        verb
    }

    /// The clause as (written word, gloss) pairs, in the language's order.
    fn items(&self, t: &Tongues, clause: &Clause) -> Vec<Item> {
        let subject = clause.subject.as_ref().map_or_else(Vec::new, |p| self.noun_phrase(t, p));
        let object = clause.object.as_ref().map_or_else(Vec::new, |p| self.noun_phrase(t, p));
        // "the stone is old": no word for "is"
        let verb = match clause.verb.as_ref().or(clause.quality.as_ref()) {
            Some(meaning) => self.verb_phrase(t, clause, meaning),
            None => Vec::new(),
        };
        let own = self.traits[ORDER];
        let order = if clause.verb.is_some() { own } else if own == "VSO" { "VSO" } else { "SVO" };
        let mut out: Vec<Item> = Vec::new();
        for key in order.chars() {
            out.extend_from_slice(match key {
                'S' => &subject,
                'O' => &object,
                _ => &verb,
            });
        }
        out.extend(clause.adverbs.iter().map(|a| self.one(a)));
        if clause.question && !clause.wh && !self.markers[3].is_empty() {
            let q = self.little("question", "Q"); // (a wh-word is enough)
            if self.traits[QUESTION] == "before" {
                out.insert(0, q);
            } else {
                out.push(q);
            }
        }
        out
    }

    pub fn say(&self, t: &Tongues, clause: &Clause) -> Said {
        let items = self.items(t, clause);
        let words: Vec<String> = items.iter().map(|i| i.word.clone()).collect();
        let text = words.join(" ");
        let first = usize::from(text.starts_with('ʻ'));
        let mut out = String::new();
        for (k, c) in text.chars().enumerate() {
            if k == first {
                out.extend(c.to_uppercase());
            } else {
                out.push(c);
            }
        }
        out.push(if clause.question { '?' } else { '.' });
        Said { text: out, words, gloss: items.into_iter().map(|i| i.gloss).collect() }
    }

    /// The grammar in plain sentences.
    pub fn describe(&self) -> Vec<String> {
        let order = match self.traits[ORDER] {
            "SOV" => "subject, object, verb",
            "SVO" => "subject, verb, object",
            _ => "verb, subject, object",
        };
        let side = |after: bool| if after { "after" } else { "before" };
        let mut out = vec![
            format!("Sentences run {order}."),
            format!("Adjectives and numbers stand {} the noun.", side(self.adjective_last)),
            format!("An owner stands {} the thing owned.", side(self.traits[OWNER] != "first")),
        ];
        for (k, (role, label)) in
            [("plural", "The plural"), ("past", "The past"), ("future", "The future")].into_iter().enumerate()
        {
            let how = self.strategy(role);
            if how == "none" {
                out.push(format!("{label} is not marked."));
                continue;
            }
            let written = self.write(&self.markers[k]);
            out.push(match how {
                "suffix" => format!("{label} is the ending -{written}."),
                "prefix" => format!("{label} is the beginning {written}-."),
                "before" => format!("{label} is shown by {written} before the word."),
                _ => format!("{label} is shown by {written} after the word."),
            });
        }
        out.push(format!("“Not” is {}, {} the verb.", self.write(&self.word("not")), self.traits[NEGATION]));
        if self.traits[QUESTION] == "none" {
            out.push("A question is asked by the voice alone.".into());
        } else {
            let begins = if self.traits[QUESTION] == "before" { "begins" } else { "ends" };
            out.push(format!("A question {begins} with {}.", self.write(&self.markers[3])));
        }
        out
    }
}

// ── a narrow English ──
fn look(table: &str, word: &str) -> Option<&'static str> {
    let rows: &[(&str, &str)] = match table {
        "pronouns" => PRONOUNS,
        "owners" => OWNERS,
        "synonyms" => SYNONYMS,
        "plurals" => PLURALS,
        _ => PASTS,
    };
    rows.iter().find(|r| r.0 == word).map(|r| r.1)
}

const PRONOUNS: &[(&str, &str)] = &[("i", "I"), ("me", "I"), ("you", "you"), ("he", "he"), ("him", "he"),
    ("she", "he"), ("her", "he"), ("it", "he"), ("we", "we"), ("us", "we"), ("they", "they"), ("them", "they")];
const OWNERS: &[(&str, &str)] =
    &[("my", "I"), ("your", "you"), ("his", "he"), ("her", "he"), ("its", "he"), ("our", "we"), ("their", "they")];
const SYNONYMS: &[(&str, &str)] = &[("large", "big"), ("little", "small"), ("people", "person"), ("folk", "person"),
    ("great", "big"), ("stream", "river"), ("ocean", "sea"), ("wood", "forest"), ("woods", "forest"), ("path", "road"),
    ("beast", "animal"), ("hot", "warm"), ("soil", "earth"), ("ground", "earth"), ("coast", "shore"),
    ("gray", "grey"), ("harbor", "harbour"),
    ("armor", "armour"), ("neighbor", "neighbour"), ("color", "colour")];
const PLURALS: &[(&str, &str)] = &[("men", "man"), ("women", "woman"), ("children", "child"), ("wives", "wife"),
    ("feet", "foot"), ("teeth", "tooth"), ("lice", "louse"), ("leaves", "leaf"), ("fish", "fish"),
    ("people", "person"), ("knives", "knife"), ("wolves", "wolf"), ("calves", "calf"), ("thieves", "thief"),
    ("loaves", "loaf"), ("shelves", "shelf"), ("lives", "life"), ("elves", "elf"), ("dwarves", "dwarf"),
    ("geese", "goose"), ("mice", "mouse"), ("oxen", "ox"), ("sheep", "sheep"),
    ("deer", "deer"), ("salmon", "salmon"), ("trout", "trout")];
const PASTS: &[(&str, &str)] = &[("saw", "see"), ("seen", "see"), ("ate", "eat"), ("eaten", "eat"),
    ("drank", "drink"), ("slept", "sleep"), ("knew", "know"), ("thought", "think"), ("heard", "hear"),
    ("gave", "give"), ("held", "hold"), ("came", "come"), ("sat", "sit"), ("stood", "stand"), ("fell", "fall"),
    ("flew", "fly"), ("swam", "swim"), ("fought", "fight"), ("sang", "sing"), ("said", "say"), ("threw", "throw"),
    ("bit", "bite"), ("blew", "blow"), ("froze", "freeze"), ("dug", "dig"), ("died", "die"), ("lay down", "lie down"),
    ("bitten", "bite"), ("known", "know"), ("given", "give"), ("hit", "hit"), ("cut", "cut"), ("split", "split"),
    ("went", "go"), ("gone", "go"), ("ran", "run"), ("rode", "ride"), ("ridden", "ride"), ("rose", "rise"),
    ("risen", "rise"), ("sank", "sink"), ("slid", "slide"), ("spun", "spin"), ("shook", "shake"), ("bent", "bend"),
    ("knelt", "kneel"), ("woke", "wake"), ("wept", "weep"), ("spoke", "speak"), ("spoken", "speak"), ("told", "tell"),
    ("wrote", "write"), ("written", "write"), ("drew", "draw"), ("taught", "teach"), ("forgot", "forget"),
    ("understood", "understand"), ("chose", "choose"), ("chosen", "choose"), ("fed", "feed"), ("grew", "grow"),
    ("grown", "grow"), ("shrank", "shrink"), ("swore", "swear"), ("sworn", "swear"), ("made", "make"),
    ("built", "build"), ("broke", "break"), ("broken", "broken"), ("brought", "bring"), ("took", "take"),
    ("taken", "take"), ("sent", "send"), ("kept", "keep"), ("lost", "lose"), ("found", "find"), ("sought", "seek"),
    ("hid", "hide"), ("hidden", "hide"), ("laid", "lay"), ("wove", "weave"), ("woven", "weave"), ("ground", "grind"),
    ("bought", "buy"), ("sold", "sell"), ("paid", "pay"), ("lent", "lend"), ("stole", "steal"), ("stolen", "steal"),
    ("struck", "strike"), ("shot", "shoot"), ("slew", "slay"), ("slain", "slay"), ("won", "win"), ("fled", "flee"),
    ("led", "lead"), ("bound", "bind"), ("drove", "drive"), ("wrung", "wring"), ("began", "begin"),
    ("became", "become"), ("shone", "shine"), ("set", "set"), ("put", "put"), ("shut", "shut")];
const NUMBERS: [&str; 8] = ["six", "seven", "eight", "nine", "ten", "twenty", "hundred", "thousand"];
const FEW: [&str; 12] =
    ["one", "two", "three", "four", "five", "many", "few", "some", "all", "other", "this", "that"];
const ADVERBS: [&str; 5] = ["here", "there", "where", "when", "how"];
const ASKING: [&str; 5] = ["who", "what", "where", "when", "how"];

fn synonym(word: &str) -> &str {
    look("synonyms", word).unwrap_or(word)
}

/// What part of speech a meaning is, a wider meaning's word for it coming first.
pub(crate) fn kind(word: &str) -> Option<&'static str> {
    if let Some(k) = concept(word) {
        return Some(concepts()[k].pos.as_str());
    }
    MEANINGS.iter().position(|&m| m == word).map(|at| &PART_OF[at..at + 1])
}

fn is_noun(word: &str) -> bool {
    kind(word) == Some("N")
}

fn is_adjective(word: &str) -> bool {
    kind(word) == Some("A")
}

fn is_quantity(word: &str) -> bool {
    FEW.contains(&word) || NUMBERS.contains(&word)
}

/// (meaning, plural) of an English noun.
fn noun(word: &str) -> Option<(String, bool)> {
    let plural = look("plurals", word);
    if let Some(one) = plural.filter(|one| is_noun(one)) {
        return Some((one.to_string(), word != "fish"));
    }
    let word = synonym(word);
    if is_noun(word) {
        return Some((word.to_string(), false));
    }
    for (end, put) in [("ies", "y"), ("es", ""), ("s", "")] {
        if let Some(stem) = word.strip_suffix(end) {
            let base = format!("{stem}{put}");
            let base = synonym(&base);
            if is_noun(base) {
                return Some((base.to_string(), true));
            }
        }
    }
    None
}

/// (meaning, is past) of an English verb form.
fn verb(word: &str) -> Option<(String, bool)> {
    let is_verb = |w: &str| kind(w) == Some("V");
    if let Some(base) = look("pasts", word).filter(|base| is_verb(base)) {
        return Some((base.to_string(), !matches!(word, "hit" | "cut" | "split")));
    }
    if is_verb(word) {
        return Some((word.to_string(), false));
    }
    let endings: [(&str, &[&str], bool); 5] = [("ied", &["y"], true), ("ed", &["", "e"], true),
        ("ies", &["y"], false), ("es", &["", "e"], false), ("s", &[""], false)];
    for (end, puts, past) in endings {
        let Some(stem) = word.strip_suffix(end) else { continue };
        let mut bases: Vec<String> = puts.iter().map(|p| format!("{stem}{p}")).collect();
        let b = stem.as_bytes();
        if past && b.len() > 1 && b[b.len() - 2] == b[b.len() - 1] {
            bases.push(stem[..stem.len() - 1].to_string());
        }
        if let Some(base) = bases.into_iter().find(|b| is_verb(b)) {
            return Some((base, past));
        }
    }
    None
}

/// `from` replaced where it stands as a word of its own.
fn replace_word(text: &str, from: &str, to: &str) -> String {
    let part = |c: Option<char>| c.is_some_and(|c| c.is_alphanumeric() || c == '_');
    let mut out = String::new();
    let mut done = 0;
    for (at, _) in text.match_indices(from) {
        if !part(text[..at].chars().next_back()) && !part(text[at + from.len()..].chars().next()) {
            out.push_str(&text[done..at]);
            out.push_str(to);
            done = at + from.len();
        }
    }
    out + &text[done..]
}

fn tokens(text: &str) -> Vec<String> {
    let b = text.as_bytes();
    let letter = |c: u8| c.is_ascii_lowercase() || c == b'_';
    let (mut out, mut k) = (Vec::new(), 0);
    while k < b.len() {
        if !letter(b[k]) {
            k += 1;
            continue;
        }
        let start = k;
        while k < b.len() && letter(b[k]) {
            k += 1;
        }
        if b[k..].starts_with(b"'s") {
            k += 2;
        }
        out.push(text[start..k].replace("lie_down", "lie down"));
    }
    out
}

#[derive(Default)]
struct Reading {
    clause: Clause,
    copula: bool,
    asked: Option<String>,
    phrase: Phrase,
    /// whether anything has been said of the next noun
    open: bool,
}

impl Reading {
    fn place(&mut self, np: Phrase) -> Result<(), String> {
        let c = &mut self.clause;
        if c.verb.is_some() || self.copula && c.subject.is_some() {
            if c.object.is_some() {
                return Err("one object at most".into());
            }
            c.object = Some(np);
        } else if c.subject.is_some() {
            return Err("I can read only one subject before the verb".into());
        } else {
            c.subject = Some(np);
        }
        Ok(())
    }

    fn counted(&self) -> bool {
        self.phrase.count.as_deref().is_some_and(|c| c != "one" && c != "other" && c != "this" && c != "that")
    }

    fn close(&mut self, head: String, plural: bool) -> Result<(), String> {
        let plural = plural || self.counted();
        let phrase = std::mem::take(&mut self.phrase);
        self.open = false;
        self.place(Phrase { head, plural, ..phrase })
    }
}

/// A short English sentence as a clause: [owner] [number] [adjectives] noun, a verb or "is" with an adjective, then an
/// object; "not", "did", "will" and a question mark are understood.
pub fn parse(text: &str) -> Result<Clause, String> {
    if text.trim().is_empty() {
        return Err("write a short sentence".into());
    }
    if text.chars().count() > MOST_TEXT {
        return Err("too long: a short sentence only".into());
    }
    let mut plain = text.to_lowercase().replace('’', "'");
    let question = plain.contains('?');
    plain = replace_word(&replace_word(&plain, "don't", "not"), "doesn't", "not");
    for (from, to) in [("didn't", "did not"), ("won't", "will not"), ("isn't", "is not"), ("aren't", "are not"),
        ("wasn't", "was not"), ("lie down", "lie_down")] {
        plain = plain.replace(from, to);
    }
    let tokens = tokens(&plain);
    let mut r = Reading { clause: Clause { tense: "present", question, ..Clause::default() }, ..Reading::default() };
    for (k, w) in tokens.iter().enumerate() {
        let w = w.as_str();
        let after = tokens.get(k + 1).map(String::as_str);
        let plain_word = synonym(w);
        let before_noun = after.is_some_and(|a| noun(a).is_some() || is_adjective(a));
        let possessed = w.strip_suffix("'s").and_then(noun);
        if matches!(w, "the" | "a" | "an" | "to" | "at" | "please" | "do" | "does") {
            continue;
        }
        if matches!(w, "will" | "shall") {
            r.clause.tense = "future";
        } else if w == "did" {
            r.clause.tense = "past";
        } else if w == "not" {
            r.clause.negated = true;
        } else if matches!(w, "is" | "are" | "am" | "be" | "was" | "were") {
            r.copula = true;
            if matches!(w, "was" | "were") {
                r.clause.tense = "past";
            }
        } else if let Some((head, plural)) = possessed {
            let mut inner = std::mem::take(&mut r.phrase);
            (inner.head, inner.plural) = (head, plural);
            r.phrase.owner = Some(Box::new(inner));
            r.open = true;
        } else if look("owners", w).is_some() && (before_noun || after.is_some_and(is_quantity)) {
            let head = look("owners", w).unwrap_or_default().to_string();
            r.phrase.owner = Some(Box::new(Phrase { head, ..Phrase::default() }));
            r.open = true;
        } else if let Some(head) = look("pronouns", w) {
            r.place(Phrase { head: head.to_string(), ..Phrase::default() })?;
        } else if ASKING.contains(&w) && !r.open {
            r.clause.question = true;
            r.clause.wh = true;
            if ADVERBS.contains(&w) {
                r.clause.adverbs.push(w.to_string());
            } else {
                r.asked = Some(w.to_string());
            }
        } else if ADVERBS.contains(&w) {
            r.clause.adverbs.push(w.to_string());
        } else if is_quantity(w) {
            if matches!(w, "this" | "that") && !before_noun {
                r.place(Phrase { head: w.to_string(), ..Phrase::default() })?;
            } else {
                r.phrase.count = Some(w.to_string());
                r.open = true;
            }
        } else if r.copula && is_adjective(plain_word) && !after.is_some_and(|a| noun(a).is_some()) {
            r.clause.quality = Some(plain_word.to_string());
        } else if is_adjective(plain_word) && before_noun {
            r.phrase.adjectives.push(plain_word.to_string());
            r.open = true;
        } else if let Some((meaning, past)) = verb(w).filter(|_| {
            r.clause.verb.is_none() && !r.copula && !r.open && (r.clause.subject.is_some() || noun(w).is_none())
        }) {
            r.clause.verb = Some(meaning);
            if past && r.clause.tense == "present" {
                r.clause.tense = "past";
            }
        } else if let Some((head, plural)) = noun(w) {
            r.close(head, plural)?;
        } else if is_adjective(plain_word) {
            return Err(if r.copula { "one quality at most".into() } else { format!("a noun is missing after {w}") });
        } else {
            let known = MEANINGS.len() + concepts().iter().filter(|c| !MEANINGS.contains(&c.word.as_str())).count();
            return Err(format!("no word for “{w}” here; the languages know {known} meanings"));
        }
    }
    if r.open {
        let p = &r.phrase;
        if matches!(p.count.as_deref(), Some("this" | "that")) || p.owner.is_some() {
            return Err("a noun is missing at the end".into());
        }
        let said = if p.adjectives.is_empty() { p.count.clone().unwrap_or_default() } else { p.adjectives.join(" ") };
        return Err(format!("a noun is missing after {said}"));
    }
    let asked = r.asked.take();
    if let Some(asked) = &asked {
        // "who sees the dog?" asks for the subject, "what did you see?" not
        let np = Phrase { head: asked.clone(), ..Phrase::default() };
        if r.clause.subject.is_none() {
            r.clause.subject = Some(np);
        } else if r.clause.object.is_none() {
            r.clause.object = Some(np);
        }
    }
    let c = r.clause;
    if r.copula && c.object.is_some() && c.quality.is_none() && asked.is_none() {
        return Err("after “is” I can read only a quality, as in “the stone is old”".into());
    }
    if c.subject.is_none() && c.object.is_none() && c.verb.is_none() && c.quality.is_none() && c.adverbs.is_empty() {
        return Err("I could not find a sentence there".into());
    }
    Ok(c)
}

/// A few things worth having ready: sayings for banners, doorposts and graves.
pub const SAYINGS: [&str; 15] = ["good day", "I see you", "come here", "where is my home?",
    "the old stone does not fall", "we will not die", "our father gave many fish", "the river is cold",
    "who knows the name of the mountain?", "the black dog sleeps", "two birds flew", "your mother will sing",
    "the king built a golden tower", "the old smith makes sharp swords", "seven ships will return"];

impl Grammar {
    pub fn sayings(&self, t: &Tongues) -> Vec<(&'static str, Result<Said, String>)> {
        SAYINGS
            .iter()
            .map(|&text| {
                let read = parse(&text.replace("the name of the mountain", "the mountain's name"));
                (text, read.map(|c| self.say(t, &c)))
            })
            .collect()
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Phrase { head, plural, adjectives, count, owner });
crate::snap_struct!(Clause { tense, negated, question, wh, adverbs, subject, object, verb, quality });
crate::snap_struct!(Said { text, words, gloss });
crate::snap_struct!(Item { word, gloss, sounds });
crate::snap_struct!(Grammar { words, wider, scheme, traits, adjective_last, markers, vowel, f });
crate::snap_struct!(Reading { clause, copula, asked, phrase, open });
