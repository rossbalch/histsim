//! The map layers: what the viewer can ask of the world itself, one value per cell (legacy/python/histsim/layers.py).

use serde_json::{json, Value};

use crate::bundle::Bundle;
use crate::http::Failure;

// key, (group, label, unit, ramp, scale, min, max (None: the array's largest), land only)
type Plain = (&'static str, &'static str, &'static str, &'static str, &'static str, &'static str, f64, Option<f64>, bool);
const PLAIN: [Plain; 11] = [
    ("elevation_m", "Land", "Height", "m", "height", "linear", -8000.0, Some(6000.0), false),
    ("relief_m", "Land", "Roughness", "m", "heat", "linear", 0.0, Some(800.0), true),
    ("slope_m_per_km", "Land", "Slope", "m/km", "heat", "linear", 0.0, Some(60.0), true),
    ("river_q", "Water", "River flow", "m3/s", "water", "log", 10.0, Some(100000.0), true),
    ("lake_fraction", "Water", "Lake share", "", "water", "linear", 0.0, Some(1.0), false),
    ("soil", "Food", "Soil", "0-1", "green", "linear", 0.0, Some(1.0), true),
    ("flood", "Food", "Flood water", "0-1", "water", "linear", 0.0, Some(1.0), true),
    ("canal", "Food", "Canal water", "0-1", "water", "linear", 0.0, Some(1.0), true),
    ("wetland", "Food", "Waterlogging", "0-1", "water", "linear", 0.0, Some(1.0), true),
    ("pasture", "Food", "Pasture", "0-1", "green", "linear", 0.0, Some(1.0), true),
    ("volcano", "Rock", "Volcanoes", "activity", "heat", "linear", 0.0, None, false),
];
const CODES: [(&str, &str, &str, &str, bool); 5] = [
    ("koppen", "Climate", "Köppen class", "koppen", false),
    ("rock", "Rock", "Rock", "rock", true),
    ("boundary", "Rock", "Plate boundaries", "boundary", false),
    ("staple", "Food", "Main staple", "staple", true),
    ("lifestyle", "Food", "Way of life", "lifestyle", true),
];

fn bad(m: impl Into<String>) -> Failure {
    Failure::bad(m)
}

pub fn catalogue(b: &Bundle) -> Value {
    let legends = &b.manifest["legends"];
    let mut out = Vec::new();
    for (key, group, label, unit, ramp, scale, low, high, land) in PLAIN {
        let high = high.unwrap_or_else(|| f64::from(b.floats(key).iter().copied().fold(f32::MIN, f32::max)).max(1e-6));
        out.push(json!({"key": key, "group": group, "label": label, "unit": unit, "kind": "value", "ramp": ramp,
            "scale": scale, "min": low, "max": high, "land": land}));
    }
    for (key, group, label, legend, land) in CODES {
        out.push(json!({"key": key, "group": group, "label": label, "kind": "code",
            "legend": legends.get(legend).cloned().unwrap_or(json!([])), "land": land}));
    }
    for (key, label, unit, ramp, low, high) in [("temp_c", "Temperature", "°C", "temperature", -40, 40), ("precip_mm", "Rain", "mm a month", "rain", 0, 350)] {
        out.push(json!({"key": key, "group": "Climate", "label": label, "unit": unit, "kind": "value", "ramp": ramp,
            "scale": "linear", "min": low, "max": high, "land": false, "monthly": true}));
    }
    if b.has("wind_u") && b.has("wind_v") {
        out.push(json!({"key": "wind", "group": "Climate", "label": "Wind speed", "unit": "m/s", "kind": "value",
            "ramp": "heat", "scale": "linear", "min": 0, "max": 15, "land": false, "monthly": true, "arrows": true}));
    }
    out.push(json!({"key": "capacity", "group": "Food", "label": "People the land could feed",
        "unit": "people per km2", "kind": "value", "ramp": "green", "scale": "log", "min": 0.1, "max": 500,
        "land": true, "capacity": true}));
    let names = legends.get("resource").and_then(Value::as_array).cloned().unwrap_or_default();
    if b.has("resource") && !names.is_empty() {
        out.push(json!({"key": "resource", "group": "Rock", "label": "Deposits", "unit": "strength", "kind": "value",
            "ramp": "heat", "scale": "linear", "min": 0, "max": 1, "land": false, "choices": names}));
    }
    Value::Array(out)
}

/// Months of a (12, N) array: one month, or the year's mean (numpy adds in order in float32, then divides).
fn monthly(b: &Bundle, key: &str, month: i64) -> Vec<f32> {
    let a = b.floats(key);
    let n = a.len() / 12;
    if month >= 0 {
        return a[month as usize * n..(month as usize + 1) * n].to_vec();
    }
    (0..n)
        .map(|i| {
            let mut sum = 0.0f32;
            for m in 0..12 {
                sum += a[m * n + i];
            }
            sum / 12.0
        })
        .collect()
}

fn base_case(b: &Bundle) -> i64 {
    b.manifest["base_case"].as_i64().unwrap_or(0)
}

fn check_case(b: &Bundle, case: i64, mask: i64) -> Result<(), Failure> {
    let cases = b.manifest["climate_cases"].as_array().map_or(0, Vec::len) as i64;
    if !(0..cases).contains(&case) || !(0..=15).contains(&mask) {
        return Err(bad("no such climate case or technique mask"));
    }
    Ok(())
}

pub fn values(b: &Bundle, key: &str, month: i64, case: Option<i64>, mask: i64, index: i64) -> Result<Vec<f32>, Failure> {
    if !(-1..=11).contains(&month) {
        return Err(bad("month is 0 to 11, or -1 for the year"));
    }
    let land = b.i32s("land_cells");
    let spread = |v: &[f32]| {
        let mut out = vec![f32::NAN; b.cells];
        for (k, &c) in land.iter().enumerate() {
            out[c as usize] = v[k];
        }
        out
    };
    match key {
        "capacity" => {
            let case = case.unwrap_or_else(|| base_case(b));
            check_case(b, case, mask)?;
            let cap = b.floats("capacity");
            let l = land.len();
            let at = (case as usize * 16 + mask as usize) * l;
            Ok(spread(&cap[at..at + l]))
        }
        "staple" | "lifestyle" => Ok(spread(&b.floats(key))),
        "temp_c" | "precip_mm" => Ok(monthly(b, key, month)),
        "wind" if b.has("wind_u") && b.has("wind_v") => {
            let (u, v) = (b.floats("wind_u"), b.floats("wind_v"));
            let n = u.len() / 12;
            if month >= 0 {
                let m = month as usize;
                return Ok((0..n).map(|i| u[m * n + i].hypot(v[m * n + i])).collect());
            }
            Ok((0..n)
                .map(|i| {
                    let mut sum = 0.0f32;
                    for m in 0..12 {
                        sum += u[m * n + i].hypot(v[m * n + i]);
                    }
                    sum / 12.0
                })
                .collect())
        }
        "resource" if b.has("resource") => {
            let shape = b.shape("resource");
            if !(0..shape[0] as i64).contains(&index) {
                return Err(bad("no such deposit"));
            }
            let a = b.floats("resource");
            let n = a.len() / shape[0];
            Ok(a[index as usize * n..(index as usize + 1) * n].to_vec())
        }
        _ => {
            let in_plain = PLAIN.iter().find(|p| p.0 == key).map(|p| p.8);
            let in_codes = CODES.iter().find(|p| p.0 == key).map(|p| p.4);
            let Some(land_only) = in_plain.or(in_codes) else { return Err(bad(format!("no layer called {key:?}"))) };
            let mut out = b.floats(key).into_owned();
            if land_only {
                let terrain = b.u8s("terrain");
                for (o, &t) in out.iter_mut().zip(terrain) {
                    if t == 0 {
                        *o = f32::NAN;
                    }
                }
            }
            Ok(out)
        }
    }
}

/// (2, N): east and north components for a month, or the year's mean.
pub fn wind(b: &Bundle, month: i64) -> Result<Vec<f32>, Failure> {
    if !b.has("wind_u") || !(-1..=11).contains(&month) {
        return Err(bad("no wind for that request"));
    }
    let mut out = monthly(b, "wind_u", month);
    out.extend(monthly(b, "wind_v", month));
    Ok(out)
}

fn r(v: f64, digits: i32) -> f64 {
    let k = 10f64.powi(digits);
    (v * k).round_ties_even() / k
}

pub fn describe(b: &Bundle, cell: i64) -> Result<Value, Failure> {
    if !(0..b.cells as i64).contains(&cell) {
        return Err(bad("no such cell"));
    }
    let cell = cell as usize;
    let legends = &b.manifest["legends"];
    let name = |legend: &str, code: i64| match legends.get(legend).and_then(|l| l.get(code as usize)) {
        Some(Value::String(s)) if code >= 0 => s.clone(),
        _ => code.to_string(),
    };
    let one = |key: &str, d: i32| r(f64::from(b.value(key, cell)), d);
    let per = |key: &str, d: i32| -> Vec<f64> {
        let a = b.floats(key);
        let n = a.len() / 12;
        (0..12).map(|m| r(f64::from(a[m * n + cell]), d)).collect()
    };
    let code = |key: &str| b.value(key, cell) as i64;
    let terrain = ["ocean", "land", "lake"][(code("terrain") as usize).min(2)];
    let mut info = json!({
        "cell": cell, "lat": one("lat", 2), "lon": one("lon", 2),
        "terrain": terrain,
        "area_km2": one("area_km2", 0), "elevation_m": one("elevation_m", 0), "relief_m": one("relief_m", 0),
        "river_q": one("river_q", 0), "river_to": code("river_to"),
        "temp_c": per("temp_c", 1), "precip_mm": per("precip_mm", 0),
        "koppen": name("koppen", code("koppen")), "rock": name("rock", code("rock")),
        "boundary": name("boundary", code("boundary")), "volcano": one("volcano", 2),
    });
    let row = b.land_row[cell];
    if row >= 0 {
        let row = row as usize;
        let base = base_case(b) as usize;
        let cap = b.floats("capacity");
        let l = b.i32s("land_cells").len();
        info["soil"] = json!(one("soil", 2));
        info["pasture"] = json!(one("pasture", 2));
        info["slope_m_per_km"] = json!(one("slope_m_per_km", 1));
        info["staple"] = json!(name("staple", b.value("staple", row) as i64));
        info["lifestyle"] = json!(name("lifestyle", b.value("lifestyle", row) as i64));
        info["capacity_rain_only"] = json!(r(f64::from(cap[(base * 16) * l + row]), 2));
        info["capacity_all_techniques"] = json!(r(f64::from(cap[(base * 16 + 15) * l + row]), 2));
    }
    if b.has("resource") {
        let names = legends.get("resource").and_then(Value::as_array).cloned().unwrap_or_default();
        let a = b.floats("resource");
        let n = a.len() / b.shape("resource")[0].max(1);
        let mut found = serde_json::Map::new();
        for (i, nm) in names.iter().enumerate() {
            let v = r(f64::from(a[i * n + cell]), 2);
            if v > 0.0 {
                found.insert(nm.as_str().unwrap_or("").to_string(), json!(v));
            }
        }
        info["resources"] = Value::Object(found);
    }
    Ok(info)
}

pub fn totals(b: &Bundle, case: Option<i64>, mask: i64) -> Result<f64, Failure> {
    let case = case.unwrap_or_else(|| base_case(b));
    check_case(b, case, mask)?;
    let cap = b.floats("capacity");
    let area = b.floats("area_km2");
    let land = b.i32s("land_cells");
    let l = land.len();
    let at = (case as usize * 16 + mask as usize) * l;
    Ok((0..l).map(|k| f64::from(cap[at + k]) * f64::from(area[land[k] as usize])).sum())
}
