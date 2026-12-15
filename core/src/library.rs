//! The app's world library (legacy/python/histsim/library.py and preview.py): each world a folder of its own under the library's home,
//! built by the Orogen exporter run as a child process, with previews of planets and saved histories.
//!
//! A world folder (`<home>/worlds/<id>/`) holds `world.json` (name, creation time, planet preset), `scenario.toml`,
//! `bundle/` once built (a build writes `bundle.new/` and swaps it in when finished), `thumbnail.png` and `histories/`.
//! A saved history is the engine's replay save (`save.rs`): plain data, so nothing here is ever executed or signed.

use std::collections::hash_map::RandomState;
use std::fs;
use std::hash::{BuildHasher, Hasher};
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Instant, SystemTime, UNIX_EPOCH};

use serde_json::{json, Map, Value};

use crate::bundle::Bundle;
use crate::scenario::Scenario;

const FORMAT: i64 = 1;
const BUNDLE: &str = "bundle";
const NODE_MEMORY_MB: i64 = 16000;
/// How many finished builds the library remembers.
const MOST_KEPT_JOBS: usize = 8;

/// The memory Node may use for the exporter: HISTSIM_NODE_MB, else a generous default.
fn node_memory_mb() -> i64 {
    std::env::var("HISTSIM_NODE_MB").ok().and_then(|v| v.trim().parse().ok()).filter(|n| (512..=1_000_000).contains(n)).unwrap_or(NODE_MEMORY_MB)
}
const KEEP_PREVIEWS: usize = 60;

pub type Said<T> = Result<T, String>;

// ── small things ──

fn now_iso() -> String {
    let secs = SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_secs()) as i64;
    let (days, rest) = (secs.div_euclid(86_400), secs.rem_euclid(86_400));
    // civil date from days since 1970-01-01 (H. Hinnant)
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z.rem_euclid(146_097);
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    let y = yoe + era * 400 + i64::from(m <= 2);
    format!("{y:04}-{m:02}-{d:02}T{:02}:{:02}:{:02}+00:00", rest / 3600, rest % 3600 / 60, rest % 60)
}

fn random_hex(n: usize) -> String {
    let mut out = String::new();
    while out.len() < n {
        let mut h = RandomState::new().build_hasher();
        h.write_u128(SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_nanos()));
        out.push_str(&format!("{:016x}", h.finish()));
    }
    out.truncate(n);
    out
}

/// A name as the library keeps it: one line, no control characters, not very long.
fn clean(name: &str) -> String {
    let one: String = name.chars().map(|c| if c.is_control() { ' ' } else { c }).collect();
    one.split_whitespace().collect::<Vec<_>>().join(" ").chars().take(80).collect()
}

fn slug(name: &str) -> String {
    let mut s = String::new();
    for c in name.to_lowercase().chars() {
        if c.is_ascii_alphanumeric() {
            s.push(c);
        } else if !s.ends_with('-') {
            s.push('-');
        }
    }
    let s: String = s.trim_matches('-').chars().take(40).collect();
    let s = s.trim_matches('-').to_string();
    // (Windows will not make a folder of these)
    let reserved = matches!(s.as_str(), "con" | "prn" | "aux" | "nul")
        || ["com", "lpt"].iter().any(|p| s.strip_prefix(p).is_some_and(|d| d.len() == 1 && d.as_bytes()[0].is_ascii_digit()));
    if s.is_empty() { "world".into() } else if reserved { format!("{s}-world") } else { s }
}

fn is_id(wid: &str) -> bool {
    !wid.is_empty() && wid.len() <= 60 && wid.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
}

fn read_json(path: &Path) -> Said<Value> {
    let text = fs::read_to_string(path).map_err(|e| format!("cannot read {}: {e}", path.display()))?;
    serde_json::from_str(&text).map_err(|e| format!("{}: {e}", path.display()))
}

fn write_atomic(path: &Path, text: &[u8]) -> Said<()> {
    let tmp = path.with_extension(format!("{}.new", path.extension().map_or(String::new(), |e| e.to_string_lossy().into_owned())));
    fs::write(&tmp, text).map_err(|e| format!("cannot write {}: {e}", path.display()))?;
    fs::rename(&tmp, path).map_err(|e| format!("cannot write {}: {e}", path.display()))
}

/// Delete a folder, giving a world just closed a moment to let go of its files (Windows holds a mapped file).
fn remove_folder(folder: &Path) -> Said<()> {
    for attempt in 0..6u64 {
        match fs::remove_dir_all(folder) {
            Ok(()) => return Ok(()),
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Ok(()),
            Err(_) => std::thread::sleep(std::time::Duration::from_millis(300 * (attempt + 1))),
        }
    }
    Err("some of the world's files are in use by another program: close it and try again".into())
}

fn link_tree(src: &Path, dst: &Path) -> Said<()> {
    fs::create_dir_all(dst).map_err(|e| e.to_string())?;
    for entry in fs::read_dir(src).map_err(|e| e.to_string())? {
        let p = entry.map_err(|e| e.to_string())?.path();
        let to = dst.join(p.file_name().unwrap_or_default());
        if p.is_dir() {
            link_tree(&p, &to)?;
        } else if fs::hard_link(&p, &to).is_err() {
            fs::copy(&p, &to).map_err(|e| e.to_string())?;
        }
    }
    Ok(())
}

/// A hash of a text as 16 hex digits (FNV-1a, 64 bits): the key of a planet's preview.
fn key_of_text(text: &str) -> String {
    let mut h = 0xcbf2_9ce4_8422_2325u64;
    for b in text.bytes() {
        h = (h ^ u64::from(b)).wrapping_mul(0x0000_0100_0000_01b3);
    }
    format!("{h:016x}")
}

// ── where it is ──

pub fn standard_home() -> PathBuf {
    if cfg!(windows) {
        return match std::env::var_os("APPDATA") {
            Some(b) => PathBuf::from(b).join("histsim"),
            None => home_dir().join("AppData").join("Roaming").join("histsim"),
        };
    }
    if cfg!(target_os = "macos") {
        return home_dir().join("Library").join("Application Support").join("histsim");
    }
    match std::env::var_os("XDG_DATA_HOME") {
        Some(b) => PathBuf::from(b).join("histsim"),
        None => home_dir().join(".local").join("share").join("histsim"),
    }
}

fn home_dir() -> PathBuf {
    std::env::var_os(if cfg!(windows) { "USERPROFILE" } else { "HOME" }).map_or_else(|| PathBuf::from("."), PathBuf::from)
}

fn config_file() -> PathBuf {
    if cfg!(windows) || cfg!(target_os = "macos") {
        return standard_home().join("config.json");
    }
    match std::env::var_os("XDG_CONFIG_HOME") {
        Some(b) => PathBuf::from(b).join("histsim").join("config.json"),
        None => home_dir().join(".config").join("histsim").join("config.json"),
    }
}

fn read_config() -> Map<String, Value> {
    read_json(&config_file()).ok().and_then(|v| v.as_object().cloned()).unwrap_or_default()
}

fn write_config(data: &Map<String, Value>) -> Said<()> {
    let f = config_file();
    fs::create_dir_all(f.parent().unwrap_or(Path::new("."))).map_err(|e| e.to_string())?;
    write_atomic(&f, serde_json::to_string_pretty(data).unwrap_or_default().as_bytes())
}

/// The settings the desktop window keeps beside itself, when it started us: (file, program folder, computer, data).
fn program_settings() -> Option<(PathBuf, PathBuf, String, Map<String, Value>)> {
    let file = PathBuf::from(std::env::var_os("HISTSIM_SETTINGS")?);
    let data = read_json(&file).ok().and_then(|v| v.as_object().cloned()).unwrap_or_default();
    let program = std::env::var_os("HISTSIM_PROGRAM").map_or_else(|| file.parent().unwrap_or(Path::new(".")).to_path_buf(), PathBuf::from);
    Some((file, program, std::env::var("HISTSIM_COMPUTER").unwrap_or_default(), data))
}

fn canonical(p: &Path) -> PathBuf {
    let c = fs::canonicalize(p).unwrap_or_else(|_| p.to_path_buf());
    // (Windows gives \\?\ paths; the library shows and keeps the plain ones)
    let plain = c.to_string_lossy();
    match plain.strip_prefix(r"\\?\UNC\") {
        Some(share) => PathBuf::from(format!(r"\\{share}")),
        None => PathBuf::from(plain.trim_start_matches(r"\\?\")),
    }
}

fn remember_home(target: &Path) -> Said<()> {
    let standard = target == canonical(&standard_home());
    let Some((file, program, computer, mut data)) = program_settings() else {
        let mut config = read_config();
        if standard {
            config.remove("library");
        } else {
            config.insert("library".into(), json!(target.to_string_lossy()));
        }
        return write_config(&config);
    };
    let program = canonical(&program);
    if let Ok(rel) = target.strip_prefix(&program) {
        data.insert("portable".into(), json!(rel.to_string_lossy().replace('\\', "/")));
    } else {
        data.remove("portable");
        let computers = data.entry("computers").or_insert_with(|| json!({}));
        computers[computer.as_str()] = json!({"library": if standard { String::new() } else { target.to_string_lossy().into_owned() }});
    }
    write_atomic(&file, serde_json::to_string_pretty(&data).unwrap_or_default().as_bytes())
}

pub fn home() -> PathBuf {
    if let Some(given) = std::env::var_os("HISTSIM_HOME").filter(|g| !g.is_empty()) {
        return PathBuf::from(given);
    }
    if let Some((_, program, computer, data)) = program_settings() {
        if let Some(p) = data.get("portable").and_then(Value::as_str).filter(|p| !p.is_empty()) {
            return program.join(p);
        }
        let chosen = data["computers"][computer.as_str()]["library"].as_str().filter(|c| !c.is_empty());
        return chosen.map_or_else(standard_home, PathBuf::from);
    }
    match read_config().get("library").and_then(Value::as_str) {
        Some(c) if !c.is_empty() && Path::new(c).is_absolute() => PathBuf::from(c),
        _ => standard_home(),
    }
}

/// The computer's memory in MB (None if it cannot be told).
pub fn system_memory_mb() -> Option<i64> {
    #[cfg(windows)]
    {
        #[repr(C)]
        struct Status {
            length: u32,
            load: u32,
            total: u64,
            free: u64,
            pt: u64,
            pf: u64,
            vt: u64,
            vf: u64,
            ve: u64,
        }
        extern "system" {
            fn GlobalMemoryStatusEx(s: *mut Status) -> i32;
        }
        let mut s = Status { length: std::mem::size_of::<Status>() as u32, load: 0, total: 0, free: 0, pt: 0, pf: 0, vt: 0, vf: 0, ve: 0 };
        // SAFETY: `s` is a properly sized, initialised struct with its length field set, as the call requires.
        return (unsafe { GlobalMemoryStatusEx(&mut s) } != 0).then(|| (s.total / (1 << 20)) as i64);
    }
    #[cfg(not(windows))]
    {
        if cfg!(target_os = "macos") {
            let out = Command::new("sysctl").args(["-n", "hw.memsize"]).output().ok()?;
            return String::from_utf8_lossy(&out.stdout).trim().parse::<i64>().ok().map(|b| b / (1 << 20));
        }
        let text = fs::read_to_string("/proc/meminfo").ok()?;
        let line = text.lines().find(|l| l.starts_with("MemTotal:"))?;
        line.split_whitespace().nth(1)?.parse::<i64>().ok().map(|kb| kb / 1024)
    }
}

/// Free space on the disk holding `path`, in GB (None if it cannot be told).
fn free_gb(path: &Path) -> Option<f64> {
    #[cfg(windows)]
    {
        use std::os::windows::ffi::OsStrExt;
        extern "system" {
            fn GetDiskFreeSpaceExW(dir: *const u16, free: *mut u64, total: *mut u64, total_free: *mut u64) -> i32;
        }
        let wide: Vec<u16> = path.as_os_str().encode_wide().chain(std::iter::once(0)).collect();
        let (mut free, mut total, mut all) = (0u64, 0u64, 0u64);
        // SAFETY: `wide` is NUL-terminated and the three out-pointers are valid for the call.
        return (unsafe { GetDiskFreeSpaceExW(wide.as_ptr(), &mut free, &mut total, &mut all) } != 0)
            .then(|| (free as f64 / f64::from(1u32 << 30) * 10.0).round() / 10.0);
    }
    #[cfg(not(windows))]
    {
        let out = Command::new("df").args(["-Pk"]).arg(path).output().ok()?;
        let text = String::from_utf8_lossy(&out.stdout).into_owned();
        let kb: f64 = text.lines().nth(1)?.split_whitespace().nth(3)?.parse().ok()?;
        Some((kb / 1048576.0 * 10.0).round() / 10.0)
    }
}

// ── jobs: builds and previews ──

#[derive(Default)]
struct JobState {
    state: &'static str,
    stage: Option<String>,
    done: Vec<(String, f64)>,
    error: Option<String>,
    log: Vec<String>,
    ended: Option<Instant>,
    facts: Option<Value>,
}

/// One planet build or preview: the exporter as a child process, its progress read from the line it prints as each stage ends.
pub struct Job {
    pub id: String,
    pub world: String,
    pub key: String,
    preview: bool,
    example: Option<PathBuf>,
    started: Instant,
    state: Mutex<JobState>,
    child: Mutex<Option<Child>>,
    cancelled: AtomicBool,
    thread: Mutex<Option<std::thread::JoinHandle<()>>>,
}

// each stage's share of a default-sized build (timed on one machine: the food capacity and the climate states take the most)
const BUILD_STAGES: [(&str, f64); 14] = [("history", 0.125), ("finish", 0.263), ("picture", 0.038), ("cells", 0.002),
    ("climate and farming parts", 0.006), ("climate states", 0.193), ("food capacity", 0.345), ("rivers", 0.003),
    ("tectonics", 0.001), ("deposits", 0.001), ("gems, stone, reach and host rock", 0.004), ("deposit size", 0.015),
    ("rasters", 0.002), ("write", 0.002)];
const PREVIEW_STAGES: [(&str, f64); 6] = [("history", 0.50), ("finish", 0.42), ("picture", 0.02),
    ("climate and farming parts", 0.01), ("food capacity", 0.02), ("write", 0.01)];

fn stage_name(key: &str) -> &str {
    match key {
        "history" => "Drifting the plates", "finish" => "Shaping the land", "picture" => "Painting the surface",
        "cells" => "Laying out places", "climate and farming parts" => "Working out the climate",
        "climate states" => "Working out warmer and colder climates", "food capacity" => "Working out what land feeds",
        "rivers" => "Tracing rivers", "tectonics" => "Recording the plates", "deposits" => "Placing ores and stone",
        "gems, stone, reach and host rock" => "Placing gems and stone", "deposit size" => "Sizing deposits",
        "rasters" => "Drawing maps", "write" => "Saving the world", other => other,
    }
}

fn stage_key(name: &str) -> String {
    BUILD_STAGES.iter().map(|s| s.0).find(|k| name == *k || name.starts_with(&format!("{k} ")) || name.starts_with(&format!("{k}(")))
        .map_or_else(|| name.to_string(), String::from)
}

/// `[ 12.3 s] stage name (detail): 4.5 s` → ("stage name", 4.5)
fn lap(line: &str) -> Option<(String, f64)> {
    let rest = line.strip_prefix('[')?;
    let (clock, rest) = rest.split_once("] ")?;
    clock.trim().strip_suffix(" s").filter(|c| c.trim().parse::<f64>().is_ok())?;
    let (head, tail) = rest.rsplit_once(": ")?;
    // the lap time, then (since the exporter began printing its memory) a trailing "(rss 0.33 GB)"
    let mut words = tail.split_whitespace();
    let secs: f64 = words.next()?.parse().ok()?;
    (words.next() == Some("s")).then_some(())?;
    let name = head.split(['(', ':']).next()?.trim();
    (!name.is_empty()).then(|| (name.to_string(), secs))
}

impl Job {
    fn new(world: &str, key: &str, preview: bool, example: Option<PathBuf>) -> Arc<Job> {
        Arc::new(Job {
            id: random_hex(12), world: world.into(), key: key.into(), preview, example, started: Instant::now(),
            state: Mutex::new(JobState { state: "running", ..JobState::default() }), child: Mutex::new(None),
            cancelled: AtomicBool::new(false), thread: Mutex::new(None),
        })
    }

    pub fn running(&self) -> bool {
        self.state.lock().unwrap().state == "running"
    }

    pub fn cancel(&self) {
        self.cancelled.store(true, Ordering::SeqCst);
        if let Some(c) = self.child.lock().unwrap().as_mut() {
            let _ = c.kill();
        }
    }

    fn join(&self, wait: std::time::Duration) {
        let handle = self.thread.lock().unwrap().take();
        if let Some(h) = handle {
            let t = Instant::now();
            while !h.is_finished() && t.elapsed() < wait {
                std::thread::sleep(std::time::Duration::from_millis(50));
            }
            if h.is_finished() {
                let _ = h.join();
            }
        }
    }

    /// Run the exporter (`args` after the node program), feeding each line to the state.
    fn run_exporter(&self, command: Vec<String>) -> Said<i32> {
        let mut cmd = Command::new(&command[0]);
        cmd.args(&command[1..]).stdout(Stdio::piped()).stderr(Stdio::piped()).stdin(Stdio::null());
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            cmd.creation_flags(0x0800_0000);
        }
        let mut child = cmd.spawn().map_err(|e| format!("cannot start {}: {e}", command[0]))?;
        let stdout = child.stdout.take();
        let stderr = child.stderr.take();
        *self.child.lock().unwrap() = Some(child);
        let me: &Job = self;
        std::thread::scope(|s| {
            if let Some(err) = stderr {
                s.spawn(move || {
                    for line in BufReader::new(err).lines().map_while(Result::ok) {
                        me.read_line(line.trim_end());
                    }
                });
            }
            if let Some(out) = stdout {
                for line in BufReader::new(out).lines().map_while(Result::ok) {
                    me.read_line(line.trim_end());
                }
            }
        });
        let mut waited = 0;
        loop {
            let status = self.child.lock().unwrap().as_mut().and_then(|c| c.try_wait().ok().flatten());
            if let Some(s) = status {
                *self.child.lock().unwrap() = None;
                return Ok(s.code().unwrap_or(-1));
            }
            if self.child.lock().unwrap().is_none() {
                return Ok(-1);
            }
            waited += 1;
            std::thread::sleep(std::time::Duration::from_millis(20));
            if waited > 50_000 {
                return Err("the exporter did not stop".into());
            }
        }
    }

    fn read_line(&self, line: &str) {
        let mut s = self.state.lock().unwrap();
        s.log.push(line.to_string());
        let keep = if self.preview { 60 } else { 200 };
        if s.log.len() > keep {
            s.log.remove(0);
        }
        if let Some((name, secs)) = lap(line) {
            s.done.push((name.clone(), secs));
            s.stage = Some(name);
        }
    }

    fn finish(&self, state: &'static str, error: Option<String>) {
        let mut s = self.state.lock().unwrap();
        s.state = state;
        s.error = error;
        s.ended = Some(Instant::now());
    }

    pub fn status(&self) -> Value {
        let s = self.state.lock().unwrap();
        let now = s.ended.unwrap_or_else(Instant::now).duration_since(self.started).as_secs_f64();
        let table: &[(&str, f64)] = if self.preview { &PREVIEW_STAGES } else { &BUILD_STAGES };
        if self.preview {
            let done: f64 = table.iter().filter(|(n, _)| s.done.iter().any(|(d, _)| d == n || d.starts_with(n))).map(|x| x.1).sum();
            let fraction = if s.state == "done" { 1.0 } else { (0.97f64).min(done.max((0.95f64).min(now / 40.0))) };
            return json!({"id": self.id, "key": self.key, "state": s.state, "fraction": (fraction * 1000.0).round() / 1000.0,
                "seconds": (now * 10.0).round() / 10.0, "error": s.error, "facts": s.facts,
                "image": (s.state == "done").then(|| format!("/api/app/preview_image?key={}", self.key))});
        }
        let seen: Vec<String> = s.done.iter().map(|(n, _)| stage_key(n)).collect();
        let fraction = if s.state == "done" {
            1.0
        } else if self.example.is_some() {
            0.5
        } else {
            let done: f64 = table.iter().filter(|(k, _)| seen.iter().any(|x| x == k)).map(|x| x.1).sum();
            let next = table.iter().find(|(k, _)| !seen.iter().any(|x| x == k));
            let elapsed: f64 = s.done.iter().map(|x| x.1).sum();
            let pace = if done > 0.0 { Some(elapsed / done) } else { None };
            let inside = match (next, pace) {
                (Some(n), Some(p)) if p > 0.0 => (n.1 * 0.95).min(((now - elapsed).max(0.0)) / p),
                // before the first stage has ended there is no pace to go by: creep towards its end on a typical clock
                (Some(n), None) => n.1 * 0.95 * (1.0 - (-now / 45.0).exp()),
                _ => 0.0,
            };
            (0.99f64).min(done + inside)
        };
        let left = (s.state == "running" && fraction > 0.05).then(|| (now / fraction - now).max(0.0).round());
        let current = (s.state == "running").then(|| table.iter().find(|(k, _)| !seen.iter().any(|x| x == k)).map(|x| x.0)).flatten();
        json!({"id": self.id, "world": self.world, "state": s.state, "fraction": (fraction * 1000.0).round() / 1000.0,
            "stage": current.map(|c| stage_name(c).to_string()), "seconds": (now * 10.0).round() / 10.0, "left": left,
            "error": s.error})
    }

    fn reason(&self, code: i32) -> String {
        let s = self.state.lock().unwrap();
        let tail = s.log[s.log.len().saturating_sub(40)..].join("\n");
        if tail.contains("heap out of memory") || tail.contains("Allocation failed") {
            return "The computer ran out of memory building this world. Try fewer detail cells.".into();
        }
        let fails: Vec<&String> = s.log.iter().filter(|l| l.starts_with("export-world:") || l.contains("Error")).collect();
        match (code != 0, fails.last()) {
            (true, Some(f)) => format!("The build failed: {f}"),
            _ => format!("The build stopped (exit code {code})."),
        }
    }
}

fn node_program(program: &Path) -> String {
    if let Some(n) = std::env::var_os("HISTSIM_NODE").filter(|n| !n.is_empty()) {
        return n.to_string_lossy().into_owned();
    }
    let packed = program.parent().map(|p| p.join("node").join(if cfg!(windows) { "node.exe" } else { "node" }));
    packed.filter(|p| p.is_file()).map_or_else(|| "node".to_string(), |p| p.to_string_lossy().into_owned())
}

fn exporter_command(program: &Path, out: &Path, name: &str, options: &[(&str, String)]) -> Vec<String> {
    let mut c = vec![node_program(program), format!("--max-old-space-size={}", node_memory_mb()),
        program.join("exporter").join("export-world.mjs").to_string_lossy().into_owned(),
        "--out".into(), out.to_string_lossy().into_owned(), "--name".into(), name.into()];
    for (k, v) in options {
        c.push((*k).into());
        c.push(v.clone());
    }
    c
}

/// The number as Python prints it (a whole float keeps its ".0"), for the exporter's command line.
fn num_text(v: &Value) -> Option<String> {
    match v {
        Value::Number(n) if n.is_i64() => Some(n.to_string()),
        Value::Number(n) => n.as_f64().map(|f| if f.fract() == 0.0 && f.abs() < 1e15 { format!("{f:.1}") } else { f.to_string() }),
        Value::String(s) => Some(s.clone()),
        _ => None,
    }
}

const BUILD_OPTIONS: [(&str, &str); 6] = [("seed", "--seed"), ("continents", "--continents"), ("time_myr", "--time"),
    ("history_cells", "--history-cells"), ("detail_cells", "--detail-cells"), ("sim_cells", "--sim-cells")];
const CLIMATE_OPTIONS: [(&str, &str); 6] = [("temperature", "--temperature"), ("rainfall", "--rainfall"),
    ("climate_shape", "--climate-shape"), ("water", "--water"), ("radius_km", "--radius"), ("tilt_deg", "--tilt")];
const BUILD_DEFAULTS: [(&str, f64); 6] = [("seed", 12345.0), ("continents", 0.30), ("time_myr", 300.0),
    ("history_cells", 20000.0), ("detail_cells", 640000.0), ("sim_cells", 160000.0)];
const PREVIEW_DETAIL: [(&str, f64); 2] = [("detail_cells", 10000.0), ("sim_cells", 5000.0)];
const PREVIEW_KEYS: [&str; 9] = ["seed", "continents", "time_myr", "history_cells", "temperature", "rainfall", "climate_shape",
    "water", "radius_km"];

/// The options of a build (the [world.build] table as plain data), as the exporter takes them.
fn build_options(build: &Value, only: Option<&[(&str, f64)]>) -> Vec<(&'static str, String)> {
    let mut out = Vec::new();
    for (key, option) in BUILD_OPTIONS {
        let given = build.get(key).filter(|v| !v.is_null());
        let over = only.and_then(|o| o.iter().find(|x| x.0 == key)).map(|x| json!(x.1 as i64));
        let default = BUILD_DEFAULTS.iter().find(|x| x.0 == key).map(|x| if x.1.fract() == 0.0 { json!(x.1 as i64) } else { json!(x.1) });
        if let Some(t) = over.as_ref().or(given).or(default.as_ref()).and_then(num_text) {
            out.push((option, t));
        }
    }
    for (key, option) in CLIMATE_OPTIONS {
        if let Some(t) = build.get(key).filter(|v| !v.is_null()).and_then(num_text) {
            out.push((option, t));
        }
    }
    out
}

// ── the picture of a planet ──

const LAND: [(f32, [f32; 3]); 6] = [(0.0, [86.0, 130.0, 70.0]), (300.0, [140.0, 160.0, 80.0]), (900.0, [170.0, 150.0, 90.0]),
    (1800.0, [140.0, 115.0, 90.0]), (3000.0, [170.0, 160.0, 150.0]), (4500.0, [245.0, 245.0, 250.0])];
const SEA: [(f32, [f32; 3]); 4] = [(-9000.0, [14.0, 30.0, 70.0]), (-4000.0, [28.0, 60.0, 120.0]), (-1000.0, [50.0, 100.0, 160.0]),
    (0.0, [95.0, 150.0, 200.0])];

fn ramp(v: f32, stops: &[(f32, [f32; 3])]) -> [f32; 3] {
    if v <= stops[0].0 {
        return stops[0].1;
    }
    for pair in stops.windows(2) {
        if v <= pair[1].0 {
            let t = (v - pair[0].0) / (pair[1].0 - pair[0].0);
            return std::array::from_fn(|c| pair[0].1[c] + t * (pair[1].1[c] - pair[0].1[c]));
        }
    }
    stops[stops.len() - 1].1
}

fn encode_png(rgb: &[u8], w: usize, h: usize) -> Said<Vec<u8>> {
    let mut out = Vec::new();
    {
        let mut enc = png::Encoder::new(&mut out, w as u32, h as u32);
        enc.set_color(png::ColorType::Rgb);
        enc.set_depth(png::BitDepth::Eight);
        let mut writer = enc.write_header().map_err(|e| format!("cannot make the picture: {e}"))?;
        writer.write_image_data(rgb).map_err(|e| format!("cannot make the picture: {e}"))?;
    }
    Ok(out)
}

/// The land and sea as a flat map: seas by depth, land by height, lakes pale, the relief shaded from the north-west.
pub fn picture(elevation: &[i16], water: &[u8], h: usize, w: usize, step: usize) -> Said<Vec<u8>> {
    let (oh, ow) = (h.div_ceil(step), w.div_ceil(step));
    let z = |y: usize, x: usize| -> f32 { elevation[y * step * w + x * step] as f32 };
    let wt = |y: usize, x: usize| water[y * step * w + x * step];
    let flat = |y: usize, x: usize| if wt(y, x) == 0 { z(y, x) } else { 0.0 };
    let grad = |a: f32, b: f32, span: f32| (b - a) / span;
    let mut rgb = Vec::with_capacity(oh * ow * 3);
    for y in 0..oh {
        for x in 0..ow {
            let colour: [f32; 3] = match wt(y, x) {
                0 => {
                    let base = ramp(z(y, x).max(0.0), &LAND);
                    let (y0, y1) = (y.saturating_sub(1), (y + 1).min(oh - 1));
                    let (x0, x1) = (x.saturating_sub(1), (x + 1).min(ow - 1));
                    let dy = grad(flat(y0, x), flat(y1, x), (y1 - y0).max(1) as f32);
                    let dx = grad(flat(y, x0), flat(y, x1), (x1 - x0).max(1) as f32);
                    let shade = (1.0 + (dx - dy) / 4000.0).clamp(0.7, 1.25);
                    base.map(|c| c * shade)
                }
                2 => [150.0, 190.0, 225.0],
                _ => ramp(z(y, x).min(0.0), &SEA),
            };
            rgb.extend(colour.iter().map(|c| c.clamp(0.0, 255.0) as u8));
        }
    }
    encode_png(&rgb, ow, oh)
}

pub fn thumbnail(b: &Bundle) -> Said<Vec<u8>> {
    let shape = b.shape("raster_elevation_m");
    let (h, w) = (shape[0], shape[1]);
    picture(b.i16s("raster_elevation_m"), b.u8s("raster_water"), h, w, (w / 512).max(1))
}

// ── the library ──

struct Inner {
    root: PathBuf,
    jobs: Vec<Arc<Job>>,
    previews: Vec<Arc<Job>>,
}

pub struct Library {
    program: PathBuf,
    inner: Mutex<Inner>,
}

impl Library {
    pub fn new(program: PathBuf, root: Option<PathBuf>) -> Said<Library> {
        let root = root.unwrap_or_else(home);
        fs::create_dir_all(root.join("worlds")).map_err(|e| format!("cannot use {}: {e}", root.display()))?;
        fs::create_dir_all(root.join("previews")).map_err(|e| e.to_string())?;
        Ok(Library { program, inner: Mutex::new(Inner { root, jobs: Vec::new(), previews: Vec::new() }) })
    }

    fn root(&self) -> PathBuf {
        self.inner.lock().unwrap().root.clone()
    }

    fn worlds(&self) -> PathBuf {
        self.root().join("worlds")
    }

    pub fn location(&self) -> Value {
        let root = self.root();
        json!({"path": root.to_string_lossy(), "standard": standard_home().to_string_lossy(),
            "fixed": std::env::var_os("HISTSIM_HOME").is_some_and(|h| !h.is_empty()), "free_gb": free_gb(&root)})
    }

    /// Keep the library in another folder from now on; with `move_worlds`, the worlds go with it.
    pub fn choose_home(&self, path: &str, move_worlds: bool) -> Said<Value> {
        if std::env::var_os("HISTSIM_HOME").is_some_and(|h| !h.is_empty()) {
            return Err("the library's folder is fixed by HISTSIM_HOME".into());
        }
        let target = PathBuf::from(path.trim());
        if path.trim().is_empty() || !target.is_absolute() {
            return Err("give the whole path of a folder".into());
        }
        let here = canonical(&self.root());
        fs::create_dir_all(target.join("worlds")).map_err(|e| format!("cannot use that folder: {e}"))?;
        let target = canonical(&target);
        if target == here {
            return Ok(self.location());
        }
        if target.starts_with(&here) || here.starts_with(target.join("worlds")) {
            return Err("the new folder cannot be inside the old one".into());
        }
        if self.inner.lock().unwrap().jobs.iter().any(|j| j.running()) {
            return Err("wait for the build to finish".into());
        }
        let probe = target.join(".histsim-write-test");
        fs::write(&probe, "ok").and_then(|()| fs::remove_file(&probe)).map_err(|e| format!("cannot use that folder: {e}"))?;
        if move_worlds {
            let names: Vec<_> = fs::read_dir(here.join("worlds")).map_err(|e| e.to_string())?.filter_map(Result::ok).map(|e| e.file_name()).collect();
            let clashes: Vec<String> = names.iter().filter(|n| target.join("worlds").join(n).exists()).map(|n| n.to_string_lossy().into_owned()).collect();
            if !clashes.is_empty() {
                return Err(format!("the new folder already has worlds named {}", clashes.iter().take(3).cloned().collect::<Vec<_>>().join(", ")));
            }
            let mut moved = Vec::new();
            for n in names {
                let (from, to) = (here.join("worlds").join(&n), target.join("worlds").join(&n));
                let done = if fs::rename(&from, &to).is_err() {
                    link_tree(&from, &to).and_then(|()| remove_folder(&from))
                } else {
                    Ok(())
                };
                match done {
                    Ok(()) => moved.push((from, to)),
                    Err(e) => {
                        // put back what was moved, so the library is not left split across two folders
                        for (from, to) in moved.into_iter().rev() {
                            if fs::rename(&to, &from).is_err() && link_tree(&to, &from).is_ok() {
                                let _ = remove_folder(&to);
                            }
                        }
                        let _ = remove_folder(&to);
                        return Err(format!("could not move the worlds: {e}"));
                    }
                }
            }
        }
        remember_home(&target)?;
        self.cancel_previews();
        fs::create_dir_all(target.join("previews")).map_err(|e| e.to_string())?;
        *self.inner.lock().unwrap() = Inner { root: target, jobs: Vec::new(), previews: Vec::new() };
        Ok(self.location())
    }

    // ── reading ──
    pub fn folder(&self, wid: &str) -> Said<PathBuf> {
        let f = self.worlds().join(wid);
        if !is_id(wid) || !f.join("world.json").exists() {
            return Err("no such world".into());
        }
        Ok(f)
    }

    fn job_of(&self, wid: &str) -> Option<Arc<Job>> {
        self.inner.lock().unwrap().jobs.iter().rev().find(|j| j.world == wid).cloned()
    }

    pub fn meta(&self, wid: &str) -> Said<Value> {
        let f = self.folder(wid)?;
        let mut meta = read_json(&f.join("world.json"))?;
        let built = f.join(BUNDLE).join("manifest.json").exists();
        let job = self.job_of(wid);
        let running = job.as_ref().is_some_and(|j| j.running());
        let state = if running { "building" } else if built { "ready" } else { "unbuilt" };
        let mut stale: Vec<String> = Vec::new();
        if built {
            match (read_json(&f.join(BUNDLE).join("manifest.json")), self.scenario(wid)) {
                (Ok(manifest), Ok(sc)) => {
                    let generator = manifest.get("generator").cloned().unwrap_or_else(|| json!({}));
                    stale = sc.differences(&generator);
                    let options = generator.get("planet_options").cloned().unwrap_or_else(|| json!({}));
                    for (key, wanted) in [("water", sc.build.water), ("radius_km", sc.build.radius_km), ("tilt_deg", sc.build.tilt_deg)] {
                        let built = options.get(key).and_then(Value::as_f64);
                        if wanted != built && !stale.iter().any(|s| s.starts_with(&format!("world.build.{key} "))) {
                            stale.push(format!("world.build.{key} is {wanted:?}, but the world was built with {built:?}"));
                        }
                    }
                }
                _ => stale = vec!["the scenario cannot be read".into()],
            }
        }
        let obj = meta.as_object_mut().ok_or("world.json is not a table")?;
        obj.insert("id".into(), json!(wid));
        obj.insert("state".into(), json!(state));
        obj.insert("stale".into(), json!(stale));
        obj.insert("job".into(), json!(job.map(|j| j.id.clone())));
        obj.insert("thumbnail".into(), json!(f.join("thumbnail.png").exists()));
        Ok(meta)
    }

    pub fn list(&self) -> Vec<Value> {
        let mut out: Vec<Value> = fs::read_dir(self.worlds())
            .into_iter()
            .flatten()
            .filter_map(Result::ok)
            .filter(|e| e.path().join("world.json").exists())
            .filter_map(|e| self.meta(&e.file_name().to_string_lossy()).ok())
            .collect();
        out.sort_by(|a, b| b["created"].as_str().unwrap_or("").cmp(a["created"].as_str().unwrap_or("")));
        out
    }

    /// The world's scenario as plain data (for the app's forms).
    pub fn data(&self, wid: &str) -> Said<Value> {
        let table = crate::scenario::read(&self.folder(wid)?.join("scenario.toml"))?;
        serde_json::to_value(&table).map_err(|e| e.to_string())
    }

    pub fn scenario(&self, wid: &str) -> Said<Scenario> {
        let f = self.folder(wid)?;
        let path = f.join("scenario.toml");
        Scenario::from_table(&crate::scenario::read(&path)?, &path, &f)
    }

    pub fn thumbnail(&self, wid: &str) -> Option<Vec<u8>> {
        fs::read(self.folder(wid).ok()?.join("thumbnail.png")).ok()
    }

    // ── changing ──
    fn checked(&self, data: &Value) -> Said<toml::Table> {
        if !data.is_object() {
            return Err("a scenario is a table of sections".into());
        }
        let mut data = strip_nulls(data.clone());
        data["world"]
            .as_object_mut()
            .map(|w| w.insert("bundle".into(), json!(BUNDLE)))
            .or_else(|| {
                data["world"] = json!({"bundle": BUNDLE});
                None
            });
        let table = toml::Table::try_from(&data).map_err(|e| format!("this scenario cannot be saved: {e}"))?;
        let base = self.worlds().join("check");
        Scenario::from_table(&table, &base.join("scenario.toml"), &base)?;
        Ok(table)
    }

    fn write_scenario(&self, f: &Path, table: &toml::Table, name: &str) -> Said<()> {
        let name = clean(name);
        let comment = format!("# {name}: made with the histsim app. The command line runs it too:\n# histsim-server \"{}\" <histsim folder>\n",
            f.join("scenario.toml").display());
        let body = toml::to_string(table).map_err(|e| e.to_string())?;
        write_atomic(&f.join("scenario.toml"), format!("{comment}{body}").as_bytes())
    }

    pub fn create(&self, name: &str, data: &Value, planet: Option<&str>) -> Said<Value> {
        let name = clean(name);
        let name = if name.is_empty() { "New world" } else { name.as_str() };
        let table = self.checked(data)?;
        let (base, mut n) = (slug(name), 2);
        let mut wid = base.clone();
        fs::create_dir_all(self.worlds()).map_err(|e| e.to_string())?;
        // (the folder is made in one step, so two worlds made at once cannot take the same one)
        let f = loop {
            let f = self.worlds().join(&wid);
            match fs::create_dir(&f) {
                Ok(()) => break f,
                Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {
                    wid = format!("{base}-{n}");
                    n += 1;
                }
                Err(e) => return Err(e.to_string()),
            }
        };
        self.write_scenario(&f, &table, name)?;
        write_atomic(&f.join("world.json"),
            serde_json::to_string_pretty(&json!({"format": FORMAT, "name": name, "created": now_iso(), "planet": planet})).unwrap().as_bytes())?;
        if let Some(image) = data["world"]["build"].as_object().and_then(|_| self.preview_image(&preview_key(&data["world"]["build"]))) {
            let _ = fs::write(f.join("thumbnail.png"), image);
        }
        self.meta(&wid)
    }

    pub fn update(&self, wid: &str, data: &Value) -> Said<Value> {
        let f = self.folder(wid)?;
        let table = self.checked(data)?;
        let name = self.meta(wid)?["name"].as_str().unwrap_or("world").to_string();
        self.write_scenario(&f, &table, &name)?;
        self.meta(wid)
    }

    pub fn rename(&self, wid: &str, name: &str) -> Said<Value> {
        let name = clean(name);
        let name = name.as_str();
        if name.is_empty() {
            return Err("a world needs a name".into());
        }
        let f = self.folder(wid)?;
        let mut meta = read_json(&f.join("world.json"))?;
        meta["name"] = json!(name);
        write_atomic(&f.join("world.json"), serde_json::to_string_pretty(&meta).unwrap().as_bytes())?;
        self.meta(wid)
    }

    /// A copy of a world: the same planet (its built files shared by hard links where the disk allows) and scenario.
    pub fn duplicate(&self, wid: &str, name: Option<&str>) -> Said<Value> {
        let src = self.folder(wid)?;
        let meta = self.meta(wid)?;
        if meta["state"] == "building" {
            return Err("wait for the build to finish".into());
        }
        let default = format!("{} (copy)", meta["name"].as_str().unwrap_or("world"));
        let new = self.create(name.filter(|n| !n.trim().is_empty()).unwrap_or(&default), &self.data(wid)?, meta["planet"].as_str())?;
        let id = new["id"].as_str().unwrap_or("").to_string();
        if src.join(BUNDLE).join("manifest.json").exists() {
            link_tree(&src.join(BUNDLE), &self.worlds().join(&id).join(BUNDLE))?;
        }
        if src.join("thumbnail.png").exists() {
            fs::copy(src.join("thumbnail.png"), self.worlds().join(&id).join("thumbnail.png")).map_err(|e| e.to_string())?;
        }
        self.meta(&id)
    }

    pub fn delete(&self, wid: &str) -> Said<()> {
        let f = self.folder(wid)?;
        if let Some(job) = self.job_of(wid).filter(|j| j.running()) {
            job.cancel();
            job.join(std::time::Duration::from_secs(30));
            if job.running() {
                return Err("its build is still stopping: try again in a moment".into());
            }
        }
        remove_folder(&f)
    }

    // ── saved histories ──
    fn histories_folder(&self, wid: &str) -> Said<PathBuf> {
        Ok(self.folder(wid)?.join("histories"))
    }

    pub fn save_history(&self, wid: &str, text: &str, name: &str, year: i64) -> Said<Value> {
        self.save_history_with(wid, text, name, year, None)
    }

    /// A saved history, with the state of the history in a file of its own beside the save when there is one.
    pub fn save_history_with(&self, wid: &str, text: &str, name: &str, year: i64, state: Option<&[u8]>) -> Said<Value> {
        let folder = self.histories_folder(wid)?;
        fs::create_dir_all(&folder).map_err(|e| e.to_string())?;
        let hid = random_hex(10);
        if let Some(state) = state {
            write_atomic(&folder.join(format!("{hid}.state")), state)?;
        }
        write_atomic(&folder.join(format!("{hid}.hist")), text.as_bytes())?;
        let name = clean(name);
        let bytes = text.len() + state.map_or(0, <[u8]>::len);
        let meta = json!({"id": hid, "name": if name.is_empty() { format!("Year {year}") } else { name },
            "year": year, "saved": now_iso(), "mb": (bytes as f64 / 1048576.0 * 10.0).round() / 10.0,
            "kind": if state.is_some() { "state" } else { "recipe" }});
        write_atomic(&folder.join(format!("{hid}.json")), meta.to_string().as_bytes())?;
        Ok(meta)
    }

    pub fn histories(&self, wid: &str) -> Said<Vec<Value>> {
        let mut out: Vec<Value> = fs::read_dir(self.histories_folder(wid)?)
            .into_iter()
            .flatten()
            .filter_map(Result::ok)
            .filter(|e| e.path().extension().is_some_and(|x| x == "json"))
            .filter_map(|e| read_json(&e.path()).ok())
            .collect();
        out.sort_by(|a, b| b["saved"].as_str().unwrap_or("").cmp(a["saved"].as_str().unwrap_or("")));
        Ok(out)
    }

    pub fn history_text(&self, wid: &str, hid: &str) -> Said<String> {
        if hid.len() != 10 || !hid.bytes().all(|b| b.is_ascii_hexdigit()) {
            return Err("no such saved history".into());
        }
        let bytes = fs::read(self.histories_folder(wid)?.join(format!("{hid}.hist"))).map_err(|_| "no such saved history".to_string())?;
        if bytes.first() != Some(&b'{') {
            return Err("this saved history was made by the older Python app, which kept it in a form this version does not open".into());
        }
        String::from_utf8(bytes).map_err(|_| "this saved history is damaged".into())
    }

    /// The state file saved beside a history, if it has one.
    pub fn history_state(&self, wid: &str, hid: &str) -> Option<Vec<u8>> {
        if hid.len() != 10 || !hid.bytes().all(|b| b.is_ascii_hexdigit()) {
            return None;
        }
        fs::read(self.histories_folder(wid).ok()?.join(format!("{hid}.state"))).ok()
    }

    pub fn delete_history(&self, wid: &str, hid: &str) -> Said<()> {
        if hid.len() != 10 || !hid.bytes().all(|b| b.is_ascii_hexdigit()) {
            return Err("no such saved history".into());
        }
        let folder = self.histories_folder(wid)?;
        for ext in ["hist", "json", "state"] {
            let _ = fs::remove_file(folder.join(format!("{hid}.{ext}")));
        }
        Ok(())
    }

    // ── building ──
    /// The example world (in the histsim folder's worlds/) built with exactly this world's planet settings, if the
    /// world still has its planet preset's settings: linked in rather than built again.
    pub fn example_for(&self, wid: &str) -> Option<PathBuf> {
        let meta = read_json(&self.folder(wid).ok()?.join("world.json")).ok()?;
        let presets: Value = serde_json::from_str(include_str!("../data/presets.json")).ok()?;
        let preset = presets["planets"].as_array()?.iter().find(|p| p["id"] == meta["planet"])?;
        let mine = self.data(wid).ok()?;
        let (a, b) = (mine["world"]["build"].as_object()?, preset["build"].as_object()?);
        let same = a.len() == b.len() && b.iter().all(|(k, v)| a.get(k).is_some_and(|x| x == v || x.as_f64().is_some() && x.as_f64() == v.as_f64()));
        let folder = self.program.join("worlds").join(preset["world"].as_str()?);
        (same && folder.join("manifest.json").exists()).then_some(folder)
    }

    pub fn build(&self, wid: &str, example: Option<PathBuf>) -> Said<Arc<Job>> {
        let f = self.folder(wid)?;
        if let Some(job) = self.job_of(wid).filter(|j| j.running()) {
            return Ok(job);
        }
        self.cancel_previews();
        let sc_data = self.data(wid)?;
        let options = build_options(&sc_data["world"]["build"], None);
        let job = Job::new(wid, "", false, example);
        {
            // (looked at and added under one hold, so two builds cannot both start)
            let mut inner = self.inner.lock().unwrap();
            if let Some(same) = inner.jobs.iter().rev().find(|j| j.world == wid && j.running()) {
                return Ok(same.clone());
            }
            if inner.jobs.iter().any(|j| j.running()) {
                return Err("another world is being built: wait for it, or cancel it".into());
            }
            // finished builds are kept for their last say, but only the latest few
            let finished = inner.jobs.iter().filter(|j| !j.running()).count();
            let mut drop_n = finished.saturating_sub(MOST_KEPT_JOBS);
            inner.jobs.retain(|j| j.running() || { let keep = drop_n == 0; drop_n = drop_n.saturating_sub(1); keep });
            inner.jobs.push(job.clone());
        }
        let (me, program, folder) = (job.clone(), self.program.clone(), f);
        let handle = std::thread::Builder::new().name(format!("build {wid}")).spawn(move || {
            let (new, old) = (folder.join(format!("{BUNDLE}.new")), folder.join(format!("{BUNDLE}.old")));
            let result: Said<()> = (|| {
                for d in [&new, &old] {
                    if d.exists() {
                        remove_folder(d)?;
                    }
                }
                if let Some(example) = &me.example {
                    me.state.lock().unwrap().stage = Some("copy".into());
                    link_tree(example, &new)?;
                    if me.cancelled.load(Ordering::SeqCst) {
                        return Err("\u{0}cancelled".into());
                    }
                } else {
                    let world_name = folder.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default();
                    let code = me.run_exporter(exporter_command(&program, &new, &world_name, &options))?;
                    if me.cancelled.load(Ordering::SeqCst) {
                        return Err("\u{0}cancelled".into());
                    }
                    if code != 0 || !new.join("manifest.json").exists() {
                        return Err(me.reason(code));
                    }
                }
                if folder.join(BUNDLE).exists() {
                    fs::rename(folder.join(BUNDLE), &old).map_err(|e| e.to_string())?;
                }
                if let Err(e) = fs::rename(&new, folder.join(BUNDLE)) {
                    // the good bundle goes back where it was
                    if old.exists() {
                        let _ = fs::rename(&old, folder.join(BUNDLE));
                    }
                    return Err(e.to_string());
                }
                let _ = remove_folder(&old);
                if let Ok(b) = Bundle::open(folder.join(BUNDLE)) {
                    if let Ok(png) = thumbnail(&b) {
                        let _ = fs::write(folder.join("thumbnail.png"), png);
                    }
                }
                Ok(())
            })();
            match result {
                Ok(()) => me.finish("done", None),
                Err(e) if e == "\u{0}cancelled" => me.finish("cancelled", None),
                Err(e) => me.finish("failed", Some(e)),
            }
            if me.state.lock().unwrap().state != "done" {
                let _ = remove_folder(&new);
            }
        }).map_err(|e| e.to_string())?;
        *job.thread.lock().unwrap() = Some(handle);
        Ok(job)
    }

    pub fn job(&self, id: &str) -> Said<Arc<Job>> {
        self.inner.lock().unwrap().jobs.iter().find(|j| j.id == id).cloned().ok_or_else(|| "no such build".to_string())
    }

    pub fn any_building(&self) -> bool {
        self.inner.lock().unwrap().jobs.iter().any(|j| j.running())
    }

    // ── previews ──
    fn previews_folder(&self) -> PathBuf {
        self.root().join("previews")
    }

    pub fn preview_image(&self, key: &str) -> Option<Vec<u8>> {
        if key.len() != 16 || !key.bytes().all(|b| b.is_ascii_hexdigit()) {
            return None;
        }
        fs::read(self.previews_folder().join(format!("{key}.png"))).ok()
    }

    pub fn start_preview(&self, build: &Value) -> Said<Arc<Job>> {
        if !build.is_object() {
            return Err("preview needs the planet's settings".into());
        }
        let settings = preview_settings(build);
        let key = preview_key(build);
        let limit = std::thread::available_parallelism().map_or(2, |n| n.get() / 2).clamp(1, 3);
        let folder = self.previews_folder();
        let cached = |key: &str| -> bool { folder.join(format!("{key}.png")).exists() };
        let mut inner = self.inner.lock().unwrap();
        if let Some(same) = inner.previews.iter().find(|j| j.key == key && (j.running() || j.state.lock().unwrap().state == "done")) {
            if same.running() || cached(&key) {
                return Ok(same.clone());
            }
        }
        // previews left half-made by a crash, and the list of old ones
        if let Ok(entries) = fs::read_dir(&folder) {
            let live: Vec<String> = inner.previews.iter().filter(|j| j.running()).map(|j| format!("work-{}", j.id)).collect();
            for e in entries.filter_map(Result::ok) {
                let name = e.file_name().to_string_lossy().into_owned();
                if name.starts_with("work-") && !live.contains(&name) {
                    let _ = fs::remove_dir_all(e.path());
                }
            }
        }
        let finished = inner.previews.iter().filter(|j| !j.running()).count();
        let mut surplus = finished.saturating_sub(MOST_KEPT_JOBS * 4);
        inner.previews.retain(|j| j.running() || { let keep = surplus == 0; surplus = surplus.saturating_sub(1); keep });
        let job = Job::new("", &key, true, None);
        if cached(&key) {
            let facts = read_json(&folder.join(format!("{key}.json"))).ok();
            let mut s = job.state.lock().unwrap();
            s.state = "done";
            s.ended = Some(job.started);
            s.facts = facts;
        } else {
            if inner.previews.iter().filter(|j| j.running()).count() >= limit {
                return Err(format!("{limit} previews are being made: wait for one to finish"));
            }
            let (me, program, folder) = (job.clone(), self.program.clone(), folder.clone());
            let options = build_options(&settings, Some(&PREVIEW_DETAIL));
            let handle = std::thread::Builder::new().name(format!("preview {key}")).spawn(move || {
                let work = folder.join(format!("work-{}", me.id));
                let mut command = exporter_command(&program, &work, &format!("preview-{}", me.key), &[("--raster-width", "512".into())]);
                command.push("--no-climate-states".into());
                for (k, v) in options {
                    command.push(k.into());
                    command.push(v);
                }
                let result: Said<Value> = (|| {
                    let code = me.run_exporter(command)?;
                    if me.cancelled.load(Ordering::SeqCst) {
                        return Err("\u{0}cancelled".into());
                    }
                    if code != 0 || !work.join("manifest.json").exists() {
                        let log = me.state.lock().unwrap().log.clone();
                        return Err(log.iter().rev().find(|l| l.starts_with("export-world:")).cloned()
                            .unwrap_or_else(|| format!("the preview stopped (exit code {code})")));
                    }
                    let b = Bundle::open(&work)?;
                    let shape = b.shape("raster_elevation_m");
                    let (h, w) = (shape[0], shape[1]);
                    let image = picture(b.i16s("raster_elevation_m"), b.u8s("raster_water"), h, w, 1)?;
                    let ocean = b.manifest["planet"]["ocean_share"].as_f64().unwrap_or(0.0);
                    let land: f64 = if b.has("area_km2") {
                        let n = b.manifest["land_cells"].as_u64().unwrap_or(0) as usize;
                        b.floats("area_km2").iter().take(n).map(|&x| f64::from(x)).sum()
                    } else {
                        0.0
                    };
                    let facts = json!({"land_share": ((1.0 - ocean) * 1000.0).round() / 1000.0,
                        "highest_m": b.i16s("raster_elevation_m").iter().copied().max().unwrap_or(0), "land_km2": land, "settings": settings});
                    fs::write(folder.join(format!("{}.json", me.key)), facts.to_string()).map_err(|e| e.to_string())?;
                    fs::write(folder.join(format!("{}.png", me.key)), image).map_err(|e| e.to_string())?;
                    Ok(facts)
                })();
                let _ = remove_folder(&work);
                match result {
                    Ok(facts) => {
                        me.state.lock().unwrap().facts = Some(facts);
                        me.finish("done", None);
                        trim_previews(&folder);
                    }
                    Err(e) if e == "\u{0}cancelled" => me.finish("cancelled", None),
                    Err(e) => me.finish("failed", Some(e)),
                }
            }).map_err(|e| e.to_string())?;
            *job.thread.lock().unwrap() = Some(handle);
        }
        inner.previews.push(job.clone());
        Ok(job)
    }

    pub fn preview_job(&self, id: &str) -> Said<Arc<Job>> {
        self.inner.lock().unwrap().previews.iter().find(|j| j.id == id).cloned().ok_or_else(|| "no such preview".to_string())
    }

    pub fn cancel_previews(&self) {
        let running: Vec<Arc<Job>> = self.inner.lock().unwrap().previews.iter().filter(|j| j.running()).cloned().collect();
        for j in &running {
            j.cancel();
        }
        for j in &running {
            j.join(std::time::Duration::from_secs(15));
        }
    }

    /// Stop every job (the server is closing).
    pub fn stop_all(&self) {
        let inner = self.inner.lock().unwrap();
        for j in inner.jobs.iter().chain(inner.previews.iter()).filter(|j| j.running()) {
            j.cancel();
        }
    }
}

fn trim_previews(folder: &Path) {
    let mut pictures: Vec<(SystemTime, PathBuf)> = fs::read_dir(folder)
        .into_iter()
        .flatten()
        .filter_map(Result::ok)
        .filter(|e| e.path().extension().is_some_and(|x| x == "png"))
        .filter_map(|e| Some((e.metadata().ok()?.modified().ok()?, e.path())))
        .collect();
    pictures.sort_by(|a, b| b.0.cmp(&a.0));
    for (_, p) in pictures.into_iter().skip(KEEP_PREVIEWS) {
        let _ = fs::remove_file(&p);
        let _ = fs::remove_file(p.with_extension("json"));
    }
}

fn preview_settings(build: &Value) -> Value {
    let mut out = Map::new();
    for key in PREVIEW_KEYS {
        if let Some(v) = build.get(key).filter(|v| !v.is_null()) {
            out.insert(key.into(), v.clone());
        }
    }
    if let Some(v) = build.get("tilt_deg").filter(|v| !v.is_null()) {
        out.insert("tilt_deg".into(), v.clone());
    }
    Value::Object(out)
}

pub fn preview_key(build: &Value) -> String {
    key_of_text(&preview_settings(build).to_string())
}

fn strip_nulls(v: Value) -> Value {
    match v {
        Value::Object(m) => Value::Object(m.into_iter().filter(|(_, x)| !x.is_null()).map(|(k, x)| (k, strip_nulls(x))).collect()),
        Value::Array(a) => Value::Array(a.into_iter().map(strip_nulls).collect()),
        other => other,
    }
}

#[cfg(test)]
mod tests {
    use super::lap;

    #[test]
    fn laps_are_read_with_or_without_the_memory_note() {
        assert_eq!(lap("[  12.1 s] history (162 steps to 310 Myr): 12.13 s (rss 0.33 GB)"), Some(("history".into(), 12.13)));
        assert_eq!(lap("[  61.6 s] climate states (5: -2.87, -1.46 °C): 18.19 s (rss 1.07 GB)"), Some(("climate states".into(), 18.19)));
        assert_eq!(lap("[  94.3 s] write: 0.31 s"), Some(("write".into(), 0.31)));
        assert_eq!(lap("mesh… surface… climate…"), None);
    }
}
