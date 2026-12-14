//! One language foundation put through its paces for legacy/core-tests/foundations.py (told on standard input).

use std::io::Read;

use histsim_core::foundations::{Foundation, Library};
use histsim_core::rng::Stream;
use histsim_core::sounds::{self, MAX_WORD};
use serde_json::{json, Value};

type Done = Result<(), Box<dyn std::error::Error>>;

fn text(word: &[u8]) -> String {
    word.iter().map(|&b| b as char).collect()
}

fn run() -> Done {
    let mut given = String::new();
    std::io::stdin().read_to_string(&mut given)?;
    let given: Value = serde_json::from_str(&given)?;
    let path = given["data"].as_str().ok_or("no data")?;
    let library = Library::new(serde_json::from_str(&std::fs::read_to_string(path)?)?)?;
    let fd = Foundation::new(&library, given["name"].as_str().unwrap_or("")).ok_or("no such foundation")?;
    let count = given["count"].as_u64().unwrap_or(0);
    let mut rng = Stream::new(count as i64, "foundations", 0, given["number"].as_i64().unwrap_or(0));
    let mut drawn = Vec::new();
    for i in 0..count {
        let lo = 2 + rng.below(3) as usize;
        let hi = lo + 1 + rng.below(5) as usize;
        let pos = if i % 5 != 0 { ["N", "V", "A", "F"][i as usize % 4] } else { "all" };
        drawn.push(fd.draw(&library, &mut rng, pos, lo, hi));
    }
    let (mut mended, mut bad) = (Vec::new(), Vec::new());
    for _ in 0..count {
        let n = 2 + rng.below(9);
        let far: Vec<u8> =
            (0..n).map(|_| sounds::code(fd.palette[rng.below(fd.palette.len() as u64) as usize])).collect();
        let heard = sounds::adapt(&far, &fd.palette);
        let guard = |w: &[u8]| fd.bad(&library, w, false);
        mended.push(sounds::repair(&heard, fd.epenthetic, MAX_WORD, Some(&guard)).map(|w| text(&w)));
        let span = |m: Option<(usize, usize)>| m.map(|(s, e)| json!([s, e]));
        bad.push(json!([span(fd.bad(&library, &far, false)), span(fd.bad(&library, &far, true)),
                        fd.is_real(&library, &far)]));
    }
    let words: Vec<&Vec<u8>> = drawn.iter().flatten().collect();
    let mut lex = vec![sounds::SEP];
    lex.extend(words.iter().map(|w| w.as_slice()).collect::<Vec<_>>().join(&sounds::SEP));
    lex.push(sounds::SEP);
    let score: Vec<f64> = words.iter().take(100).map(|w| fd.score(w)).collect();
    let out = json!({
        "drawn": drawn.iter().map(|w| w.as_ref().map(|w| text(w))).collect::<Vec<_>>(),
        "mended": mended, "bad": bad, "score": score,
        "lex": [fd.lex_score(&library, &lex), fd.typical(&library)],
        "endings": fd.endings.iter().map(|e| text(e)).collect::<Vec<_>>(),
        "weights": fd.ending_weights,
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
