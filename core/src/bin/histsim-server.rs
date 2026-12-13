//! The history server and the app.
//!
//! `histsim-server <scenario.toml> <histsim folder> [port]`: one world given at the start.
//! `histsim-server --app <histsim folder> [port] [library folder]`: the app, with its library of worlds (the library's
//! usual place, `HISTSIM_HOME`, or the folder given).

use histsim_core::scenario::Scenario;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let port_of = |s: Option<&String>| -> Result<u16, String> {
        match s {
            None => Ok(8770),
            Some(p) => p.parse().map_err(|_| format!("the port must be a number from 0 to 65535, not {p:?}")),
        }
    };
    let result = match &args[..] {
        [flag, folder, rest @ ..] if flag == "--app" => {
            let home = rest.get(1).map(std::path::PathBuf::from);
            port_of(rest.first()).and_then(|port| histsim_core::server::serve_app(folder.into(), home, port))
        }
        [scenario, folder, rest @ ..] => Scenario::load(scenario, folder)
            .map_err(|e| e.to_string())
            .and_then(|s| port_of(rest.first()).and_then(|port| histsim_core::server::serve(s, folder.into(), port))),
        _ => {
            eprintln!("histsim-server <scenario.toml> <histsim folder> [port]\nhistsim-server --app <histsim folder> [port] [library folder]");
            std::process::exit(2);
        }
    };
    if let Err(e) = result {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
