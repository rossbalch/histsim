//! histsim's window. Starts the engine folder, shows the screens it serves, saves the history on closing, and stops
//! it. The screens are ordinary web pages from the engine and are given no access to this program.

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod data;
mod engine;

use std::sync::atomic::{AtomicBool, AtomicU16, Ordering};
use tauri::{AppHandle, Manager, WebviewWindowBuilder, WindowEvent};
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons, MessageDialogKind};

static PORT: AtomicU16 = AtomicU16::new(0);
static CLOSING: AtomicBool = AtomicBool::new(false);

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .setup(|app| {
            let app = app.handle().clone();
            std::thread::spawn(move || open(app));
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                api.prevent_close();
                if !CLOSING.swap(true, Ordering::SeqCst) {
                    let app = window.app_handle().clone();
                    std::thread::spawn(move || close(app));
                }
            }
        })
        .run(tauri::generate_context!())
        .expect("histsim could not start");
}

fn open(app: AppHandle) {
    if let Err(why) = start(&app) {
        app.dialog().message(why).title("histsim").kind(MessageDialogKind::Error).blocking_show();
        app.exit(1);
    }
}

/// Ask where the data lives (the first time), then make the window and start the engine.
fn start(app: &AppHandle) -> Result<(), String> {
    let folder = engine::folder()?;
    let Some(data) = data::choose(app)? else {
        app.exit(0);
        return Ok(());
    };
    let config = app.config().app.windows.first().ok_or("no window is described")?;
    let mut builder = WebviewWindowBuilder::from_config(app, config).map_err(|e| e.to_string())?;
    if let Some(portable) = &data.portable {
        builder = builder.data_directory(portable.join("webview"));
    }
    let window = builder.build().map_err(|e| e.to_string())?;
    let log = data.portable.clone().unwrap_or_else(std::env::temp_dir).join("histsim-engine.log");
    loop {
        let (mut engine, port) = engine::start(&folder, &data.env, &log)?;
        PORT.store(port, Ordering::SeqCst);
        let page = format!("http://127.0.0.1:{port}/start").parse().expect("an address");
        window.navigate(page).map_err(|e| e.to_string())?;
        // watch it: a window whose engine has gone shows only "refused to connect", with no way back
        let _ = engine.wait();
        if CLOSING.load(Ordering::SeqCst) {
            return Ok(());
        }
        PORT.store(0, Ordering::SeqCst);
        let again = app.dialog()
            .message(format!("histsim's engine stopped unexpectedly. A history that was not saved is lost; your worlds \
                              and saved histories are kept.\n\nWhat happened is recorded in {}",
                             log.with_extension("previous.log").display()))
            .title("histsim").kind(MessageDialogKind::Error)
            .buttons(MessageDialogButtons::OkCancelCustom("Restart".into(), "Quit".into()))
            .blocking_show();
        if !again {
            app.exit(0);
            return Ok(());
        }
    }
}

/// A build in progress is asked about first; a history on screen is saved as "Autosave", as the screens do.
fn close(app: AppHandle) {
    let port = PORT.load(Ordering::SeqCst);
    let window = app.get_webview_window("main");
    if port != 0 {
        let building = engine::ask(port, "/api/app/worlds", None).ok()
            .and_then(|r| r["worlds"].as_array().map(|w| w.iter().any(|w| w["state"] == "building")))
            .unwrap_or(false);
        if building {
            let stop = app.dialog().message("A world is being built. Closing now stops it.").title("histsim")
                .buttons(MessageDialogButtons::OkCancelCustom("Close anyway".into(), "Keep building".into()))
                .blocking_show();
            if !stop {
                CLOSING.store(false, Ordering::SeqCst);
                return;
            }
        }
        if let Some(window) = &window {
            let _ = window.hide();
        }
        let lived = engine::ask(port, "/api/history/status", None).ok()
            .and_then(|r| r["frames"].as_array().map(|f| !f.is_empty() && r["loading"].is_null()))
            .unwrap_or(false);
        // (a history still being played again from its save is not saved: the save it comes from is already kept)
        if lived {
            if let Err(why) = engine::ask(port, "/api/app/history_save", Some("{\"auto\": true}")) {
                let leave = app.dialog().message(format!("The history could not be saved: {why}"))
                    .title("histsim").kind(MessageDialogKind::Error)
                    .buttons(MessageDialogButtons::OkCancelCustom("Close anyway".into(), "Go back".into()))
                    .blocking_show();
                if !leave {
                    if let Some(window) = &window {
                        let _ = window.show();
                    }
                    CLOSING.store(false, Ordering::SeqCst);
                    return;
                }
            }
        }
    }
    app.exit(0);
}
