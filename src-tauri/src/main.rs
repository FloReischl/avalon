mod backend;
mod input_shape;

use backend::{BackendMonitor, BackendSnapshot};
use input_shape::InputRect;
use serde::Serialize;
use std::sync::Mutex;
use tauri::{Emitter, Manager};

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct ProactiveConfirmationChat {
    chat_id: i64,
    agent_id: i64,
}

#[derive(Default)]
struct ManagementWindowState {
    proactive_chat: Mutex<Option<ProactiveConfirmationChat>>,
}

#[tauri::command]
fn get_backend_snapshot(
    backend: tauri::State<'_, BackendMonitor>,
) -> Result<BackendSnapshot, String> {
    backend.snapshot()
}

#[tauri::command]
fn get_backend_url(backend: tauri::State<'_, BackendMonitor>) -> String {
    backend.url().to_string()
}

#[tauri::command]
fn set_window_input_regions(
    window: tauri::WebviewWindow,
    rectangles: Vec<InputRect>,
) -> Result<(), String> {
    input_shape::set_window_input_regions(&window, rectangles)
}

#[tauri::command]
fn resize_companion_window(
    window: tauri::WebviewWindow,
    width: f64,
    height: f64,
) -> Result<(), String> {
    if !width.is_finite() || !height.is_finite() || width <= 0.0 || height <= 0.0 {
        return Err("Companion window size must be finite and positive".to_string());
    }

    window
        .set_size(tauri::LogicalSize::new(width, height))
        .map_err(|error| error.to_string())?;

    Ok(())
}

#[tauri::command]
fn show_chat_window(app: tauri::AppHandle) -> Result<(), String> {
    let window = app
        .get_webview_window("chat")
        .ok_or_else(|| "Chat window not found".to_string())?;

    window.unminimize().map_err(|error| error.to_string())?;
    window.show().map_err(|error| error.to_string())?;
    window.set_focus().map_err(|error| error.to_string())?;

    Ok(())
}

#[tauri::command]
fn show_confirmation_window(
    app: tauri::AppHandle,
    state: tauri::State<'_, ManagementWindowState>,
) -> Result<(), String> {
    *state
        .proactive_chat
        .lock()
        .map_err(|error| error.to_string())? = None;
    let window = app
        .get_webview_window("management")
        .ok_or("Confirmation window is unavailable")?;
    window.show().map_err(|error| error.to_string())?;
    window.set_focus().map_err(|error| error.to_string())?;
    app.emit_to("management", "reactive-confirmations", ())
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn hide_confirmation_window(app: tauri::AppHandle) -> Result<(), String> {
    let window = app
        .get_webview_window("management")
        .ok_or("Confirmation window is unavailable")?;
    window.hide().map_err(|error| error.to_string())
}

#[tauri::command]
fn show_confirmation_window_for_chat(
    app: tauri::AppHandle,
    state: tauri::State<'_, ManagementWindowState>,
    chat_id: i64,
    agent_id: i64,
) -> Result<(), String> {
    let chat = ProactiveConfirmationChat {
        chat_id,
        agent_id,
    };
    *state
        .proactive_chat
        .lock()
        .map_err(|error| error.to_string())? = Some(chat.clone());
    let window = app
        .get_webview_window("management")
        .ok_or("Confirmation window is unavailable")?;
    window.show().map_err(|error| error.to_string())?;
    window.set_focus().map_err(|error| error.to_string())?;
    app.emit_to("management", "proactive-confirmations-for-chat", chat)
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn get_proactive_confirmation_chat(
    state: tauri::State<'_, ManagementWindowState>,
) -> Result<Option<ProactiveConfirmationChat>, String> {
    Ok(state
        .proactive_chat
        .lock()
        .map_err(|error| error.to_string())?
        .clone())
}

#[tauri::command]
fn exit_app(app: tauri::AppHandle) {
    app.exit(0);
}

fn main() {
    let backend = BackendMonitor::new(backend::load_backend_url().expect("Failed to load backend configuration"));

    let app = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_fs::init())
        .plugin(tauri_plugin_opener::init())
        .manage(backend.clone())
        .manage(ManagementWindowState::default())
        .invoke_handler(tauri::generate_handler![
            get_backend_snapshot,
            get_backend_url,
            set_window_input_regions,
            resize_companion_window,
            show_chat_window,
            show_confirmation_window,
            hide_confirmation_window,
            show_confirmation_window_for_chat,
            get_proactive_confirmation_chat,
            exit_app
        ])
        .setup(move |app| {
            // Clear WebKit's HTTP caches on startup, preserving persistent website data.
            #[cfg(target_os = "linux")]
            {
                use webkit2gtk::{
                    WebContextExt,
                    WebViewExt,
                    WebsiteDataManagerExtManual,
                    WebsiteDataTypes,
                };

                let main = app
                    .get_webview_window("main")
                    .ok_or_else(|| std::io::Error::other("window 'main' not found"))?;

                main.with_webview(|webview| {
                    if let Some(context) = webview.inner().web_context() {
                        if let Some(manager) = context.website_data_manager() {
                            manager.clear(
                                WebsiteDataTypes::MEMORY_CACHE | WebsiteDataTypes::DISK_CACHE,
                                webkit2gtk::glib::TimeSpan(0),
                                None::<&webkit2gtk::gio::Cancellable>,
                                |result| {
                                    if let Err(error) = result {
                                        eprintln!("WebKit cache clear failed: {error}");
                                    }
                                },
                            );
                        }
                    }
                })
                .map_err(std::io::Error::other)?;
            }

            let icon = tauri::include_image!("./icons/icon.png");

            for label in ["main", "chat", "management"] {
                let window = app
                    .get_webview_window(label)
                    .ok_or_else(|| std::io::Error::other(format!("window '{label}' not found")))?;

                window
                    .set_icon(icon.clone())
                    .map_err(std::io::Error::other)?;
            }

            backend.start(app.handle().clone());
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building Avalon");

    app.run(|app_handle, event| {
        if let tauri::RunEvent::WindowEvent {
            label,
            event: tauri::WindowEvent::CloseRequested { api, .. },
            ..
        } = &event
        {
            if label == "main" {
                app_handle.exit(0);
            } else if label == "chat" || label == "management" {
                api.prevent_close();
                if label == "management" {
                    if let Err(error) = app_handle.emit_to("management", "confirmation-close-requested", ()) {
                        eprintln!("failed to request confirmation close: {error}");
                    }
                } else if let Some(window) = app_handle.get_webview_window(label) {
                    if let Err(error) = app_handle.emit_to("chat", "chat-window-hidden", ()) {
                        eprintln!("failed to notify chat window: {error}");
                    }
                    if let Err(error) = app_handle.emit("companion-agent-changed", "default") {
                        eprintln!("failed to reset companion: {error}");
                    }
                    if let Err(error) = window.hide() {
                        eprintln!("failed to hide Avalon window '{label}': {error}");
                    }
                }
            }
        }

    });
}
