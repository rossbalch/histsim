//! A region map of a window: region_map_pic <scenario.toml> <histsim folder> <lat> <lon> <width km> <out.svg> [portrait]
use histsim_core::bundle::Bundle;
use histsim_core::engine::Engine;
use histsim_core::regionmap::{draw, Window};
use histsim_core::scenario::Scenario;
use histsim_core::world::World;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let scenario = Scenario::load(&a[1], &a[2]).unwrap();
    let bundle = Bundle::open(&scenario.bundle).unwrap();
    let base = World::new(&bundle).unwrap();
    let data = std::fs::read_to_string(std::path::Path::new(&a[2]).join("core/data/foundations.json")).unwrap();
    let library = histsim_core::foundations::Library::new(serde_json::from_str(&data).unwrap()).unwrap();
    let e = Engine::new(&scenario, &bundle, &base, &library).unwrap();
    if a[3] == "ascii" {
        let (h, w) = (bundle.shape("raster_water")[0], bundle.shape("raster_water")[1]);
        let water = bundle.u8s("raster_water");
        for i in (0..36).map(|k| k * h / 36 + h / 72) {
            let line: String = (0..72).map(|k| if water[i * w + k * w / 72 + w / 144] == 0 { '#' } else { '.' }).collect();
            println!("{:>4} {line}", 90 - (i * 180 / h) as i64);
        }
        return;
    }
    let t = std::time::Instant::now();
    let win = Window { lat: a[3].parse().unwrap(), lon: a[4].parse().unwrap(), width_km: a[5].parse().unwrap(), portrait: a.get(7).is_some(), year: 0 };
    // FRAME=1: draw with the engine's frame at its first year (languages, towns), as the server does
    let frame = std::env::var("FRAME").is_ok().then(|| e.frame(std::sync::Arc::new(e.ground())));
    let svg = draw(&e, frame.as_ref(), &win).unwrap();
    std::fs::write(&a[6], &svg).unwrap();
    eprintln!("{} bytes in {:.1}s", svg.len(), t.elapsed().as_secs_f64());
}
