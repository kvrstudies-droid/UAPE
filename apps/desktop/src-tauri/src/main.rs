//! UAPE Studio — Tauri v2 desktop shell (Track B §B1).
//!
//! Sidecar lifecycle (§B2 contract):
//! 1. spawn `binaries/uape-sidecar` (PyInstaller bundle of
//!    `src/uape_layout/sidecar_server.py`);
//! 2. parse the FIRST stdout line (`{"event":"ready","port":...,"token":...}`)
//!    and emit it to the webview as the `sidecar-ready` IPC event — the
//!    bearer token is never hardcoded in JS;
//! 3. on window close / app exit, write `shutdown` to the child's stdin so
//!    the sidecar's watcher terminates uvicorn cleanly (PyInstaller child
//!    process trees on Windows must not rely on `process.kill()` alone).

use std::sync::Mutex;

use tauri::{Emitter, Manager, RunEvent, WindowEvent};
use tauri_plugin_shell::process::{CommandChild, CommandEvent};
use tauri_plugin_shell::ShellExt;

struct SidecarHandle(Mutex<Option<CommandChild>>);
struct SidecarReadyState(Mutex<Option<SidecarReady>>);

#[derive(Clone, serde::Serialize)]
struct SidecarReady {
    port: u64,
    token: String,
}

#[tauri::command]
fn get_sidecar_ready(state: tauri::State<'_, SidecarReadyState>) -> Option<SidecarReady> {
    state.0.lock().ok().and_then(|guard| guard.clone())
}

fn write_shutdown(handle: &tauri::AppHandle) {
    if let Some(state) = handle.try_state::<SidecarHandle>() {
        if let Ok(mut guard) = state.0.lock() {
            // Take/drop once so CloseRequested + RunEvent::Exit never double-writes
            // and closing the stdin handle delivers EOF cleanly.
            if let Some(mut child) = guard.take() {
                let _ = child.write(b"shutdown\n");
                drop(child);
            }
        }
    }
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .manage(SidecarHandle(Mutex::new(None)))
        .manage(SidecarReadyState(Mutex::new(None)))
        .invoke_handler(tauri::generate_handler![get_sidecar_ready])
        .setup(|app| {
            let handle = app.handle().clone();
            let sidecar = handle.shell().sidecar("uape-sidecar")?;
            let (mut rx, child) = sidecar.spawn()?;
            if let Some(state) = handle.try_state::<SidecarHandle>() {
                if let Ok(mut guard) = state.0.lock() {
                    *guard = Some(child);
                }
            }
            tauri::async_runtime::spawn(async move {
                while let Some(event) = rx.recv().await {
                    match event {
                        CommandEvent::Stdout(line) => {
                            let text = String::from_utf8_lossy(&line);
                            if let Ok(payload) =
                                serde_json::from_str::<serde_json::Value>(text.trim())
                            {
                                if payload.get("event").and_then(|v| v.as_str()) == Some("ready") {
                                    let ready = SidecarReady {
                                        port: payload
                                            .get("port")
                                            .and_then(|v| v.as_u64())
                                            .unwrap_or(0),
                                        token: payload
                                            .get("token")
                                            .and_then(|v| v.as_str())
                                            .unwrap_or_default()
                                            .to_string(),
                                    };
                                    if let Some(rs) = handle.try_state::<SidecarReadyState>() {
                                        if let Ok(mut guard) = rs.0.lock() {
                                            *guard = Some(ready.clone());
                                        }
                                    }
                                    let _ = handle.emit("sidecar-ready", &ready);
                                }
                            }
                        }
                        CommandEvent::Terminated(_) => {
                            if let Some(state) = handle.try_state::<SidecarHandle>() {
                                if let Ok(mut guard) = state.0.lock() {
                                    let _ = guard.take();
                                }
                            }
                            if let Some(rs) = handle.try_state::<SidecarReadyState>() {
                                if let Ok(mut guard) = rs.0.lock() {
                                    let _ = guard.take();
                                }
                            }
                            let _ = handle.emit("sidecar-terminated", ());
                            break;
                        }
                        _ => {}
                    }
                }
            });
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { .. } = event {
                write_shutdown(window.app_handle());
            }
        })
        .build(tauri::generate_context!())
        .expect("error while building UAPE desktop")
        .run(|app_handle, event| {
            if let RunEvent::Exit = event {
                write_shutdown(app_handle);
            }
        });
}
