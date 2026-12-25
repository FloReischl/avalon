import { emit, listen, type UnlistenFn } from "@tauri-apps/api/event";

export type CompanionVisualState =
  | "standard"
  | "listening"
  | "thinking"
  | "speaking";

export interface CompanionRuntimeState {
  state: CompanionVisualState;
  backendPending: boolean;
}

export interface ChatCallSelection {
  chatId?: number;
  agentKey: string;
  agentId?: number;
  modelKey: string;
  thinkMode: boolean | "auto" | null;
  ready: boolean;
}

export function publishChatCallSelection(selection: ChatCallSelection | null): Promise<void> {
  return emit("chat-call-selection", selection);
}

export function listenToChatCallSelection(handler: (selection: ChatCallSelection | null) => void): Promise<UnlistenFn> {
  return listen<ChatCallSelection | null>("chat-call-selection", (event) => handler(event.payload));
}

const COMPANION_RUNTIME_STATE_EVENT = "companion-runtime-state";

export function publishCompanionRuntimeState(
  state: CompanionRuntimeState,
): Promise<void> {
  return emit(COMPANION_RUNTIME_STATE_EVENT, state);
}

export async function listenToCompanionRuntimeState(
  handler: (state: CompanionRuntimeState) => void,
): Promise<UnlistenFn> {
  return listen<CompanionRuntimeState>(
    COMPANION_RUNTIME_STATE_EVENT,
    (event) => handler(event.payload),
  );
}

export function publishCompanionAgent(key: string): Promise<void> {
  return emit("companion-agent-changed", key);
}

export function listenToCompanionAgent(handler: (key: string) => void): Promise<UnlistenFn> {
  return listen<string>("companion-agent-changed", (event) => handler(event.payload));
}

export function listenToChatWindowHidden(handler: () => void): Promise<UnlistenFn> {
  return listen("chat-window-hidden", handler);
}
