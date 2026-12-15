//! Opening a save plays the history again from its first year. While it does, the engine thread answers at once ("still
//! loading", 503) instead of making questions wait, Stop ends the replay quickly, and the replay's frames are shown only when
//! it has reached the saved year.

use histsim_core::runner::Runner;
use histsim_core::scenario::Scenario;
use serde_json::{json, Value};
use std::path::PathBuf;
use std::time::{Duration, Instant};

fn folder() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..")
}

fn runner() -> Runner {
    let path = folder().join("scenarios").join("second.toml");
    let scenario = Scenario::load(path.to_str().unwrap(), folder().to_str().unwrap()).unwrap();
    Runner::new(scenario, folder())
}

fn wait(r: &Runner, what: &str, done: impl Fn(&Value) -> bool) -> Value {
    let end = Instant::now() + Duration::from_secs(300);
    loop {
        let s = r.status();
        if done(&s) {
            return s;
        }
        assert!(Instant::now() < end, "timed out waiting for {what}: {s}");
        std::thread::sleep(Duration::from_millis(20));
    }
}

fn a_save(years: i64) -> Value {
    let r = runner();
    r.control(&json!({"action": "step", "years": years})).unwrap();
    wait(&r, "the first history", |s| s["year"].as_i64() == Some(years) && s["playing"] == false && s["starting"] == false);
    let save = r.save().unwrap();
    r.close();
    save
}

#[test]
fn a_save_being_opened_answers_still_loading_and_then_lands_on_its_year() {
    let save = a_save(400);
    let r = runner();
    r.resume(&save).unwrap();
    wait(&r, "the replay to start", |s| s["starting"] == true);
    let t = Instant::now();
    let asked = r.save();
    let took = t.elapsed();
    let err = asked.expect_err("a save asked during the replay is not made");
    assert_eq!(err.status, 503, "{}", err.message);
    assert_eq!(err.info.as_ref().unwrap()["to"], 400);
    assert!(took < Duration::from_secs(2), "the answer came after {took:?}");
    assert_eq!(r.frame_at(None).err().map(|e| e.status), Some(503), "no frame is shown while loading");
    let s = r.status();
    assert_eq!(s["loading"]["to"], 400);
    assert!(s["frames"].as_array().unwrap().is_empty(), "the replay's frames are not shown while it plays: {}", s["frames"]);
    let s = wait(&r, "the save to be open", |s| s["starting"] == false);
    assert_eq!(s["year"], 400);
    assert!(s["loading"].is_null());
    assert!(s["error"].is_null(), "the replay reached the saved digest: {}", s["error"]);
    assert_eq!(s["frames"].as_array().unwrap().last().and_then(Value::as_i64), Some(400));
    assert_eq!(r.frame_at(None).unwrap().year, 400);
    // once open it is saved again as it was
    assert_eq!(r.save().unwrap()["digest"], save["digest"]);
    r.close();
}

#[test]
fn stop_during_a_replay_ends_it_quickly() {
    let save = a_save(400);
    let r = runner();
    r.resume(&save).unwrap();
    wait(&r, "the replay to start", |s| s["starting"] == true && s["year"].as_i64().unwrap_or(0) > 0);
    let t = Instant::now();
    r.close();
    assert!(t.elapsed() < Duration::from_secs(3), "closing took {:?}", t.elapsed());
}

fn a_save_with_state(years: i64) -> (Value, Vec<u8>) {
    let r = runner();
    r.control(&json!({"action": "step", "years": years})).unwrap();
    wait(&r, "the first history", |s| s["year"].as_i64() == Some(years) && s["playing"] == false && s["starting"] == false);
    let out = r.save_with_state().unwrap();
    r.close();
    out
}

#[test]
fn a_save_with_its_state_opens_at_once_and_plays_on_the_same() {
    let (save, state) = a_save_with_state(400);
    assert_eq!(save["format"], 2);
    assert!(save["past"].as_array().is_some_and(|p| p.len() > 4), "past in the save: {}", save["past"]);
    let r = runner();
    let t = Instant::now();
    r.resume_with(&save, Some(state.clone())).unwrap();
    let s = wait(&r, "the save to be open", |s| s["starting"] == false && s["loading"].is_null());
    assert_eq!(s["year"], 400);
    assert!(s["error"].is_null(), "no fallback: {}", s["error"]);
    println!("opened from its state in {:?}", t.elapsed());
    // the charts reach back to the first year, though only the first and last frames are there to look at
    let years = |s: &serde_json::Value| s["series"].as_array().unwrap().iter().map(|r| r["year"].as_i64().unwrap()).collect::<Vec<_>>();
    let ys = years(&s);
    assert!(ys.len() > 4 && ys[0] == 0 && *ys.last().unwrap() == 400 && ys.windows(2).all(|w| w[0] < w[1]), "{ys:?}");
    assert_eq!(s["frames"].as_array().unwrap().len(), 2);
    assert_eq!(r.save().unwrap()["digest"], save["digest"]);
    // it plays on as a history played straight through does: 100 more years, same digest as the straight one
    r.control(&json!({"action": "step", "years": 100})).unwrap();
    wait(&r, "100 more years", |s| s["year"] == 500 && s["playing"] == false);
    let loaded = r.save().unwrap()["digest"].clone();
    let ys = years(&r.status());
    assert!(ys[0] == 0 && *ys.last().unwrap() == 500 && ys.windows(2).all(|w| w[0] < w[1]), "{ys:?}");
    r.close();
    let straight = runner();
    straight.control(&json!({"action": "step", "years": 500})).unwrap();
    wait(&straight, "500 years", |s| s["year"] == 500 && s["playing"] == false);
    assert_eq!(straight.save().unwrap()["digest"], loaded);
    straight.close();
}

#[test]
fn a_damaged_state_falls_back_to_playing_the_history_again() {
    let (save, mut state) = a_save_with_state(200);
    let n = state.len();
    state[n / 2] ^= 0xff;
    let r = runner();
    r.resume_with(&save, Some(state)).unwrap();
    let s = wait(&r, "the save to be open", |s| s["starting"] == false && s["loading"].is_null());
    assert_eq!(s["year"], 200);
    assert!(s["error"].as_str().is_some_and(|e| e.contains("playing the history again")), "{}", s["error"]);
    assert_eq!(r.save().unwrap()["digest"], save["digest"], "played again to the same history");
    r.close();
}
