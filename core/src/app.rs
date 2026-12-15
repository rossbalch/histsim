//! The app's routes (`/api/app/*`, legacy/python/histsim/server.py `app_get` and `app_post`): settings, the library of worlds,
//! builds and previews, saved histories, and opening a world.

use std::sync::OnceLock;

use serde_json::{json, Value};

use crate::http::{Failure, Reply, Request, Response};
use crate::library::{self, Library};
use crate::rng::Stream;
use crate::scenario::Scenario;
use crate::server::App;

const SCHEMA: &str = include_str!("../data/schema.json");
const PRESETS: &str = include_str!("../data/presets.json");

fn said<T>(r: Result<T, String>) -> Result<T, Failure> {
    r.map_err(Failure::bad)
}

fn text(body: &Value, key: &str) -> String {
    body.get(key).and_then(Value::as_str).unwrap_or("").to_string()
}

impl App {
    fn library(&self) -> Result<&Library, Failure> {
        self.library.as_ref().ok_or_else(|| Failure::missing("this server has no world library (start it with --app)"))
    }

    pub(crate) fn app_get(&self, what: &str, r: &Request) -> Reply {
        match what {
            "schema" => return Ok(Response::of("application/json", SCHEMA.as_bytes().to_vec())),
            "presets" => return Ok(Response::of("application/json", PRESETS.as_bytes().to_vec())),
            "current" => {
                let open = self.open_now();
                return Ok(Response::json(&json!({"world": open.as_ref().and_then(|o| o.id.clone()), "open": open.is_some()})));
            }
            _ => {}
        }
        let lib = self.library()?;
        let id = r.get("id").unwrap_or("");
        match what {
            "worlds" => Ok(Response::json(&json!({"worlds": lib.list(), "home": lib.location()["path"]}))),
            "library" => Ok(Response::json(&lib.location())),
            "system" => Ok(Response::json(&json!({"memory_mb": library::system_memory_mb()}))),
            "world" => Ok(Response::json(&json!({"meta": said(lib.meta(id))?, "scenario": said(lib.data(id))?}))),
            "job" => Ok(Response::json(&said(lib.job(id))?.status())),
            "preview" => Ok(Response::json(&said(lib.preview_job(id))?.status())),
            "unique" => Ok(Response::json(&json!({"species": unique(r.int("count", 1)?, r.int("seed", 1)?)}))),
            "face" => {
                const HUES: [&str; 5] = ["blue", "green", "yellow", "purple", "red"];
                const MARKS: [&str; 14] = ["pointed_ears", "long_ears", "horns", "ram_horns", "antlers", "crest", "feathers", "tusks", "brow_ridge",
                    "third_eye", "slit_eyes", "scales", "markings", "mane"];
                let body = match r.get("body").unwrap_or("human") { b @ ("stout" | "slender" | "broad") => b, _ => "human" };
                let marks: Vec<String> = r.get("marks").unwrap_or("").split(',').filter(|m| MARKS.contains(m)).map(String::from).collect();
                let hue = r.get("hue").and_then(|h| HUES.iter().position(|x| *x == h));
                return Ok(Response::json(&json!({"svg": crate::portraits::face_sample(r.int("seed", 1)?, body, &marks, hue)})));
            }
            "sample" => Ok(Response::json(&self.language_sample(r.get("foundation").unwrap_or(""), r.int("seed", 1)?)?)),
            "histories" => Ok(Response::json(&json!({"histories": said(lib.histories(id))?}))),
            "thumbnail" => match lib.thumbnail(id) {
                Some(image) => Ok(Response::of("image/png", image).with("Cache-Control", "no-cache")),
                None => Err(Failure::missing("no picture")),
            },
            "preview_image" => match lib.preview_image(r.get("key").unwrap_or("")) {
                Some(image) => Ok(Response::of("image/png", image).with("Cache-Control", "max-age=86400")),
                None => Err(Failure::missing("no such picture")),
            },
            _ => Err(Failure::missing("not found")),
        }
    }

    pub(crate) fn app_post(&self, what: &str, body: &Value) -> Reply {
        if what == "check" {
            let mut data = body.get("scenario").cloned().unwrap_or_else(|| json!({}));
            if !data.is_object() {
                data = json!({});
            }
            if !data["world"].is_object() {
                data["world"] = json!({});
            }
            if data["world"].get("bundle").is_none() {
                data["world"]["bundle"] = json!("bundle");
            }
            let checked = strip_nulls(data);
            let result = toml::Table::try_from(&checked)
                .map_err(|e| e.to_string())
                .and_then(|t| Scenario::from_table(&t, &self.program.join("scenario.toml"), &self.program).map(|_| ()));
            return Ok(Response::json(&match result {
                Ok(()) => json!({"ok": true}),
                Err(e) => json!({"ok": false, "error": e}),
            }));
        }
        let lib = self.library()?;
        let wid = text(body, "id");
        let is_open = |id: &str| self.open_now().is_some_and(|o| o.id.as_deref() == Some(id));
        let json_of = |v: Value| Ok(Response::json(&v));
        match what {
            "create" => json_of(said(lib.create(&text(body, "name"), body.get("scenario").unwrap_or(&Value::Null), body.get("planet").and_then(Value::as_str)))?),
            "update" => {
                if is_open(&wid) {
                    self.close_world();
                }
                json_of(said(lib.update(&wid, body.get("scenario").unwrap_or(&Value::Null)))?)
            }
            "rename" => json_of(said(lib.rename(&wid, &text(body, "name")))?),
            "duplicate" => json_of(said(lib.duplicate(&wid, body.get("name").and_then(Value::as_str)))?),
            "delete" => {
                if is_open(&wid) {
                    self.close_world();
                }
                said(lib.delete(&wid))?;
                json_of(json!({"deleted": wid}))
            }
            "build" => {
                if is_open(&wid) {
                    self.close_world();
                }
                let example = lib.example_for(&wid);
                json_of(said(lib.build(&wid, example))?.status())
            }
            "preview" => {
                if lib.any_building() {
                    return Err(Failure::bad("a world is being built: previews wait until it is done"));
                }
                let build = body.get("build").filter(|b| b.is_object()).ok_or_else(|| Failure::bad("preview needs the planet's settings"))?;
                json_of(said(lib.start_preview(build))?.status())
            }
            "history_save" => {
                let o = self.open_now().filter(|o| o.id.is_some()).ok_or_else(|| Failure::bad("no world of the library is open"))?;
                let id = o.id.clone().unwrap_or_default();
                let auto = body.get("auto").and_then(Value::as_bool).unwrap_or(false);
                // "state": the history's state is saved too, so that it opens at once but the file is bigger; "recipe": only
                // what it was made from, small, played again to its year when opened. A save of the window's own is "state".
                let with_state = match body.get("kind").and_then(Value::as_str) {
                    Some("state") => true,
                    Some("recipe") => false,
                    None => auto,
                    Some(_) => return Err(Failure::bad("kind is \"state\" or \"recipe\"")),
                };
                let (save, state) = if with_state {
                    let (s, z) = o.runner.save_with_state()?;
                    (s, Some(z))
                } else {
                    (o.runner.save()?, None)
                };
                let year = save["year"].as_i64().unwrap_or(0);
                let name = if auto { "Autosave".to_string() } else { text(body, "name") };
                let old: Vec<String> = if auto {
                    said(lib.histories(&id))?.iter().filter(|h| h["name"] == "Autosave").filter_map(|h| h["id"].as_str().map(String::from)).collect()
                } else {
                    Vec::new()
                };
                let saved = said(lib.save_history_with(&id, &save.to_string(), &name, year, state.as_deref()))?;
                for h in old {
                    let _ = lib.delete_history(&id, &h);
                }
                json_of(saved)
            }
            "history_load" => {
                let o = self.open_now().filter(|o| o.id.is_some()).ok_or_else(|| Failure::bad("no world of the library is open"))?;
                let t = said(lib.history_text(o.id.as_deref().unwrap_or(""), &text(body, "history")))?;
                let save: Value = serde_json::from_str(&t).map_err(|e| Failure::bad(format!("this saved history is damaged: {e}")))?;
                let state = lib.history_state(o.id.as_deref().unwrap_or(""), &text(body, "history"));
                o.runner.resume_with(&save, state)?;
                json_of(o.runner.status())
            }
            "history_delete" => {
                let id = self.open_now().and_then(|o| o.id.clone()).unwrap_or(wid);
                said(lib.delete_history(&id, &text(body, "history")))?;
                json_of(json!({"deleted": body.get("history")}))
            }
            "cancel_previews" => {
                lib.cancel_previews();
                json_of(json!({"cancelled": true}))
            }
            "cancel" => {
                let job = said(lib.job(&text(body, "job")))?;
                job.cancel();
                json_of(job.status())
            }
            "open" => {
                let meta = said(lib.meta(&wid))?;
                if meta["state"] != "ready" {
                    return Err(Failure::bad("this world is not built yet"));
                }
                let sc = said(lib.scenario(&wid))?;
                said(self.open_world(sc, Some(&wid)))?;
                json_of(json!({"world": wid, "open": true}))
            }
            "close" => {
                self.close_world();
                json_of(json!({"world": null, "open": false}))
            }
            "library" => {
                self.close_world();
                json_of(said(lib.choose_home(&text(body, "path"), body.get("move").and_then(Value::as_bool).unwrap_or(false)))?)
            }
            _ => Err(Failure::missing("not found")),
        }
    }

    /// A few invented nouns and names in the style of a founding language, spelt as that language's people would.
    fn language_sample(&self, name: &str, seed: i64) -> Result<Value, Failure> {
        // (kept once read; a failed read is tried again next time, not remembered)
        static LIBRARY: OnceLock<crate::foundations::Library> = OnceLock::new();
        let lib = match LIBRARY.get() {
            Some(l) => l,
            None => {
                let file = self.program.join("core").join("data").join("foundations.json");
                let text = std::fs::read_to_string(&file).map_err(|e| Failure::internal(format!("{}: {e}", file.display())))?;
                let parsed = serde_json::from_str(&text).map_err(|e| Failure::internal(e.to_string()))?;
                let made = crate::foundations::Library::new(parsed).map_err(Failure::internal)?;
                LIBRARY.get_or_init(|| made)
            }
        };
        let fd = crate::foundations::Foundation::new(lib, name).ok_or_else(|| Failure::bad(format!("no such language {name}")))?;
        let mut rng = Stream::new(seed, "sample", 0, 0);
        let mut draw = |name_form: bool| -> Vec<String> {
            let mut out: Vec<String> = Vec::new();
            for _ in 0..40 {
                if let Some(w) = fd.draw(lib, &mut rng, "N", 3, 8) {
                    let spelt = crate::spelling::spell(&w, Some(fd.name()), name_form);
                    let spelt = if name_form { crate::spelling::tidy_name(&spelt) } else { spelt };
                    if !spelt.is_empty() && !out.contains(&spelt) {
                        out.push(spelt);
                    }
                }
            }
            out.truncate(6);
            out
        };
        let words = draw(false);
        let names = draw(true);
        Ok(json!({"foundation": name, "words": words, "names": names}))
    }
}

fn strip_nulls(v: Value) -> Value {
    match v {
        Value::Object(m) => Value::Object(m.into_iter().filter(|(_, x)| !x.is_null()).map(|(k, x)| (k, strip_nulls(x))).collect()),
        Value::Array(a) => Value::Array(a.into_iter().map(strip_nulls).collect()),
        other => other,
    }
}

// ── made-up peoples (legacy/python/histsim/species_gen.py) ──

type Home = (&'static str, [i64; 4], [i64; 4], [i64; 4], Value);

fn homes() -> Vec<Home> {
    vec![
        ("river lands", [-4, 10, 24, 32], [200, 600, 1800, 3500], [-100, 0, 900, 2500], json!({"knacks": {"Crops/Food": 1.2}})),
        ("open grassland", [-10, 2, 18, 28], [100, 250, 700, 1200], [0, 200, 1800, 3500], json!({"movement": 1.5, "knacks": {"Animals/Mount": 1.4}})),
        ("deserts", [10, 20, 32, 42], [0, 50, 350, 900], [-100, 0, 1200, 2800], json!({"knacks": {"Minerals/Stone": 1.2}})),
        ("rainforest", [16, 22, 30, 36], [1200, 1800, 4000, 7000], [-50, 0, 900, 2000], json!({"knacks": {"Crops/Medicine": 1.4, "Natural Resources/Wood": 1.2}})),
        ("marshes", [0, 12, 26, 34], [600, 1000, 2800, 5000], [-100, -20, 200, 700], json!({"knacks": {"Crops/Food": 1.2}})),
        ("high mountains", [-14, -2, 16, 26], [100, 400, 1800, 3500], [500, 1500, 3500, 5500], json!({"delving": 0.7, "movement": 0.6, "knacks": {"Minerals/Metal": 1.3, "Minerals/Stone": 1.3}})),
        ("the cold north and south", [-25, -10, 8, 18], [50, 200, 900, 1800], [-50, 0, 1200, 3000], json!({"warlike": 1.2})),
        ("cool woodland", [-6, 6, 18, 28], [500, 900, 2000, 3500], [-50, 0, 1200, 2800], json!({"knacks": {"Natural Resources/Wood": 1.3}})),
        ("coasts and islands", [-2, 12, 26, 34], [300, 800, 2500, 4500], [-100, 0, 200, 800], json!({"seafaring": 1.5, "knacks": {"Sea": 1.5}})),
    ]
}

fn round2(x: f64) -> f64 {
    (x * 100.0).round() / 100.0
}

/// `count` made-up peoples (the same seed, the same peoples).
fn unique(count: i64, seed: i64) -> Vec<Value> {
    let mut rng = Stream::new(seed, "unique-peoples", 0, 0);
    let uni = |lo: f64, hi: f64, rng: &mut Stream| lo + (hi - lo) * rng.random();
    let hues = ["blue", "green", "yellow", "purple", "red"];
    let lives: [(i64, f64); 6] = [(35, 1.5), (50, 1.2), (70, 1.0), (110, 0.75), (200, 0.55), (320, 0.45)];
    let builds = ["human", "stout", "slender", "broad"];
    let head = ["horns", "ram_horns", "antlers", "crest", "feathers", "", ""];
    let ears = ["pointed_ears", "long_ears", "", ""];
    let face = ["tusks", "brow_ridge", "third_eye", "slit_eyes", "markings", "scales", "mane"];
    let table = homes();
    (0..count.clamp(0, 6))
        .map(|k| {
            let (where_, temp, rain, height, extra) = table[rng.below(table.len() as u64) as usize].clone();
            let shift = rng.below(5) as i64 - 2;
            let wetter = uni(0.85, 1.15, &mut rng);
            let (lifespan, growth) = lives[rng.below(lives.len() as u64) as usize];
            let founders = [1, 2, 2, 3][rng.below(4) as usize];
            let mut marks: Vec<&str> = [head[rng.below(7) as usize], ears[rng.below(4) as usize]].into_iter().filter(|m| !m.is_empty()).collect();
            let want = if marks.len() > 1 { 1 } else { 2 };
            let mut pool = face.to_vec();
            for _ in 0..want {
                marks.push(pool.remove(rng.below(pool.len() as u64) as usize));
            }
            let hued = rng.random() < 0.55;
            let body = builds[rng.below(4) as usize];
            let woody = where_.contains("wood") || where_.contains("forest");
            // how its settlements are drawn follows from the home it was made for (no draw is spent on it)
            let style = match where_ {
                "open grassland" => "steppe",
                "deserts" => "desert",
                "rainforest" | "cool woodland" => "sylvan",
                "marshes" | "coasts and islands" => "tide",
                "high mountains" => "delve",
                _ => "common",
            };
            let mut row = json!({"id": format!("unique{:06x}", rng.below(1 << 24)), "name": format!("Unique people {}", k + 1),
                "unique": true, "fantasy": true, "style": style, "about": format!("At home in {where_}."), "body": body, "marks": marks,
                "temperature_c": temp.iter().map(|t| t + shift).collect::<Vec<_>>(),
                "rain_mm": rain.iter().map(|&v| ((v as f64 * wetter / 10.0).round() * 10.0) as i64).collect::<Vec<_>>(),
                "elevation_m": height, "growth": growth, "lifespan": lifespan,
                "movement": round2(uni(0.6, 1.3, &mut rng)),
                "clearing": round2(if woody { uni(0.05, 0.4, &mut rng) } else { uni(0.3, 1.6, &mut rng) }),
                "farming": round2(uni(0.4, 1.2, &mut rng)), "warlike": round2(uni(0.7, 1.3, &mut rng)),
                "magic_affinity": round2(uni(0.05, 0.9, &mut rng)), "delving": round2(uni(0.0, 0.25, &mut rng)),
                "founders": founders, "hues": if hued { json!(hues) } else { json!([]) },
                "hue_chance": if hued { 0.7 } else { 0.0 }, "foundations": vec!["random"; founders as usize]});
            if let Some(extra) = extra.as_object() {
                for (key, value) in extra {
                    row[key] = value.clone();
                }
            }
            if growth < 0.8 {
                row["found_size"] = json!(0.3);
                row["found_farming"] = json!(0.0);
                row["unity"] = json!(0.2);
                row["span"] = json!(0.6);
            }
            row
        })
        .collect()
}
