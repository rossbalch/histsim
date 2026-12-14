//! A great city's plan stays a manageable drawing, says its scale, and is drawn the same way every time.

use serde_json::json;

fn spec(pop: i64, peak: i64, tradition: &str, metres: f64) -> serde_json::Value {
    json!({"name": "Testtown", "seed": 5, "population": pop, "peak": peak, "temp": 12.0, "rain": 800.0, "relief": "plain",
        "wooded": 0.3, "wetland": false, "coast": null, "river": true, "capital": false, "walls": true, "tradition": tradition,
        "accent": "#8f3b2f", "words": [], "hills": 0.1, "metres_per_unit": metres})
}

#[test]
fn a_great_city_is_drawn_small_and_the_same_every_time() {
    let svg = histsim_core::townplan::draw(&spec(50000, 50000, "lanes", 1.0));
    assert_eq!(svg, histsim_core::townplan::draw(&spec(50000, 50000, "lanes", 1.0)));
    assert!(svg.len() < 12_000_000, "a city of 50,000 drew {} bytes", svg.len());
    assert!(svg.contains("500 m"), "the scale bar of a city at a metre to the unit");
}

#[test]
fn a_city_beyond_the_canvas_has_a_wider_scale() {
    let svg = histsim_core::townplan::draw(&spec(50000, 50000, "lanes", 2.0));
    assert!(svg.contains("1 km"), "the scale bar of a city at two metres to the unit");
}

#[test]
fn the_view_is_in_the_ratio_of_iso_paper() {
    let svg = histsim_core::townplan::draw(&spec(3000, 3000, "grid", 1.0));
    let view = svg.split("viewBox=\"").nth(1).unwrap().split('"').next().unwrap();
    let v: Vec<f64> = view.split(' ').map(|x| x.parse().unwrap()).collect();
    assert!((v[2] / v[3] - 2f64.sqrt()).abs() < 0.02, "{view}");
}
