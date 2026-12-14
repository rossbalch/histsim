//! Founding a language and making names with it, for legacy/core-tests/wordcraft.py (told on standard input).

use std::io::Read;

use histsim_core::foundations::{Foundation, Library};
use histsim_core::rng::Stream;
use histsim_core::wordcraft::{self, Kit};
use histsim_core::words::{FEATURE_NOUNS, MEANINGS, PERSON_PARTS};
use serde_json::{json, Value};

type Done = Result<(), Box<dyn std::error::Error>>;

fn text(word: &[u8]) -> String {
    word.iter().map(|&b| b as char).collect()
}

fn run() -> Done {
    let mut given = String::new();
    std::io::stdin().read_to_string(&mut given)?;
    let given: Value = serde_json::from_str(&given)?;
    let library = Library::new(serde_json::from_str(&std::fs::read_to_string(given["data"].as_str().ok_or("data")?)?)?)?;
    let list = |v: &Value| -> Vec<usize> {
        v.as_array().into_iter().flatten().filter_map(Value::as_u64).map(|n| n as usize).collect()
    };
    let (palette, other) = (list(&given["palette"]), list(&given["other"]));
    let found = given["found"].as_str().and_then(|n| Foundation::new(&library, n));
    let f = found.is_some().then_some(0);
    let kit = Kit { library: &library, foundations: found.into_iter().collect() };
    let g = &mut Stream::new(given["case"].as_i64().unwrap_or(0), "wordcraft", 0, 0);
    let proto = if f.is_some() { kit.proto_found(g, 0) } else { wordcraft::proto(g, &palette) };
    let lex = &proto.lex;
    let words = wordcraft::words_of(lex);
    let any = |g: &mut Stream, n: usize| g.below(n as u64) as usize;
    let (mut places, mut people) = (Vec::new(), Vec::new());
    for i in 0..150 {
        let marks = g.below(1 << FEATURE_NOUNS.len()) as u32;
        let (form, meaning) = kit.coin_place(g, &words, marks, f, proto.head_first, lex, i % 3 > 0);
        let fitted = kit.fit_name(&form, f, lex);
        places.push(json!([text(&form), meaning, text(&fitted), kit.spell_name(&fitted, f)]));
        let a = PERSON_PARTS[any(g, PERSON_PARTS.len())];
        let b = PERSON_PARTS[any(g, PERSON_PARTS.len())];
        let (roll, u) = (g.random(), g.random());
        let (form, gloss) = kit.person_form(&words, f, a, b, roll, u, lex);
        people.push(json!([text(&form), gloss, kit.spell_name(&form, f)]));
    }
    let named: Vec<String> = MEANINGS.iter().map(|m| kit.name_word(lex, f, m)).collect();
    let pairs: Vec<(&str, &str)> =
        (0..100).map(|_| (MEANINGS[any(g, MEANINGS.len())], MEANINGS[any(g, MEANINGS.len())])).collect();
    let compounds: Vec<String> =
        pairs.iter().map(|(a, b)| kit.name_compound(lex, f, proto.head_first, a, b)).collect();
    let apart: Vec<u32> = (0..200)
        .map(|_| {
            let a = any(g, words.len());
            let b = any(g, words.len());
            wordcraft::edit_distance(&words[a], &words[b])
        })
        .collect();
    let out = json!({
        "lex": text(lex), "traits": [proto.coda, proto.cluster, proto.head_first, proto.length],
        "adapted": text(&wordcraft::adapt_lexicon(lex, &other)),
        "places": places, "people": people, "named": named, "compounds": compounds, "apart": apart,
    });
    println!("{out}");
    Ok(())
}

fn main() {
    if let Err(message) = run() {
        eprintln!("{message}");
        std::process::exit(1);
    }
}
