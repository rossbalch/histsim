//! A small HTTP/1.1 server for the app's own screens, over `std::net`: it listens on 127.0.0.1 only, one thread per
//! connection, no keep-alive. The checks are the Python server's (legacy/python/histsim/server.py): a request must name the
//! viewer's own host, a POST must come from it (Origin) and carry JSON of limited size.

use std::collections::BTreeMap;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, RwLock};
use std::time::Duration;

use serde_json::Value;

/// Largest request body: 1 MiB for the app routes, 4 KiB for history commands (as in Python).
pub const MAX_APP_BODY: usize = 1 << 20;
pub const MAX_COMMAND_BODY: usize = 4096;
const MAX_HEAD: usize = 16 * 1024;

pub struct Request {
    pub method: String,
    pub path: String,
    pub query: BTreeMap<String, String>,
    pub body: Vec<u8>,
}

impl Request {
    pub fn get(&self, key: &str) -> Option<&str> {
        self.query.get(key).map(String::as_str)
    }

    /// An integer query value, or `default` if absent; an unparsable one is an error.
    pub fn int(&self, key: &str, default: i64) -> Result<i64, Failure> {
        match self.get(key) {
            None => Ok(default),
            Some(v) => v.trim().parse().map_err(|_| Failure::bad(format!("{key} must be a whole number"))),
        }
    }

    pub fn float(&self, key: &str) -> Result<f64, Failure> {
        self.get(key).unwrap_or("").trim().parse::<f64>().ok().filter(|v| v.is_finite()).ok_or_else(|| Failure::bad(format!("{key} must be a number")))
    }

    pub fn json(&self) -> Result<Value, Failure> {
        match serde_json::from_slice::<Value>(&self.body) {
            Ok(v @ Value::Object(_)) => Ok(v),
            Ok(_) => Err(Failure::bad("a command is an object")),
            Err(e) => Err(Failure::bad(format!("not JSON: {e}"))),
        }
    }
}

pub struct Response {
    pub status: u16,
    pub kind: &'static str,
    pub body: Vec<u8>,
    pub headers: Vec<(String, String)>,
}

impl Response {
    pub fn json(v: &Value) -> Self {
        Self { status: 200, kind: "application/json", body: v.to_string().into_bytes(), headers: Vec::new() }
    }

    pub fn bytes(body: Vec<u8>) -> Self {
        Self { status: 200, kind: "application/octet-stream", body, headers: Vec::new() }
    }

    pub fn of(kind: &'static str, body: Vec<u8>) -> Self {
        Self { status: 200, kind, body, headers: Vec::new() }
    }

    pub fn with(mut self, key: &str, value: &str) -> Self {
        self.headers.push((key.to_string(), value.to_string()));
        self
    }
}

/// An error with the status Python would have sent: 400 a bad request, 404 not found, 409 no world open, 500 other.
#[derive(Debug)]
pub struct Failure {
    pub status: u16,
    pub message: String,
    /// more for the reply's body (a 503 "still loading" carries the year reached and the year aimed for)
    pub info: Option<Value>,
}

impl Failure {
    /// The history is being played again from a save: asked of the engine, this answers at once with how far it has got.
    pub fn loading(year: i64, to: i64) -> Self {
        Self { status: 503, message: "still loading the saved history".into(), info: Some(serde_json::json!({"loading": true, "year": year, "to": to})) }
    }
    pub fn bad(m: impl Into<String>) -> Self {
        Self { status: 400, message: m.into(), info: None }
    }
    pub fn missing(m: impl Into<String>) -> Self {
        Self { status: 404, message: m.into(), info: None }
    }
    pub fn no_world() -> Self {
        Self { status: 409, message: "no world is open".into(), info: None }
    }
    pub fn internal(m: impl Into<String>) -> Self {
        Self { status: 500, message: m.into(), info: None }
    }
}

pub type Reply = Result<Response, Failure>;

pub trait Handler: Send + Sync + 'static {
    fn handle(&self, request: Request) -> Reply;
    /// Called once the listener stops, so nothing outlives the app.
    fn close(&self) {}
}

pub struct Server {
    listener: TcpListener,
    pub port: u16,
    allowed: Arc<RwLock<Vec<String>>>,
    stop: Arc<AtomicBool>,
}

fn status_text(code: u16) -> &'static str {
    match code {
        200 => "OK",
        400 => "Bad Request",
        403 => "Forbidden",
        404 => "Not Found",
        409 => "Conflict",
        413 => "Payload Too Large",
        503 => "Service Unavailable",
        _ => "Internal Server Error",
    }
}

fn unescape(s: &str) -> String {
    let b = s.as_bytes();
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        match b[i] {
            b'+' => out.push(b' '),
            b'%' if i + 2 < b.len() && b[i + 1].is_ascii_hexdigit() && b[i + 2].is_ascii_hexdigit() => {
                let digit = |c: u8| (c as char).to_digit(16).unwrap_or(0) as u8;
                out.push(digit(b[i + 1]) * 16 + digit(b[i + 2]));
                i += 2;
            }
            c => out.push(c),
        }
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}

pub fn parse_query(q: &str) -> BTreeMap<String, String> {
    q.split('&')
        .filter(|p| !p.is_empty())
        .map(|p| match p.split_once('=') {
            Some((k, v)) => (unescape(k), unescape(v)),
            None => (unescape(p), String::new()),
        })
        .collect()
}

fn send(stream: &mut TcpStream, r: &Response, head_only: bool) {
    let mut head = format!(
        "HTTP/1.1 {} {}\r\nContent-Type: {}\r\nContent-Length: {}\r\nConnection: close\r\n",
        r.status,
        status_text(r.status),
        r.kind,
        r.body.len()
    );
    if !r.headers.iter().any(|(k, _)| k.eq_ignore_ascii_case("cache-control")) {
        head.push_str("Cache-Control: no-store\r\n");
    }
    for (k, v) in &r.headers {
        head.push_str(&format!("{k}: {v}\r\n"));
    }
    head.push_str("\r\n");
    let _ = stream.write_all(head.as_bytes());
    if !head_only {
        let _ = stream.write_all(&r.body);
    }
    let _ = stream.flush();
}

fn fail(stream: &mut TcpStream, status: u16, message: &str) {
    fail_with(stream, status, message, None)
}

fn fail_with(stream: &mut TcpStream, status: u16, message: &str, info: Option<Value>) {
    let mut body = serde_json::json!({"error": message});
    if let (Some(Value::Object(extra)), Some(map)) = (info, body.as_object_mut()) {
        map.extend(extra);
    }
    let body = body.to_string().into_bytes();
    send(stream, &Response { status, kind: "application/json", body, headers: Vec::new() }, false);
}

/// One line of a request head, read no further than the head may run: a line with no end stops there.
fn head_line(reader: &mut BufReader<TcpStream>, into: &mut String) -> usize {
    reader.by_ref().take(MAX_HEAD as u64 + 1).read_line(into).unwrap_or(0)
}

/// How many requests may be served at once.
const MOST_CONNECTIONS: usize = 64;
static CONNECTIONS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

struct Connection;

impl Connection {
    fn open() -> Option<Self> {
        if CONNECTIONS.fetch_add(1, Ordering::SeqCst) >= MOST_CONNECTIONS {
            CONNECTIONS.fetch_sub(1, Ordering::SeqCst);
            return None;
        }
        Some(Connection)
    }
}

impl Drop for Connection {
    fn drop(&mut self) {
        CONNECTIONS.fetch_sub(1, Ordering::SeqCst);
    }
}

fn serve(mut stream: TcpStream, handler: &dyn Handler, allowed: &RwLock<Vec<String>>) {
    let _ = stream.set_read_timeout(Some(Duration::from_secs(20)));
    let Ok(clone) = stream.try_clone() else { return };
    let mut reader = BufReader::new(clone);
    let mut line = String::new();
    if head_line(&mut reader, &mut line) == 0 {
        return;
    }
    if !line.ends_with('\n') {
        return fail(&mut stream, 400, "request head too large");
    }
    let mut parts = line.split_whitespace();
    let (Some(method), Some(target)) = (parts.next(), parts.next()) else {
        return fail(&mut stream, 400, "bad request");
    };
    let (method, target) = (method.to_string(), target.to_string());
    let head_only = method == "HEAD";
    let mut headers: BTreeMap<String, String> = BTreeMap::new();
    let mut size = line.len();
    loop {
        let mut h = String::new();
        if head_line(&mut reader, &mut h) == 0 {
            return;
        }
        size += h.len();
        if size > MAX_HEAD {
            return fail(&mut stream, 400, "request head too large");
        }
        let h = h.trim_end();
        if h.is_empty() {
            break;
        }
        if let Some((k, v)) = h.split_once(':') {
            headers.insert(k.trim().to_ascii_lowercase(), v.trim().to_string());
        }
    }
    let (path, query) = match target.split_once('?') {
        Some((p, q)) => (unescape(p), parse_query(q)),
        None => (unescape(&target), BTreeMap::new()),
    };
    let hosts = allowed.read().unwrap();
    let host_ok = headers.get("host").is_some_and(|h| hosts.iter().any(|a| a == h));
    if !host_ok {
        return fail(&mut stream, 403, "not from the viewer");
    }
    let mut body = Vec::new();
    if method == "POST" {
        let origin_ok = headers.get("origin").is_none_or(|o| hosts.iter().any(|a| a == o.trim_start_matches("http://")));
        let json = headers.get("content-type").is_some_and(|c| c.split(';').next() == Some("application/json"));
        if !origin_ok || !json {
            return fail(&mut stream, 403, "not from the viewer");
        }
        let limit = if path.starts_with("/api/app/") { MAX_APP_BODY } else { MAX_COMMAND_BODY };
        let length: usize = headers.get("content-length").and_then(|l| l.parse().ok()).unwrap_or(0);
        if length == 0 {
            return fail(&mut stream, 400, "no command");
        }
        if length > limit {
            return fail(&mut stream, 400, "no command");
        }
        body.resize(length, 0);
        if reader.read_exact(&mut body).is_err() {
            return fail(&mut stream, 400, "no command");
        }
    } else if method != "GET" && method != "HEAD" {
        return fail(&mut stream, 404, "not found");
    }
    drop(hosts);
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        handler.handle(Request { method, path, query, body })
    }));
    match result {
        Ok(Ok(r)) => send(&mut stream, &r, head_only),
        Ok(Err(f)) => fail_with(&mut stream, f.status, &f.message, f.info),
        Err(_) => fail(&mut stream, 500, "internal error"),
    }
}

impl Server {
    /// Listen on 127.0.0.1 (port 0: any free one).
    pub fn bind(port: u16) -> std::io::Result<Self> {
        let listener = TcpListener::bind(SocketAddr::from(([127, 0, 0, 1], port)))?;
        let port = listener.local_addr()?.port();
        let allowed = Arc::new(RwLock::new(vec![format!("127.0.0.1:{port}"), format!("localhost:{port}")]));
        Ok(Self { listener, port, allowed, stop: Arc::new(AtomicBool::new(false)) })
    }

    /// A flag that, once set, makes `run` return after the next connection.
    pub fn stopper(&self) -> Arc<AtomicBool> {
        self.stop.clone()
    }

    pub fn run(self, handler: Arc<dyn Handler>) {
        for stream in self.listener.incoming() {
            if self.stop.load(Ordering::SeqCst) {
                break;
            }
            let Ok(stream) = stream else { continue };
            let handler = handler.clone();
            let allowed = self.allowed.clone();
            let Some(guard) = Connection::open() else {
                let mut stream = stream;
                fail(&mut stream, 503, "busy: try again");
                continue;
            };
            std::thread::spawn(move || {
                let _guard = guard;
                serve(stream, handler.as_ref(), &allowed)
            });
        }
        handler.close();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn query_values_are_unescaped() {
        let q = parse_query("a=1&text=hello%20there+you&flag");
        assert_eq!(q["a"], "1");
        assert_eq!(q["text"], "hello there you");
        assert_eq!(q["flag"], "");
    }

    #[test]
    fn percent_at_the_end_is_kept() {
        assert_eq!(unescape("50%"), "50%");
        assert_eq!(unescape("%4"), "%4");
        assert_eq!(unescape("%41"), "A");
        assert_eq!(unescape("%a\u{e9}x"), "%a\u{e9}x");
        assert_eq!(unescape("%+4z"), "% 4z"); // (a bad escape is kept; the plus after it is still a space)
    }
}
