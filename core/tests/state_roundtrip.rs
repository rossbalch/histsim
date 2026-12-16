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
    check_with(scenario, save_at, run_to, seed, false)
}

/// (set before the engine is made: the added parts of the simulation, `[mechanisms]`)
fn check_realism(scenario: &str, save_at: i64, run_to: i64, seed: Option<i64>, realism: histsim_core::scenario::Realism) {
    use histsim_core::scenario::Mechanisms;
    let on = realism != histsim_core::scenario::Realism::Realistic;
    let m = Mechanisms { realism, early_delving: on, delve_food: realism == histsim_core::scenario::Realism::Fantastical,
                         confederacies: on, claims: on };
    check_inner(scenario, save_at, run_to, seed, false, Some(m))
}

/// `orders`: events ordered for years after the save before it is made, and more after it is loaded (as a player does).
fn check_with(scenario: &str, save_at: i64, run_to: i64, seed: Option<i64>, orders: bool) {
    check_inner(scenario, save_at, run_to, seed, orders, None)
}

fn check_inner(scenario: &str, save_at: i64, run_to: i64, seed: Option<i64>, orders: bool,
               mechanisms: Option<histsim_core::scenario::Mechanisms>) {
    let path = folder().join("scenarios").join(scenario);
    let mut sc = Scenario::load(path.to_str().unwrap(), folder().to_str().unwrap()).unwrap();
    if let Some(s) = seed {
        sc.time.seed = s;
    }
    if let Some(m) = mechanisms {
        sc.mechanisms = m;
    }
    let bundle = Bundle::open(&sc.bundle).unwrap();
    let base = World::new(&bundle).unwrap();
    let data = std::fs::read_to_string(folder().join("core/data/foundations.json")).unwrap();
    let library = Library::new(serde_json::from_str(&data).unwrap()).unwrap();

    let mut straight = Engine::new(&sc, &bundle, &base, &library).unwrap();
    while straight.year < save_at {
        straight.step();
    }
    if orders {
        straight.command(save_at + 5, &serde_json::json!({"type": "drought", "row": 10, "size": 3})).unwrap();
        straight.command(save_at + 30, &serde_json::json!({"type": "eruption", "lat": 10.0, "lon": 20.0, "size": 2})).unwrap();
    }
    let bytes = straight.state_save();

    let mut loaded = Engine::new(&sc, &bundle, &base, &library).unwrap();
    loaded.state_load(&bytes).unwrap();
    loaded.orders = straight.orders.clone();      // (the orders come from the save's recipe, not from the state)
    let (a, b) = (straight.state_all(), loaded.state_all());
    assert!(a == b, "{scenario}: right after loading at year {save_at}: {}", first_difference(&a, &b));
    assert_eq!(loaded.state_save(), bytes, "{scenario}: saving what was loaded gives the same bytes");

    if orders {
        for e in [&mut straight, &mut loaded] {
            e.command(save_at + 60, &serde_json::json!({"type": "plague", "row": 5, "size": 2})).unwrap();
        }
    }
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

/// (the land changes every 50 years in these: the land's own tables are written, and the world is made again on loading)
#[test]
fn fourth_world_with_land_change() {
    check("fourth.toml", 260, 400, Some(3));
}

#[test]
fn fifth_world_with_land_change() {
    check("fifth.toml", 210, 330, Some(11));
}

#[test]
fn boreal_world_with_land_change() {
    check("boreal.toml", 175, 300, None);
}

#[test]
fn hothouse_world_with_land_change() {
    check("hothouse.toml", 330, 420, Some(5));
}

#[test]
fn orders_given_before_and_after_the_save() {
    check_with("fourth.toml", 150, 300, Some(9), true);
}

/// the added parts: confederacies of herders (a realm kind), hubs, halls with food: all in the saved state
#[test]
fn enhanced_and_fantastical_worlds() {
    check_realism("poc.toml", 500, 650, Some(2), histsim_core::scenario::Realism::Enhanced);
    check_realism("wet.toml", 500, 650, Some(1), histsim_core::scenario::Realism::Fantastical);
}
