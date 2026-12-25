import { getCurrentWindow } from "@tauri-apps/api/window";

export async function setCompanionWindowTitle(title: string): Promise<void> {
  await getCurrentWindow().setTitle(title);
}

export async function setChatWindowTitle(title: string): Promise<void> {
  await getCurrentWindow().setTitle(title);
}
