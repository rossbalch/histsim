//! Size and time of a saved state along a long history, and whether it opens as the same history:
//! `state_size <scenario.toml> <histsim folder> <years> <mark>...` (the scenario's folder holds its bundle).
use histsim_core::bundle::Bundle;
use histsim_core::engine::Engine;
use histsim_core::foundations::Library;
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use std::io::Write;
use std::time::Instant;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (scen, folder, years) = (&a[1], &a[2], a[3].parse::<i64>().unwrap());
    let marks: Vec<i64> = a[4..].iter().map(|x| x.parse().unwrap()).collect();
    let path = std::path::Path::new(scen);
    let table = histsim_core::scenario::read(path).unwrap();
    let sc = Scenario::from_table(&table, path, path.parent().unwrap()).unwrap();
    let bundle = Bundle::open(&sc.bundle).unwrap();
    let base = World::new(&bundle).unwrap();
    let data = std::fs::read_to_string(std::path::Path::new(folder).join("core/data/foundations.json")).unwrap();
    let library = Library::new(serde_json::from_str(&data).unwrap()).unwrap();
    let mut e = Engine::new(&sc, &bundle, &base, &library).unwrap();
    let started = Instant::now();
    let mut next = 0;
    while e.year < years {
        e.step();
        if next < marks.len() && e.year == marks[next] {
            next += 1;
            let t = Instant::now();
            let raw = e.state_save();
            let t_save = t.elapsed();
            let t = Instant::now();
            let mut z = flate2::write::ZlibEncoder::new(Vec::new(), flate2::Compression::fast());
            z.write_all(&raw).unwrap();
            let z = z.finish().unwrap();
            let t_deflate = t.elapsed();
            let t = Instant::now();
            let mut fresh = Engine::new(&sc, &bundle, &base, &library).unwrap();
            let t_new = t.elapsed();
            let t = Instant::now();
            let mut back = Vec::new();
            std::io::Read::read_to_end(&mut flate2::read::ZlibDecoder::new(&z[..]), &mut back).unwrap();
            let t_inflate = t.elapsed();
            let t = Instant::now();
            fresh.state_load(&back).unwrap();
            let t_load = t.elapsed();
            for (n, b) in e.state_parts() { if b.len() > 2_000_000 { println!("   part {n}: {:.1} MB", b.len() as f64 / 1e6); } }
            for (n, b) in e.tongues.state_fields() { if b.len() > 1_000_000 { println!("   tongues.{n}: {:.1} MB", b.len() as f64 / 1e6); } }
            if e.year == years { std::fs::write(std::env::var("STATE_OUT").unwrap_or("state.bin".into()), &raw).unwrap(); }
            let same = fresh.state_all() == e.state_all();
            if !same {
                let (x, y, z2) = (fresh.state_all(), e.state_all(), e.state_all());
                println!("   state_all: fresh {} bytes, straight {} bytes, straight again {} bytes; straight twice same: {}; first difference at {}", x.len(), y.len(), z2.len(), y == z2, x.iter().zip(&y).position(|(a, b)| a != b).unwrap_or(0));
                for ((n, a), (_, b)) in fresh.tongues.state_fields().iter().zip(e.tongues.state_fields().iter()) {
                    if a != b { println!("   tongues.{n} differs ({} and {} bytes, first at {})", a.len(), b.len(), a.iter().zip(b).position(|(x, y)| x != y).unwrap_or(0)); }
                }
                for ((n, a), (_, b)) in fresh.state_parts().iter().zip(e.state_parts().iter()) {
                    if a != b { println!("   differs: {n} ({} and {} bytes, first at {})", a.len(), b.len(), a.iter().zip(b).position(|(x, y)| x != y).unwrap_or(0)); }
                }
            }
            println!("year {} (played {:.0}s): state {:.1} MB, deflated {:.1} MB; write {:.2}s, deflate {:.2}s, Engine::new {:.2}s, inflate {:.2}s, read {:.2}s; same as the straight run: {same}",
                e.year, started.elapsed().as_secs_f64(), raw.len() as f64 / 1e6, z.len() as f64 / 1e6, t_save.as_secs_f64(),
                t_deflate.as_secs_f64(), t_new.as_secs_f64(), t_inflate.as_secs_f64(), t_load.as_secs_f64());
        }
    }
}
