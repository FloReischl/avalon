import { getCurrentWindow } from "@tauri-apps/api/window";
import { createApp } from "vue";

import App from "./App.vue";
import ChatWindow from "./ChatWindow.vue";
import ManagementWindow from "./ManagementWindow.vue";
import { initializeBackendUrl } from "./services/backend";
import "./styles.css";

async function bootstrap() {
  await initializeBackendUrl();
  const currentWindow = getCurrentWindow();
  const isChatWindow = currentWindow?.label === "chat";
  const isManagementWindow = currentWindow?.label === "management";

  if (currentWindow && isChatWindow) {
    await currentWindow.setTitle("New Chat - Avalon");
  }

  createApp(isManagementWindow ? ManagementWindow : isChatWindow ? ChatWindow : App).mount("#app");
}

void bootstrap().catch((error) => {
  console.error("[startup] failed to initialize Avalon", error);
});
