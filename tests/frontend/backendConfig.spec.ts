import { expect, it, vi } from "vitest";
import { getBackendHealth, initializeBackendUrl } from "../../frontend/src/services/backend";

it("uses the URL returned by Tauri for backend requests", async () => {
  const invoke = vi.fn().mockResolvedValue("http://192.168.1.25:9123");
  Object.assign(window, { __TAURI_INTERNALS__: { invoke } });
  const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ status: "ok", service: "Avalon" }), { status: 200 }),
  );

  await initializeBackendUrl();
  await getBackendHealth();

  expect(invoke).toHaveBeenCalledWith("get_backend_url", {}, undefined);
  expect(fetchMock).toHaveBeenCalledWith("http://192.168.1.25:9123/health");
  fetchMock.mockRestore();
  Reflect.deleteProperty(window, "__TAURI_INTERNALS__");
});
