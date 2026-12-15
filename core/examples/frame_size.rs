//! What the recorded frames of a history weigh: `frame_size <scenario.toml> <histsim folder> <years>`
//! (a frame every `snapshot_every` years, as the runner keeps them). Prints running totals, raw and deflated.
use histsim_core::bundle::Bundle;
use histsim_core::engine::Engine;
use histsim_core::foundations::Library;
use histsim_core::frames::Frame;
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use std::io::Write;

fn bytes(f: &Frame) -> Vec<u8> {
    let mut o: Vec<u8> = Vec::new();
    f.pop.iter().for_each(|x| o.extend(x.to_le_bytes()));
    o.extend(&f.farming);
    f.language.iter().for_each(|x| o.extend(x.to_le_bytes()));
    f.farmed_since.iter().for_each(|x| o.extend(x.to_le_bytes()));
    f.people.iter().for_each(|x| o.extend(x.to_le_bytes()));
    o.extend(&f.magic);
    o.extend(&f.strain);
    if let Some(c) = &f.cleared { o.extend(c); }
    if let Some(s) = &f.sea { o.extend(s.iter().map(|x| *x as u8)); }
    f.sea_lanes.iter().for_each(|x| o.extend((*x as u32).to_le_bytes()));
    if let Some(s) = &f.sea_summary { o.extend(s.to_string().bytes()); }
    if let Some((a, b)) = &f.mining { o.extend(a); o.extend(b); }
    if let Some((a, b)) = &f.realms { a.iter().for_each(|x| o.extend(x.to_le_bytes())); b.iter().for_each(|x| o.extend(x.to_le_bytes())); }
    if let Some((a, b)) = &f.standing { a.iter().chain(b).for_each(|v| o.extend(v.to_string().bytes())); }
    f.languages.iter().for_each(|v| o.extend(v.to_string().bytes()));
    for t in &f.towns { o.extend((t.id as u32).to_le_bytes()); o.extend((t.row as u32).to_le_bytes()); o.extend(t.size.to_le_bytes()); if let Some(n) = &t.name { o.extend(n.bytes()); } }
    if let Some(r) = &f.routes {
        r.a.iter().for_each(|x| o.extend(x.to_le_bytes())); r.b.iter().for_each(|x| o.extend(x.to_le_bytes()));
        r.flow.iter().for_each(|x| o.extend(x.to_le_bytes())); o.extend(r.sea.iter().map(|x| *x as u8));
        o.extend(r.lane.iter().map(|x| *x as u8)); r.path_start.iter().for_each(|x| o.extend(x.to_le_bytes()));
        r.path.iter().for_each(|x| o.extend(x.to_le_bytes()));
    }
    if let Some(e) = &f.econ {
        o.extend(&e.wealth); e.hinterland.iter().for_each(|x| o.extend(x.to_le_bytes()));
        e.know.iter().for_each(|k| o.extend(k.iter().map(|x| *x as u8)));
        e.tech_places.iter().for_each(|x| o.extend(x.to_le_bytes()));
        e.counts.iter().for_each(|(k, v)| { o.extend(k.bytes()); v.iter().for_each(|x| o.extend(x.to_le_bytes())); });
    }
    o
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (scen, folder, years) = (&a[1], &a[2], a[3].parse::<i64>().unwrap());
    let path = std::path::Path::new(scen);
    let table = histsim_core::scenario::read(path).unwrap();
    let sc = Scenario::from_table(&table, path, path.parent().unwrap()).unwrap();
    let bundle = Bundle::open(&sc.bundle).unwrap();
    let base = World::new(&bundle).unwrap();
    let data = std::fs::read_to_string(std::path::Path::new(folder).join("core/data/foundations.json")).unwrap();
    let library = Library::new(serde_json::from_str(&data).unwrap()).unwrap();
    let mut e = Engine::new(&sc, &bundle, &base, &library).unwrap();
    let mut ground = std::sync::Arc::new(e.ground());
    let (mut n, mut raw, mut zip) = (0usize, 0usize, 0usize);
    let mut every = sc.time.snapshot_every;
    loop {
        if e.year % every == 0 {
            if ground.version != e.land_version { ground = std::sync::Arc::new(e.ground()); }
            let f = e.frame(ground.clone());
            let b = bytes(&f);
            let mut z = flate2::write::ZlibEncoder::new(Vec::new(), flate2::Compression::new(3));
            z.write_all(&b).unwrap();
            let z = z.finish().unwrap();
            n += 1; raw += b.len(); zip += z.len();
            if n == 1 || e.year % 1000 == 0 || e.year >= years {
                println!("year {}: {} frames; this one {:.2} MB raw, {:.2} MB deflated; all so far {:.1} MB raw, {:.1} MB deflated (every {every} years; rows {})",
                    e.year, n, b.len() as f64 / 1e6, z.len() as f64 / 1e6, raw as f64 / 1e6, zip as f64 / 1e6, f.rows());
            }
        }
        if e.year >= years { break; }
        e.step();
        every = sc.time.snapshot_every;
    }
}
