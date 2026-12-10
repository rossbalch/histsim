//! Where the data lives, asked on first start and remembered beside the program in `histsim-settings.json`:
//! `{"portable": "data"}` (a folder with the program, for any computer), or
//! `{"computers": {"<id>": {"library": "<folder, or empty for the user folder>"}}}` (asked once on each computer).
//! The engine reads and rewrites the same file (histsim/library.py) when the library folder is changed in the app.

use serde_json::{json, Value};
use std::path::{Path, PathBuf};
use tauri::AppHandle;
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons, MessageDialogResult};

pub struct Data {
    /// What to tell the engine, as environment variables.
    pub env: Vec<(&'static str, std::ffi::OsString)>,
    /// The folder that travels with the program, when that is the choice: the window's cache and the log go there too.
    pub portable: Option<PathBuf>,
}

/// None when the person chose to quit.
pub fn choose(app: &AppHandle) -> Result<Option<Data>, String> {
    if std::env::var_os("HISTSIM_HOME").is_some() {
        return Ok(Some(Data { env: Vec::new(), portable: None })); // (set for development: nothing to ask)
    }
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    let program = exe.parent().ok_or("the program has no folder")?.to_path_buf();
    let beside = writable(&program);
    // a program folder that cannot be written (Program Files) keeps its settings in the user folder
    let file = if beside { program.clone() } else { user_folder() }.join("histsim-settings.json");
    let id = computer();
    loop {
        let mut settings: Value = std::fs::read_to_string(&file).ok().and_then(|t| serde_json::from_str(&t).ok())
            .filter(Value::is_object).unwrap_or_else(|| json!({}));
        let env = || vec![("HISTSIM_SETTINGS", file.clone().into_os_string()),
                          ("HISTSIM_PROGRAM", program.clone().into_os_string()),
                          ("HISTSIM_COMPUTER", id.clone().into())];
        let mut lost = None;
        if let Some(inside) = settings["portable"].as_str() {
            let data = program.join(inside);
            if std::fs::create_dir_all(&data).is_ok() && writable(&data) {
                return Ok(Some(Data { env: env(), portable: Some(data) }));
            }
            lost = Some(data);
        } else if let Some(library) = settings["computers"][&id]["library"].as_str() {
            if library.is_empty() || (Path::new(library).is_dir() && writable(Path::new(library))) {
                return Ok(Some(Data { env: env(), portable: None }));
            }
            lost = Some(PathBuf::from(library));
        }
        if let Some(lost) = lost {
            // (a drive left unplugged must not lead quietly to a new, empty library)
            let answer = app.dialog()
                .message(format!("Your data folder cannot be opened:\n\n{}\n\nIf it is on a drive or a network, \
                                  connect it and try again.", lost.display()))
                .title("histsim")
                .buttons(MessageDialogButtons::YesNoCancelCustom("Try again".into(), "Choose again".into(), "Quit".into()))
                .blocking_show_with_result();
            if picked(&answer, "Try again", MessageDialogResult::Yes) {
                continue;
            }
            if !picked(&answer, "Choose again", MessageDialogResult::No) {
                return Ok(None);
            }
        }
        let Some(choice) = ask(app, &program, beside) else { return Ok(None) };
        match choice {
            Choice::Portable => settings["portable"] = json!("data"),
            Choice::Library(library) => {
                settings.as_object_mut().expect("an object").remove("portable");
                if !settings["computers"].is_object() {
                    settings["computers"] = json!({});
                }
                settings["computers"][&id] = json!({ "library": library });
            }
        }
        if let Some(parent) = file.parent() {
            std::fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        }
        std::fs::write(&file, serde_json::to_string_pretty(&settings).expect("json"))
            .map_err(|e| format!("The choice could not be saved in {}: {e}", file.display()))?;
    }
}

enum Choice {
    Portable,
    Library(String),
}

fn ask(app: &AppHandle, program: &Path, beside: bool) -> Option<Choice> {
    let user = user_folder();
    // worlds already kept on this computer, by the app run without its window or an earlier copy of it
    let chosen = std::fs::read_to_string(user.join("config.json")).ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
        .and_then(|c| c["library"].as_str().map(str::to_string))
        .filter(|l| Path::new(l).is_dir());
    let here = chosen.clone().map(PathBuf::from).unwrap_or_else(|| user.clone());
    let have = std::fs::read_dir(here.join("worlds")).map(|mut d| d.next().is_some()).unwrap_or(false);
    let second = if have { "Where they are now" } else { "My user folder" };
    let mut text = String::from("Where should histsim keep your worlds?\n");
    if beside {
        text += &format!("\nWith the program: in {}. Copy the program's folder and they come along.",
                         program.join("data").display());
    }
    if have {
        text += &format!("\nWhere they are now: {} (you already have worlds there).", here.display());
    } else {
        text += &format!("\nMy user folder: {}.", here.display());
    }
    text += "\nAnother folder: one you pick.";
    loop {
        let buttons = if beside {
            MessageDialogButtons::YesNoCancelCustom("With the program".into(), second.into(), "Another folder…".into())
        } else {
            MessageDialogButtons::OkCancelCustom(second.into(), "Another folder…".into())
        };
        let answer = app.dialog().message(text.clone()).title("histsim").buttons(buttons).blocking_show_with_result();
        if beside && picked(&answer, "With the program", MessageDialogResult::Yes) {
            return Some(Choice::Portable);
        }
        if picked(&answer, second, if beside { MessageDialogResult::No } else { MessageDialogResult::Ok }) {
            return Some(Choice::Library(chosen.unwrap_or_default()));
        }
        if let Some(folder) = app.dialog().file().set_title("Keep histsim's worlds in").blocking_pick_folder() {
            if let Ok(folder) = folder.into_path() {
                if std::fs::create_dir_all(folder.join("worlds")).is_ok() {
                    return Some(Choice::Library(folder.display().to_string()));
                }
            }
        }
        let back = app.dialog().message("No folder was chosen.").title("histsim")
            .buttons(MessageDialogButtons::OkCancelCustom("Back".into(), "Quit".into()))
            .blocking_show_with_result();
        if !picked(&back, "Back", MessageDialogResult::Ok) {
            return None;
        }
    }
}

fn picked(answer: &MessageDialogResult, label: &str, plain: MessageDialogResult) -> bool {
    matches!(answer, MessageDialogResult::Custom(text) if text == label) || *answer == plain
}

fn writable(folder: &Path) -> bool {
    let probe = folder.join(".histsim-write-test");
    let ok = std::fs::write(&probe, b"ok").is_ok();
    let _ = std::fs::remove_file(probe);
    ok
}

/// As the engine's standard_home() (histsim/library.py).
fn user_folder() -> PathBuf {
    let var = |name: &str| std::env::var_os(name).filter(|v| !v.is_empty()).map(PathBuf::from);
    let home = var("USERPROFILE").or_else(|| var("HOME")).unwrap_or_default();
    if cfg!(windows) {
        var("APPDATA").unwrap_or_else(|| home.join("AppData").join("Roaming")).join("histsim")
    } else if cfg!(target_os = "macos") {
        home.join("Library").join("Application Support").join("histsim")
    } else {
        var("XDG_DATA_HOME").unwrap_or_else(|| home.join(".local").join("share")).join("histsim")
    }
}

/// A scrambled form of the ID this installation of the system gave itself.
fn computer() -> String {
    let mut hash = 0xcbf2_9ce4_8422_2325u64; // (FNV-1a)
    for byte in machine().bytes() {
        hash = (hash ^ u64::from(byte)).wrapping_mul(0x0100_0000_01b3);
    }
    format!("{hash:016x}")
}

#[cfg(windows)]
fn machine() -> String {
    use windows_sys::Win32::System::Registry::{RegGetValueW, HKEY_LOCAL_MACHINE, RRF_RT_REG_SZ};
    let wide = |s: &str| s.encode_utf16().chain([0]).collect::<Vec<u16>>();
    let (key, name) = (wide("SOFTWARE\\Microsoft\\Cryptography"), wide("MachineGuid"));
    let mut value = [0u16; 128];
    let mut size = std::mem::size_of_val(&value) as u32;
    let read = unsafe {
        RegGetValueW(HKEY_LOCAL_MACHINE, key.as_ptr(), name.as_ptr(), RRF_RT_REG_SZ, std::ptr::null_mut(),
                     value.as_mut_ptr().cast(), &mut size)
    };
    if read == 0 {
        String::from_utf16_lossy(&value[..(size as usize / 2).saturating_sub(1)])
    } else {
        std::env::var("COMPUTERNAME").unwrap_or_default()
    }
}

#[cfg(not(windows))]
fn machine() -> String {
    std::fs::read_to_string("/etc/machine-id").or_else(|_| std::fs::read_to_string("/etc/hostname")).unwrap_or_default()
}
