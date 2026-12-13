//! Reads a world bundle (docs/reference/bundle-format.md) and checks that it hangs together: legacy/python/histsim/bundle.py.

use std::collections::{BTreeMap, HashMap};
use std::fs;
use std::path::{Path, PathBuf};

use serde_json::Value;

const FORMAT: &str = "histsim-world";
const VERSION: i64 = 1;

type Spec = (&'static str, &'static str, &'static [&'static str]); // (key, dtype, shape in the document's letters)

const REQUIRED: &[Spec] = &[
    ("xyz", "float32", &["N", "3"]),
    ("lat", "float32", &["N"]),
    ("lon", "float32", &["N"]),
    ("area_km2", "float32", &["N"]),
    ("neighbor_offsets", "int32", &["N+1"]),
    ("neighbor_index", "int32", &["M"]),
    ("terrain", "uint8", &["N"]),
    ("land_cells", "int32", &["L"]),
    ("elevation_m", "float32", &["N"]),
    ("relief_m", "float32", &["N"]),
    ("lake_fraction", "float32", &["N"]),
    ("river_q", "float32", &["N"]),
    ("river_to", "int32", &["N"]),
    ("temp_c", "float32", &["12", "N"]),
    ("precip_mm", "float32", &["12", "N"]),
    ("koppen", "uint8", &["N"]),
    ("soil", "float32", &["N"]),
    ("flood", "float32", &["N"]),
    ("canal", "float32", &["N"]),
    ("wetland", "float32", &["N"]),
    ("pasture", "float32", &["N"]),
    ("slope_m_per_km", "float32", &["N"]),
    ("rock", "uint8", &["N"]),
    ("boundary", "uint8", &["N"]),
    ("volcano", "float32", &["N"]),
    ("capacity", "float32", &["C", "16", "L"]),
    ("staple", "uint8", &["L"]),
    ("lifestyle", "uint8", &["L"]),
    ("raster_cell", "int32", &["H", "W"]),
    ("raster_elevation_m", "int16", &["H", "W"]),
    ("raster_water", "uint8", &["H", "W"]),
    ("river_start", "int32", &["K+1"]),
    ("river_lat", "float32", &["P"]),
    ("river_lon", "float32", &["P"]),
    ("river_flow", "float32", &["P"]),
];

const OPTIONAL: &[Spec] = &[
    ("wind_u", "float32", &["12", "N"]),
    ("wind_v", "float32", &["12", "N"]),
    ("resource", "float32", &["R", "N"]),
    ("land_km2", "float32", &["N"]),
    ("gem", "float32", &["G", "N"]),
    ("stone", "float32", &["S", "N"]),
    ("resource_reach", "float32", &["Q", "N"]),
    ("rock_age_myr", "int16", &["N"]),
    ("cover_km", "float32", &["N"]),
    ("exhum_km", "float32", &["N"]),
    ("wild_food", "float32", &["L"]),
    ("fish_food", "float32", &["L"]),
    ("river_end", "uint8", &["N"]),
    ("coast", "uint8", &["N"]),
    ("ice_share", "float32", &["N"]),
    ("temp_states", "float32", &["KS", "L"]),
    ("rain_states", "float32", &["KS", "L"]),
    ("state_dt", "float32", &["KS"]),
    ("deposit_size", "float32", &["L"]),
    ("shelf_depth_m", "float32", &["L"]),
];

/// Optional arrays with one row per legend entry (the array and its legend share a name).
const ROW_LEGENDS: [&str; 4] = ["resource", "gem", "stone", "resource_reach"];

pub enum Data {
    U8(Vec<u8>),
    I16(Vec<i16>),
    I32(Vec<i32>),
    F32(Vec<f32>),
}

pub struct Array {
    pub shape: Vec<usize>,
    pub data: Data,
}

/// One exported world, read into memory.
pub struct Bundle {
    pub folder: PathBuf,
    pub manifest: Value,
    arrays: BTreeMap<&'static str, Array>,
    /// cell number -> row in the land arrays (-1: not land)
    pub land_row: Vec<i32>,
    pub cells: usize,
}

macro_rules! typed {
    ($name:ident, $kind:ident, $of:ty) => {
        /// The array's values. For a required array, or an optional one that `has` says is there.
        pub fn $name(&self, key: &str) -> &[$of] {
            match &self.arrays[key].data {
                Data::$kind(v) => v,
                _ => panic!("'{key}' is not {}", stringify!($of)),
            }
        }
    };
}

impl Bundle {
    typed!(u8s, U8, u8);
    typed!(i16s, I16, i16);
    typed!(i32s, I32, i32);
    typed!(f32s, F32, f32);

    /// An array's bytes as numpy's `tobytes` gives them (little-endian, row-major).
    pub fn raw(&self, key: &str) -> Option<Vec<u8>> {
        Some(match &self.arrays.get(key)?.data {
            Data::U8(v) => v.clone(),
            Data::I16(v) => v.iter().flat_map(|x| x.to_le_bytes()).collect(),
            Data::I32(v) => v.iter().flat_map(|x| x.to_le_bytes()).collect(),
            Data::F32(v) => v.iter().flat_map(|x| x.to_le_bytes()).collect(),
        })
    }

    /// Any array's values as f32 (as numpy's `np.asarray(a, np.float32)`).
    pub fn floats(&self, key: &str) -> std::borrow::Cow<'_, [f32]> {
        use std::borrow::Cow;
        match &self.arrays[key].data {
            Data::U8(v) => Cow::Owned(v.iter().map(|&x| f32::from(x)).collect()),
            Data::I16(v) => Cow::Owned(v.iter().map(|&x| f32::from(x)).collect()),
            Data::I32(v) => Cow::Owned(v.iter().map(|&x| x as f32).collect()),
            Data::F32(v) => Cow::Borrowed(v),
        }
    }

    /// One value of an array as f32 (no copy of the array).
    pub fn value(&self, key: &str, i: usize) -> f32 {
        match &self.arrays[key].data {
            Data::U8(v) => f32::from(v[i]),
            Data::I16(v) => f32::from(v[i]),
            Data::I32(v) => v[i] as f32,
            Data::F32(v) => v[i],
        }
    }

    pub fn has(&self, key: &str) -> bool {
        self.arrays.contains_key(key)
    }

    pub fn shape(&self, key: &str) -> &[usize] {
        &self.arrays[key].shape
    }

    pub fn open(folder: impl AsRef<Path>) -> Result<Bundle, String> {
        let folder = folder.as_ref().to_path_buf();
        let path = folder.join("manifest.json");
        if !path.is_file() {
            return Err(format!("no world bundle at {} (manifest.json is missing)", folder.display()));
        }
        let text = fs::read_to_string(&path).map_err(|e| format!("cannot read {}: {e}", path.display()))?;
        let manifest: Value = serde_json::from_str(&text).map_err(|e| format!("cannot read {}: {e}", path.display()))?;
        if manifest["format"].as_str() != Some(FORMAT) || manifest["version"].as_i64() != Some(VERSION) {
            return Err(format!("{} is not a {FORMAT} version {VERSION} bundle", path.display()));
        }
        for key in ["cells", "land_cells", "raster", "arrays", "legends", "climate_cases", "base_case"] {
            if manifest.get(key).is_none() {
                return Err(format!("{} has no '{key}'", path.display()));
            }
        }
        let size = |v: &Value, what: &str| v.as_u64().map(|n| n as usize).ok_or_else(|| format!("{what} is not a count"));
        let cells = size(&manifest["cells"], "cells")?;
        let mut sizes: HashMap<&str, usize> = HashMap::from([
            ("N", cells),
            ("N+1", cells + 1),
            ("L", size(&manifest["land_cells"], "land_cells")?),
            ("H", size(&manifest["raster"]["height"], "raster.height")?),
            ("W", size(&manifest["raster"]["width"], "raster.width")?),
            ("C", manifest["climate_cases"].as_array().map_or(0, Vec::len)),
        ]);
        let mut arrays = BTreeMap::new();
        for (specs, required) in [(REQUIRED, true), (OPTIONAL, false)] {
            for &(key, dtype, shape) in specs {
                let Some(entry) = manifest["arrays"].get(key) else {
                    if required {
                        return Err(format!("the bundle lacks the array '{key}'"));
                    }
                    continue;
                };
                arrays.insert(key, read_array(&folder, entry, key, dtype, shape, &mut sizes)?);
            }
        }
        let mut bundle = Bundle { folder, manifest, arrays, land_row: vec![-1; cells], cells };
        let land: Vec<i32> = bundle.i32s("land_cells").to_vec();
        for (row, &cell) in land.iter().enumerate() {
            if cell < 0 || cell as usize >= cells {
                return Err("land_cells names a cell that does not exist".into());
            }
            bundle.land_row[cell as usize] = row as i32;
        }
        Ok(bundle)
    }

    pub fn radius_km(&self) -> f64 {
        self.manifest["radius_km"].as_f64().unwrap_or(6371.0)
    }

    /// The names in a legend (empty when the manifest has none).
    pub fn legend(&self, name: &str) -> Vec<&str> {
        self.manifest["legends"][name].as_array().map_or(Vec::new(), |a| a.iter().map(|v| v.as_str().unwrap_or("")).collect())
    }

    pub fn neighbours(&self, cell: usize) -> &[i32] {
        let offsets = self.i32s("neighbor_offsets");
        &self.i32s("neighbor_index")[offsets[cell] as usize..offsets[cell + 1] as usize]
    }

    /// Deeper consistency checks: the problems found (none when sound).
    pub fn check(&self) -> Vec<String> {
        let mut problems: Vec<String> = Vec::new();
        macro_rules! bad {
            ($condition:expr, $($message:tt)*) => {
                if $condition {
                    problems.push(format!($($message)*));
                }
            };
        }
        let n = self.cells;
        let (offsets, index) = (self.i32s("neighbor_offsets"), self.i32s("neighbor_index"));
        bad!(offsets[0] != 0 || offsets[n] as i64 != index.len() as i64 || offsets.windows(2).any(|w| w[1] < w[0]),
             "neighbor_offsets do not describe neighbor_index");
        bad!(index.iter().any(|&c| c < 0 || c as usize >= n), "neighbor_index out of range");
        if !problems.is_empty() {
            return problems;
        }
        let mut pairs = Vec::with_capacity(index.len());
        let mut back = Vec::with_capacity(index.len());
        for cell in 0..n {
            for &other in self.neighbours(cell) {
                pairs.push(cell as u64 * n as u64 + other as u64);
                back.push(other as u64 * n as u64 + cell as u64);
            }
        }
        pairs.sort_unstable();
        back.sort_unstable();
        bad!(pairs != back, "neighbours are not symmetric");

        let area: f64 = self.f32s("area_km2").iter().map(|&a| a as f64).sum();
        let sphere = 4.0 * std::f64::consts::PI * self.radius_km() * self.radius_km();
        bad!((area / sphere - 1.0).abs() > 0.02, "cell areas sum to {area:.3e} km2, the planet is {sphere:.3e}");
        let terrain = self.u8s("terrain");
        let land: Vec<i32> = (0..n).filter(|&c| terrain[c] == 1).map(|c| c as i32).collect();
        bad!(self.i32s("land_cells") != land.as_slice(), "land_cells does not match terrain");

        for key in ["temp_c", "precip_mm", "capacity", "elevation_m", "river_q"] {
            bad!(!self.f32s(key).iter().all(|v| v.is_finite()), "{key} holds values that are not numbers");
        }
        bad!(self.f32s("precip_mm").iter().any(|&v| v < 0.0), "precip_mm is negative somewhere");
        bad!(self.f32s("capacity").iter().any(|&v| v < 0.0), "capacity is negative somewhere");

        let down = self.i32s("river_to");
        if down.iter().any(|&d| d < -1 || d as i64 >= n as i64) {
            problems.push("river_to out of range".into());
        } else {
            let past = down.iter().enumerate()
                .any(|(c, &d)| d >= 0 && pairs.binary_search(&(c as u64 * n as u64 + d as u64)).is_err());
            bad!(past, "river_to points past a neighbour");
            // a cycle never reaches an end: follow every link by pointer doubling
            let mut end: Vec<usize> = down.iter().map(|&d| if d >= 0 { d as usize } else { n }).collect();
            end.push(n);
            for _ in 0..(usize::BITS - n.leading_zeros()) + 1 {
                end = end.iter().map(|&e| end[e]).collect();
            }
            bad!(end.iter().any(|&e| e != n), "river_to contains a cycle");
        }

        bad!(self.i32s("raster_cell").iter().any(|&c| c < 0 || c as usize >= n), "raster_cell out of range");
        let start = self.i32s("river_start");
        bad!(start.is_empty() || start[0] != 0 || start[start.len() - 1] as i64 != self.f32s("river_lat").len() as i64
                 || start.windows(2).any(|w| w[1] < w[0]),
             "river_start does not describe the river points");
        bad!(self.f32s("river_lon").len() != self.f32s("river_lat").len() || self.f32s("river_flow").len() != self.f32s("river_lat").len(),
             "the river arrays are not all the same length");
        let (picture, water) = (self.shape("raster_elevation_m"), self.shape("raster_water"));
        bad!(picture.len() != 2 || picture != water || picture.iter().any(|&d| d == 0),
             "the elevation and water pictures are not the same, non-empty shape");
        for key in ["koppen", "rock", "boundary", "staple", "lifestyle"] {
            let size = self.legend(key).len();
            bad!(self.u8s(key).iter().any(|&v| v as usize >= size), "{key} has codes beyond its legend");
        }
        for key in ROW_LEGENDS {
            if self.has(key) {
                bad!(self.shape(key)[0] != self.legend(key).len(), "{key} rows do not match its legend");
            }
        }
        for key in ["gem", "stone", "resource_reach", "cover_km", "wild_food", "fish_food", "ice_share"] {
            if self.has(key) {
                bad!(!self.f32s(key).iter().all(|&v| v.is_finite() && v >= 0.0),
                     "{key} holds values that are negative or not numbers");
            }
        }
        for key in ["temp_states", "rain_states", "state_dt", "deposit_size", "shelf_depth_m"] {
            if self.has(key) {
                bad!(!self.f32s(key).iter().all(|v| v.is_finite()), "{key} holds values that are not numbers");
            }
        }
        if self.has("rain_states") {
            bad!(self.f32s("rain_states").iter().any(|&v| v < 0.0), "rain_states is negative somewhere");
        }
        if self.has("deposit_size") {
            bad!(self.f32s("deposit_size").iter().any(|&v| !(0.0..=1.0).contains(&v)), "deposit_size is outside 0 to 1");
        }
        if self.has("shelf_depth_m") {
            bad!(self.f32s("shelf_depth_m").iter().any(|&v| v < 0.0), "shelf_depth_m is negative somewhere");
        }
        if self.has("temp_states") {
            bad!(!self.has("state_dt") || !self.has("rain_states"), "temp_states without state_dt and rain_states");
            if self.has("state_dt") {
                let dt = self.f32s("state_dt");
                bad!(dt.windows(2).any(|w| w[1] < w[0]), "state_dt is not in rising order");
                let zero: Vec<usize> = (0..dt.len()).filter(|&k| dt[k] == 0.0).collect();
                bad!(zero.len() != 1, "state_dt has no single 0 state (the bundle's own climate)");
                let (land, temp, states) = (self.i32s("land_cells"), self.f32s("temp_c"), self.f32s("temp_states"));
                if zero.len() == 1 && !land.is_empty() {
                    let first = zero[0] * land.len();
                    let off = land.iter().enumerate().any(|(row, &cell)| {
                        let year: f64 = (0..12).map(|m| temp[m * n + cell as usize] as f64).sum::<f64>() / 12.0;
                        (states[first + row] as f64 - year).abs() > 0.01
                    });
                    bad!(off, "the 0 climate state is not temp_c's year");
                }
            }
        }
        if let Some(planet) = self.manifest.get("planet").filter(|p| !p.is_null()) {
            bad!(["radius_km", "water_level", "tilt_deg"].iter().any(|k| planet.get(k).is_none()),
                 "manifest planet lacks radius_km, water_level or tilt_deg");
            if let Some(radius) = planet.get("radius_km").and_then(Value::as_f64) {
                bad!((radius - self.radius_km()).abs() > 1e-6, "manifest planet.radius_km differs from radius_km");
            }
        }
        if let Some(climate) = self.manifest.get("climate").filter(|c| !c.is_null()) {
            let keys = ["drawn", "greenhouse_wm2", "precip_scale", "rainfall", "shape", "temperature"];
            let whole = keys.iter().all(|k| climate.get(k).is_some());
            bad!(!whole, "manifest climate lacks one of {}", keys.join(", "));
            if whole {
                for key in ["temperature", "rainfall"] {
                    bad!(!climate[key].as_f64().is_some_and(|v| (-1.0..=1.0).contains(&v)),
                         "manifest climate.{key} is not a number from -1 to 1");
                }
                let drawn = &climate["drawn"];
                let differs = |k: &str| !drawn[k].is_null() && drawn[k].as_f64() != climate[k].as_f64();
                bad!(!drawn.is_null() && (!drawn.is_object() || differs("temperature") || differs("rainfall")),
                     "manifest climate.drawn differs from the climate's values");
                bad!(!climate["precip_scale"].as_f64().is_some_and(|v| v >= 0.0), "manifest climate.precip_scale is negative");
            }
        }
        if self.has("river_end") {
            bad!(self.u8s("river_end").iter().any(|&v| v > 2), "river_end has codes beyond 2");
        }
        let base = self.manifest["base_case"].as_i64().unwrap_or(-1);
        bad!(base < 0 || base as usize >= self.manifest["climate_cases"].as_array().map_or(0, Vec::len),
             "base_case out of range");
        problems
    }
}

fn read_array(folder: &Path, entry: &Value, key: &str, dtype: &str, shape: &[&'static str],
              sizes: &mut HashMap<&str, usize>) -> Result<Array, String> {
    let actual: Vec<usize> = entry["shape"]
        .as_array()
        .and_then(|a| a.iter().map(|v| v.as_u64().map(|n| n as usize)).collect())
        .ok_or_else(|| format!("'{key}' has no shape"))?;
    let found = entry["dtype"].as_str().unwrap_or("");
    if found != dtype {
        return Err(format!("'{key}' is {found}, expected {dtype}"));
    }
    if actual.len() != shape.len() {
        return Err(format!("'{key}' has shape {actual:?}, expected {shape:?}"));
    }
    for (&got, &want) in actual.iter().zip(shape) {
        let expected = match want.parse() {
            Ok(n) => n,
            // a size set by the manifest, or by the first array that uses it
            Err(_) => *sizes.entry(want).or_insert(got),
        };
        if got != expected {
            return Err(format!("'{key}' has shape {actual:?}: expected {want} = {expected}"));
        }
    }
    let name = entry["file"].as_str().unwrap_or("");
    if Path::new(name).file_name().and_then(|f| f.to_str()) != Some(name) {
        return Err(format!("'{key}' names a file outside the bundle"));
    }
    let width = match dtype {
        "uint8" => 1,
        "int16" => 2,
        _ => 4,
    };
    let want_bytes = actual.iter().product::<usize>() * width;
    let bytes = fs::read(folder.join(name)).map_err(|_| format!("{name}: missing bytes, expected {want_bytes}"))?;
    if bytes.len() != want_bytes {
        return Err(format!("{name}: {} bytes, expected {want_bytes}", bytes.len()));
    }
    let data = match dtype {
        "uint8" => Data::U8(bytes),
        "int16" => Data::I16(bytes.chunks_exact(2).map(|b| i16::from_le_bytes([b[0], b[1]])).collect()),
        "int32" => Data::I32(bytes.chunks_exact(4).map(|b| i32::from_le_bytes([b[0], b[1], b[2], b[3]])).collect()),
        _ => Data::F32(bytes.chunks_exact(4).map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]])).collect()),
    };
    Ok(Array { shape: actual, data })
}
