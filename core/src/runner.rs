//! Plays a history on a thread of its own, and keeps the frames the viewer reads (Runner in sim/engine.py).
//!
//! The thread owns the scenario, the world and the engine (which borrows them), so nothing else needs a lock on the
//! engine. Views of the past read `frames`; views of the present send a closure to the thread with `ask`.
//! Branches, going back and orders from the screen are not here yet (docs/server-plan.md).

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::mpsc::{channel, Receiver, RecvTimeoutError, Sender};
use std::sync::{Arc, Mutex, RwLock};
use std::time::{Duration, Instant};

use serde_json::{json, Value};

use crate::bundle::Bundle;
use crate::engine::Engine;
use crate::foundations::Library;
use crate::frames::{Frame, Ground};
use crate::http::Failure;
use crate::scenario::Scenario;
use crate::world::World;

/// A history may run to this many times the scenario's length.
const LONGEST: i64 = 3;

type Job = Box<dyn for<'e> FnOnce(&mut Engine<'e>) -> Result<Value, Failure> + Send>;
/// A question about the shown history and another branch: the shown engine, the other one, and the other's frames.
type Job2 = Box<dyn for<'e> FnOnce(&mut Engine<'e>, &Engine<'e>, &BTreeMap<i64, Arc<Frame>>) -> Result<Value, Failure> + Send>;

enum Message {
    Control(Value, Sender<Result<(), Failure>>),
    Ask(Job, Sender<Result<Value, Failure>>),
    Other(usize, Job2, Sender<Result<Value, Failure>>),
    Stop,
}

#[derive(Default)]
struct State {
    seed: i64,
    generation: u64,
    year: i64,
    playing: bool,
    starting: bool,
    speed: f64,
    rate: f64,
    error: Option<String>,
    events: usize,
    queued: Vec<Value>,
    branching: bool,
    /// a history being played again: (year reached, year aimed for, "open" for a save being opened or "branch")
    loading: Option<(i64, i64, &'static str)>,
    branch: usize,
    branches: Vec<(usize, String, Option<usize>, i64)>,
    /// the year each branch that is not shown has reached
    held: BTreeMap<usize, i64>,
    species: Vec<String>,
    fantasy: Vec<Value>,
    /// the summary rows (as `series`) of the years that have no frame, from a save opened from its state, and the
    /// generation they belong to
    past: Vec<Value>,
    past_generation: u64,
}

pub struct Runner {
    scenario: Scenario,
    /// the scenario file as it was when the world was opened (what a save records)
    text: Option<String>,
    state: Arc<Mutex<State>>,
    frames: Arc<RwLock<BTreeMap<i64, Arc<Frame>>>>,
    tx: Sender<Message>,
    thread: Mutex<Option<std::thread::JoinHandle<()>>>,
    /// the state of a save being opened, for the engine thread to take when it reads the order to resume
    state_file: Arc<Mutex<Option<Vec<u8>>>>,
}

fn whole(command: &Value, key: &str, default: i64, low: i64, high: i64) -> Result<i64, Failure> {
    match command.get(key) {
        None => Ok(default),
        Some(v) => match v.as_i64() {
            Some(n) if (low..=high).contains(&n) && !v.is_boolean() => Ok(n),
            _ => Err(Failure::bad(format!("{key} must be a whole number from {low} to {high}"))),
        },
    }
}

fn peoples_of(sc: &Scenario) -> (Vec<String>, Vec<Value>) {
    (sc.species.iter().map(|x| x.name.clone()).collect(),
     sc.every.iter().filter(|x| x.fantasy).map(|x| json!({"id": x.id, "name": x.name, "in": !sc.left_out.contains(&x.id)})).collect())
}

/// The scenario with the fantasy peoples the screen chose (`"all"`, `"none"` or a list of ids).
fn choose_peoples(original: &Scenario, c: &Value) -> Result<Scenario, Failure> {
    let ids: Vec<String>;
    let choice = match &c["fantasy"] {
        Value::String(s) if s == "all" => crate::scenario::Fantasy::All,
        Value::String(s) if s == "none" => crate::scenario::Fantasy::None,
        Value::Array(a) if a.iter().all(Value::is_string) => {
            ids = a.iter().filter_map(|x| x.as_str().map(String::from)).collect();
            crate::scenario::Fantasy::Only(&ids)
        }
        _ => return Err(Failure::bad("peoples.fantasy must be \"all\", \"none\" or a list of species ids")),
    };
    original.choose(choice).map_err(Failure::bad)
}

impl Runner {
    pub fn new(scenario: Scenario, folder: PathBuf) -> Self {
        let (species, fantasy) = peoples_of(&scenario);
        let state = Arc::new(Mutex::new(State { seed: scenario.time.seed, species, fantasy, ..State::default() }));
        let frames = Arc::new(RwLock::new(BTreeMap::new()));
        let (tx, rx) = channel();
        let (s, st, f) = (scenario.clone(), state.clone(), frames.clone());
        let given = Arc::new(Mutex::new(None));
        let g = given.clone();
        let handle = std::thread::spawn(move || run(s, folder, st, f, rx, g));
        let text = std::fs::read_to_string(&scenario.path).ok();
        Self { scenario, text, state, frames, tx, thread: Mutex::new(Some(handle)), state_file: given }
    }

    pub fn control(&self, command: &Value) -> Result<(), Failure> {
        let (back, wait) = channel();
        self.tx.send(Message::Control(command.clone(), back)).map_err(|_| Failure::internal("the history stopped"))?;
        wait.recv().map_err(|_| Failure::internal("the history stopped"))?
    }

    /// Ask the engine thread something about the present.
    pub fn ask<F>(&self, f: F) -> Result<Value, Failure>
    where
        F: for<'e> FnOnce(&mut Engine<'e>) -> Result<Value, Failure> + Send + 'static,
    {
        let (back, wait) = channel();
        self.tx.send(Message::Ask(Box::new(f), back)).map_err(|_| Failure::internal("the history stopped"))?;
        wait.recv().map_err(|_| Failure::internal("the history stopped"))?
    }

    /// Ask for a file: (name, bytes) made on the engine thread.
    pub fn ask_bytes<F>(&self, f: F) -> Result<(String, Vec<u8>), Failure>
    where
        F: for<'e> FnOnce(&mut Engine<'e>) -> Result<(String, Vec<u8>), Failure> + Send + 'static,
    {
        let slot = Arc::new(Mutex::new(None));
        let put = slot.clone();
        self.ask(move |e| {
            *put.lock().unwrap() = Some(f(e)?);
            Ok(Value::Null)
        })?;
        let made = slot.lock().unwrap().take();
        made.ok_or_else(|| Failure::internal("nothing was made"))
    }

    /// Ask the engine thread something about the shown history and another branch.
    pub fn ask_other<F>(&self, other: usize, f: F) -> Result<Value, Failure>
    where
        F: for<'e> FnOnce(&mut Engine<'e>, &Engine<'e>, &BTreeMap<i64, Arc<Frame>>) -> Result<Value, Failure> + Send + 'static,
    {
        let (back, wait) = channel();
        self.tx.send(Message::Other(other, Box::new(f), back)).map_err(|_| Failure::internal("the history stopped"))?;
        wait.recv().map_err(|_| Failure::internal("the history stopped"))?
    }

    /// The recorded frame nearest below `year`, or the latest (None).
    pub fn frame_at(&self, year: Option<i64>) -> Result<Arc<Frame>, Failure> {
        let frames = self.frames.read().unwrap();
        let Some(latest) = frames.values().next_back() else {
            if let Some((year, to, "open")) = self.state.lock().unwrap().loading {
                return Err(Failure::loading(year, to));
            }
            return Err(Failure { status: 400, message: "no history yet: press play".into(), info: None });
        };
        match year {
            Some(y) if y < latest.year => Ok(frames.range(..=y).next_back().map_or(frames.values().next().unwrap(), |(_, f)| f).clone()),
            _ => Ok(latest.clone()),
        }
    }

    /// The shown history's recorded frames (the frames are shared, so this is cheap).
    pub fn frames_snapshot(&self) -> BTreeMap<i64, Arc<Frame>> {
        self.frames.read().unwrap().clone()
    }

    pub fn status(&self) -> Value {
        let s = self.state.lock().unwrap();
        let frames = self.frames.read().unwrap();
        let past = if s.past_generation == s.generation && s.branch == 0 { s.past.as_slice() } else { &[] };
        let mut series: Vec<Value> = past.iter().filter(|r| r["year"].as_i64().is_some_and(|y| !frames.contains_key(&y))).cloned().chain(frames
            .values()
            .map(|f| {
                json!({"year": f.year, "people": f.people, "farming_share": f.farming_share,
                       "languages": f.languages.len(), "places": f.places, "realms": f.standing.as_ref().map_or(0, |x| x.0.len()),
                       "sea_stage": f.sea_summary.as_ref().and_then(|v| v["stage"].as_array()).and_then(|a| a.iter().filter_map(Value::as_i64).max())})
            }))
            .collect();
        series.sort_by_key(|r| r["year"].as_i64().unwrap_or(0));
        let sc = &self.scenario;
        json!({
            "seed": s.seed, "generation": s.generation, "year": s.year, "years": sc.time.years,
            "playing": s.playing, "starting": s.starting, "branching": s.branching,
            "speed": s.speed, "rate": if s.playing { (s.rate * 10.0).round() / 10.0 } else { 0.0 },
            "error": s.error,
            "species": s.species,
            "fantasy": s.fantasy,
            "branch": s.branch,
            "branches": s.branches.iter().map(|b| json!({"id": b.0, "name": b.1, "parent": b.2, "forked": b.3,
                "year": if b.0 == s.branch { s.year } else { s.held.get(&b.0).copied().unwrap_or(b.3) }})).collect::<Vec<_>>(),
            "loading": s.loading.map(|(year, to, what)| json!({"year": year, "to": to, "what": what})),
            "events": s.events, "queued": s.queued, "voided": [],
            "frames": frames.keys().collect::<Vec<_>>(),
            "series": series,
        })
    }

    /// The history so far, as a replay save (`save.rs`) with the scenario's own text.
    pub fn save(&self) -> Result<Value, Failure> {
        let text = self.text.clone().ok_or_else(|| Failure::internal("cannot read the scenario"))?;
        self.ask(move |e| Ok(crate::save::save(e, &text)))
    }

    /// The history so far with its state (format 2): the save and the deflated state.
    pub fn save_with_state(&self) -> Result<(Value, Vec<u8>), Failure> {
        let text = self.text.clone().ok_or_else(|| Failure::internal("cannot read the scenario"))?;
        let (name, bytes) = self.ask_bytes(move |e| {
            let (v, z) = crate::save::save_state(e, &text);
            Ok((v.to_string(), z))
        })?;
        let mut save: Value = serde_json::from_str(&name).map_err(|e| Failure::internal(e.to_string()))?;
        // the summary of every recorded year, so that the charts of an opened state reach back to the start
        save["past"] = self.status()["series"].clone();
        Ok((save, bytes))
    }

    /// Show a saved history instead of this one, from its state (a save of format 2 and its state file), or else played
    /// again to its year; paused there.
    pub fn resume_with(&self, save: &Value, state: Option<Vec<u8>>) -> Result<(), Failure> {
        *self.state_file.lock().unwrap() = state.filter(|_| crate::save::state_wanted(save));
        let r = self.resume(save);
        if r.is_err() {
            self.state_file.lock().unwrap().take();
        }
        r
    }

    /// Show a saved history instead of this one: played again to its year, paused there.
    pub fn resume(&self, save: &Value) -> Result<(), Failure> {
        if let (Some(saved), Some(now)) = (save["scenario"].as_str(), &self.text) {
            if saved != now {
                return Err(Failure::bad("the save was made from a different scenario than this world's: open the world it came from"));
            }
        }
        self.control(&json!({"action": "resume", "save": save}))
    }

    pub fn close(&self) {
        let _ = self.tx.send(Message::Stop);
        if let Some(h) = self.thread.lock().unwrap().take() {
            // the thread reads Stop between the years of a replay, so this is quick; but it never holds the app up for long
            // (a thread still busy with something long is let go, and ends when it next reads its channel)
            let end = Instant::now() + CLOSE_WAIT;
            while !h.is_finished() && Instant::now() < end {
                std::thread::sleep(Duration::from_millis(20));
            }
            if h.is_finished() {
                let _ = h.join();
            }
        }
    }
}

/// A branch that is not the one shown: its engine, its recorded frames and its picture of the land.
struct Held<'a> {
    engine: Engine<'a>,
    frames: BTreeMap<i64, Arc<Frame>>,
    ground: Arc<Ground>,
}

/// What a branch or a going back is to make, once the reply has been sent.
enum Task {
    Fork { year: i64, event: Option<(i64, Value)>, rewind: bool },
}

const MOST_BRANCHES: usize = 6;

/// How long closing a history waits for its thread to end.
const CLOSE_WAIT: Duration = Duration::from_secs(5);

/// What `replay` returns as its error when Stop came while it was playing.
const STOPPED: &str = "\u{0}stopped";

/// Between the years of a long replay the engine thread reads its channel, so that nothing waits for the replay to end:
/// a question gets "still loading" (with the year reached and the year aimed for) at once, and Stop is passed on (true).
fn busy(rx: &Receiver<Message>, state: &Mutex<State>, what: &'static str, year: i64, to: i64) -> bool {
    state.lock().unwrap().loading = Some((year, to, what));
    loop {
        match rx.try_recv() {
            Ok(Message::Stop) | Err(std::sync::mpsc::TryRecvError::Disconnected) => return true,
            Err(std::sync::mpsc::TryRecvError::Empty) => return false,
            Ok(Message::Ask(_, back)) | Ok(Message::Other(_, _, back)) => {
                let _ = back.send(Err(Failure::loading(year, to)));
            }
            Ok(Message::Control(c, back)) => {
                let r = match c.get("action").and_then(Value::as_str) {
                    Some("pause") => Ok(()),
                    _ => Err(Failure::loading(year, to)),
                };
                let _ = back.send(r);
            }
        }
    }
}

/// A history played again from its first year to `year` with `orders` (as saved), its frames recorded as it goes; with
/// an `event`, the happening of that year is added and the year played.
fn replay<'a>(sc: &'a Scenario, bundle: &'a Bundle, base: &'a World, library: &'a Library, orders: Vec<(i64, crate::engine::Order)>,
              year: i64, event: Option<&(i64, Value)>, rx: &Receiver<Message>, state: &Mutex<State>) -> Result<(Engine<'a>, BTreeMap<i64, Arc<Frame>>, Arc<Ground>), String> {
    let mut e = Engine::new(sc, bundle, base, library)?;
    let mut ground = Arc::new(e.ground());
    let mut frames = BTreeMap::new();
    let keep = |e: &Engine, frames: &mut BTreeMap<i64, Arc<Frame>>, ground: &mut Arc<Ground>| {
        if ground.version != e.land_version {
            *ground = Arc::new(e.ground());
        }
        let f = Arc::new(e.frame(ground.clone()));
        frames.insert(f.year, f);
    };
    keep(&e, &mut frames, &mut ground);
    e.orders = orders;
    while e.year < year {
        if busy(rx, state, "branch", e.year, year) {
            return Err(STOPPED.into());
        }
        e.step();
        if e.year % sc.time.snapshot_every == 0 {
            keep(&e, &mut frames, &mut ground);
        }
    }
    state.lock().unwrap().loading = None;
    if let Some((at, ev)) = event {
        e.command(*at, ev)?;
        e.step();
    }
    if !frames.contains_key(&e.year) {
        keep(&e, &mut frames, &mut ground);
    }
    Ok((e, frames, ground))
}

fn run(scenario: Scenario, folder: PathBuf, state: Arc<Mutex<State>>, frames: Arc<RwLock<BTreeMap<i64, Arc<Frame>>>>, rx: Receiver<Message>,
       state_file: Arc<Mutex<Option<Vec<u8>>>>) {
    let (mut playing, mut until, mut speed) = (false, 0i64, 0.0f64);
    let mut sc = scenario.clone();
    let mut pending: Option<Message> = None;
    let mut chosen: Option<i64> = None;
    let mut chosen_peoples: Option<Scenario> = None;
    let mut resuming: Option<(Vec<(i64, crate::engine::Order)>, i64, String)> = None;
    // the save being opened and its state (if it has one the engine reads)
    let mut opening: Option<(Value, Option<Vec<u8>>)> = None;
    'worlds: loop {
        if let Some(p) = chosen_peoples.take() {
            sc = p;
        }
        if let Some(seed) = chosen.take() {
            sc.time.seed = seed;
        }
        // nothing exists until play is pressed
        let mut started = resuming.is_some();
        while !started {
            match rx.recv() {
                Ok(Message::Control(c, back)) => {
                    let action = c.get("action").and_then(Value::as_str).unwrap_or("");
                    match action {
                        "play" | "step" => {
                            pending = Some(Message::Control(c, back));
                            started = true;
                        }
                        "resume" => match crate::save::read(&c["save"], LONGEST * sc.time.years) {
                            Ok(read) => {
                                let seed = c["save"]["seed"].as_i64().unwrap_or(sc.time.seed);
                                sc.time.seed = seed;
                                state.lock().unwrap().seed = seed;
                                until = read.1;
                                state.lock().unwrap().loading = Some((0, read.1, "open"));
                                opening = Some((c["save"].clone(), state_file.lock().unwrap().take()));
                                resuming = Some(read);
                                started = true;
                                let _ = back.send(Ok(()));
                            }
                            Err(e) => {
                                let _ = back.send(Err(Failure::bad(e)));
                            }
                        },
                        _ => {
                            let r = idle(&c, &mut sc, &scenario, &state, &mut speed);
                            let _ = back.send(r);
                        }
                    }
                }
                Ok(Message::Ask(_, back)) | Ok(Message::Other(_, _, back)) => {
                    let _ = back.send(Err(Failure::bad("no history yet: press play")));
                }
                Ok(Message::Stop) | Err(_) => return,
            }
        }
        state.lock().unwrap().starting = true;
        let built = (|| -> Result<(Bundle, World, Library), String> {
            let bundle = Bundle::open(&sc.bundle)?;
            let base = World::new(&bundle)?;
            let data = folder.join("core/data/foundations.json");
            let text = std::fs::read_to_string(&data).map_err(|e| format!("{}: {e}", data.display()))?;
            let library = Library::new(serde_json::from_str(&text).map_err(|e| e.to_string())?)?;
            Ok((bundle, base, library))
        })();
        let (bundle, base, library) = match built {
            Ok(x) => x,
            Err(e) => {
                let mut s = state.lock().unwrap();
                s.error = Some(e);
                s.starting = false;
                drop(s);
                resuming = None;
                if let Some(Message::Control(_, back)) = pending.take() {
                    let _ = back.send(Ok(()));
                }
                continue 'worlds;
            }
        };
        let mut engine = match Engine::new(&sc, &bundle, &base, &library) {
            Ok(e) => e,
            Err(e) => {
                let mut s = state.lock().unwrap();
                s.error = Some(e);
                s.starting = false;
                drop(s);
                resuming = None;
                if let Some(Message::Control(_, back)) = pending.take() {
                    let _ = back.send(Ok(()));
                }
                continue 'worlds;
            }
        };
        let mut ground = Arc::new(engine.ground());
        let make = |engine: &Engine, ground: &mut Arc<Ground>| -> Arc<Frame> {
            if ground.version != engine.land_version {
                *ground = Arc::new(engine.ground());
            }
            Arc::new(engine.frame(ground.clone()))
        };
        let record = |engine: &Engine, ground: &mut Arc<Ground>| {
            let f = make(engine, ground);
            frames.write().unwrap().insert(f.year, f);
        };
        // a save being opened is played again out of sight: its frames are shown all at once when it has reached its year
        let mut hidden: Option<BTreeMap<i64, Arc<Frame>>> = None;
        let mut past: Vec<Value> = Vec::new();
        if resuming.is_some() {
            let f = make(&engine, &mut ground);
            hidden = Some(BTreeMap::from([(f.year, f)]));
        } else {
            record(&engine, &mut ground);
        }
        let mut meta: BTreeMap<usize, (String, Option<usize>, i64)> = BTreeMap::new();
        meta.insert(0, ("first history".into(), None, 0));
        let mut stored: BTreeMap<usize, Held> = BTreeMap::new();
        let (mut active, mut next_branch) = (0usize, 1usize);
        if let Some((orders, year, digest)) = resuming.take() {
            let (orders, year, digest) = match crate::save::vet(&orders, &engine, LONGEST * sc.time.years) {
                Ok(()) => (orders, year, digest),
                Err(e) => {
                    // a damaged save: begin as if none was given
                    state.lock().unwrap().error = Some(e);
                    (Vec::new(), 0, String::new())
                }
            };
            // a save with its state: the state is read into the engine just made, unless it will not do (then the history
            // is played again as for a save without one)
            if let Some((save, Some(bytes))) = opening.take() {
                match crate::save::open_state(&mut engine, &save, &bytes, year, &digest) {
                    Ok(()) => {
                        past = save["past"].as_array().cloned().unwrap_or_default();
                    }
                    Err(why) => {
                        match Engine::new(&sc, &bundle, &base, &library) {
                            Ok(fresh) => engine = fresh,
                            Err(e) => {
                                let mut s = state.lock().unwrap();
                                s.error = Some(e);
                                s.starting = false;
                                s.loading = None;
                                drop(s);
                                continue 'worlds;
                            }
                        }
                        ground = Arc::new(engine.ground());
                        state.lock().unwrap().error = Some(format!("the saved state could not be used ({why}): playing the history again"));
                    }
                }
            }
            engine.orders = orders;
            let mut shown = hidden.take().unwrap_or_default();
            while engine.year < year {
                if busy(&rx, &state, "open", engine.year, year) {
                    return;
                }
                engine.step();
                if engine.year % sc.time.snapshot_every == 0 {
                    let f = make(&engine, &mut ground);
                    shown.insert(f.year, f);
                }
                state.lock().unwrap().year = engine.year;
            }
            if !shown.contains_key(&engine.year) {
                let f = make(&engine, &mut ground);
                shown.insert(f.year, f);
            }
            *frames.write().unwrap() = shown;
            state.lock().unwrap().loading = None;
            let now = crate::save::fingerprint(&engine);
            if !digest.is_empty() && now != digest {
                state.lock().unwrap().error = Some(format!("the history played again differs from the save (digest {now}, saved {digest})"));
            }
        }
        if let Some(shown) = hidden.take() {
            // (no save was read after all: the first frame is shown)
            *frames.write().unwrap() = shown;
        }
        {
            let mut s = state.lock().unwrap();
            s.loading = None;
            s.starting = false;
            s.year = engine.year;
            // (the made-up peoples have names by now, from their own languages)
            s.species = engine.scenario.species.iter().map(|x| x.name.clone()).collect();
            s.generation += 1;
            s.past = std::mem::take(&mut past);
            s.past_generation = s.generation;
            s.branch = 0;
            s.branches = vec![(0, "first history".into(), None, 0)];
            s.held.clear();
            s.branching = false;
        }
        let longest = LONGEST * sc.time.years;
        let mut last_pace = Instant::now();
        loop {
            // take what has been asked
            let message = pending.take().or_else(|| {
                if playing {
                    rx.try_recv().ok()
                } else {
                    match rx.recv_timeout(Duration::from_millis(500)) {
                        Ok(m) => Some(m),
                        Err(RecvTimeoutError::Timeout) => None,
                        Err(RecvTimeoutError::Disconnected) => Some(Message::Stop),
                    }
                }
            });
            match message {
                Some(Message::Stop) => return,
                Some(Message::Ask(job, back)) => {
                    let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| job(&mut engine)))
                        .unwrap_or_else(|_| Err(Failure::internal("that question broke the history's reading of itself")));
                    let _ = back.send(r);
                }
                Some(Message::Other(n, job, back)) => {
                    let r = match stored.get(&n) {
                        Some(h) => std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| job(&mut engine, &h.engine, &h.frames)))
                            .unwrap_or_else(|_| Err(Failure::internal("that question broke the history's reading of itself"))),
                        None => Err(Failure::bad("no such branch")),
                    };
                    let _ = back.send(r);
                }
                Some(Message::Control(c, back)) => {
                    let action = c.get("action").and_then(Value::as_str).unwrap_or("").to_string();
                    let year = engine.year;
                    let mut task: Option<Task> = None;
                    let mut switched = false;
                    let result: Result<(), Failure> = (|| match action.as_str() {
                        "play" | "step" => {
                            if year >= longest {
                                return Err(Failure::bad(format!("a history may run to year {longest}")));
                            }
                            if action == "step" {
                                until = (year + whole(&c, "years", 100, 1, 100_000)?).min(longest);
                            } else {
                                let end = sc.time.years;
                                until = (if year < end { end } else { year + end }).min(longest);
                            }
                            playing = true;
                            state.lock().unwrap().error = None;
                            Ok(())
                        }
                        "pause" => {
                            playing = false;
                            Ok(())
                        }
                        "speed" => {
                            speed = whole(&c, "years_a_second", 0, 0, 100_000)? as f64;
                            state.lock().unwrap().speed = speed;
                            Ok(())
                        }
                        "reset" => {
                            let peoples = if c.get("fantasy").is_some() { Some(choose_peoples(&scenario, &c)?) } else { None };
                            let seed = whole(&c, "seed", state.lock().unwrap().seed, 0, 2i64.pow(31) - 1)?;
                            if let Some(p) = peoples {
                                let (species, fantasy) = peoples_of(&p);
                                let mut s = state.lock().unwrap();
                                s.species = species;
                                s.fantasy = fantasy;
                                drop(s);
                                chosen_peoples = Some(p);
                            }
                            chosen = Some(seed);
                            state.lock().unwrap().seed = seed;
                            Ok(())
                        }
                        "trigger" => {
                            let at = whole(&c, "year", year + 1, 1, longest)?;
                            let Some(event) = c.get("event").filter(|e| e.is_object()) else {
                                return Err(Failure::bad("say which event"));
                            };
                            if at <= year {
                                if meta.len() >= MOST_BRANCHES {
                                    return Err(Failure::bad(format!("there are already {MOST_BRANCHES} branches; drop one first")));
                                }
                                // refuse a bad one now, not after the replay: tried on this history's own state
                                // (the branch checks it again as things stood)
                                task = Some(Task::Fork { year: at - 1, event: Some((at, event.clone())), rewind: false });
                                playing = false;
                                return Ok(());
                            }
                            engine.command(at, event).map_err(Failure::bad)?;
                            state.lock().unwrap().queued = engine.queued();
                            if !playing && at == year + 1 {
                                // paused: take the year, so that it is seen
                                until = at;
                                playing = true;
                                state.lock().unwrap().error = None;
                            }
                            Ok(())
                        }
                        "resume" => match crate::save::read(&c["save"], LONGEST * sc.time.years) {
                            Ok(read) => {
                                let seed = c["save"]["seed"].as_i64().unwrap_or(sc.time.seed);
                                chosen = Some(seed);
                                state.lock().unwrap().seed = seed;
                                state.lock().unwrap().loading = Some((0, read.1, "open"));
                                opening = Some((c["save"].clone(), state_file.lock().unwrap().take()));
                                resuming = Some(read);
                                Ok(())
                            }
                            Err(e) => Err(Failure::bad(e)),
                        },
                        "branch" | "rewind" => {
                            let at = whole(&c, "year", year, 0, year)?;
                            if action == "branch" && meta.len() >= MOST_BRANCHES {
                                return Err(Failure::bad(format!("there are already {MOST_BRANCHES} branches; drop one first")));
                            }
                            playing = false;
                            task = Some(Task::Fork { year: at, event: None, rewind: action == "rewind" });
                            Ok(())
                        }
                        "switch" => {
                            let n = whole(&c, "branch", active as i64, 0, 1_000_000_000)? as usize;
                            let Some(target) = stored.remove(&n).filter(|_| n != active).or_else(|| None) else {
                                return if n == active && meta.contains_key(&n) { playing = false; Ok(()) }
                                       else { Err(Failure::bad("no such branch, or one is still being made")) };
                            };
                            let old = Held { engine: std::mem::replace(&mut engine, target.engine), frames: frames.read().unwrap().clone(),
                                             ground: std::mem::replace(&mut ground, target.ground) };
                            *frames.write().unwrap() = target.frames;
                            stored.insert(active, old);
                            active = n;
                            playing = false;
                            switched = true;
                            Ok(())
                        }
                        "drop" => {
                            let n = whole(&c, "branch", active as i64, 0, 1_000_000_000)? as usize;
                            if !meta.contains_key(&n) || meta.len() < 2 {
                                return Err(Failure::bad("that branch cannot be dropped"));
                            }
                            let parent = meta[&n].1;
                            for m in meta.values_mut() {
                                if m.1 == Some(n) {
                                    m.1 = parent;
                                }
                            }
                            meta.remove(&n);
                            if active == n {
                                let to = *meta.keys().next().unwrap_or(&0);
                                let target = stored.remove(&to).ok_or_else(|| Failure::bad("that branch cannot be dropped"))?;
                                engine = target.engine;
                                ground = target.ground;
                                *frames.write().unwrap() = target.frames;
                                active = to;
                                playing = false;
                                switched = true;
                            } else {
                                stored.remove(&n);
                                switched = true;
                            }
                            Ok(())
                        }
                        _ => Err(Failure::bad("unknown action")),
                    })();
                    let reset = result.is_ok() && (action == "reset" || action == "resume");
                    let _ = back.send(result);
                    if let Some(Task::Fork { year: at, event, rewind }) = task.take() {
                        let before = engine.year;
                        state.lock().unwrap().branching = true;
                        let keep: Vec<_> = engine.orders.iter().filter(|(y, _)| *y <= at || (event.is_none() && !rewind && at == before)).cloned().collect();
                        match replay(&sc, &bundle, &base, &library, keep, at, event.as_ref(), &rx, &state) {
                            Ok((made, made_frames, made_ground)) => {
                                let made_year = made.year;
                                if rewind {
                                    let name = format!("{} (back to {made_year})", meta[&active].0.split(" (back").next().unwrap_or(""));
                                    meta.get_mut(&active).map(|m| m.0 = name);
                                    engine = made;
                                    ground = made_ground;
                                    *frames.write().unwrap() = made_frames;
                                } else {
                                    let what = event.as_ref().map_or_else(|| "fork".to_string(), |(_, e)| e["type"].as_str().unwrap_or("event").replace('_', " "));
                                    let name = format!("{what} in year {}", if event.is_some() { made_year } else { at });
                                    let old = Held { engine: std::mem::replace(&mut engine, made), frames: frames.read().unwrap().clone(),
                                                     ground: std::mem::replace(&mut ground, made_ground) };
                                    *frames.write().unwrap() = made_frames;
                                    stored.insert(active, old);
                                    meta.insert(next_branch, (name, Some(active), at));
                                    active = next_branch;
                                    next_branch += 1;
                                }
                                switched = true;
                                if event.is_some() && before > made_year {
                                    until = before;
                                    playing = true;
                                }
                                state.lock().unwrap().error = None;
                            }
                            Err(e) if e == STOPPED => return,
                            Err(e) => {
                                let mut s = state.lock().unwrap();
                                s.loading = None;
                                s.error = Some(e);
                            }
                        }
                        state.lock().unwrap().branching = false;
                    }
                    if switched || action == "reset" {
                        let mut s = state.lock().unwrap();
                        s.branch = active;
                        s.branches = meta.iter().map(|(k, v)| (*k, v.0.clone(), v.1, v.2)).collect();
                        s.held = stored.iter().map(|(k, h)| (*k, h.engine.year)).collect();
                        s.year = engine.year;
                        s.events = engine.events.log.len();
                        s.queued = engine.queued();
                        s.generation += 1;
                    }
                    if reset {
                        playing = false;
                        frames.write().unwrap().clear();
                        let mut s = state.lock().unwrap();
                        s.year = 0;
                        s.events = 0;
                        s.playing = false;
                        s.generation += 1;
                        continue 'worlds;
                    }
                    state.lock().unwrap().playing = playing;
                }
                None => {}
            }
            if playing {
                let t = Instant::now();
                if std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| engine.step())).is_err() {
                    // the year did not finish: stop here and say so; the history can be reset or rewound
                    playing = false;
                    let mut s = state.lock().unwrap();
                    s.playing = false;
                    s.error = Some(format!("the history broke in year {}: reset it or go back", engine.year + 1));
                    continue;
                }
                let year = engine.year;
                if year % sc.time.snapshot_every == 0 {
                    record(&engine, &mut ground);
                }
                if year >= until {
                    playing = false;
                    if !frames.read().unwrap().contains_key(&year) {
                        record(&engine, &mut ground);
                    }
                }
                {
                    let mut s = state.lock().unwrap();
                    s.year = year;
                    s.playing = playing;
                    s.events = engine.events.log.len();
                    s.queued = engine.queued();
                }
                let spent = t.elapsed().as_secs_f64();
                if speed > 0.0 {
                    let pause = 1.0 / speed - spent;
                    if pause > 0.0 {
                        std::thread::sleep(Duration::from_secs_f64(pause));
                    }
                }
                let whole_year = last_pace.elapsed().as_secs_f64();
                last_pace = Instant::now();
                state.lock().unwrap().rate = 1.0 / whole_year.max(1e-9);
            }
        }
    }
}

/// Commands that make sense before any history exists.
fn idle(c: &Value, sc: &mut Scenario, original: &Scenario, state: &Mutex<State>, speed: &mut f64) -> Result<(), Failure> {
    match c.get("action").and_then(Value::as_str) {
        Some("pause") => Ok(()),
        Some("speed") => {
            *speed = whole(c, "years_a_second", 0, 0, 100_000)? as f64;
            state.lock().unwrap().speed = *speed;
            Ok(())
        }
        Some("reset") => {
            let chosen = if c.get("fantasy").is_some() { Some(choose_peoples(original, c)?) } else { None };
            let seed = whole(c, "seed", state.lock().unwrap().seed, 0, 2i64.pow(31) - 1)?;
            if let Some(chosen) = chosen {
                let (species, fantasy) = peoples_of(&chosen);
                let mut s = state.lock().unwrap();
                s.species = species;
                s.fantasy = fantasy;
                drop(s);
                *sc = chosen;
            }
            sc.time.seed = seed;
            state.lock().unwrap().seed = seed;
            Ok(())
        }
        Some("trigger" | "branch" | "rewind") => Err(Failure::bad("no history yet: press play")),
        Some("switch" | "drop") => Err(Failure::bad("no such branch, or one is still being made")),
        _ => Err(Failure::bad("unknown action")),
    }
}

/// The frame of a branch's frames nearest below `year` (or the latest).
pub fn nearest(frames: &BTreeMap<i64, Arc<Frame>>, year: i64) -> Option<Arc<Frame>> {
    frames.range(..=year).next_back().or_else(|| frames.iter().next()).map(|(_, f)| f.clone())
}
