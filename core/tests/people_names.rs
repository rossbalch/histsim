//! Made-up peoples (`unique = true`) take their names from their own languages when the history begins, so the
//! chronicle, the annals and the viewer never show the wizard's placeholder ("Unique people 2").

use histsim_core::bundle::Bundle;
use histsim_core::engine::Engine;
use histsim_core::foundations::Library;
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use std::path::PathBuf;

fn folder() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..")
}

/// A world's own scenario with the two made-up peoples added, run for `years`: the names the peoples go by in the
/// chronicle's book at the end.
fn run(world: &str, seed: i64, years: i64) -> Vec<String> {
    let text = std::fs::read_to_string(folder().join("scenarios").join(format!("{world}.toml"))).unwrap();
    let mut table: toml::Table = text.parse().unwrap();
    table["time"].as_table_mut().unwrap().insert("seed".into(), toml::Value::Integer(seed));
    let extra: toml::Table = include_str!("unique_peoples.toml").parse().unwrap();
    let mut species = table.get("species").and_then(|s| s.as_array().cloned()).unwrap_or_default();
    species.extend(extra["species"].as_array().unwrap().iter().cloned());
    table.insert("species".into(), toml::Value::Array(species));
    let path = folder().join("scenarios").join(format!("{world}.toml"));
    let scenario = Scenario::from_table(&table, &path, &folder()).unwrap();
    let bundle = Bundle::open(&scenario.bundle).unwrap();
    let base = World::new(&bundle).unwrap();
    let data = std::fs::read_to_string(folder().join("core/data/foundations.json")).unwrap();
    let library = Library::new(serde_json::from_str(&data).unwrap()).unwrap();
    let mut engine = Engine::new(&scenario, &bundle, &base, &library).unwrap();
    let start: Vec<String> = engine.scenario.species.iter().map(|s| s.name.clone()).collect();
    for _ in 0..years {
        engine.step();
    }
    let book = engine.book();
    assert_eq!(book.species, start, "a people keeps its name through the history");
    let told = serde_json::to_string(&book.log).unwrap();
    assert!(!told.contains("Unique people"), "the annals name a people by its placeholder");
    let chronicle: String = histsim_core::chronicle::Teller::new(&book).chronicle(None, None, None, 0)
        .into_iter().map(|(_, _, _, text)| text).collect::<Vec<_>>().join("\n");
    assert!(!chronicle.contains("Unique people"), "the chronicle names a people by its placeholder");
    eprintln!("{world} seed {seed}, {years} years: {:?}; {} annals, {} chronicle lines", book.species, book.log.len(),
              chronicle.lines().count());
    book.species.clone()
}

fn check(names: &[String]) {
    for (k, name) in names.iter().enumerate() {
        assert!(!name.starts_with("Unique people"), "people {k} still has the placeholder {name:?}");
        assert!(name.chars().count() >= 3, "people {k} has no real name: {name:?}");
        assert_eq!(names.iter().filter(|n| *n == name).count(), 1, "{name:?} names two peoples");
    }
}

#[test]
fn made_up_peoples_are_named_in_their_own_language() {
    for (world, seed) in [("second", 1), ("third", 7)] {
        let years = std::env::var("HISTSIM_NAMES_YEARS").ok().and_then(|y| y.parse().ok()).unwrap_or(120);
        check(&run(world, seed, years));
    }
}
