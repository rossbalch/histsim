//! A history saved as state and loaded again is the same history: loaded at year N and run to year M, it is byte for byte
//! the state of one played straight from year 0 to M (docs/snapshot-plan.md, the determinism rule).

use histsim_core::bundle::Bundle;
use histsim_core::engine::Engine;
use histsim_core::foundations::Library;
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use std::path::PathBuf;

fn folder() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..")
}

fn first_difference(a: &[u8], b: &[u8]) -> String {
    let at = a.iter().zip(b).position(|(x, y)| x != y).unwrap_or(a.len().min(b.len()));
    format!("{} and {} bytes, first different at {at}", a.len(), b.len())
}

fn check(scenario: &str, save_at: i64, run_to: i64, seed: Option<i64>) {
    let path = folder().join("scenarios").join(scenario);
    let mut sc = Scenario::load(path.to_str().unwrap(), folder().to_str().unwrap()).unwrap();
    if let Some(s) = seed {
        sc.time.seed = s;
    }
    let bundle = Bundle::open(&sc.bundle).unwrap();
    let base = World::new(&bundle).unwrap();
    let data = std::fs::read_to_string(folder().join("core/data/foundations.json")).unwrap();
    let library = Library::new(serde_json::from_str(&data).unwrap()).unwrap();

    let mut straight = Engine::new(&sc, &bundle, &base, &library).unwrap();
    while straight.year < save_at {
        straight.step();
    }
    let bytes = straight.state_save();

    let mut loaded = Engine::new(&sc, &bundle, &base, &library).unwrap();
    loaded.state_load(&bytes).unwrap();
    let (a, b) = (straight.state_all(), loaded.state_all());
    assert!(a == b, "{scenario}: right after loading at year {save_at}: {}", first_difference(&a, &b));
    assert_eq!(loaded.state_save(), bytes, "{scenario}: saving what was loaded gives the same bytes");

    while straight.year < run_to {
        straight.step();
        loaded.step();
    }
    let (a, b) = (straight.state_all(), loaded.state_all());
    assert!(a == b, "{scenario}: after running on from year {save_at} to {run_to}: {}", first_difference(&a, &b));
}

#[test]
fn second_world() {
    check("second.toml", 120, 220, None);
}

#[test]
fn third_world() {
    check("third.toml", 150, 250, Some(7));
}
