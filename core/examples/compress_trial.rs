//! Compress a saved state at each level: `compress_trial <state.bin>`
use std::io::Write;
use std::time::Instant;
fn main() {
    let raw = std::fs::read(std::env::args().nth(1).unwrap()).unwrap();
    for level in [1, 3, 6, 9] {
        let t = Instant::now();
        let mut z = flate2::write::ZlibEncoder::new(Vec::new(), flate2::Compression::new(level));
        z.write_all(&raw).unwrap();
        let z = z.finish().unwrap();
        println!("level {level}: {:.1} MB raw -> {:.1} MB in {:.1}s", raw.len() as f64 / 1e6, z.len() as f64 / 1e6, t.elapsed().as_secs_f64());
    }
}
