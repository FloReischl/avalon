use std::{
    fs,
    io::{Read, Write},
    net::{SocketAddr, TcpStream},
    sync::{Arc, Mutex},
    thread,
    time::Duration,
};

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Emitter};

const HEALTH_ATTEMPTS: usize = 50;
const HEALTH_RETRY_DELAY: Duration = Duration::from_millis(200);
const HEALTH_IO_TIMEOUT: Duration = Duration::from_millis(250);

#[derive(Deserialize)]
struct Config {
    hosting: Hosting,
}

#[derive(Deserialize)]
struct Hosting {
    host: String,
    port: u16,
}

pub fn load_backend_url() -> Result<String, String> {
    let home = std::env::var_os("HOME").ok_or("HOME is not set")?;
    let path = std::path::PathBuf::from(home).join(".avalon/config.yaml");
    let yaml = fs::read_to_string(&path)
        .map_err(|error| format!("Failed to read {}: {error}", path.display()))?;
    parse_backend_url(&yaml).map_err(|error| format!("Invalid {}: {error}", path.display()))
}

fn parse_backend_url(yaml: &str) -> Result<String, String> {
    let config: Config = serde_yaml::from_str(yaml).map_err(|error| error.to_string())?;
    if config.hosting.host.trim().is_empty() || config.hosting.port == 0 {
        return Err("hosting.host and hosting.port must be valid".to_string());
    }
    Ok(format!(
        "http://{}:{}",
        config.hosting.host, config.hosting.port
    ))
}

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct BackendSnapshot {
    pub status: String,
    pub logs: Vec<String>,
}

impl Default for BackendSnapshot {
    fn default() -> Self {
        Self {
            status: "initializing".to_string(),
            logs: Vec::new(),
        }
    }
}

#[derive(Clone)]
pub struct BackendMonitor {
    snapshot: Arc<Mutex<BackendSnapshot>>,
    url: String,
}

impl BackendMonitor {
    pub fn new(url: String) -> Self {
        Self {
            snapshot: Arc::new(Mutex::new(BackendSnapshot::default())),
            url,
        }
    }

    pub fn url(&self) -> &str {
        &self.url
    }

    pub fn start(&self, app: AppHandle) {
        let monitor = self.clone();
        thread::spawn(move || wait_for_readiness(app, monitor));
    }

    pub fn snapshot(&self) -> Result<BackendSnapshot, String> {
        self.snapshot
            .lock()
            .map(|snapshot| snapshot.clone())
            .map_err(|_| "Backend snapshot lock is poisoned".to_string())
    }

    fn set_status(&self, status: &str) {
        match self.snapshot.lock() {
            Ok(mut snapshot) => {
                snapshot.status = status.to_string();
            }
            Err(error) => {
                eprintln!("[backend] failed to update backend status snapshot: {error}");
            }
        }
    }

    fn add_log(&self, message: &str) {
        match self.snapshot.lock() {
            Ok(mut snapshot) => {
                snapshot.logs.push(message.to_string());
            }
            Err(error) => {
                eprintln!("[backend] failed to update backend log snapshot: {error}");
            }
        }
    }
}

fn wait_for_readiness(app: AppHandle, process: BackendMonitor) {
    emit_status(&app, &process, "waiting-for-health");
    emit_log(
        &app,
        &process,
        "Waiting for backend health endpoint".to_string(),
    );

    let address = process
        .url
        .strip_prefix("http://")
        .expect("backend URL uses HTTP");
    for _ in 0..HEALTH_ATTEMPTS {
        if backend_is_healthy(address) {
            emit_log(&app, &process, "Backend ready".to_string());
            emit_status(&app, &process, "ready");
            return;
        }

        thread::sleep(HEALTH_RETRY_DELAY);
    }

    emit_log(
        &app,
        &process,
        format!("Backend at {address} is unavailable. Start the backend before starting Avalon."),
    );
    emit_status(&app, &process, "failed");
}

fn backend_is_healthy(address: &str) -> bool {
    let Ok(socket_address) = address.parse::<SocketAddr>() else {
        return false;
    };

    let Ok(mut stream) = TcpStream::connect_timeout(&socket_address, HEALTH_IO_TIMEOUT) else {
        return false;
    };

    let _ = stream.set_read_timeout(Some(HEALTH_IO_TIMEOUT));
    let _ = stream.set_write_timeout(Some(HEALTH_IO_TIMEOUT));

    if stream
        .write_all(
            format!("GET /health HTTP/1.1\r\nHost: {address}\r\nConnection: close\r\n\r\n")
                .as_bytes(),
        )
        .is_err()
    {
        return false;
    }

    let mut response = String::new();
    if stream.read_to_string(&mut response).is_err() {
        return false;
    }

    response.starts_with("HTTP/1.1 200") || response.starts_with("HTTP/1.0 200")
}

fn emit_status(app: &AppHandle, process: &BackendMonitor, status: &str) {
    process.set_status(status);
    println!("[backend] status={status}");
    if let Err(error) = app.emit("backend-status", status) {
        eprintln!("[backend] failed to emit backend-status event: {error}");
    }
}

fn emit_log(app: &AppHandle, process: &BackendMonitor, message: String) {
    process.add_log(&message);
    println!("[backend] {message}");
    if let Err(error) = app.emit("backend-log", message) {
        eprintln!("[backend] failed to emit backend-log event: {error}");
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::net::TcpListener;

    #[test]
    fn reads_backend_url_from_hosting() {
        assert_eq!(
            parse_backend_url("hosting:\n  host: 192.168.1.25\n  port: 9123\n").unwrap(),
            "http://192.168.1.25:9123"
        );
        assert!(parse_backend_url("hosting:\n  host: 192.168.1.25\n").is_err());
        assert!(parse_backend_url("hosting:\n  host: ''\n  port: 0\n").is_err());
    }

    #[test]
    fn health_check_accepts_http_200() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();

        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().unwrap();
            let mut request = [0_u8; 512];
            let _ = stream.read(&mut request);
            stream
                .write_all(
                    b"HTTP/1.1 200 OK\r\nContent-Length: 15\r\nConnection: close\r\n\r\n{\"status\":\"ok\"}",
                )
                .unwrap();
        });

        assert!(backend_is_healthy(&address.to_string()));
        server.join().unwrap();
    }

    #[test]
    fn health_check_rejects_non_200_response() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();

        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().unwrap();
            let mut request = [0_u8; 512];
            let _ = stream.read(&mut request);
            stream
                .write_all(
                    b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n",
                )
                .unwrap();
        });

        assert!(!backend_is_healthy(&address.to_string()));
        server.join().unwrap();
    }
}
