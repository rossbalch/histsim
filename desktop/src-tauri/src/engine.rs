//! The engine folder (tools/package_engine.py): finding it, running it, and asking it things over HTTP.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpStream;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::Duration;

/// HISTSIM_ENGINE; else `engine` beside the program; else `engine-build/engine` above it (a build from source).
pub fn folder() -> Result<PathBuf, String> {
    let has = |f: &Path| (f.join("python").join("python.exe").is_file() || f.join(SERVER).is_file()) && f.join("histsim").is_dir();
    if let Some(given) = std::env::var_os("HISTSIM_ENGINE") {
        let given = PathBuf::from(given);
        return if has(&given) { Ok(given) } else { Err(format!("HISTSIM_ENGINE names no engine folder: {}", given.display())) };
    }
    let program = std::env::current_exe().map_err(|e| e.to_string())?;
    for above in program.ancestors().skip(1) {
        for place in [above.join("engine"), above.join("engine-build").join("engine")] {
            if has(&place) {
                return Ok(place);
            }
        }
    }
    Err("The engine folder was not found beside the program.".into())
}

/// The Rust engine (core/, `histsim-server --app`): used when the engine folder holds it, else the Python one.
const SERVER: &str = "histsim-server.exe";

/// The same port at every start where it is free: the screens' own choices are kept by the browser under the address.
const USUAL_PORT: u16 = 47_615;

fn port_to_use() -> u16 {
    // (tried by binding it: on Windows the engine could share a port in use without being told)
    if std::net::TcpListener::bind(("127.0.0.1", USUAL_PORT)).is_ok() { USUAL_PORT } else { 0 }
}

/// Start the engine's app; returns the process and the port once it is listening.
pub fn start(folder: &Path, env: &[(&str, std::ffi::OsString)], log_path: &Path) -> Result<(Child, u16), String> {
    let _ = std::fs::rename(log_path, log_path.with_extension("previous.log")); // (a crash's report outlives a restart)
    let log = std::fs::File::create(log_path).map_err(|e| e.to_string())?;
    let port = port_to_use().to_string();
    let mut command;
    if folder.join(SERVER).is_file() {
        command = Command::new(folder.join(SERVER));
        command.args(["--app".as_ref(), folder.join("histsim").as_os_str(), port.as_ref()]).current_dir(folder.join("histsim"));
    } else {
        command = Command::new(folder.join("python").join("python.exe"));
        // faulthandler: should Python itself crash, the log says where it was
        command.args(["-X", "faulthandler", "-m", "histsim", "app", "--port", &port]).current_dir(folder.join("histsim"));
    }
    command
        .envs(env.iter().map(|(k, v)| (k, v)))
        .stdin(Stdio::null()).stdout(Stdio::piped()).stderr(log);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    let mut child = command.spawn().map_err(|e| format!("The engine could not be started: {e}"))?;
    tie(&child)?;
    let mut out = BufReader::new(child.stdout.take().expect("piped"));
    let mut line = String::new();
    out.read_line(&mut line).map_err(|e| e.to_string())?;
    let port = line.split("http://127.0.0.1:").nth(1)
        .and_then(|rest| rest.split('/').next()).and_then(|p| p.parse().ok());
    std::thread::spawn(move || { let _ = std::io::copy(&mut out, &mut std::io::sink()); });
    match port {
        Some(port) => Ok((child, port)),
        None => {
            let _ = child.kill();
            Err(format!("The engine stopped as it started. What it said is in {}", log_path.display()))
        }
    }
}

/// Have Windows end the engine, and the programs it starts, when this program ends however it ends.
#[cfg(windows)]
fn tie(child: &Child) -> Result<(), String> {
    use std::os::windows::io::AsRawHandle;
    use windows_sys::Win32::System::JobObjects::*;
    unsafe {
        let job = CreateJobObjectW(std::ptr::null(), std::ptr::null()); // (left open: closed by Windows at our end)
        let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = std::mem::zeroed();
        limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        let size = std::mem::size_of_val(&limits) as u32;
        if job.is_null()
            || SetInformationJobObject(job, JobObjectExtendedLimitInformation, (&raw const limits).cast(), size) == 0
            || AssignProcessToJobObject(job, child.as_raw_handle() as _) == 0
        {
            return Err("Windows would not tie the engine to this window.".into());
        }
    }
    Ok(())
}

#[cfg(not(windows))]
fn tie(_child: &Child) -> Result<(), String> {
    Ok(())
}

/// One request of the engine: its JSON reply, or what it said was wrong.
pub fn ask(port: u16, path: &str, body: Option<&str>) -> Result<serde_json::Value, String> {
    let fail = |e: std::io::Error| e.to_string();
    let mut stream = TcpStream::connect(("127.0.0.1", port)).map_err(fail)?;
    stream.set_read_timeout(Some(Duration::from_secs(600))).map_err(fail)?;
    let method = if body.is_some() { "POST" } else { "GET" };
    let body = body.unwrap_or("");
    write!(stream, "{method} {path} HTTP/1.0\r\nHost: 127.0.0.1:{port}\r\nX-Histsim: 1\r\n\
                    Content-Type: application/json\r\nContent-Length: {}\r\n\r\n{body}", body.len()).map_err(fail)?;
    let mut reply = Vec::new();
    stream.read_to_end(&mut reply).map_err(fail)?;
    let reply = String::from_utf8_lossy(&reply);
    let (head, text) = reply.split_once("\r\n\r\n").ok_or("no reply from the engine")?;
    let value: serde_json::Value = serde_json::from_str(text).map_err(|e| e.to_string())?;
    if head.split_whitespace().nth(1) == Some("200") {
        Ok(value)
    } else {
        Err(value["error"].as_str().unwrap_or("the engine refused").to_string())
    }
}
