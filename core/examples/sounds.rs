//! The sound layer run over a lexicon sent by legacy/core-tests/sounds.py on standard input; prints what each step made.

use std::collections::BTreeMap;
use std::io::Read;

use histsim_core::rng::Stream;
use histsim_core::sounds::{self, MAX_WORD, NS};
use serde_json::{json, Value};

type Done = Result<(), Box<dyn std::error::Error>>;

/// Words cross as one character a byte.
fn bytes(v: &Value) -> Vec<u8> {
    v.as_str().unwrap_or("").chars().map(|c| c as u32 as u8).collect()
}

fn text(word: &[u8]) -> String {
    word.iter().map(|&b| b as char).collect()
}

fn run() -> Done {
    let mut given = String::new();
    std::io::stdin().read_to_string(&mut given)?;
    let given: Value = serde_json::from_str(&given)?;
    let whole = |v: &Value| v.as_u64().unwrap_or(0) as usize;
    let palette: Vec<usize> = given["palette"].as_array().into_iter().flatten().map(whole).collect();
    let mut lex = bytes(&given["lex"]);
    let target = given["target"].as_f64().unwrap_or(0.0);
    let drift: Option<BTreeMap<String, f64>> = given["drift"]
        .as_object()
        .map(|m| m.iter().map(|(k, v)| (k.clone(), v.as_f64().unwrap_or(1.0))).collect());
    let lean = |name: &str| drift.as_ref().and_then(|m| m.get(name).copied());
    let lean: Option<&dyn Fn(&str) -> Option<f64>> = if drift.is_some() { Some(&lean) } else { None };
    let mut rng = Stream::new(given["case"].as_i64().unwrap_or(0), "sounds", 0, 0);
    let mut steps = Vec::new();
    for step in 0..whole(&given["steps"]) {
        let mut entry = serde_json::Map::new();
        if let Some(rule) = sounds::propose(&mut rng, &palette, &lex, target, lean) {
            lex = rule.apply(&lex, MAX_WORD, None);
            entry.insert("t".into(), json!(rule.template));
            entry.insert("rule".into(), json!(rule.describe()));
            entry.insert("lex".into(), json!(text(&lex)));
        }
        let word = sounds::coin(&mut rng, &lex, 0.5, 0.4, 1 + step % 3, MAX_WORD);
        let far: Vec<u8> = {
            let n = 2 + rng.below(11);
            (0..n).map(|_| sounds::code(rng.below(NS as u64) as usize)).collect()
        };
        let heard = sounds::adapt(&far, &sounds::lexicon_sounds(&lex));
        let mended = sounds::repair(&far, sounds::commonest_vowel(&lex), MAX_WORD, None);
        entry.insert("coin".into(), json!(text(&word)));
        entry.insert("spelt".into(), json!(sounds::spell(&word)));
        entry.insert("heard".into(), json!(text(&heard)));
        entry.insert("mended".into(), json!(mended.map(|w| text(&w))));
        entry.insert("far".into(), json!(sounds::spell(&far)));
        entry.insert("ok".into(), json!([sounds::ok(&far, MAX_WORD, None), sounds::ok(&heard, MAX_WORD, None)]));
        steps.push(Value::Object(entry));
    }
    println!("{}", Value::Array(steps));
    Ok(())
}

fn main() {
    if let Err(message) = run() {
        eprintln!("{message}");
        std::process::exit(1);
    }
}
