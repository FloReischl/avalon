import { emit, listen, type UnlistenFn } from "@tauri-apps/api/event";

export type AvatarVisualState =
  | "standard"
  | "listening"
  | "thinking"
  | "speaking";

export interface AvatarRuntimeState {
  state: AvatarVisualState;
  backendPending: boolean;
}

export interface ChatCallSelection {
  chatId?: number;
  agentKey: string;
  agentId?: number;
  modelKey: string;
  thinkMode: boolean | null;
  ready: boolean;
}

export function publishChatCallSelection(selection: ChatCallSelection | null): Promise<void> {
  return emit("chat-call-selection", selection);
}

export function listenToChatCallSelection(handler: (selection: ChatCallSelection | null) => void): Promise<UnlistenFn> {
  return listen<ChatCallSelection | null>("chat-call-selection", (event) => handler(event.payload));
}

const AVATAR_RUNTIME_STATE_EVENT = "avatar-runtime-state";

export function publishAvatarRuntimeState(
  state: AvatarRuntimeState,
): Promise<void> {
  return emit(AVATAR_RUNTIME_STATE_EVENT, state);
}

export async function listenToAvatarRuntimeState(
  handler: (state: AvatarRuntimeState) => void,
): Promise<UnlistenFn> {
  return listen<AvatarRuntimeState>(
    AVATAR_RUNTIME_STATE_EVENT,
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
