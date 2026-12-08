import { initializeBackendUrl } from "./src/services/backend";

Object.assign(window, { __TAURI_INTERNALS__: { invoke: async () => "http://192.168.178.60:8095" } });
await initializeBackendUrl();
Reflect.deleteProperty(window, "__TAURI_INTERNALS__");
