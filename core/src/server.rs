//! The routes (legacy/python/histsim/server.py): the screens' files, the world's arrays, and the views of a history.
//! A single open world for now; the library, builds and the rest of the views are ported route by route
//! (docs/server-plan.md).

use std::path::PathBuf;
use std::sync::{Arc, RwLock};

use serde_json::Value;

use crate::bundle::Bundle;
use crate::http::{Failure, Handler, Reply, Request, Response};
use crate::layers;
use crate::library::Library;
use crate::runner::Runner;
use crate::scenario::Scenario;

const STATIC: [(&str, &str, &str); 23] = [
    ("/", "index.html", "text/html; charset=utf-8"),
    ("/app.js", "app.js", "text/javascript; charset=utf-8"),
    ("/history.js", "history.js", "text/javascript; charset=utf-8"),
    ("/extras.js", "extras.js", "text/javascript; charset=utf-8"),
    ("/style.css", "style.css", "text/css; charset=utf-8"),
    ("/start", "start.html", "text/html; charset=utf-8"),
    ("/start.js", "start.js", "text/javascript; charset=utf-8"),
    ("/wizard.js", "wizard.js", "text/javascript; charset=utf-8"),
    ("/start.css", "start.css", "text/css; charset=utf-8"),
    ("/pages.js", "pages.js", "text/javascript; charset=utf-8"),
    ("/navtools.js", "navtools.js", "text/javascript; charset=utf-8"),
    ("/detail.js", "detail.js", "text/javascript; charset=utf-8"),
    ("/projection.js", "projection.js", "text/javascript; charset=utf-8"),
    ("/chronicle", "chronicle.html", "text/html; charset=utf-8"),
    ("/chronicle.js", "chronicle.js", "text/javascript; charset=utf-8"),
    ("/town", "town.html", "text/html; charset=utf-8"),
    ("/town.js", "town.js", "text/javascript; charset=utf-8"),
    ("/atlas", "atlas.html", "text/html; charset=utf-8"),
    ("/atlas.js", "atlas.js", "text/javascript; charset=utf-8"),
    ("/atlas-export.js", "atlas-export.js", "text/javascript; charset=utf-8"),
    ("/regionbox.js", "regionbox.js", "text/javascript; charset=utf-8"),
    ("/lore.js", "lore.js", "text/javascript; charset=utf-8"),
    ("/symbols.json", "symbols.json", "application/json; charset=utf-8"),
];

const ARRAYS: [&str; 9] = [
    "raster_cell", "raster_elevation_m", "raster_water", "river_start", "river_lat", "river_lon", "river_flow", "lat",
    "lon",
];

/// An open world: its summary, its bundle for the layers, and its history.
pub struct Open {
    pub world: Value,
    pub bundle: Bundle,
    pub runner: Runner,
    pub id: Option<String>,
}

pub struct App {
    web: PathBuf,
    pub(crate) program: PathBuf,
    pub(crate) library: Option<Library>,
    open: RwLock<Option<Arc<Open>>>,
}

impl App {
    /// One world given at the start (the command line): no library.
    pub fn new(scenario: Scenario, folder: PathBuf) -> Result<Self, String> {
        let app = Self { web: folder.join("web"), program: folder, library: None, open: RwLock::new(None) };
        app.open_world(scenario, None)?;
        Ok(app)
    }

    /// The app: a library of worlds, none open.
    pub fn with_library(folder: PathBuf, home: Option<PathBuf>) -> Result<Self, String> {
        let library = Library::new(folder.clone(), home)?;
        Ok(Self { web: folder.join("web"), program: folder, library: Some(library), open: RwLock::new(None) })
    }

    pub(crate) fn open_world(&self, scenario: Scenario, id: Option<&str>) -> Result<(), String> {
        // the new world is opened and checked before the old one is let go, so a bad one leaves the old one open
        let bundle = Bundle::open(&scenario.bundle)?;
        let problems = bundle.check();
        if !problems.is_empty() {
            return Err(format!("the built world has problems: {}", problems.iter().take(3).cloned().collect::<Vec<_>>().join("; ")));
        }
        self.close_world();
        let mut world = world_summary(&scenario, &bundle);
        world["library"] = id.map_or(Value::Null, |i| Value::String(i.into()));
        if let (Some(lib), Some(i)) = (&self.library, id) {
            if let Ok(meta) = lib.meta(i) {
                world["name"] = meta["name"].clone();
            }
        }
        let runner = Runner::new(scenario, self.program.clone());
        *self.open.write().unwrap() = Some(Arc::new(Open { world, bundle, runner, id: id.map(String::from) }));
        Ok(())
    }

    pub(crate) fn close_world(&self) {
        let old = self.open.write().unwrap().take();
        if let Some(o) = old {
            o.runner.close();
        }
    }

    pub(crate) fn open_now(&self) -> Option<Arc<Open>> {
        self.open.read().unwrap().clone()
    }

    fn open(&self) -> Result<Arc<Open>, Failure> {
        self.open_now().ok_or_else(Failure::no_world)
    }

    /// The shown history's frame and another branch's, of the latest year both recorded.
    fn both(runner: &Runner, other: usize, year: Option<i64>) -> Result<(Arc<crate::frames::Frame>, Arc<crate::frames::Frame>), Failure> {
        let mine = runner.frame_at(year)?;
        let mine_frames = runner.frames_snapshot();
        let (a, b) = (mine.year, other);
        let out = runner.ask_other(b, move |_, _, theirs| {
            let last = theirs.keys().rev().find(|y| **y <= a && mine_frames.contains_key(y)).copied().unwrap_or(0);
            Ok(serde_json::json!(last))
        })?;
        let last = out.as_i64().unwrap_or(0);
        let mine = runner.frames_snapshot().get(&last).cloned().ok_or_else(|| Failure::bad("no shared year recorded"))?;
        let theirs_year = last;
        let got = std::sync::Arc::new(std::sync::Mutex::new(None));
        let sink = got.clone();
        runner.ask_other(b, move |_, _, theirs| {
            *sink.lock().unwrap() = theirs.get(&theirs_year).cloned();
            Ok(serde_json::json!(null))
        })?;
        let theirs = got.lock().unwrap().take().ok_or_else(|| Failure::bad("no shared year recorded"))?;
        Ok((mine, theirs))
    }

    fn year(r: &Request) -> Result<Option<i64>, Failure> {
        match r.get("year") {
            None => Ok(None),
            Some(_) => r.int("year", 0).map(Some),
        }
    }

    fn history(&self, what: &str, r: &Request) -> Reply {
        let o = self.open()?;
        let year = Self::year(r)?;
        match what {
            "status" => Ok(Response::json(&o.runner.status())),
            "layer" => {
                let (key, species) = (r.get("key").unwrap_or(""), r.int("species", -1)?);
                if key == "difference" {
                    let Some(other) = r.get("other") else { return Err(Failure::bad("choose a branch to compare with")) };
                    let other: usize = other.parse().map_err(|_| Failure::bad("other must be a branch number"))?;
                    let (mine, theirs) = Self::both(&o.runner, other, year)?;
                    return Ok(floats(&mine.layer_against(key, species, Some(&theirs)).map_err(Failure::bad)?));
                }
                let frame = o.runner.frame_at(year)?;
                let values = frame.layer(key, species).map_err(|m| Failure::bad(m))?;
                Ok(floats(&values))
            }
            "compare" => {
                let other = r.int("other", -1)?;
                if other < 0 {
                    return Err(Failure::bad("choose a branch to compare with"));
                }
                let (mine, theirs) = Self::both(&o.runner, other as usize, year)?;
                let v = o.runner.ask_other(other as usize, move |e, there, _| Ok(crate::views::compare(e, there, &mine, &theirs)))?;
                Ok(Response::json(&v))
            }
            "events" => {
                let v = o.runner.ask(move |e| Ok(crate::views::events(e, year, 400)))?;
                Ok(Response::json(&v))
            }
            "realms" => {
                let frame = o.runner.frame_at(year)?;
                Ok(Response::json(&crate::views::realms(&frame).map_err(Failure::bad)?))
            }
            "faiths" => {
                let frame = o.runner.frame_at(year)?;
                let v = o.runner.ask(move |e| crate::views::faiths(e, &frame).map_err(Failure::bad))?;
                Ok(Response::json(&v))
            }
            "realm" => {
                let id = r.int("id", -1)?;
                if id < 0 {
                    return Err(Failure::bad("no such realm"));
                }
                let frame = o.runner.frame_at(year)?;
                let v = o.runner.ask(move |e| crate::views::realm(e, &frame, id as usize).map_err(Failure::bad))?;
                Ok(Response::json(&v))
            }
            "languages" => Ok(Response::json(&crate::views::languages(&*o.runner.frame_at(year)?))),
            "tree" => Ok(Response::json(&o.runner.ask(move |e| Ok(crate::views::tree(e)))?)),
            "land" => Ok(Response::json(&crate::views::land(&*o.runner.frame_at(year)?))),
            "place" => {
                let cell = r.int("cell", -1)?;
                let frame = o.runner.frame_at(year)?;
                let v = o.runner.ask(move |e| crate::views::place(e, &frame, cell).map_err(Failure::bad))?;
                Ok(Response::json(&v))
            }
            "words" => {
                let ids: Vec<i64> = r.get("ids").unwrap_or("").split(',').filter(|x| !x.is_empty())
                    .map(|x| x.trim().parse().map_err(|_| Failure::bad("ids must be whole numbers"))).collect::<Result<_, _>>()?;
                let count = r.int("count", 40)?.clamp(1, 250) as usize;
                let v = o.runner.ask(move |e| crate::views::words(e, &ids, count).map_err(Failure::bad))?;
                Ok(Response::json(&v))
            }
            "export" => {
                let (lat, lon, radius) = (r.float("lat")?, r.float("lon")?, if r.get("radius").is_some() { r.float("radius")? } else { 300.0 });
                let frame = o.runner.frame_at(year)?;
                let frames = o.runner.frames_snapshot();
                let (name, body) = o.runner.ask_bytes(move |e| crate::region::export(e, &frame, frames, lat, lon, radius, year).map_err(Failure::bad))?;
                Ok(Response::of("application/zip", body).with("Content-Disposition", &format!("attachment; filename=\"{name}\"")))
            }
            "dictionary" => {
                let id = r.int("id", -1)?;
                let (name, body) = o.runner.ask_bytes(move |e| crate::dictionary::zip(e, id).map_err(Failure::bad))?;
                Ok(Response::of("application/zip", body).with("Content-Disposition", &format!("attachment; filename=\"{name}\"")))
            }
            "phrase" => {
                let (id, text) = (r.int("id", -1)?, r.get("text").unwrap_or("").to_string());
                let v = o.runner.ask(move |e| crate::views::phrase(e, id, &text).map_err(Failure::bad))?;
                Ok(Response::json(&v))
            }
            "wealth" => {
                let frame = o.runner.frame_at(year)?;
                Ok(floats(&crate::views::wealth(&frame).map_err(Failure::bad)?))
            }
            "economy" => {
                let frame = o.runner.frame_at(year)?;
                Ok(Response::json(&o.runner.ask(move |e| Ok(crate::views::economy(e, &frame)))?))
            }
            "tech_places" => {
                let (frame, tech) = (o.runner.frame_at(year)?, r.get("tech").unwrap_or("").to_string());
                Ok(Response::json(&o.runner.ask(move |e| crate::views::tech_places(e, &frame, &tech).map_err(Failure::bad))?))
            }
            "place_economy" => {
                let (frame, id) = (o.runner.frame_at(year)?, r.int("settlement", -1)?);
                if id < 0 {
                    return Err(Failure::bad("no such settlement"));
                }
                Ok(Response::json(&o.runner.ask(move |e| crate::views::place_economy(e, &frame, id as usize).map_err(Failure::bad))?))
            }
            "climate" => {
                let frame = o.runner.frame_at(year)?;
                Ok(Response::json(&o.runner.ask(move |e| Ok(crate::views::climate(e, &frame)))?))
            }
            "regimes" => {
                let frame = o.runner.frame_at(year)?;
                Ok(Response::json(&o.runner.ask(move |e| Ok(crate::views::regime_strip(e, &frame)))?))
            }
            "regime_layer" => {
                let frame = o.runner.frame_at(year)?;
                Ok(floats(&crate::views::regime_values(&frame).map_err(Failure::bad)?))
            }
            "society" => {
                let (lat, lon, deg) = (r.float("lat")?, r.float("lon")?, r.float("deg")?);
                let only = r.int("species", -1)?;
                let frame = o.runner.frame_at(year)?;
                Ok(Response::json(&o.runner.ask(move |e| crate::society::society(e, &frame, lat, lon, deg, only).map_err(Failure::bad))?))
            }
            "marks" => {
                let frame = o.runner.frame_at(year)?;
                Ok(Response::json(&o.runner.ask(move |e| Ok(crate::views::marks(e, &frame)))?))
            }
            "life" => {
                let frame = o.runner.frame_at(year)?;
                Ok(Response::json(&o.runner.ask(move |e| Ok(crate::views::life(e, &frame)))?))
            }
            "cards" => {
                let frame = o.runner.frame_at(year)?;
                let (calling, rarity, species) = (r.get("calling").filter(|x| !x.is_empty()).map(String::from),
                    r.get("rarity").filter(|x| !x.is_empty()).map(String::from), r.get("species").filter(|x| !x.is_empty()).map(String::from));
                let most = r.int("most", 60)?.clamp(1, 300) as usize;
                Ok(Response::json(&o.runner.ask(move |e| Ok(crate::views::cards(e, &frame, calling.as_deref(), rarity.as_deref(), species.as_deref(), most)))?))
            }
            "card" => {
                let (frame, id) = (o.runner.frame_at(year)?, r.int("id", -1)?);
                if id < 0 {
                    return Err(Failure::bad("no such character"));
                }
                Ok(Response::json(&o.runner.ask(move |e| crate::views::card(e, &frame, id as usize).map_err(Failure::bad))?))
            }
            "portrait" => {
                let (id, size) = (r.int("id", -1)?, r.int("size", 120)?);
                if id < 0 {
                    return Err(Failure::bad("no such character"));
                }
                let svg = o.runner.ask_bytes(move |e| Ok((String::new(), crate::views::portrait(e, id as usize, size).map_err(Failure::bad)?.into_bytes())))?;
                Ok(Response::of("image/svg+xml", svg.1))
            }
            "sites" => {
                let kind = r.get("kind").unwrap_or("").to_string();
                Ok(Response::json(&o.runner.ask(move |e| e.sites(&kind).map_err(Failure::bad))?))
            }
            "seafaring" => {
                let frame = o.runner.frame_at(year)?;
                Ok(Response::json(&o.runner.ask(move |e| Ok(crate::views::seafaring(e, &frame)))?))
            }
            "chronicle" => {
                let realm = if r.get("realm").is_some() { Some(r.int("realm", 0)?.max(0) as usize) } else { None };
                let most = r.int("most", 200)?.clamp(1, 1000) as usize;
                let v = o.runner.ask(move |e| crate::views::chronicle(e, year, realm, most).map_err(Failure::bad))?;
                Ok(Response::json(&v))
            }
            "story" => {
                let id = r.int("settlement", -1)?;
                if id < 0 {
                    return Err(Failure::bad("no such settlement"));
                }
                let frame = o.runner.frame_at(year)?;
                let v = o.runner.ask(move |e| crate::views::story(e, &frame, id as usize).map_err(Failure::bad))?;
                Ok(Response::json(&v))
            }
            "network" => {
                let frame = o.runner.frame_at(year)?;
                let v = o.runner.ask(move |e| Ok(crate::views::network(e, &frame)))?;
                Ok(Response::json(&v))
            }
            "regionmap" => {
                // a painted map of a window of the world in an A-series ratio: centre, width in km, portrait or landscape
                let (lat, lon, width_km) = (r.float("lat")?, r.float("lon")?, r.float("width_km")?);
                let portrait = r.get("portrait") == Some("1");
                let frame = o.runner.frame_at(year)?;
                let when = frame.year;
                let (_, body) = o.runner.ask_bytes(move |e| {
                    let svg = crate::regionmap::draw(e, Some(&*frame), &crate::regionmap::Window { lat, lon, width_km, portrait, year: when }).map_err(Failure::bad)?;
                    Ok(("region-map.svg".to_string(), svg.into_bytes()))
                })?;
                Ok(Response::of("image/svg+xml", body))
            }
            "town" => {
                let id = r.int("settlement", -1)?;
                if id < 0 {
                    return Err(Failure::bad("no such settlement"));
                }
                let (frame, frames) = (o.runner.frame_at(year)?, o.runner.frames_snapshot());
                let v = o.runner.ask(move |e| crate::townview::spec_of(e, &frames, &frame, id as usize).map_err(Failure::bad))?;
                let svg = crate::townplan::draw(&v["spec"]);
                let mut about = v["about"].clone();
                about["svg"] = serde_json::Value::String(svg);
                Ok(Response::json(&about))
            }
            other => Err(Failure::bad(format!("the Rust server has no view called {other:?} yet"))),
        }
    }
}

impl Handler for App {
    fn handle(&self, r: Request) -> Reply {
        if r.method == "POST" {
            if let Some(what) = r.path.strip_prefix("/api/app/") {
                return self.app_post(what, &r.json()?);
            }
            if r.path != "/api/history/control" {
                return Err(Failure::missing("not found"));
            }
            let o = self.open()?;
            o.runner.control(&r.json()?)?;
            return Ok(Response::json(&o.runner.status()));
        }
        if r.path == "/" && self.library.is_some() && self.open_now().is_none() {
            let body = std::fs::read(self.web.join("start.html")).map_err(|e| Failure::internal(format!("start.html: {e}")))?;
            return Ok(Response::of("text/html; charset=utf-8", body));
        }
        if let Some((_, name, kind)) = STATIC.iter().find(|(p, _, _)| *p == r.path) {
            let body = std::fs::read(self.web.join(name)).map_err(|e| Failure::internal(format!("{name}: {e}")))?;
            return Ok(Response::of(kind, body));
        }
        if let Some(what) = r.path.strip_prefix("/api/app/") {
            return self.app_get(what, &r);
        }
        if let Some(what) = r.path.strip_prefix("/api/history/") {
            return self.history(what, &r);
        }
        if !r.path.starts_with("/api/") {
            return Err(Failure::missing("not found"));
        }
        let o = self.open()?;
        match r.path.as_str() {
            "/api/world" => return Ok(Response::json(&o.world)),
            "/api/layer" => {
                let case = if r.get("case").is_some() { Some(r.int("case", 0)?) } else { None };
                let v = layers::values(&o.bundle, r.get("key").unwrap_or(""), r.int("month", -1)?, case,
                                       r.int("mask", 15)?, r.int("index", 0)?)?;
                return Ok(floats(&v));
            }
            "/api/wind" => return Ok(floats(&layers::wind(&o.bundle, r.int("month", -1)?)?)),
            "/api/cell" => return Ok(Response::json(&layers::describe(&o.bundle, r.int("id", -1)?)?)),
            "/api/total" => {
                let case = if r.get("case").is_some() { Some(r.int("case", 0)?) } else { None };
                let people = layers::totals(&o.bundle, case, r.int("mask", 15)?)?;
                return Ok(Response::json(&serde_json::json!({"people": people})));
            }
            _ => {}
        }
        if let Some(key) = r.path.strip_prefix("/api/").filter(|k| ARRAYS.contains(k)) {
            return o.bundle.raw(key).map(Response::bytes).ok_or_else(|| Failure::missing("not found"));
        }
        Err(Failure::missing("not found"))
    }

    fn close(&self) {
        if let Some(lib) = &self.library {
            lib.stop_all();
        }
        self.close_world();
    }
}

pub fn serve(scenario: Scenario, folder: PathBuf, port: u16) -> Result<(), String> {
    run(Arc::new(App::new(scenario, folder)?), port)
}

/// The app: a library of worlds (in `home`, or the usual place), none open.
pub fn serve_app(folder: PathBuf, home: Option<PathBuf>, port: u16) -> Result<(), String> {
    run(Arc::new(App::with_library(folder, home)?), port)
}

fn run(app: Arc<App>, port: u16) -> Result<(), String> {
    let server = crate::http::Server::bind(port).map_err(|e| e.to_string())?;
    println!("http://127.0.0.1:{}", server.port);
    server.run(app);
    Ok(())
}

fn floats(v: &[f32]) -> Response {
    Response::bytes(v.iter().flat_map(|x| x.to_le_bytes()).collect())
}

/// What the screens read of the open world (world_summary in server.py).
pub fn world_summary(sc: &Scenario, b: &Bundle) -> Value {
    use serde_json::json;
    let m = &b.manifest;
    let mut planet = json!({"radius_km": 6371.0, "water_level": null, "tilt_deg": 23.4});
    planet["radius_km"] = json!(m.get("radius_km").and_then(Value::as_f64).unwrap_or(6371.0));
    if let Some(p) = m.get("planet").and_then(Value::as_object) {
        for (k, v) in p {
            planet[k] = v.clone();
        }
    }
    let name = m.get("name").cloned().unwrap_or_else(|| json!(b.folder.file_name().map(|n| n.to_string_lossy().into_owned())));
    json!({
        "name": name, "cells": b.cells, "land_cells": m["land_cells"], "raster": m["raster"],
        "radius_km": planet["radius_km"], "generator": m.get("generator").cloned().unwrap_or(json!({})),
        "notes": m.get("notes").cloned().unwrap_or(json!([])), "layers": layers::catalogue(b),
        "climate_cases": m["climate_cases"], "base_case": m["base_case"],
        "techniques": m.get("techniques").cloned().unwrap_or(json!(["flood", "canal", "terrace", "raised"])),
        "hotspots": m.get("hotspots").cloned().unwrap_or(json!([])),
        "scenario": {
            "file": sc.path.file_name().map(|n| n.to_string_lossy().into_owned()),
            "magic": {"enabled": sc.magic.enabled, "abundance": sc.magic.abundance, "strength": sc.magic.strength,
                "cost": sc.magic.cost, "volatility": sc.magic.volatility},
            "events": {"director": sc.events.director, "rate": sc.events.rate},
            "languages": {"origin": sc.languages.origin, "change_rate": sc.languages.change_rate},
            "time": {"years": sc.time.years, "snapshot_every": sc.time.snapshot_every, "seed": sc.time.seed},
            "trade": {"enabled": sc.trade},
            "seafaring": {"enabled": sc.seafaring.enabled, "rate": sc.seafaring.rate},
            "kingdoms": {"enabled": sc.kingdoms.enabled, "rate": sc.kingdoms.rate, "war": sc.kingdoms.war, "faiths": sc.kingdoms.faiths},
            "mining": {"enabled": sc.mining.enabled, "rate": sc.mining.rate},
            "economy": sc.economy.enabled, "climate": sc.climate.enabled, "characters": sc.characters.enabled,
            "politics": sc.politics.enabled && sc.kingdoms.enabled,
            "species": sc.species.iter().map(|s| &s.name).collect::<Vec<_>>(),
            "fantasy": sc.every.iter().filter(|x| x.fantasy).map(|x| json!({"id": x.id, "name": x.name,
                "in": !sc.left_out.contains(&x.id)})).collect::<Vec<_>>(),
        },
    })
}
