//! Reading what the checks capture from Python.
#![allow(dead_code)]

use histsim_core::bundle::Bundle;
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
