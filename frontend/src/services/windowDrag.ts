import { getCurrentWindow } from "@tauri-apps/api/window";

export async function startCompanionWindowDrag(): Promise<void> {
  await getCurrentWindow().startDragging();
}