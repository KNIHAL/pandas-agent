use std::sync::Mutex;

use tauri::{Manager, RunEvent, State};
use tauri_plugin_shell::process::{CommandChild, CommandEvent};
use tauri_plugin_shell::ShellExt;
use uuid::Uuid;

/// Holds the running causly-analyst-runtime sidecar so we can kill it when the
/// app exits. Without this, closing the window would leave the Python
/// process (and its bound port 8765) running in the background.
struct SidecarState(Mutex<Option<CommandChild>>);

/// Random secret generated for this launch. The sidecar refuses any request that does not
/// carry it (see desktop_runtime/security.py), so other programs and web pages that can
/// reach localhost:8765 cannot use the runtime. The webview asks for it with the
/// `runtime_token` command before it makes its first request.
struct RuntimeToken(String);

#[tauri::command]
fn runtime_token(token: State<'_, RuntimeToken>) -> String {
  token.0.clone()
}

fn new_token() -> String {
  format!("{}{}", Uuid::new_v4().simple(), Uuid::new_v4().simple())
}

/// Stop the sidecar *and everything it started*. The packaged runtime is a PyInstaller
/// one-file executable: a bootloader process whose child is the real Python runtime, and
/// killing only the bootloader (what `CommandChild::kill` does) leaves that child running
/// on port 8765. On Windows `taskkill /T` takes the whole tree down; the runtime also exits
/// by itself once this app is gone (CAUSLY_PARENT_PID, see desktop_runtime/lifecycle.py),
/// which covers crashes where this code never runs.
fn stop_sidecar(child: CommandChild) {
  #[cfg(windows)]
  {
    use std::os::windows::process::CommandExt;
    const CREATE_NO_WINDOW: u32 = 0x0800_0000;
    let _ = std::process::Command::new("taskkill")
      .args(["/PID", &child.pid().to_string(), "/T", "/F"])
      .creation_flags(CREATE_NO_WINDOW)
      .status();
  }
  let _ = child.kill();
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
  tauri::Builder::default()
    .plugin(tauri_plugin_shell::init())
    .plugin(tauri_plugin_dialog::init())
    .manage(SidecarState(Mutex::new(None)))
    .manage(RuntimeToken(new_token()))
    .invoke_handler(tauri::generate_handler![runtime_token])
    .setup(|app| {
      if cfg!(debug_assertions) {
        app.handle().plugin(
          tauri_plugin_log::Builder::default()
            .level(log::LevelFilter::Info)
            .build(),
        )?;
      }

      // Spawn the bundled Python backend (desktop_runtime/main.py, built with
      // PyInstaller as causly-analyst-runtime, see desktop-app/scripts/build-sidecar.ps1)
      // as a sidecar. It binds to 127.0.0.1:8765 and the Next.js frontend talks to it over
      // HTTP/SSE (see desktop-app/src/lib/runtime.ts).
      let token = app.state::<RuntimeToken>().0.clone();
      let sidecar = app
        .shell()
        .sidecar("causly-analyst-runtime")
        .expect("failed to resolve causly-analyst-runtime sidecar binary")
        .env("CAUSLY_RUNTIME_TOKEN", token)
        // The runtime exits when this process does (desktop_runtime/lifecycle.py).
        .env("CAUSLY_PARENT_PID", std::process::id().to_string());
      let (mut rx, child) = sidecar
        .spawn()
        .expect("failed to spawn causly-analyst-runtime sidecar");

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
          stop_sidecar(child);
        }
      }
    });
}
