//! Draw one town plan: plan <population> <peak> <out.svg> [seed] [tradition] [metres to a unit]
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (pop, peak): (i64, i64) = (a[1].parse().unwrap(), a[2].parse().unwrap());
    let seed: i64 = a.get(4).map_or(12345, |s| s.parse().unwrap());
    let mut spec = serde_json::json!({"name": "Testtown", "seed": seed, "population": pop, "peak": peak, "temp": 12.0, "rain": 800.0,
        "relief": "plain", "wooded": 0.3, "wetland": false, "coast": null, "river": true, "capital": false, "walls": true,
        "tradition": a.get(5).map_or("lanes", |s| s.as_str()), "accent": "#8f3b2f", "words": [], "hills": 0.1, "metres_per_unit": a.get(6).map_or(1.0, |s| s.parse::<f64>().unwrap())});
    // PLAN_TOWN='{"known":[...],"faiths":[...]}' gives the town a history: what it knew, what it believed
    if let Ok(t) = std::env::var("PLAN_TOWN") {
        spec["town"] = serde_json::from_str(&t).unwrap();
        spec["works"] = serde_json::json!({"tavern": "Drinkhome", "smithy": "Firehit"});
    }
    // PLAN_SPEC=file.json draws that spec as it is (a town's spec as the engine builds it), the numbers above being ignored
    if let Ok(f) = std::env::var("PLAN_SPEC") {
        spec = serde_json::from_str(&std::fs::read_to_string(f).unwrap()).unwrap();
    }
    let t = std::time::Instant::now();
    let svg = histsim_core::townplan::draw(&spec);
    std::fs::write(&a[3], &svg).unwrap();
    eprintln!("{pop}/{peak}: {} bytes in {:.1}s", svg.len(), t.elapsed().as_secs_f64());
}
