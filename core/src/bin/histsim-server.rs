//! The history server: `histsim-server <scenario.toml> <histsim folder> [port]`.

use histsim_core::scenario::Scenario;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [scenario, folder, rest @ ..] = &args[..] else {
        eprintln!("histsim-server <scenario.toml> <histsim folder> [port]");
        std::process::exit(2);
    };
    let port = rest.first().and_then(|p| p.parse().ok()).unwrap_or(8770);
    let result = Scenario::load(scenario, folder)
        .map_err(|e| e.to_string())
        .and_then(|s| histsim_core::server::serve(s, folder.into(), port));
    if let Err(e) = result {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
