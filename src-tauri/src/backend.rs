use std::{
    io::{Read, Write},
    net::{SocketAddr, TcpStream},
    sync::{Arc, Mutex},
    thread,
    time::Duration,
};

use serde::Serialize;
use tauri::{AppHandle, Emitter};

const BACKEND_ADDRESS: &str = "192.168.178.60:8095";
const HEALTH_IO_TIMEOUT: Duration = Duration::from_millis(250);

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

#[derive(Clone, Default)]
pub struct BackendMonitor {
    snapshot: Arc<Mutex<BackendSnapshot>>,
}

impl BackendMonitor {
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

    if backend_is_healthy(BACKEND_ADDRESS) {
        emit_log(&app, &process, "Backend ready".to_string());
        emit_status(&app, &process, "ready");
        return;
    }

    emit_log(
        &app,
        &process,
        format!("Backend at {BACKEND_ADDRESS} is unavailable. Start the backend before starting Avalon."),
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
        .write_all(b"GET /health HTTP/1.1\r\nHost: 192.168.178.60\r\nConnection: close\r\n\r\n")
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
    fn health_check_accepts_http_200() {
        let listener = TcpListener::bind("192.168.178.60:0").unwrap();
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
        let listener = TcpListener::bind("192.168.178.60:0").unwrap();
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
