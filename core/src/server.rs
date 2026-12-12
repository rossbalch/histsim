//! The routes (histsim/server.py): the screens' files, the world's arrays, and the views of a history.
//! A single open world for now; the library, builds and the rest of the views are ported route by route
//! (docs/server-plan.md).

use std::path::PathBuf;
use std::sync::Arc;

use serde_json::Value;

use crate::bundle::Bundle;
use crate::http::{Failure, Handler, Reply, Request, Response};
use crate::runner::Runner;
use crate::scenario::Scenario;

const STATIC: [(&str, &str, &str); 20] = [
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
    ("/detail.js", "detail.js", "text/javascript; charset=utf-8"),
    ("/projection.js", "projection.js", "text/javascript; charset=utf-8"),
    ("/chronicle", "chronicle.html", "text/html; charset=utf-8"),
    ("/chronicle.js", "chronicle.js", "text/javascript; charset=utf-8"),
    ("/town", "town.html", "text/html; charset=utf-8"),
    ("/town.js", "town.js", "text/javascript; charset=utf-8"),
    ("/atlas", "atlas.html", "text/html; charset=utf-8"),
    ("/atlas.js", "atlas.js", "text/javascript; charset=utf-8"),
    ("/atlas-export.js", "atlas-export.js", "text/javascript; charset=utf-8"),
    ("/lore.js", "lore.js", "text/javascript; charset=utf-8"),
];

const ARRAYS: [&str; 9] = [
    "raster_cell", "raster_elevation_m", "raster_water", "river_start", "river_lat", "river_lon", "river_flow", "lat",
    "lon",
];

pub struct App {
    web: PathBuf,
    bundle: Bundle,
    runner: Runner,
}

impl App {
    pub fn new(scenario: Scenario, folder: PathBuf) -> Result<Self, String> {
        let bundle = Bundle::open(&scenario.bundle)?;
        let web = folder.join("web");
        Ok(Self { web, bundle, runner: Runner::new(scenario, folder) })
    }

    fn year(r: &Request) -> Result<Option<i64>, Failure> {
        match r.get("year") {
            None => Ok(None),
            Some(_) => r.int("year", 0).map(Some),
        }
    }

    fn history(&self, what: &str, r: &Request) -> Reply {
        let year = Self::year(r)?;
        match what {
            "status" => Ok(Response::json(&self.runner.status())),
            "layer" => {
                let frame = self.runner.frame_at(year)?;
                let values = frame
                    .layer(r.get("key").unwrap_or(""), r.int("species", -1)?)
                    .map_err(|m| Failure::bad(m))?;
                Ok(Response::bytes(values.iter().flat_map(|v| v.to_le_bytes()).collect()))
            }
            other => Err(Failure::bad(format!("the Rust server has no view called {other:?} yet"))),
        }
    }
}

impl Handler for App {
    fn handle(&self, r: Request) -> Reply {
        if r.method == "POST" {
            if r.path != "/api/history/control" {
                return Err(Failure::missing("not found"));
            }
            self.runner.control(&r.json()?)?;
            return Ok(Response::json(&self.runner.status()));
        }
        if let Some((_, name, kind)) = STATIC.iter().find(|(p, _, _)| *p == r.path) {
            let body = std::fs::read(self.web.join(name)).map_err(|e| Failure::internal(format!("{name}: {e}")))?;
            return Ok(Response::of(kind, body));
        }
        if let Some(what) = r.path.strip_prefix("/api/history/") {
            return self.history(what, &r);
        }
        if r.path == "/api/world" {
            return Ok(Response::json(&Value::Null));
        }
        if let Some(key) = r.path.strip_prefix("/api/").filter(|k| ARRAYS.contains(k)) {
            return self.bundle.raw(key).map(Response::bytes).ok_or_else(|| Failure::missing("not found"));
        }
        Err(Failure::missing("not found"))
    }

    fn close(&self) {
        self.runner.close();
    }
}

pub fn serve(scenario: Scenario, folder: PathBuf, port: u16) -> Result<(), String> {
    let app = Arc::new(App::new(scenario, folder)?);
    let server = crate::http::Server::bind(port).map_err(|e| e.to_string())?;
    println!("http://127.0.0.1:{}", server.port);
    server.run(app);
    Ok(())
}
