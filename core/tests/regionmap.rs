//! The region map: the same window and year give the same picture, a window of land shows land and sea with rims and coast, the
//! picture is in the ratio of A-series paper (landscape and portrait), and a window off the scale is refused.

use histsim_core::bundle::Bundle;
use histsim_core::engine::Engine;
use histsim_core::foundations::Library;
use histsim_core::regionmap::{draw, Window};
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use std::path::PathBuf;

fn folder() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..")
}

#[test]
fn a_window_is_drawn_the_same_every_time_in_the_paper_ratio() {
    let path = folder().join("scenarios").join("second.toml");
    let scenario = Scenario::load(path.to_str().unwrap(), folder().to_str().unwrap()).unwrap();
    let bundle = Bundle::open(&scenario.bundle).unwrap();
    let base = World::new(&bundle).unwrap();
    let data = std::fs::read_to_string(folder().join("core/data/foundations.json")).unwrap();
    let library = Library::new(serde_json::from_str(&data).unwrap()).unwrap();
    let engine = Engine::new(&scenario, &bundle, &base, &library).unwrap();
    // look for a window holding both land and sea: the first of a few that draws a coast
    let mut found = None;
    for (lat, lon) in [(30.0, 0.0), (45.0, 10.0), (10.0, 20.0), (-20.0, 130.0), (50.0, -100.0), (0.0, 110.0), (35.0, 135.0)] {
        let win = Window { lat, lon, width_km: 900.0, portrait: false, year: 100 };
        let svg = draw(&engine, None, &win).unwrap();
        if svg.contains("class=\"l-coast\"") && svg.contains("<path d=\"M") {
            found = Some((win, svg));
            break;
        }
    }
    let (win, svg) = found.expect("no coast in the sample windows");
    assert_eq!(svg, draw(&engine, None, &win).unwrap(), "the same window is drawn the same");
    let ratio = |svg: &str| {
        let view = svg.split("viewBox=\"").nth(1).unwrap().split('"').next().unwrap();
        let v: Vec<f64> = view.split(' ').map(|x| x.parse().unwrap()).collect();
        v[2] / v[3]
    };
    assert!((ratio(&svg) - 2f64.sqrt()).abs() < 0.01, "landscape ratio");
    let tall = draw(&engine, None, &Window { portrait: true, ..win }).unwrap();
    assert!((ratio(&tall) - 1.0 / 2f64.sqrt()).abs() < 0.01, "portrait ratio");
    assert!(draw(&engine, None, &Window { width_km: 5.0, ..win }).is_err(), "too small a window");
    assert!(draw(&engine, None, &Window { width_km: 20000.0, ..win }).is_err(), "too large a window");
}
