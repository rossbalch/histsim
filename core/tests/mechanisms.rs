//! The `[mechanisms]` section: what a realism setting turns on, what a file that says nothing gets, and that the new-world
//! preset and the wizard's schema agree with the scenario reader.

use histsim_core::scenario::{Realism, Scenario};
use serde_json::{json, Value};
use std::path::PathBuf;

fn folder() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..")
}

fn read(mechanisms: Option<Value>) -> Result<Scenario, String> {
    let presets: Value = serde_json::from_str(include_str!("../data/presets.json")).unwrap();
    let mut data = presets["new_world"].clone();
    data["world"]["bundle"] = json!("bundle");
    match mechanisms {
        Some(m) => data["mechanisms"] = m,
        None => {
            data.as_object_mut().unwrap().remove("mechanisms");
        }
    }
    let table = toml::Table::try_from(&data).map_err(|e| e.to_string())?;
    let base = folder();
    Scenario::from_table(&table, &base.join("scenario.toml"), &base)
}

#[test]
fn a_file_that_says_nothing_has_everything_off() {
    let m = read(None).unwrap().mechanisms;
    assert_eq!(m.realism, Realism::Realistic);
    assert!(!m.early_delving && !m.delve_food && !m.confederacies && !m.claims);
}

#[test]
fn the_new_world_preset_is_enhanced() {
    let m = read(Some(json!({"realism": "enhanced"}))).unwrap().mechanisms;
    assert_eq!(m.realism, Realism::Enhanced);
    assert!(m.early_delving && m.confederacies && m.claims && !m.delve_food);
}

#[test]
fn fantastical_adds_food_and_a_switch_overrides_the_mode() {
    let m = read(Some(json!({"realism": "fantastical"}))).unwrap().mechanisms;
    assert!(m.delve_food && m.early_delving);
    let m = read(Some(json!({"realism": "enhanced", "claims": false, "delve_food": true}))).unwrap().mechanisms;
    assert!(!m.claims && m.delve_food && m.confederacies);
}

#[test]
fn a_bad_realism_or_key_is_refused() {
    assert!(read(Some(json!({"realism": "mythic"}))).is_err());
    assert!(read(Some(json!({"realism": "enhanced", "nonsense": true}))).is_err());
}

#[test]
fn the_wizard_schema_lists_what_the_reader_takes() {
    let schema: Value = serde_json::from_str(include_str!("../data/schema.json")).unwrap();
    let section = schema["sections"].as_array().unwrap().iter().find(|s| s["id"] == "mechanisms").unwrap();
    let keys: Vec<&str> = section["fields"].as_array().unwrap().iter().map(|f| f["key"].as_str().unwrap()).collect();
    assert_eq!(keys, ["realism", "early_delving", "delve_food", "confederacies", "claims"]);
    let choices: Vec<&str> =
        section["fields"][0]["choices"].as_array().unwrap().iter().map(|c| c.as_str().unwrap()).collect();
    for c in choices {
        assert!(read(Some(json!({"realism": c}))).is_ok());
    }
}
