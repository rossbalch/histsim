//! Statistics of one history, from the engine's own records, for judging changes to the simulation.
//!     measure <scenario.toml> <histsim folder> <years> [seed]
//! Writes one JSON object: realms (lifetimes, mature-size duration), reigns, wars, coverage of the map by terrain and
//! species, and how records link to their causes. Nothing here changes the history.

use std::collections::BTreeMap;

use histsim_core::bundle::Bundle;
use histsim_core::engine::Engine;
use histsim_core::scenario::Scenario;
use histsim_core::world::World;
use serde_json::{json, Value};

fn quantiles(mut v: Vec<f64>) -> Value {
    if v.is_empty() {
        return json!({"n": 0});
    }
    v.sort_by(|a, b| a.total_cmp(b));
    let n = v.len();
    let q = |p: f64| v[((n - 1) as f64 * p).round() as usize];
    json!({"n": n, "mean": v.iter().sum::<f64>() / n as f64, "median": q(0.5), "q1": q(0.25), "q3": q(0.75), "max": v[n - 1]})
}

fn count<T: Ord + Clone>(items: impl Iterator<Item = T>) -> BTreeMap<T, usize> {
    let mut m = BTreeMap::new();
    for i in items {
        *m.entry(i).or_insert(0) += 1;
    }
    m
}

fn run(args: &[String]) -> Result<(), Box<dyn std::error::Error>> {
    let (scenario, folder, years) = match args {
        [a, b, c, ..] => (a, b, c.parse::<i64>()?),
        _ => return Err("measure <scenario> <folder> <years> [seed]".into()),
    };
    let mut scenario = Scenario::load(scenario, folder)?;
    if let Some(seed) = args.get(3) {
        scenario.time.seed = seed.parse()?;
    }
    let bundle = Bundle::open(&scenario.bundle)?;
    let base = World::new(&bundle)?;
    let data = std::path::Path::new(folder).join("core/data/foundations.json");
    let library = histsim_core::foundations::Library::new(serde_json::from_str(&std::fs::read_to_string(data)?)?)?;
    let mut engine = Engine::new(&scenario, &bundle, &base, &library)?;
    // people of each realm, each year, for the crossings of 80% and 50% of its greatest
    let mut series: Vec<Vec<(i64, f64)>> = Vec::new();
    for year in 1..=years {
        engine.step();
        let realms = &engine.realms.realms;
        series.resize(realms.len(), Vec::new());
        for (i, r) in realms.iter().enumerate() {
            if r.ended.is_none() {
                series[i].push((year, r.people));
            }
        }
    }
    let r = &engine.realms;
    let species: Vec<&str> = engine.scenario.species.iter().map(|s| s.id.as_str()).collect();

    // realms
    let mut lifetimes = Vec::new();
    let mut mature = Vec::new();
    for (i, x) in r.realms.iter().enumerate() {
        if let Some(end) = x.ended {
            lifetimes.push((end - x.founded) as f64);
        }
        let s = &series[i];
        let top = s.iter().map(|p| p.1).fold(0.0, f64::max);
        if top > 0.0 {
            let up = s.iter().find(|p| p.1 >= 0.8 * top).map(|p| p.0);
            let peak_at = s.iter().position(|p| p.1 >= top).unwrap_or(0);
            let down = s[peak_at..].iter().find(|p| p.1 < 0.5 * top).map(|p| p.0);
            if let (Some(u), Some(d)) = (up, down) {
                mature.push((d - u) as f64);
            }
        }
    }
    let confed: Vec<&histsim_core::realms::Realm> = r.realms.iter().filter(|x| x.confed).collect();
    let confed_life: Vec<f64> = confed.iter().filter_map(|x| x.ended.map(|e| (e - x.founded) as f64)).collect();
    let by_species = count(r.realms.iter().map(|x| species.get(x.species).copied().unwrap_or("?")));

    // reigns
    let reigns = &r.rulers;
    let tenure: Vec<f64> = reigns.iter().filter_map(|x| x.died.map(|d| (d - x.crowned) as f64)).collect();
    let age: Vec<f64> = reigns.iter().map(|x| (x.crowned - x.born) as f64).collect();
    let ends = count(reigns.iter().filter_map(|x| x.end.clone()));
    let hows = count(reigns.iter().map(|x| x.how.clone()));

    // wars
    let wars = &r.wars;
    let began: Vec<i64> = wars.iter().map(|w| w.began).collect();
    let gaps: Vec<f64> = began.windows(2).map(|p| (p[1] - p[0]) as f64).collect();
    let (gm, gv) = {
        let n = gaps.len().max(1) as f64;
        let m = gaps.iter().sum::<f64>() / n;
        (m, gaps.iter().map(|g| (g - m).powi(2)).sum::<f64>() / n)
    };
    let duration: Vec<f64> = wars.iter().filter_map(|w| w.ended.map(|e| (e - w.began) as f64)).collect();
    let toll: Vec<f64> = wars.iter().map(|w| w.dead).collect();
    let outcomes = count(wars.iter().filter_map(|w| w.outcome.clone()));

    // the map: where people are, where towns are, what realms reach
    let w = &engine.world;
    let rows = w.size;
    let pop = &engine.peoples.people.pop;
    let total: Vec<f64> = (0..rows).map(|l| (0..species.len()).map(|s| pop[s * rows + l]).sum()).collect();
    let towns = &engine.settlements.towns;
    // rows a realm's market serves, and with claims on, the land it claims round them
    let mut own: Vec<i16> = vec![-1; rows];
    if let Some(t) = engine.trade.as_ref() {
        for (k, p) in t.territory.iter().enumerate().take(rows) {
            if let Some(place) = *p {
                if let Some(&o) = r.owner.get(place) {
                    own[k] = o.clamp(-1, i16::MAX as i64) as i16;
                }
            }
        }
    }
    if engine.scenario.mechanisms.claims {
        engine.claim(&mut own);
    }
    let near: Vec<bool> = own.iter().map(|&o| o >= 0).collect(); // rows a realm serves or claims
    let terrain = |l: usize| -> &'static str {
        if w.elevation_m[l] >= 1000.0 {
            "mountain"
        } else if w.rain_year[l] < 500.0 {
            "dry"
        } else if w.rain_year[l] >= 1500.0 && w.temp_year[l] >= 8.0 {
            "wet"
        } else {
            "lowland"
        }
    };
    let mut land: BTreeMap<&str, [f64; 4]> = BTreeMap::new(); // rows, populated, reached, area
    for l in 0..rows {
        if w.area_km2[l] <= 0.0 || w.ice[l] {
            continue;
        }
        let e = land.entry(terrain(l)).or_insert([0.0; 4]);
        e[0] += 1.0;
        e[1] += f64::from(u8::from(total[l] >= 5.0));
        e[2] += f64::from(u8::from(near[l]));
        e[3] += w.area_km2[l];
    }
    let land: BTreeMap<_, _> = land
        .into_iter()
        .map(|(k, v)| (k, json!({"rows": v[0], "populated": v[1], "reached": v[2], "km2": v[3]})))
        .collect();
    let living: Vec<&histsim_core::settlements::Town> = towns.iter().filter(|t| t.living()).collect();
    let towns_by = count(living.iter().map(|t| (species.get(t.species).copied().unwrap_or("?"), terrain(t.row))));
    let towns_by: BTreeMap<String, usize> = towns_by.into_iter().map(|((s, t), n)| (format!("{s}/{t}"), n)).collect();
    let deep = engine.mining.as_ref().map_or(0, |m| m.holds.iter().filter(|h| h.ended.is_none()).count());
    let populated_share = {
        let (n, p): (f64, f64) = (0..rows).filter(|&l| w.area_km2[l] > 0.0 && !w.ice[l]).fold((0.0, 0.0), |(n, p), l| {
            (n + 1.0, p + f64::from(u8::from(total[l] >= 5.0)))
        });
        p / n.max(1.0)
    };

    let chain = r.annals.chain_stats();
    let out = json!({
        "scenario": engine.scenario.path.file_name().and_then(|n| n.to_str()),
        "seed": engine.seed,
        "years": years,
        "realms": {"made": r.realms.len(), "standing": r.realms.iter().filter(|x| x.ended.is_none()).count(),
                   "by_species": by_species, "confederacies": {"ends": count(confed.iter().map(|x| x.end.clone().unwrap_or_else(|| "standing".into()))), "made": confed.len(), "standing": confed.iter().filter(|x| x.ended.is_none()).count(), "lifetime": quantiles(confed_life)}, "lifetime": quantiles(lifetimes), "mature_duration": quantiles(mature)},
        "reigns": {"n": reigns.len(), "tenure": quantiles(tenure), "age_at_accession": quantiles(age),
                   "ends": ends, "how": hows},
        "wars": {"n": wars.len(), "gap_mean": gm, "gap_variance": gv, "dispersion": if gm > 0.0 { gv / (gm * gm) } else { 0.0 },
                 "duration": quantiles(duration), "toll": quantiles(toll), "outcomes": outcomes},
        "coverage": {"populated_share": populated_share, "land_by_terrain": land, "living_towns": living.len(),
                     "towns_by_species_terrain": towns_by, "halls_standing": deep},
        "causes": {"records": chain.records, "with_cause": chain.caused, "within_three_links": chain.within_three,
                   "longest_chain": chain.longest, "depth": chain.depth},
    });
    println!("{}", serde_json::to_string(&out)?);
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Err(e) = run(&args) {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
