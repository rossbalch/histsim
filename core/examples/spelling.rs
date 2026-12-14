//! Words from standard input (legacy/core-tests/spelling.py) written in every fashion asked for.

use std::io::Read;

use histsim_core::spelling::spell;
use serde_json::{json, Value};

type Done = Result<(), Box<dyn std::error::Error>>;

fn run() -> Done {
    let mut given = String::new();
    std::io::stdin().read_to_string(&mut given)?;
    let given: Value = serde_json::from_str(&given)?;
    let list = |v: &Value| v.as_array().cloned().unwrap_or_default();
    let schemes = list(&given["schemes"]);
    let out: Vec<Value> = list(&given["words"])
        .iter()
        .map(|w| {
            let word: Vec<u8> = w.as_str().unwrap_or("").chars().map(|c| c as u32 as u8).collect();
            let all: Vec<Value> = schemes
                .iter()
                .map(|s| json!([spell(&word, s.as_str(), false), spell(&word, s.as_str(), true)]))
                .collect();
            Value::Array(all)
        })
        .collect();
    println!("{}", Value::Array(out));
    Ok(())
}

fn main() {
    if let Err(message) = run() {
        eprintln!("{message}");
        std::process::exit(1);
    }
}
