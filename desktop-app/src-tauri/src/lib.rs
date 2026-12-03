use std::sync::Mutex;

use tauri::{Manager, RunEvent};
use tauri_plugin_shell::process::{CommandChild, CommandEvent};
use tauri_plugin_shell::ShellExt;

/// Holds the running panda-agent-runtime sidecar so we can kill it when the
/// app exits. Without this, closing the window would leave the Python
/// process (and its bound port 8765) running in the background.
struct SidecarState(Mutex<Option<CommandChild>>);

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
  tauri::Builder::default()
    .plugin(tauri_plugin_shell::init())
    .manage(SidecarState(Mutex::new(None)))
    .setup(|app| {
      if cfg!(debug_assertions) {
        app.handle().plugin(
          tauri_plugin_log::Builder::default()
            .level(log::LevelFilter::Info)
            .build(),
        )?;
      }

      // Spawn the bundled Python backend (desktop_runtime/main.py, built with
      // PyInstaller as panda-agent-runtime) as a sidecar. It binds to
      // 127.0.0.1:8765 and the Next.js frontend talks to it over HTTP/SSE
      // (see desktop-app/src/lib/api.ts).
      let sidecar = app
        .shell()
        .sidecar("panda-agent-runtime")
        .expect("failed to resolve panda-agent-runtime sidecar binary");
      let (mut rx, child) = sidecar
        .spawn()
        .expect("failed to spawn panda-agent-runtime sidecar");

      *app.state::<SidecarState>().0.lock().unwrap() = Some(child);

      tauri::async_runtime::spawn(async move {
        while let Some(event) = rx.recv().await {
          match event {
            CommandEvent::Stdout(line) => log::info!("[runtime] {}", String::from_utf8_lossy(&line)),
            CommandEvent::Stderr(line) => log::info!("[runtime] {}", String::from_utf8_lossy(&line)),
            CommandEvent::Error(err) => log::error!("[runtime] spawn error: {err}"),
            CommandEvent::Terminated(payload) => {
              log::warn!("[runtime] exited: {payload:?}");
              break;
            }
            _ => {}
          }
        }
      });

      Ok(())
    })
    .build(tauri::generate_context!())
    .expect("error while building tauri application")
    .run(|app_handle, event| {
      // Make sure the sidecar doesn't outlive the window.
      if matches!(event, RunEvent::ExitRequested { .. } | RunEvent::Exit) {
        if let Some(child) = app_handle.state::<SidecarState>().0.lock().unwrap().take() {
          let _ = child.kill();
        }
      }
    });
}
