//! How long the chronicle takes on a long history: book_time <scenario.toml> <histsim folder> <years> [until...]
use histsim_core::bundle::Bundle;
use histsim_core::engine::Engine;
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use std::time::Instant;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let scenario = Scenario::load(&a[1], &a[2]).unwrap();
    let bundle = Bundle::open(&scenario.bundle).unwrap();
    let base = World::new(&bundle).unwrap();
    let data = std::fs::read_to_string(std::path::Path::new(&a[2]).join("core/data/foundations.json")).unwrap();
    let library = histsim_core::foundations::Library::new(serde_json::from_str(&data).unwrap()).unwrap();
    let mut e = Engine::new(&scenario, &bundle, &base, &library).unwrap();
    let t = Instant::now();
    for _ in 0..a[3].parse::<i64>().unwrap() {
        e.step();
    }
    eprintln!("ran in {:.0}s; {} annals", t.elapsed().as_secs_f64(), e.book().log.len());
    for until in &a[4..] {
        let until: i64 = until.parse().unwrap();
        let t = Instant::now();
        let v = histsim_core::views::chronicle(&e, Some(until), None, 1000).unwrap();
        let text = serde_json::to_string(&v).unwrap();
        eprintln!("until {until}: {:.2}s, {} lines, {} bytes, hash {:x}", t.elapsed().as_secs_f64(), v.as_array().unwrap().len(), text.len(),
                  text.bytes().fold(0u64, |h, b| h.wrapping_mul(1099511628211) ^ u64::from(b)));
    }
}
