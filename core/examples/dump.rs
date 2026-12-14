//! What the Rust engine reads, written out for legacy/core-tests/compare.py to hold against the Python engine.
//!     dump scenario <file.toml> <histsim folder>     prints the checked scenario as JSON
//!     dump world <bundle folder> <out folder>        writes each array of the World as 64-bit floats

use std::fs;
use std::path::Path;

use histsim_core::bundle::Bundle;
use histsim_core::scenario::{Control, Scenario, Species, Switch};
use histsim_core::world::{Shape, World};
use serde_json::{json, Value};

fn species(s: &Species) -> Value {
    json!({
        "id": s.id, "name": s.name, "temperature_c": s.temperature_c, "rain_mm": s.rain_mm,
        "elevation_m": s.elevation_m, "growth": s.growth, "lifespan": s.lifespan, "movement": s.movement,
        "farming": s.farming, "magic_affinity": s.magic_affinity, "founders": s.founders, "seafaring": s.seafaring,
        "warlike": s.warlike, "found_size": s.found_size, "found_farming": s.found_farming, "unity": s.unity,
        "span": s.span, "hold": s.hold, "town_min": s.town_min, "clearing": s.clearing, "foundations": s.foundations,
        "sounds": s.sounds, "homeland": s.homeland, "fantasy": s.fantasy, "body": s.body, "marks": s.marks,
        "unique": s.unique, "about": s.about, "hues": s.hues, "hue_chance": s.hue_chance, "delving": s.delving,
        "knacks": s.knacks,
    })
}

fn switch(s: &Switch) -> Value {
    json!({"enabled": s.enabled, "rate": s.rate})
}

fn scenario(s: &Scenario) -> Value {
    let control = |c: &Control| match c {
        Control::Random => json!("random"),
        Control::Set(v) => json!(v),
    };
    let b = &s.build;
    let mut build = json!({
        "seed": b.seed, "continents": b.continents, "time_myr": b.time_myr, "history_cells": b.history_cells,
        "detail_cells": b.detail_cells, "sim_cells": b.sim_cells,
    });
    let optional = [
        ("temperature", b.temperature.as_ref().map(control)),
        ("rainfall", b.rainfall.as_ref().map(control)),
        ("climate_shape", b.climate_shape.map(|v| json!(v))),
        ("water", b.water.map(|v| json!(v))),
        ("radius_km", b.radius_km.map(|v| json!(v))),
        ("tilt_deg", b.tilt_deg.map(|v| json!(v))),
    ];
    for (key, value) in optional {
        if let Some(value) = value {
            build[key] = value;
        }
    }
    let (m, k, h, l) = (&s.magic, &s.kingdoms, &s.hazards, &s.landchange);
    let hazards = if h.enabled {
        json!({"enabled": true, "quakes": h.quakes, "eruptions": h.eruptions, "floods": h.floods, "rivers": h.rivers,
               "sea": h.sea, "rate": h.rate, "sea_per_degree": h.sea_per_degree})
    } else {
        json!({"enabled": false})
    };
    json!({
        "build": build,
        "time": {"years": s.time.years, "snapshot_every": s.time.snapshot_every, "seed": s.time.seed},
        "magic": {"enabled": m.enabled, "abundance": m.abundance, "strength": m.strength, "cost": m.cost,
                  "volatility": m.volatility},
        "events": {"director": s.events.director, "rate": s.events.rate},
        "languages": {"origin": s.languages.origin, "change_rate": s.languages.change_rate},
        "farming": {"hearth_rate": s.farming.hearth_rate, "spread_rate": s.farming.spread_rate},
        "species": s.species.iter().map(species).collect::<Vec<_>>(),
        "every": s.every.iter().map(species).collect::<Vec<_>>(),
        "left_out": s.left_out,
        "trade": {"enabled": s.trade},
        "seafaring": switch(&s.seafaring),
        "kingdoms": {"enabled": k.enabled, "rate": k.rate, "war": k.war, "faiths": k.faiths},
        "looks_pace": s.looks_pace,
        "mining": switch(&s.mining),
        "economy": switch(&s.economy),
        "climate": {"enabled": s.climate.enabled, "amplitude": s.climate.amplitude, "anchor": s.climate.anchor},
        "characters": switch(&s.characters),
        "politics": switch(&s.politics),
        "hazards": hazards,
        "disease": serde_json::to_value(&s.disease).unwrap(),
        "raids": {"rate": s.raids},
        "landchange": {"enabled": l.enabled, "every": l.every, "rate": l.rate, "glaciers": l.glaciers,
                       "deltas": l.deltas, "coasts": l.coasts, "spread": l.spread, "drown": l.drown},
    })
}

fn world(w: &World, out: &Path) -> std::io::Result<()> {
    fs::create_dir_all(out)?;
    let save = |name: &str, values: Vec<f64>| {
        fs::write(out.join(format!("{name}.bin")), values.iter().flat_map(|v| v.to_le_bytes()).collect::<Vec<u8>>())
    };
    macro_rules! floats {
        ($($name:ident),*) => { $( save(stringify!($name), w.$name.clone())?; )* };
    }
    floats!(lat, lon, area_km2, cell_km2, temp_year, temp_cold, temp_warm, rain_year, rain_driest, elevation_m,
            relief_m, slope, river_q, river_q_open, soil, flood, canal, wetland, pasture, volcano, capacity,
            capacity_open, wild_food, fish_food, shelf_depth, sea_share);
    macro_rules! whole {
        ($($name:ident),*) => { $( save(stringify!($name), w.$name.iter().map(|&v| v as u8 as f64).collect())?; )* };
    }
    whole!(coast, ice, rock, river_end, drowned);
    save("risen_cells", w.risen_cells.iter().map(|&v| v as f64).collect())?;
    save("cells", w.cells.iter().map(|&v| v as f64).collect())?;
    save("down", w.down.iter().map(|&v| v as f64).collect())?;
    save("xyz", w.xyz.iter().flatten().copied().collect())?;
    for (name, values) in [("rock_age_myr", &w.rock_age_myr), ("cover_km", &w.cover_km), ("exhum_km", &w.exhum_km)] {
        if let Some(values) = values {
            save(name, values.clone())?;
        }
    }
    if let Some(states) = &w.states {
        save("temp_states", states.temp.clone())?;
        save("rain_states", states.rain.clone())?;
        save("state_dt", states.dt.clone())?;
    }
    save("edge_src", w.edges.iter().map(|e| e.src as f64).collect())?;
    save("edge_dst", w.edges.iter().map(|e| e.dst as f64).collect())?;
    save("edge_km", w.edges.iter().map(|e| e.km).collect())?;
    save("edge_travel", w.edges.iter().map(|e| e.travel).collect())?;
    save("edge_sea", w.edges.iter().map(|e| e.sea as u8 as f64).collect())?;
    save("edge_nav", w.edges.iter().map(|e| e.nav as u8 as f64).collect())?;
    save("edge_start", w.edge_start.iter().map(|&v| v as f64).collect())
}

fn run(args: &[String]) -> Result<(), String> {
    match args {
        [what, file, base] if what == "scenario" => println!("{}", scenario(&Scenario::load(file, base)?)),
        [what, folder, spec, out] if what == "changed" => {
            let bundle = Bundle::open(folder)?;
            let text = fs::read_to_string(spec).map_err(|e| e.to_string())?;
            let spec: Value = serde_json::from_str(&text).map_err(|e| e.to_string())?;
            let at = |v: &Value| v.as_u64().unwrap_or(0) as usize;
            let list = |v: &Value| v.as_array().cloned().unwrap_or_default();
            let drowned: Vec<usize> = list(&spec["drowned"]).iter().map(at).collect();
            let raised: Vec<(usize, usize)> = list(&spec["raised"]).iter().map(|p| (at(&p[0]), at(&p[1]))).collect();
            let s = &spec["shape"];
            let ratios = |v: &Value| list(v).iter().map(|p| (at(&p[0]), p[1].as_f64().unwrap_or(1.0))).collect();
            let moves = |v: &Value| list(v).iter().map(|p| (at(&p[0]), at(&p[1]))).collect();
            let shape = (!s.is_null()).then(|| Shape {
                ice: list(&s["ice"]).iter().map(at).collect(),
                delta: ratios(&s["delta"]),
                coast: ratios(&s["coast"]),
                river: moves(&s["river"]),
                built: moves(&s["built"]),
                sea_m: s["sea_m"].as_f64().unwrap_or(0.0),
            });
            let changed = World::new(&bundle)?.changed(&bundle, &drowned, &raised, shape.as_ref());
            world(&changed, Path::new(out)).map_err(|e| e.to_string())?;
        }
        [what, folder, out] if what == "world" => {
            let bundle = Bundle::open(folder)?;
            println!("{}", json!(bundle.check()));
            world(&World::new(&bundle)?, Path::new(out)).map_err(|e| e.to_string())?;
        }
        _ => return Err("dump scenario <file> <histsim folder> | dump world <bundle> <out>".into()),
    }
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Err(message) = run(&args) {
        eprintln!("{message}");
        std::process::exit(1);
    }
}
