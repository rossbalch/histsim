//! Reading what the checks capture from Python.
#![allow(dead_code)]

use histsim_core::bundle::Bundle;
use histsim_core::settlements::{Cause, Drowned, Fell, Settlements, Shock, Town};
use histsim_core::world::{Shape, World};
use serde_json::Value;

pub fn list(v: &Value) -> &[Value] {
    v.as_array().map_or(&[], Vec::as_slice)
}

pub fn floats(v: &Value) -> Vec<f64> {
    list(v).iter().map(|x| x.as_f64().unwrap_or(x.as_bool().unwrap_or(false) as u8 as f64)).collect()
}

pub fn bools(v: &Value) -> Vec<bool> {
    list(v).iter().map(|x| x.as_bool().unwrap_or(false)).collect()
}

pub fn at(v: &Value) -> usize {
    v.as_u64().unwrap_or(0) as usize
}

pub fn int(v: &Value) -> i64 {
    v.as_i64().unwrap_or(0)
}

/// The world with the changes of `sim.land` as captured.
pub fn land(bundle: &Bundle, base: &World, land: &Value) -> World {
    let drowned: Vec<usize> = list(&land["drowned"]).iter().map(at).collect();
    let raised: Vec<(usize, usize)> = list(&land["raised"]).iter().map(|p| (at(&p[0]), at(&p[1]))).collect();
    let s = &land["shape"];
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
    base.changed(bundle, &drowned, &raised, shape.as_ref())
}

pub fn cause(v: &Value) -> Cause {
    Cause { kind: v["kind"].as_str().unwrap_or("").to_string(), event: v["event"].as_i64(), annal: v["annal"].as_i64(),
        realm: v["realm"].as_i64(), from: v["from"].as_i64() }
}

pub fn shock(v: &Value) -> Option<Shock> {
    (!v.is_null()).then(|| Shock { cause: cause(v), year: int(&v["year"]), loss: v["loss"].as_f64().unwrap_or(0.0) })
}

pub fn load_towns(s: &mut Settlements, v: &Value) {
    let n = floats(&v["row"]).len();
    let col = |k: &str| floats(&v[k]);
    let (row, founded, abandoned, resettled, species) =
        (col("row"), col("founded"), col("abandoned"), col("resettled"), col("species"));
    let (size, trade, market, fortune, wealth, health, blight) = (
        col("size"), col("trade"), col("market"), col("fortune"), col("wealth"), col("health"), col("blight"));
    s.year = int(&v["year"]);
    s.towns = (0..n)
        .map(|i| {
            let f = &v["fell"][i];
            let peak = floats(&v["peak"][i]);
            Town {
                row: row[i] as usize,
                founded: founded[i] as i64,
                abandoned: abandoned[i] as i64,
                resettled: resettled[i] as i64,
                species: species[i] as usize,
                size: size[i],
                trade: trade[i],
                market: market[i],
                wealth: wealth[i],
                health: health[i],
                fortune: fortune[i],
                blight: blight[i],
                shock: shock(&v["shock"][i]),
                fell: (!f.is_null()).then(|| {
                    let struck = f["drops"].as_object().is_some_and(|d| d.is_empty());
                    Fell {
                        year: int(&f["year"]),
                        cause: f["cause"].as_str().unwrap_or("").to_string(),
                        shock: if struck { None } else { shock(&f["shock"]) },
                        struck_by: struck.then(|| cause(&f["shock"])),
                        peak: f["peak"].as_f64().unwrap_or(0.0),
                        peak_year: int(&f["peak_year"]),
                        drops: ["country", "soil", "trade", "fortune", "blight"]
                            .iter()
                            .filter_map(|k| f["drops"][k].as_f64())
                            .collect(),
                    }
                }),
                peak: std::array::from_fn(|k| peak.get(k).copied().unwrap_or(0.0)),
                drowned: None,
                why: None,
            }
        })
        .collect();
    for d in v["drowned"].as_array().into_iter().flatten() {
        s.towns[int(&d[0]) as usize].drowned = Some(Drowned { year: int(&d[1]), event: int(&d[2]), rose: d[3].as_i64() });
    }
    for w in v["why"].as_array().into_iter().flatten() {
        s.towns[int(&w[0]) as usize].why = w[1].as_str().map(str::to_string);
    }
    s.at_row.fill(None);
    s.ruin_row.fill(None);
    for (i, t) in s.towns.iter().enumerate() {
        if t.living() {
            s.at_row[t.row] = Some(i);
        } else {
            s.ruin_row[t.row] = Some(i);
        }
    }
}
