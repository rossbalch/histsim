//! Tell a captured history's annals (legacy/core-tests/chronicle.py compares this with Python's teller).
use histsim_core::chronicle::{Book, Teller};
use serde_json::{json, Value};

fn list(v: &Value) -> Vec<Value> {
    v.as_array().cloned().unwrap_or_default()
}

fn main() {
    let file = std::env::args().nth(3).expect("captured file");
    let given: Value = serde_json::from_str(&std::fs::read_to_string(file).expect("read")).expect("json");
    let mut book = Book {
        seed: given["seed"].as_i64().unwrap_or(0),
        log: list(&given["log"]),
        realms: list(&given["realms"]),
        rulers: list(&given["rulers"]),
        faiths: list(&given["faiths"]),
        lifespan: list(&given["lifespan"]).iter().filter_map(Value::as_f64).collect(),
        town_names: list(&given["town_names"]).iter().map(|x| x.as_str().unwrap_or("").to_string()).collect(),
        town_named: list(&given["town_named"]).iter().filter_map(Value::as_i64).collect(),
        events: list(&given["events"]),
        species: list(&given["species"]).iter().map(|x| x.as_str().unwrap_or("").to_string()).collect(),
        ..Book::default()
    };
    book.index();
    let teller = Teller::new(&book);
    let said: Vec<Value> = book.log.iter().map(|a| json!(teller.sentence(a))).collect();
    let tuple = |v: Vec<(usize, i64, String, String)>| -> Vec<Value> {
        v.into_iter().map(|(i, y, k, t)| json!([i, y, k, t])).collect()
    };
    let world = tuple(teller.chronicle(None, None, None, 0));
    let realms: Vec<Value> = (0..book.realms.len()).map(|r| json!(tuple(teller.chronicle(None, None, Some(r), 0)))).collect();
    let stories: Vec<Value> = (0..book.town_names.len()).map(|i| json!(tuple(teller.story(i)))).collect();
    println!("{}", json!({"said": said, "world": world, "realms": realms, "stories": stories}));
}
