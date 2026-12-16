<script setup lang="ts">
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  watch,
} from "vue";


import { StreamingAudio } from "./services/streamingAudio";
import MarkdownComposer from "./components/MarkdownComposer.vue";
import MarkdownMessage from "./components/MarkdownMessage.vue";
import WorkflowDecorator from "./components/WorkflowDecorator.vue";
import type { ChatMessage } from "./types/chat";

import watermarkUrl from "./assets/watermark.png";

import { useTransientChat } from "./composables/useTransientChat";
import { loadUiConfig, type UiConfig } from "./uiConfig";

import {
  abortAudioRecording as abortBackendAudioRecording,
  notifyTtsPlaybackEnded,
  startAudioRecording as startBackendAudioRecording,
  synthesizeSpeechStreaming,
  readTtsChunks,
  startAudioCall,
  getAudioCallStatus,
  BACKEND_BASE_URL,
  getLlmStatus,
  setLlm,
  setChatAgent,
  deleteMessagesFollowing,
  loadAgentBearerToken,
  setAgentBearerToken,
  searchChats,
  type Attachment,
  type ChatSearchResult,
  type LlmModel,
} from "./services/backend";
import {
  exportChatToMarkdown,
  getChatMarkdown,
} from "./services/chatExport";
import { showConfirmationWindowForChat } from "./services/confirmationWindow";
import { formatMessageTime } from "./services/messageTime";
import { requestRuntimeWarmUp } from "./services/runtimeWarmup";
import {
  publishAvatarRuntimeState,
  publishCompanionAgent,
  listenToChatWindowHidden,
  type AvatarVisualState,
} from "./services/avatarState";
import { setChatWindowTitle } from "./services/windowTitle";
import { listenToBrokerEvent } from "./services/eventBroker";
import {
  agents,
  loadAgents,
  resolveAgentPortraitUrl,
  resolveAgentName,
} from "./services/agents";


const uiConfig = ref<UiConfig>();

const {

  messages,
  input,
  isGenerating,
  isDialogResponding,
  isDialogProcessing,
  backendPending,
  errorMessage,
  chatSummaries,
  selectedChatId,
  isSelectingChat,
  isChatCompressionFailed,
  refreshChats,
  refreshSelectedChat,
  selectChat,
  newChat: createNewChat,
  renameChat,
  setChatPinned,
  deleteChat,
  isChatRunning,
  send,

  sendAudio,
  sendDialogAudio,
  abortDialogTurn,
  stop,
} = useTransientChat();

watch(input, (value) => {
  if (value.length > 0) {
    requestRuntimeWarmUp();
  }
});

const messagesElement = ref<HTMLElement>();
const isComposerExpanded = ref(false);
const isRecording = ref(false);
const remainingRecordingSeconds = ref(30);
const isTtsSynthesizing = ref(false);
const isDialogActive = ref(false);
const isDialogConnecting = ref(false);
const isDialogTtsActive = ref(false);
const isTtsPlaying = ref(false);
const skipDialogTts = ref(false);
const callTurnActive = ref(false);
const boundCallActive = ref(false);
const selectedAttachments = ref<Attachment[] | undefined>();
const copiedMessages = ref<ChatMessage[]>([]);
const copyFeedbackTimers = new Map<ChatMessage, ReturnType<typeof setTimeout>>();
const llmModels = ref<LlmModel[]>([]);
const selectedLlmKey = ref("");
const activeLlmKey = ref("");
const isLlmSwitching = ref(false);
const thinkSupport = ref(false);
const thinkMode = ref<boolean | null>(null);
const transientAgentKey = ref("default");
const chatWindowHidden = ref(false);
let unlistenChatWindowHidden: (() => void) | undefined;
const isAgentSwitching = ref(false);
const agentTokenReady = ref(true);
const deleteMessageId = ref<number>();
const isDeletingMessages = ref(false);
const isSearchOpen = ref(false);
const searchQuery = ref("");
const searchSort = ref<"relevance" | "newest">("relevance");
const searchResults = ref<ChatSearchResult[]>([]);
const searchTotal = ref(0);
const isSearching = ref(false);
const searchError = ref<string>();
const searchInput = ref<HTMLInputElement>();
let agentTokenRequest = 0;
let searchTimer: ReturnType<typeof setTimeout> | undefined;
let searchRequestSequence = 0;
let chatRefreshScheduled = false;

function clearSearchTimer() {
  if (searchTimer !== undefined) {
    clearTimeout(searchTimer);
    searchTimer = undefined;
  }
}

function resetSearch() {
  searchRequestSequence += 1;
  clearSearchTimer();
  searchQuery.value = "";
  searchResults.value = [];
  searchTotal.value = 0;
  searchError.value = undefined;
  isSearching.value = false;
}

function openSearch() {
  isSearchOpen.value = true;
  resetSearch();
  void nextTick(() => searchInput.value?.focus());
}

function closeSearch() {
  isSearchOpen.value = false;
  resetSearch();
}

async function runSearch() {
  const query = searchQuery.value.trim();
  if (!query || !isSearchOpen.value) return;

  const requestSequence = ++searchRequestSequence;
  isSearching.value = true;
  searchError.value = undefined;
  try {
    const response = await searchChats(query, searchSort.value);
    if (requestSequence !== searchRequestSequence || !isSearchOpen.value) return;
    searchResults.value = response.results;
    searchTotal.value = response.total;
  } catch (error) {
    if (requestSequence !== searchRequestSequence || !isSearchOpen.value) return;
    console.error("[chat-search] failed to search chats", error);
    searchError.value = "Chats konnten nicht durchsucht werden.";
    searchResults.value = [];
    searchTotal.value = 0;
  } finally {
    if (requestSequence === searchRequestSequence) isSearching.value = false;
  }
}

function scheduleSearch() {
  searchRequestSequence += 1;
  clearSearchTimer();
  if (!searchQuery.value.trim()) {
    searchResults.value = [];
    searchTotal.value = 0;
    searchError.value = undefined;
    isSearching.value = false;
    return;
  }
  searchTimer = setTimeout(() => {
    searchTimer = undefined;
    void runSearch();
  }, 300);
}

function setSearchSort(sort: "relevance" | "newest") {
  if (searchSort.value === sort) return;
  searchSort.value = sort;
  clearSearchTimer();
  if (searchQuery.value.trim()) void runSearch();
}

function selectSearchResult(chatId: number) {
  closeSearch();
  void selectChatWithModel(chatId);
}

function highlightSearchText(value: string): Array<{ text: string; match: boolean }> {
  const terms = searchQuery.value.match(/[\p{L}\p{N}]+/gu) ?? [];
  if (!terms.length) return [{ text: value, match: false }];
  const normalizedTerms = terms.map(normalizeSearchText);
  const segments: Array<{ text: string; match: boolean }> = [];
  let index = 0;
  const wordExpression = /[\p{L}\p{N}]+/gu;
  for (const match of value.matchAll(wordExpression)) {
    const wordStart = match.index ?? 0;
    const word = match[0];
    const normalizedWord = normalizeSearchText(word);
    const matchingTerm = normalizedTerms.find((term) => normalizedWord.startsWith(term));
    if (!matchingTerm) continue;

    const matchingLength = sourceLengthForNormalizedPrefix(word, matchingTerm);
    if (wordStart > index) segments.push({ text: value.slice(index, wordStart), match: false });
    segments.push({ text: word.slice(0, matchingLength), match: true });
    if (matchingLength < word.length) {
      segments.push({ text: word.slice(matchingLength), match: false });
    }
    index = wordStart + word.length;
  }
  if (index < value.length) segments.push({ text: value.slice(index), match: false });
  return segments.length ? segments : [{ text: value, match: false }];
}

function normalizeSearchText(value: string): string {
  return value.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase();
}

function sourceLengthForNormalizedPrefix(value: string, prefix: string): number {
  let normalizedLength = 0;
  let sourceLength = 0;
  for (const character of value) {
    sourceLength += character.length;
    normalizedLength += normalizeSearchText(character).length;
    if (normalizedLength >= prefix.length) return sourceLength;
  }
  return value.length;
}

function formatSearchTime(value: string | null): string {
  return value ? formatMessageTime({ role: "assistant", content: "", created_at: value }) : "";
}

watch(searchQuery, () => {
  if (isSearchOpen.value) scheduleSearch();
});

const hasActiveWorkflow = computed(() => messages.value.some(
  (message) => message.kind === "progress"
    && (message.workflow_execution?.state === "running"
      || message.workflow_execution?.state === "pending"),
));

const isMessageDeletionIdle = computed(() => !isGenerating.value
  && !isDialogResponding.value
  && !isDialogProcessing.value
  && !backendPending.value
  && !hasActiveWorkflow.value
  && (selectedChatId.value === undefined
    || !isChatRunning(selectedChatId.value)));

function isFirstUserMessage(message: ChatMessage): boolean {
  return messages.value.find((candidate) => candidate.role === "user") === message;
}

function canDeleteMessage(message: ChatMessage): boolean {
  return message.role === "user"
    && message.id !== undefined
    && !isFirstUserMessage(message);
}

function openDeleteMessageDialog(messageId: number) {
  if (!isMessageDeletionIdle.value || isDeletingMessages.value) {
    return;
  }
  deleteMessageId.value = messageId;
}

function closeDeleteMessageDialog() {
  if (!isDeletingMessages.value) {
    deleteMessageId.value = undefined;
  }
}

async function confirmDeleteMessage() {
  const chatId = selectedChatId.value;
  const messageId = deleteMessageId.value;
  if (chatId === undefined || messageId === undefined || isDeletingMessages.value) {
    return;
  }

  isDeletingMessages.value = true;
  errorMessage.value = undefined;
  try {
    await deleteMessagesFollowing(chatId, messageId);
    deleteMessageId.value = undefined;
    await refreshSelectedChat();
  } catch (error) {
    console.error("[chat] failed to delete messages", error);
    errorMessage.value = "Nachrichten konnten nicht gelöscht werden.";
  } finally {
    isDeletingMessages.value = false;
  }
}

function newChat() {
  createNewChat();
  const defaultKey = uiConfig.value?.defaultAgentKey ?? "default";
  transientAgentKey.value = defaultKey;
  const agent = agents.value.find((candidate) => candidate.key === defaultKey);
  if (agent) void refreshAgentToken(agent.id, undefined);
}

async function refreshLlmStatus() {
  try {
    const status = await getLlmStatus();
    const modelChanged = activeLlmKey.value !== status.active_model;
    llmModels.value = status.models;
    selectedLlmKey.value = status.active_model;
    activeLlmKey.value = status.active_model;
    if (modelChanged) {
      thinkSupport.value = status.think_support;
      thinkMode.value = status.think_support ? status.think_mode : null;
    }
  } catch (error) {
    console.error("[llm] failed to load model status", error);
  }
}

async function switchLlm() {
  const previousKey = activeLlmKey.value;
  if (
    selectedLlmKey.value === previousKey
    || isGenerating.value
    || isLlmSwitching.value
  ) return;

  isLlmSwitching.value = true;
  try {
    const status = await setLlm(selectedLlmKey.value);
    llmModels.value = status.models;
    selectedLlmKey.value = status.active_model;
    activeLlmKey.value = status.active_model;
    thinkSupport.value = status.think_support;
    thinkMode.value = status.think_support ? status.think_mode : null;
  } catch (error) {
    console.error("[llm] failed to switch model", error);
    errorMessage.value = "Modell konnte nicht gewechselt werden.";
    selectedLlmKey.value = previousKey;
    await refreshLlmStatus();
  } finally {
    isLlmSwitching.value = false;
  }
}

async function selectChatWithModel(chatId: number) {
  await selectChat(chatId);
  if (selectedChatId.value !== chatId) return;
  const chat = chatSummaries.value.find((item) => item.id === chatId);
  if (!chat) return;
  try {
    let status = await getLlmStatus();
    const found = status.models.some((model) => model.key === chat.model_key);
    const key = found ? chat.model_key! : "default";
    if (status.active_model !== key) {
      isLlmSwitching.value = true;
      status = await setLlm(key);
    }
    if (selectedChatId.value !== chatId) return;
    llmModels.value = status.models;
    selectedLlmKey.value = status.active_model;
    activeLlmKey.value = status.active_model;
    thinkSupport.value = status.think_support;
    thinkMode.value = status.think_support
      ? (found ? chat.think_mode ?? null : status.think_mode)
      : null;
  } catch (error) {
    console.error("[llm] failed to restore chat model", error);
    errorMessage.value = "Modell konnte nicht gewechselt werden.";
    await refreshLlmStatus();
  } finally {
    isLlmSwitching.value = false;
  }
}

let unlistenAudioCallStatus: (() => void) | undefined;
let unlistenWorkflowExecutions: (() => void) | undefined;
let unlistenChatsChanged: (() => void) | undefined;
let isUnmounted = false;
let callStatusRefreshScheduled = false;
let callStatusRequest = 0;
let observedCallChatId: number | null = null;

const isBoundCallTurnActive = computed(() => callTurnActive.value);
const isChatIdentityReady = computed(
  () => agentTokenReady.value && !isSelectingChat.value,
);

function openAttachments(attachments: Attachment[]) {
  selectedAttachments.value = attachments;
}

function closeAttachments() {
  selectedAttachments.value = undefined;
}

async function refreshCallStatus() {
  const request = ++callStatusRequest;
  try {
    const status = await getAudioCallStatus();
    if (isUnmounted || request !== callStatusRequest) return;
    const newlyBound = status.active && status.chat_id !== null && observedCallChatId === null;
    observedCallChatId = status.active ? status.chat_id : null;
    if (newlyBound && selectedChatId.value === undefined) {
      await selectChat(status.chat_id!);
      if (isUnmounted || request !== callStatusRequest) return;
    }
    const wasBoundCall = boundCallActive.value;
    const isBoundCall = status.active
      && status.chat_id === selectedChatId.value;

    boundCallActive.value = isBoundCall;
    callTurnActive.value = isBoundCall && status.turn_active;

    if (isBoundCall || wasBoundCall) {
      await refreshSelectedChat();
    }
  } catch (error) {
    console.error("[audio-call] failed to sync status", error);
  }

}

function scheduleCallStatusRefresh() {
  if (callStatusRefreshScheduled) return;
  callStatusRefreshScheduled = true;
  queueMicrotask(() => {
    callStatusRefreshScheduled = false;
    if (!isUnmounted) void refreshCallStatus();
  });
}

const isDialogRespondingOrSpeaking = computed(
  () => isDialogResponding.value || isDialogTtsActive.value,
);

const isDialogSpeaking = computed(
  () => isDialogActive.value && isTtsPlaying.value,
);

const avatarPending = computed(
  () => backendPending.value || isTtsSynthesizing.value,
);

const avatarVisualState = computed<AvatarVisualState>(() => {
  if (isRecording.value) return "listening";
  if (isTtsPlaying.value) return "speaking";
  // The audio does not speak until HTMLAudioElement.play() has resolved.
  // Fetching and decoding the WAV remains backend work, thus "thinking".
  if (isTtsSynthesizing.value) return "thinking";
  if (
    isDialogActive.value
    && !isDialogProcessing.value
    && !isDialogResponding.value
  ) return "listening";
  if (backendPending.value) return "thinking";
  if (isDialogActive.value) return "listening";
  return "standard";
});

watch(
  [avatarVisualState, avatarPending],
  ([state, pending]) => {
    void publishAvatarRuntimeState({ state, backendPending: pending })
      .catch((error) => {
        console.error("[avatar-state] failed to publish runtime state", error);
      });
  },
  { immediate: true },
);

const pinnedChats = computed(
  () => chatSummaries.value.filter((chat) => chat.pinned),
);
const historyChats = computed(
  () => chatSummaries.value.filter((chat) => !chat.pinned),
);

const selectedChat = computed(() => {
  if (selectedChatId.value === undefined) {
    return undefined;
  }
  return chatSummaries.value.find(
    (summary) => summary.id === selectedChatId.value,
  );
});

const activeAgentKey = computed(
  () => selectedChat.value?.agent_key ?? transientAgentKey.value,
);

watch(
  [selectedChatId, () => selectedChat.value?.agent_key],
  ([chatId, key]) => { if (!chatWindowHidden.value) void publishCompanionAgent(chatId === undefined ? "default" : key ?? "default"); },
  { immediate: true },
);

watch(
  () => uiConfig.value?.defaultAgentKey,
  (defaultAgentKey) => {
    if (defaultAgentKey && selectedChatId.value === undefined) {
      transientAgentKey.value = defaultAgentKey;
    }
  },
  { immediate: true },
);

watch(
  () => selectedChat.value?.agent_id,
  async (agentId) => {
    if (agentId === undefined) return;
    await refreshAgentToken(agentId, selectedChat.value?.id);
  },
);

async function refreshAgentToken(
  agentId: number,
  expectedChatId: number | undefined,
): Promise<boolean> {
  const request = ++agentTokenRequest;
  if (selectedChatId.value !== expectedChatId) {
    return false;
  }
  agentTokenReady.value = false;
  try {
    const token = await loadAgentBearerToken(agentId);
    if (request !== agentTokenRequest || selectedChatId.value !== expectedChatId) {
      return false;
    }
    setAgentBearerToken(token);
    agentTokenReady.value = true;
    return true;
  } catch (error) {
    if (request === agentTokenRequest && selectedChatId.value === expectedChatId) {
      console.error("[agent] failed to load agent token", error);
      errorMessage.value = "Agent-Token konnte nicht aktualisiert werden.";
    }
    return false;
  }
}

async function selectTransientAgent(agentKey: string) {
  if (isAgentSwitching.value || isSelectingChat.value) return;
  const agent = agents.value.find((candidate) => candidate.key === agentKey);
  if (!agent) return;
  if (agentKey === transientAgentKey.value) {
    await refreshAgentToken(agent.id, undefined);
    return;
  }
  if (await refreshAgentToken(agent.id, undefined)) {
    transientAgentKey.value = agent.key;
  }
}

async function switchAgent(agentKey: string) {
  const chat = selectedChat.value;
  if (!chat || isGenerating.value || isAgentSwitching.value || isSelectingChat.value) {
    return;
  }

  const agent = agents.value.find((candidate) => candidate.key === agentKey);
  if (!agent) {
    return;
  }

  if (agentKey === chat.agent_key) {
    await refreshAgentToken(agent.id, chat.id);
    return;
  }

  isAgentSwitching.value = true;
  try {
    await setChatAgent(chat.id, agentKey);
    Object.assign(chat, {
      agent_id: agent.id,
      agent_key: agent.key,
      agent_name: agent.name,
      agent_icon: agent.icon,
    });
    await refreshAgentToken(agent.id, chat.id);
  } catch (error) {
    console.error("[agent] failed to switch agent", error);
    errorMessage.value = "Agent konnte nicht gewechselt werden.";
  } finally {
    isAgentSwitching.value = false;
  }
}

function resolveMessagePortrait(message: { agent_id?: number | null }): string {
  return resolveAgentPortraitUrl(message.agent_id, activeAgentKey.value);
}

function resolveMessageRole(message: { role: string; agent_id?: number | null }): string {
  if (message.role === "user") {
    return "Du";
  }
  return resolveAgentName(message.agent_id)
    ?? selectedChat.value?.agent_name
    ?? uiConfig.value?.name
    ?? "";
}

const chatWindowTitle = computed(() => {
  return `${selectedChat.value?.title ?? "New Chat"} - Avalon`;
});

watch(
  chatWindowTitle,
  (title) => {
    void setChatWindowTitle(title).catch((error) => {
      console.error("[window-title] failed to update chat window title", error);
    });
  },
  { immediate: true },
);

const openChatMenuId = ref<number>();
const openExportMenuId = ref<number>();
const renameChatId = ref<number>();
const renameTitle = ref("");
const renameValidationError = ref<string>();
const deleteChatId = ref<number>();

let recordingTimer: number | undefined;


let recordingStartPending = false;
let recordingReleaseAction: "finish" | "abort" | undefined;

function clearRecordingTimer() {
  if (recordingTimer !== undefined) {
    window.clearInterval(recordingTimer);
    recordingTimer = undefined;
  }
}

function removeRecordingListeners() {
  window.removeEventListener("pointerup", finishAudioRecording);
  window.removeEventListener("pointercancel", abortAudioRecording);
}

function resetRecordingState() {
  clearRecordingTimer();
  removeRecordingListeners();
  isRecording.value = false;
  remainingRecordingSeconds.value = 30;
}

async function startAudioRecording(event: PointerEvent) {
  if (
    event.button !== 0
    || isGenerating.value
    || isChatCompressionFailed.value
    || isRecording.value
    || recordingStartPending
    || !isChatIdentityReady.value
    || isAgentSwitching.value
  ) {
    return;
  }

  event.preventDefault();
  errorMessage.value = undefined;
  recordingStartPending = true;
  recordingReleaseAction = undefined;
  window.addEventListener("pointerup", finishAudioRecording);
  window.addEventListener("pointercancel", abortAudioRecording);

  try {
    await startBackendAudioRecording();
  } catch (error) {
    console.error("[audio] failed to start recording", error);
    recordingStartPending = false;
    recordingReleaseAction = undefined;
    removeRecordingListeners();
    errorMessage.value = "Audioaufnahme konnte nicht gestartet werden.";
    return;
  }

  recordingStartPending = false;

  if (recordingReleaseAction === "finish") {
    recordingReleaseAction = undefined;
    removeRecordingListeners();
    await sendAudio();
    return;
  }

  if (recordingReleaseAction === "abort") {
    recordingReleaseAction = undefined;
    removeRecordingListeners();
    try {
      await abortBackendAudioRecording();
    } catch (error) {
      console.error("[audio] failed to abort recording", error);
      errorMessage.value = "Audioaufnahme konnte nicht verworfen werden.";
    }
    return;
  }

  isRecording.value = true;
  recordingTimer = window.setInterval(() => {
    remainingRecordingSeconds.value -= 1;
    if (remainingRecordingSeconds.value <= 0) {
      void abortAudioRecording();
    }
  }, 1000);
}

async function finishAudioRecording() {
  if (recordingStartPending) {
    recordingReleaseAction = "finish";
    return;
  }
  if (!isRecording.value) {
    return;
  }
  resetRecordingState();
  await sendAudio();
}

async function abortAudioRecording() {
  if (recordingStartPending) {
    recordingReleaseAction = "abort";
    return;
  }
  if (!isRecording.value) {
    return;
  }
  resetRecordingState();
  try {
    await abortBackendAudioRecording();
  } catch (error) {
    console.error("[audio] failed to abort recording", error);
    errorMessage.value = "Audioaufnahme konnte nicht verworfen werden.";
  }
}

function closeChatMenu() {
  openChatMenuId.value = undefined;
  openExportMenuId.value = undefined;
}

function toggleChatMenu(chatId: number) {
  const isOpen = openChatMenuId.value === chatId;
  openChatMenuId.value = isOpen ? undefined : chatId;
  openExportMenuId.value = undefined;
}

function toggleExportMenu(chatId: number) {
  openExportMenuId.value =
    openExportMenuId.value === chatId ? undefined : chatId;
}

function openRenameDialog(chatId: number) {
  const chat = chatSummaries.value.find(
    (summary) => summary.id === chatId,
  );
  if (!chat) {
    return;
  }

  closeChatMenu();
  renameChatId.value = chatId;
  renameTitle.value = chat.title;
  renameValidationError.value = undefined;
}

function closeRenameDialog() {
  renameChatId.value = undefined;
  renameTitle.value = "";
  renameValidationError.value = undefined;
}

async function confirmRename() {
  const chatId = renameChatId.value;
  if (chatId === undefined) {
    return;
  }

  const title = renameTitle.value.trim();
  if (title.length === 0) {
    renameValidationError.value =
      "Der Chatname darf nicht leer sein.";
    return;
  }

  if (await renameChat(chatId, title)) {
    closeRenameDialog();
  }
}

function openDeleteDialog(chatId: number) {
  closeChatMenu();
  deleteChatId.value = chatId;
}

function closeDeleteDialog() {
  deleteChatId.value = undefined;
}

async function confirmDelete() {
  const chatId = deleteChatId.value;
  if (chatId === undefined) {
    return;
  }

  if (await deleteChat(chatId)) {
    closeDeleteDialog();
  }
}

function deleteChatTitle() {
  if (deleteChatId.value === undefined) {
    return "";
  }

  return chatSummaries.value.find(
    (chat) => chat.id === deleteChatId.value,
  )?.title ?? "";
}

async function togglePinned(
  chatId: number,
  pinned: boolean,
) {
  closeChatMenu();
  await setChatPinned(chatId, !pinned);
}

async function exportChat(chatId: number) {
  closeChatMenu();

  try {
    if (!uiConfig.value) {
      throw new Error("UI configuration has not been loaded.");
    }

    await exportChatToMarkdown(chatId, uiConfig.value.name);
  } catch (error) {

    console.error("[chat-export] failed to export chat", error);
    errorMessage.value = "Chat konnte nicht exportiert werden.";
  }
}

async function copyChatMarkdownToClipboard(chatId: number) {
  closeChatMenu();

  try {
    if (!uiConfig.value) {
      throw new Error("UI configuration has not been loaded.");
    }

    const markdown = await getChatMarkdown(
      chatId,
      uiConfig.value.name,
    );
    const clipboard = navigator.clipboard;
    if (clipboard?.writeText) {
      await clipboard.writeText(markdown);
      return;
    }

    if (typeof document.execCommand !== "function") {
      throw new Error("Clipboard API is not available.");
    }

    const textarea = document.createElement("textarea");
    textarea.value = markdown;
    textarea.setAttribute("readonly", "");
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.append(textarea);

    try {
      textarea.select();
      if (!document.execCommand("copy")) {
        throw new Error("Could not copy chat Markdown to clipboard.");
      }
    } finally {
      textarea.remove();
    }
  } catch (error) {
    console.error(
      "[chat-export] failed to copy chat to clipboard",
      error,
    );
    errorMessage.value = "Chat konnte nicht exportiert werden.";
  }
}

async function openPermissionsDialog(chatId: number) {
  closeChatMenu();
  try {
    const chat = chatSummaries.value.find((summary) => summary.id === chatId);
    if (chat === undefined) {
      throw new Error("Chat is missing from the chat list");
    }
    await showConfirmationWindowForChat(chatId, chat.agent_id);
  } catch (error) {
    console.error("[permissions] failed to show chat permissions", error);
    errorMessage.value = "Permissions konnten nicht geöffnet werden.";
  }
}

function handleWindowKeydown(event: KeyboardEvent) {
  if (event.key !== "Escape") {
    return;
  }

  if (renameChatId.value !== undefined) {
    closeRenameDialog();
    return;
  }

  if (isSearchOpen.value) {
    closeSearch();
    return;
  }

  if (deleteChatId.value !== undefined) {
    closeDeleteDialog();
    return;
  }

  closeChatMenu();
}

async function handleWindowFocus() {
  chatWindowHidden.value = false;
  void publishCompanionAgent(selectedChatId.value === undefined ? "default" : selectedChat.value?.agent_key ?? "default");
  await refreshChats();
  await refreshCallStatus();
}

function scheduleChatRefresh() {
  if (chatRefreshScheduled) return;

  chatRefreshScheduled = true;
  queueMicrotask(() => {
    chatRefreshScheduled = false;
    if (isUnmounted) return;
    void refreshChats();
    void refreshSelectedChat();
  });
}

onMounted(async () => {
  void listenToChatWindowHidden(() => { chatWindowHidden.value = true; }).then((unlisten) => {
    if (isUnmounted) unlisten();
    else unlistenChatWindowHidden = unlisten;
  }).catch((error) => {
    console.error("[chat] failed to subscribe to window close", error);
  });
  document.addEventListener("pointerdown", closeChatMenu);
  window.addEventListener("keydown", handleWindowKeydown);
  window.addEventListener("focus", handleWindowFocus);

  try {
    uiConfig.value = await loadUiConfig();
  } catch (error) {
    console.error("[startup] failed to load UI config", error);
    errorMessage.value = `UI-Konfiguration konnte nicht geladen werden: ${
      error instanceof Error ? error.message : String(error)
    }`;
    return;
  }

  void loadAgents().catch((error) => {
    console.error("[startup] failed to load agents", error);
  });

  try {
    const unlisten = await listenToBrokerEvent(
      "workflow_execution",
      () => { void refreshSelectedChat(); },
    );
    if (isUnmounted) {
      unlisten();
      return;
    }
    unlistenWorkflowExecutions = unlisten;
  } catch (error) {
    console.error("[event-broker] failed to subscribe to workflow executions", error);
  }

  try {
    const unlisten = await listenToBrokerEvent(
      "chats_changed",
      scheduleChatRefresh,
    );
    if (isUnmounted) {
      unlisten();
      return;
    }
    unlistenChatsChanged = unlisten;
  } catch (error) {
    console.error("[event-broker] failed to subscribe to chat changes", error);
  }

  try {
    const unlisten = await listenToBrokerEvent("audio_call_status_changed", () => {
      scheduleCallStatusRefresh();
    });
    if (isUnmounted) {
      unlisten();
      return;
    }
    unlistenAudioCallStatus = unlisten;
  } catch (error) {
    console.error("[audio-call] failed to subscribe to call changes", error);
  }

  await refreshChats(true, 20);
  await refreshLlmStatus();
  await refreshCallStatus();
});


onBeforeUnmount(() => {
  isUnmounted = true;
  unlistenChatWindowHidden?.();
  document.removeEventListener("pointerdown", closeChatMenu);
  window.removeEventListener("keydown", handleWindowKeydown);
  window.removeEventListener("focus", handleWindowFocus);
  clearSearchTimer();

  if (isRecording.value) {
    void abortBackendAudioRecording().catch((error) => {
      console.error("[audio] failed to abort recording during cleanup", error);
    });
  }

  if (isDialogActive.value) {
    isDialogActive.value = false;
    abortDialogTurn();
  }

  replaceCurrentTts();
  resetRecordingState();
  copyFeedbackTimers.forEach((timer) => clearTimeout(timer));
  copyFeedbackTimers.clear();
  unlistenAudioCallStatus?.();
  unlistenWorkflowExecutions?.();
  unlistenChatsChanged?.();
});



type MarkdownMessageInstance = {
  getRenderedHtml: () => string;
  getPlainText: () => string;
};

const messageRenderers = new Map<number, MarkdownMessageInstance>();

let ttsAbortController: AbortController | undefined;
let ttsAudio: StreamingAudio | undefined;
let ttsPlaybackId: string | undefined;
let ttsRequestToken = 0;
let ttsRelease: Promise<void> = Promise.resolve();
const isTtsWaiting = ref(false);

watch(isTtsWaiting, (waiting) => {
  document.body.classList.toggle("tts-waiting", waiting);
}, { flush: "sync" });

function cleanupTtsAudio() {
  isTtsPlaying.value = false;
  ttsAudio?.stop();
  ttsAudio = undefined;
}

function replaceCurrentTts(): Promise<void> {
  ttsRequestToken += 1;
  ttsAbortController?.abort();
  ttsAbortController = undefined;
  cleanupTtsAudio();
  isTtsSynthesizing.value = false;
  isTtsWaiting.value = false;
  const playbackId = ttsPlaybackId;
  ttsPlaybackId = undefined;
  if (playbackId) {
    ttsRelease = ttsRelease.then(() => notifyTtsPlaybackEnded(playbackId));
    void ttsRelease.catch((error) => console.error("[tts] failed to notify playback end", error));
  }
  return ttsRelease;
}

async function readMessageAloud(index: number) {
  const text = messageRenderers.get(index)?.getPlainText().trim() ?? "";
  if (!text) return;

  const release = replaceCurrentTts();
  const requestToken = ttsRequestToken;
  const controller = new AbortController();
  ttsAbortController = controller;
  isTtsSynthesizing.value = true;
  isTtsWaiting.value = true;
  errorMessage.value = undefined;
  let networkError: unknown;

  try {
    const audio = new StreamingAudio((waiting) => {
      if (requestToken === ttsRequestToken) {
        isTtsWaiting.value = waiting;
        isTtsPlaying.value = !waiting;
      }
    });
    ttsAudio = audio;
    await release;
    if (requestToken !== ttsRequestToken) return;
    const message = messages.value[index];
    if (message?.id !== undefined && message.agent_id == null) {
      throw new Error("Message has no agent identity");
    }
    const tts = await synthesizeSpeechStreaming(
      text, controller.signal, message?.agent_id ?? selectedChat.value?.agent_id,
    );
    if (requestToken !== ttsRequestToken) {
      await notifyTtsPlaybackEnded(tts.playbackId);
      return;
    }
    ttsPlaybackId = tts.playbackId;

    try {
      for await (const chunk of readTtsChunks(tts.response)) {
        if (requestToken !== ttsRequestToken) break;
        await audio.add(chunk);
      }
    } catch (error) {
      networkError = error;
      controller.abort();
    }

    await audio.finish();
    if (requestToken !== ttsRequestToken) return;
    if (networkError) throw networkError;
  } catch (error) {
    if (requestToken !== ttsRequestToken || (error instanceof DOMException && error.name === "AbortError")) return;
    console.error("[tts] read aloud failed", error);
    ttsRelease = Promise.resolve();
    errorMessage.value = "Vorlesen fehlgeschlagen.";
  } finally {
    if (requestToken === ttsRequestToken) {
      cleanupTtsAudio();
      isTtsWaiting.value = false;
      isTtsSynthesizing.value = false;
      ttsAbortController = undefined;
      const playbackId = ttsPlaybackId;
      ttsPlaybackId = undefined;
      if (playbackId) {
        ttsRelease = notifyTtsPlaybackEnded(playbackId);
        try {
          await ttsRelease;
        } catch (error) {
          console.error("[tts] failed to notify playback end", error);
          ttsRelease = Promise.resolve();
        }
      }
    }
  }
}

async function runDialogLoop() {
  while (isDialogActive.value) {
    if (!isChatIdentityReady.value || isAgentSwitching.value) {
      isDialogActive.value = false;
      return;
    }
    skipDialogTts.value = false;

    const result = await sendDialogAudio();

    if (!isDialogActive.value) {
      return;
    }

    if (!result) {
      isDialogActive.value = false;
      return;
    }

    if (!skipDialogTts.value) {
      await nextTick();

      isDialogTtsActive.value = true;
      try {
        await readMessageAloud(result.assistantIndex);
      } finally {
        isDialogTtsActive.value = false;
      }
    }
  }
}

function startDialog() {
  if (
    isDialogActive.value
    || isRecording.value
    || recordingStartPending
    || isGenerating.value
    || isChatCompressionFailed.value
  ) {
    return;
  }

  errorMessage.value = undefined;
  isDialogActive.value = true;
  void runDialogLoop();
}

function endDialog() {
  if (!isDialogActive.value || isDialogSpeaking.value) {
    return;
  }

  isDialogActive.value = false;
  abortDialogTurn();
}

function stopDialogAudio() {
  if (!isDialogSpeaking.value) {
    return;
  }

  skipDialogTts.value = true;

  replaceCurrentTts();
}

function handleDialogButton() {
  if (
    selectedChatId.value === undefined
    || isChatCompressionFailed.value
    || isDialogConnecting.value
  ) return;
  isDialogConnecting.value = true;
  requestRuntimeWarmUp();
  void startAudioCall(selectedChatId.value, thinkMode.value)
    .then(async (status) => {
      boundCallActive.value = status.active
        && status.chat_id === selectedChatId.value;
      callTurnActive.value = boundCallActive.value && status.turn_active;
    })
    .catch((error) => {
      console.error("[audio-call] failed to delegate call to avatar", error);
      errorMessage.value = "Dialog konnte nicht gestartet werden.";
    })
    .finally(() => {
      isDialogConnecting.value = false;
    });
}

const DEFAULT_SIDEBAR_WIDTH_PX = 280;
const MIN_SIDEBAR_WIDTH_PX = 220;
const MAX_SIDEBAR_WIDTH_RATIO = 0.45;

const sidebarWidth = ref(DEFAULT_SIDEBAR_WIDTH_PX);

function startSidebarResize(event: PointerEvent) {
  const startX = event.clientX;
  const startWidth = sidebarWidth.value;

  function handlePointerMove(moveEvent: PointerEvent) {
    const requestedWidth = startWidth + moveEvent.clientX - startX;
    const maxWidth = window.innerWidth * MAX_SIDEBAR_WIDTH_RATIO;

    sidebarWidth.value = Math.min(
      Math.max(requestedWidth, MIN_SIDEBAR_WIDTH_PX),
      maxWidth,
    );
  }

  function stopSidebarResize() {
    window.removeEventListener("pointermove", handlePointerMove);
    window.removeEventListener("pointerup", stopSidebarResize);
    window.removeEventListener("pointercancel", stopSidebarResize);
  }

  window.addEventListener("pointermove", handlePointerMove);
  window.addEventListener("pointerup", stopSidebarResize);
  window.addEventListener("pointercancel", stopSidebarResize);
}

watch(
  messages,
  async () => {
    const element = messagesElement.value;
    const wasAtBottom = element
      ? element.scrollHeight - element.scrollTop - element.clientHeight <= 2
      : false;

    const activeMessages = new Set(messages.value);
    copyFeedbackTimers.forEach((timer, message) => {
      if (!activeMessages.has(message)) {
        clearTimeout(timer);
        copyFeedbackTimers.delete(message);
      }
    });
    copiedMessages.value = copiedMessages.value.filter(
      (message) => activeMessages.has(message),
    );

    await nextTick();

    if (wasAtBottom && element && element === messagesElement.value) {
      element.scrollTop = element.scrollHeight;
    }
  },
  { deep: true },
);

function setMessageRenderer(index: number, instance: unknown) {
  const renderer = instance as MarkdownMessageInstance | null;

  if (renderer) {
    messageRenderers.set(index, renderer);
    return;
  }


  messageRenderers.delete(index);
}

function isCopyFeedbackVisible(message: ChatMessage) {
  return copiedMessages.value.includes(message);
}

function clearCopyFeedback(message: ChatMessage) {
  const timer = copyFeedbackTimers.get(message);
  if (timer) {
    clearTimeout(timer);
    copyFeedbackTimers.delete(message);
  }
  copiedMessages.value = copiedMessages.value.filter(
    (copiedMessage) => copiedMessage !== message,
  );
}

function showCopyFeedback(message: ChatMessage) {
  clearCopyFeedback(message);

  copiedMessages.value = [...copiedMessages.value, message];

  copyFeedbackTimers.set(message, setTimeout(() => {
    clearCopyFeedback(message);
  }, 2_000));
}

async function copyMessage(
  message: ChatMessage,
  index: number,
) {
  const { content } = message;
  const clipboard = navigator.clipboard;

  if (
    clipboard?.write
    && clipboard.writeText
    && typeof ClipboardItem !== "undefined"
  ) {
    const item = new ClipboardItem({
      "text/plain": new Blob(
        [content],
        { type: "text/plain" },
      ),
      "text/html": new Blob(
        [messageRenderers.get(index)?.getRenderedHtml() ?? ""],
        { type: "text/html" },
      ),
    });

    try {
      await clipboard.write([item]);
    } catch {
      await clipboard.writeText(content);
    }
  } else if (clipboard?.writeText) {
    await clipboard.writeText(content);
  } else if (typeof document.execCommand === "function") {
    const textarea = document.createElement("textarea");
    textarea.value = content;
    textarea.setAttribute("readonly", "");
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.append(textarea);

    let copied = false;
    try {
      textarea.select();
      copied = document.execCommand("copy");
    } finally {
      textarea.remove();
    }
    if (!copied) {
      return;
    }
  } else {
    return;
  }

  if (isUnmounted || !messages.value.includes(message)) {
    return;
  }
  showCopyFeedback(message);
}

function toggleComposerExpanded() {
  isComposerExpanded.value = !isComposerExpanded.value;
}

function sendComposerInput() {
  if (!isChatIdentityReady.value || isAgentSwitching.value || isTtsSynthesizing.value) return;
  const isLlmCommand = /^\/llm\s+set(?:\s|$)/i.test(input.value);
  void send(selectedChatId.value === undefined ? transientAgentKey.value : undefined, thinkMode.value)
    .then(async () => {
      if (isLlmCommand) {
        await refreshLlmStatus();
      }
    })
    .catch((error) => {
      console.error("[audio-call] failed to publish chat response", error);
    });
  isComposerExpanded.value = false;
}


function handleInputKeydown(event: KeyboardEvent) {
  if (
    event.key !== "Enter"
    || isGenerating.value
    || isTtsSynthesizing.value
    || isChatCompressionFailed.value
    || !isChatIdentityReady.value
    || isAgentSwitching.value
  ) {
    return;
  }

  if (event.ctrlKey) {
    event.preventDefault();
    sendComposerInput();
    return;
  }

  if (
    event.shiftKey
    || input.value.includes("\n")
  ) {
    return;
  }

  event.preventDefault();
  sendComposerInput();
}


</script>

<template>
  <main class="chat-window">
    <aside
      class="sidebar"
      data-testid="chat-sidebar"
      :style="{ width: `${sidebarWidth}px` }"
    >
      <header class="sidebar-header">
        <h1>Avalon</h1>
      </header>

      <div class="sidebar-chat-actions">
        <button
          class="new-chat-button icon-button"
          type="button"
          data-testid="new-chat"
          aria-label="Neuer Chat"
          title="Neuer Chat"
          @click="newChat"
        >
          <svg
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path
              d="M12 5v14M5 12h14"
            />
          </svg>
        </button>

        <button
          class="search-chats-button icon-button"
          type="button"
          data-testid="open-chat-search"
          aria-label="Chats durchsuchen"
          title="Chats durchsuchen"
          @click="openSearch"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="11" cy="11" r="6" />
            <path d="m16 16 4 4" />
          </svg>
        </button>
      </div>

      <section
        class="chat-list-section chat-list-section--pinned"
        data-testid="pinned-chats"
      >

        <h2 class="chat-list-heading">
          Pinned Chats
        </h2>

        <nav
          class="chat-history"
          aria-label="Angeheftete Chats"
        >
          <div
            v-for="chat in pinnedChats"
            :key="chat.id"
            class="chat-history-item"
            :class="{
              'chat-history-item--selected': selectedChatId === chat.id,
            }"
            :data-testid="`chat-${chat.id}`"
            @click="selectChatWithModel(chat.id)"
          >
            <span
              class="chat-history-title"
              :title="chat.agent_name ? `${chat.title}\nAgent: ${chat.agent_name}` : chat.title"
            >
              {{ chat.task_unread_status === "error" ? "❗ " : chat.task_unread_status === "unread" ? "🔹 " : "" }}{{ chat.agent_icon ? `${chat.agent_icon} ${chat.title}` : chat.title }}
            </span>

            <span
              v-if="isChatRunning(chat.id)"
              class="chat-running-indicator"
              data-testid="chat-running"
              aria-label="Antwort läuft"
              title="Antwort läuft"
            />

            <div
              class="chat-menu-container"
              @click.stop
              @pointerdown.stop
            >
              <button
                class="chat-menu-button"
                type="button"
                :data-testid="`chat-menu-${chat.id}`"
                aria-label="Chat-Menü"
                title="Chat-Menü"
                @click="toggleChatMenu(chat.id)"
              >
                ⋮
              </button>

              <div
                v-if="openChatMenuId === chat.id"
                class="chat-menu"
                :data-testid="`chat-menu-popup-${chat.id}`"
                role="menu"
              >
                <button
                  class="chat-menu-item"
                  type="button"
                  role="menuitemcheckbox"
                  :aria-checked="chat.pinned"
                  :data-testid="`chat-pin-${chat.id}`"
                  @click="togglePinned(chat.id, chat.pinned)"
                >
                  Pin
                  <span class="chat-menu-check">
                    {{ chat.pinned ? "✓" : "" }}
                  </span>
                </button>
                <button
                  class="chat-menu-item"
                  type="button"
                  role="menuitem"
                  :data-testid="`chat-rename-${chat.id}`"
                  @click="openRenameDialog(chat.id)"
                >
                  Rename
                </button>
                <div class="chat-menu-submenu">
                  <button
                    class="chat-menu-item chat-menu-submenu-trigger"
                    type="button"
                    role="menuitem"
                    aria-haspopup="menu"
                    :aria-expanded="openExportMenuId === chat.id"
                    :data-testid="`chat-export-${chat.id}`"
                    @click="toggleExportMenu(chat.id)"
                  >
                    Export
                  </button>
                  <div
                    v-if="openExportMenuId === chat.id"
                    class="chat-menu-submenu-content"
                    role="menu"
                    :data-testid="`chat-export-submenu-${chat.id}`"
                  >
                    <button
                      class="chat-menu-item"
                      type="button"
                      role="menuitem"
                      :data-testid="`chat-export-download-${chat.id}`"
                      @click="exportChat(chat.id)"
                    >
                      Download Markdown File...
                    </button>
                    <button
                      class="chat-menu-item"
                      type="button"
                      role="menuitem"
                      :data-testid="`chat-export-clipboard-${chat.id}`"
                      @click="copyChatMarkdownToClipboard(chat.id)"
                    >
                      Markdown to Clipboard
                    </button>
                  </div>
                </div>
                <div class="chat-menu-separator" role="separator" />
                <button
                  class="chat-menu-item"
                  type="button"
                  role="menuitem"
                  :data-testid="`chat-permissions-${chat.id}`"
                  @click="openPermissionsDialog(chat.id)"
                >
                  Permissions
                </button>
                <div class="chat-menu-separator" role="separator" />
                <button
                  class="chat-menu-item chat-menu-item--danger"
                  type="button"
                  role="menuitem"
                  :data-testid="`chat-delete-${chat.id}`"
                  @click="openDeleteDialog(chat.id)"
                >
                  Delete
                </button>
              </div>
            </div>
          </div>
        </nav>
      </section>

      <section class="chat-list-section chat-list-section--history">
        <h2 class="chat-list-heading">
          Chats
        </h2>

        <div
          v-if="historyChats.length === 0"
          class="chat-history-placeholder"
        >
          Noch keine gespeicherten Chats
        </div>

        <nav
          v-else
          class="chat-history"
          aria-label="Gespeicherte Chats"
        >
          <div
            v-for="chat in historyChats"
            :key="chat.id"
            class="chat-history-item"
            :class="{
              'chat-history-item--selected': selectedChatId === chat.id,
            }"
            :data-testid="`chat-${chat.id}`"
            @click="selectChatWithModel(chat.id)"
          >
            <span
              class="chat-history-title"
              :title="chat.agent_name ? `${chat.title}\nAgent: ${chat.agent_name}` : chat.title"
            >
              {{ chat.task_unread_status === "error" ? "❗ " : chat.task_unread_status === "unread" ? "🔹 " : "" }}{{ chat.agent_icon ? `${chat.agent_icon} ${chat.title}` : chat.title }}
            </span>

            <span
              v-if="isChatRunning(chat.id)"
              class="chat-running-indicator"
              data-testid="chat-running"
              aria-label="Antwort läuft"
              title="Antwort läuft"
            />

            <div
              class="chat-menu-container"
              @click.stop
              @pointerdown.stop
            >
              <button
                class="chat-menu-button"
                type="button"
                :data-testid="`chat-menu-${chat.id}`"
                aria-label="Chat-Menü"
                title="Chat-Menü"
                @click="toggleChatMenu(chat.id)"
              >
                ⋮
              </button>

              <div
                v-if="openChatMenuId === chat.id"
                class="chat-menu"
                :data-testid="`chat-menu-popup-${chat.id}`"
                role="menu"
              >
                <button
                  class="chat-menu-item"
                  type="button"
                  role="menuitemcheckbox"
                  :aria-checked="chat.pinned"
                  :data-testid="`chat-pin-${chat.id}`"
                  @click="togglePinned(chat.id, chat.pinned)"
                >
                  Pin
                  <span class="chat-menu-check">
                    {{ chat.pinned ? "✓" : "" }}
                  </span>
                </button>
                <button
                  class="chat-menu-item"
                  type="button"
                  role="menuitem"
                  :data-testid="`chat-rename-${chat.id}`"
                  @click="openRenameDialog(chat.id)"
                >
                  Rename
                </button>
                <div class="chat-menu-submenu">
                  <button
                    class="chat-menu-item chat-menu-submenu-trigger"
                    type="button"
                    role="menuitem"
                    aria-haspopup="menu"
                    :aria-expanded="openExportMenuId === chat.id"
                    :data-testid="`chat-export-${chat.id}`"
                    @click="toggleExportMenu(chat.id)"
                  >
                    Export
                  </button>
                  <div
                    v-if="openExportMenuId === chat.id"
                    class="chat-menu-submenu-content"
                    role="menu"
                    :data-testid="`chat-export-submenu-${chat.id}`"
                  >
                    <button
                      class="chat-menu-item"
                      type="button"
                      role="menuitem"
                      :data-testid="`chat-export-download-${chat.id}`"
                      @click="exportChat(chat.id)"
                    >
                      Download Markdown File...
                    </button>
                    <button
                      class="chat-menu-item"
                      type="button"
                      role="menuitem"
                      :data-testid="`chat-export-clipboard-${chat.id}`"
                      @click="copyChatMarkdownToClipboard(chat.id)"
                    >
                      Markdown to Clipboard
                    </button>
                  </div>
                </div>
                <div class="chat-menu-separator" role="separator" />
                <button
                  class="chat-menu-item"
                  type="button"
                  role="menuitem"
                  :data-testid="`chat-permissions-${chat.id}`"
                  @click="openPermissionsDialog(chat.id)"
                >
                  Permissions
                </button>
                <div class="chat-menu-separator" role="separator" />
                <button
                  class="chat-menu-item chat-menu-item--danger"
                  type="button"
                  role="menuitem"
                  :data-testid="`chat-delete-${chat.id}`"
                  @click="openDeleteDialog(chat.id)"
                >
                  Delete
                </button>
              </div>
            </div>
          </div>
        </nav>
      </section>
    </aside>

    <div
      class="sidebar-splitter"
      data-testid="sidebar-splitter"
      role="separator"
      aria-orientation="vertical"
      @pointerdown="startSidebarResize"
    />

    <div
      v-if="isSearchOpen"
      class="modal-backdrop"
      data-testid="chat-search-dialog"
      @pointerdown.self="closeSearch"
    >
      <section
        class="chat-dialog chat-search-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="chat-search-title"
      >
        <header class="chat-search-header">
          <h2 id="chat-search-title">Chats durchsuchen</h2>
          <button type="button" class="icon-button" data-testid="close-chat-search" aria-label="Suche schließen" @click="closeSearch">×</button>
        </header>
        <div class="chat-search-input-row">
          <input
            ref="searchInput"
            v-model="searchQuery"
            class="chat-dialog-input"
            data-testid="chat-search-input"
            aria-label="Chats durchsuchen"
            placeholder="Chats durchsuchen"
          >
          <button
            v-if="searchQuery"
            type="button"
            class="icon-button"
            data-testid="clear-chat-search"
            aria-label="Suche löschen"
            @click="resetSearch"
          >×</button>
        </div>

        <div v-if="searchQuery && !searchError" class="chat-search-toolbar">
          <span data-testid="chat-search-total">{{ searchTotal }} Chats gefunden</span>
          <div class="chat-search-sort" aria-label="Sortierung">
            <button
              type="button"
              :class="{ 'chat-search-sort--active': searchSort === 'relevance' }"
              data-testid="chat-search-sort-relevance"
              @click="setSearchSort('relevance')"
            >Relevanz</button>
            <button
              type="button"
              :class="{ 'chat-search-sort--active': searchSort === 'newest' }"
              data-testid="chat-search-sort-newest"
              @click="setSearchSort('newest')"
            >Neueste</button>
          </div>
        </div>

        <p v-if="isSearching" class="chat-search-status" data-testid="chat-search-loading">Suche läuft …</p>
        <p v-else-if="searchError" class="chat-dialog-validation" role="alert">{{ searchError }}</p>
        <p v-else-if="searchQuery && searchResults.length === 0" class="chat-search-status" data-testid="chat-search-empty">Keine Chats gefunden.</p>
        <ul v-else-if="searchResults.length" class="chat-search-results" data-testid="chat-search-results">
          <li v-for="result in searchResults" :key="result.chat_id">
            <button type="button" :data-testid="`chat-search-result-${result.chat_id}`" @click="selectSearchResult(result.chat_id)">
              <strong>
                <template v-for="(segment, index) in highlightSearchText(result.title)" :key="index"><mark v-if="segment.match">{{ segment.text }}</mark><template v-else>{{ segment.text }}</template></template>
              </strong>
              <span v-if="result.snippet" class="chat-search-snippet">
                <template v-for="(segment, index) in highlightSearchText(result.snippet)" :key="index"><mark v-if="segment.match">{{ segment.text }}</mark><template v-else>{{ segment.text }}</template></template>
              </span>
              <time v-if="result.last_message_at" :datetime="result.last_message_at">{{ formatSearchTime(result.last_message_at) }}</time>
            </button>
          </li>
        </ul>
      </section>
    </div>

    <div
      v-if="renameChatId !== undefined"
      class="modal-backdrop"
      data-testid="rename-chat-dialog"
      @pointerdown.self="closeRenameDialog"
    >
      <form
        class="chat-dialog"
        @submit.prevent="confirmRename"
      >
        <h2>Chat umbenennen</h2>

        <input
          v-model="renameTitle"
          class="chat-dialog-input"
          data-testid="rename-chat-input"
          aria-label="Chatname"
          autofocus
        >

        <div
          v-if="renameValidationError"
          class="chat-dialog-validation"
          role="alert"
        >
          {{ renameValidationError }}
        </div>

        <div class="chat-dialog-actions">
          <button
            type="button"
            data-testid="rename-chat-cancel"
            @click="closeRenameDialog"
          >
            Cancel
          </button>
          <button
            type="submit"
            data-testid="rename-chat-confirm"
          >
            Rename
          </button>
        </div>
      </form>
    </div>

    <div
      v-if="deleteChatId !== undefined"
      class="modal-backdrop"
      data-testid="delete-chat-dialog"
      @pointerdown.self="closeDeleteDialog"
    >
      <section
        class="chat-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-chat-title"
      >
        <h2 id="delete-chat-title">
          Chat löschen
        </h2>

        <p>
          Chat ‚{{ deleteChatTitle() }}‘ wirklich löschen?
        </p>

        <div class="chat-dialog-actions">
          <button
            type="button"
            data-testid="delete-chat-cancel"
            @click="closeDeleteDialog"
          >
            Cancel
          </button>
          <button
            type="button"
            data-testid="delete-chat-confirm"
            @click="confirmDelete"
          >
            Delete
          </button>
        </div>
      </section>
    </div>

    <div
      v-if="selectedAttachments !== undefined"
      class="modal-backdrop"
      data-testid="message-attachments-dialog"
      @pointerdown.self="closeAttachments"
    >
      <section
        class="chat-dialog attachments-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="message-attachments-title"
      >
        <h2 id="message-attachments-title">Anhänge</h2>
        <ul class="attachment-list">
          <li v-for="attachment in selectedAttachments" :key="attachment.id">
            <span>{{ attachment.original_file_name }}</span>
            <a
              class="message-action-button icon-button"
              :href="`${BACKEND_BASE_URL}/api/v1/attachments/${attachment.id}/download`"
              :download="attachment.original_file_name"
              :aria-label="`${attachment.original_file_name} herunterladen`"
              title="Herunterladen"
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 3v12M7 10l5 5 5-5M5 20h14" />
              </svg>
            </a>
          </li>
        </ul>
        <div class="chat-dialog-actions">
          <button type="button" @click="closeAttachments">Schließen</button>
        </div>
      </section>
    </div>

    <section class="chat-main">
      <section
        v-show="!isComposerExpanded"
        class="messages-shell"
      >
        <img
          class="chat-watermark"
          :src="watermarkUrl"
          alt=""
          aria-hidden="true"
        >

        <section
          ref="messagesElement"
          class="messages"
          data-testid="messages"
          aria-live="polite"
        >
          <div
            v-for="(message, index) in messages"
            :key="index"
            class="message-row"
            :class="[
              `message-row--${message.role}`,
              { 'message-row--audio': message.kind === 'audio', 'message-row--progress': message.kind === 'progress' },
            ]"
            :data-testid="`message-row-${message.role}`"
          >
            <img
              v-if="message.role === 'assistant'"
              class="message-portrait message-portrait--agent"
              :src="resolveMessagePortrait(message)"
              alt="Agent Portrait"
              data-testid="message-portrait-agent"
            >

            <article
              class="message"
              :class="[
                `message-${message.role}`,
                { 'message-audio': message.kind === 'audio', 'message-progress': message.kind === 'progress' },
              ]"
              :data-testid="`message-${message.role}`"
            >
              <div v-if="message.source_task_name" class="task-source" data-testid="task-source">
                Task: {{ message.source_task_name }} · {{ formatMessageTime(message) }}
              </div>
              <div v-if="message.kind !== 'progress'" class="message-role">
                {{ resolveMessageRole(message) }}
              </div>
              <MarkdownMessage
                v-if="message.kind !== 'progress'"
                :ref="(instance) => setMessageRenderer(index, instance)"
                class="message-content"
                :content="message.content"
                :preserve-line-breaks="message.role === 'user'"
              />
              <WorkflowDecorator
                v-if="message.kind === 'progress' && message.workflow_execution"
                :execution="message.workflow_execution"
                :messages="message.progress_messages ?? []"
              />


            <div
              class="message-actions"
              :data-testid="`message-actions-${message.role}`"
            >
              <span
                v-if="message.role === 'user'"
                class="message-time"
                data-testid="message-time"
              >
                {{ formatMessageTime(message) }}
              </span>

              <button
                class="message-action-button icon-button"
                type="button"
                data-testid="message-attachments"
                aria-label="Anhänge anzeigen"
                title="Anhänge anzeigen"
                :disabled="!message.attachments?.length"
                @click="openAttachments(message.attachments ?? [])"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M8.5 12.5 14.8 6.2a3.5 3.5 0 1 1 5 5l-7.8 7.8a5 5 0 0 1-7.1-7.1l7.3-7.3" />
                </svg>
              </button>

              <span
                class="copy-action"
                :class="`copy-action--${message.role}`"
              >
                <button
                  class="message-action-button icon-button"
                  type="button"
                  data-testid="copy-message"
                  aria-label="Nachricht kopieren"
                  title="Nachricht kopieren"
                  @click="copyMessage(message, index)"
                >
                  <svg
                    viewBox="0 0 24 24"
                    aria-hidden="true"
                  >
                    <rect x="9" y="9" width="10" height="10" rx="2" />
                    <path d="M15 9V7a2 2 0 0 0-2-2H7a2 2 0 0 0 2 2v6a2 2 0 0 0 2 2h2" />
                  </svg>
                </button>

                <span
                  v-if="isCopyFeedbackVisible(message)"
                  class="copy-feedback"
                  data-testid="copy-feedback"
                  role="status"
                >
                  Kopiert
                </span>
              </span>

              <button
                v-if="message.role === 'assistant'"
                class="message-action-button icon-button"
                type="button"
                data-testid="read-aloud-message"
                aria-label="Vorlesen"
                title="Vorlesen"
                :disabled="isGenerating"
                @click="readMessageAloud(index)"
              >

                <svg
                  viewBox="0 0 24 24"
                  aria-hidden="true"
                >
                  <path d="M11 5 6 9H3v6h3l5 4V5Z" />
                  <path d="M15 9a4 4 0 0 1 0 6M17.5 6.5a8 8 0 0 1 0 11" />
                </svg>
              </button>

              <button
                v-if="message.role === 'assistant'"
                class="message-action-button icon-button"
                type="button"
                data-testid="branch-message"
                aria-label="Neuen Chat ab hier starten"
                title="Neuen Chat ab hier starten"
                disabled
              >
                <svg
                  viewBox="0 0 24 24"
                  aria-hidden="true"
                >
                  <circle cx="6" cy="5" r="2" />
                  <circle cx="18" cy="7" r="2" />
                  <circle cx="18" cy="17" r="2" />
                  <path d="M8 5h2a4 4 0 0 1 4 4v4a4 4 0 0 0 4 4M14 10a4 4 0 0 1 4-3" />
                </svg>
              </button>

              <button
                v-if="message.role === 'user'"
                class="message-action-button icon-button"
                type="button"
                data-testid="edit-message"
                aria-label="Nachricht bearbeiten"
                title="Nachricht bearbeiten"
                disabled
              >
                <svg
                  viewBox="0 0 24 24"
                  aria-hidden="true"
                >
                  <path d="M4 20h4l11-11-4-4L4 16v4Z" />
                  <path d="m13 7 4 4" />
                </svg>
              </button>

              <button
                v-if="canDeleteMessage(message)"
                class="message-action-button icon-button"
                type="button"
                data-testid="delete-message"
                aria-label="Diese und folgende Nachrichten löschen"
                title="Diese und folgende Nachrichten löschen"
                :disabled="!isMessageDeletionIdle || isDeletingMessages"
                @click="openDeleteMessageDialog(message.id!)"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M4 7h16M9 7V4h6v3m-8 0 1 13h8l1-13M10 11v5m4-5v5" />
                </svg>
              </button>

              <span
                v-if="message.role === 'assistant'"
                class="message-time"
                data-testid="message-time"
              >
                {{ formatMessageTime(message) }}
              </span>
              </div>
            </article>

            <img
              v-if="message.role === 'user'"
              class="message-portrait message-portrait--user"
              :src="`${BACKEND_BASE_URL}/api/v1/assets/portraits/user`"
              alt="User Portrait"
              data-testid="message-portrait-user"
            >
          </div>
        </section>
      </section>

      <footer

        class="composer"
        :class="{ 'composer--expanded': isComposerExpanded }"
      >
        <div class="composer-input">
          <button
            class="composer-expand-button icon-button"
            type="button"
            data-testid="toggle-composer"
            :aria-label="isComposerExpanded ? 'Eingabe verkleinern' : 'Eingabe vergrößern'"
            :title="isComposerExpanded ? 'Eingabe verkleinern' : 'Eingabe vergrößern'"
            @click="toggleComposerExpanded"
          >
            <svg
              v-if="!isComposerExpanded"
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <path d="M9 4H4v5M15 4h5v5M9 20H4v-5M15 20h5v-5" />
            </svg>
            <svg
              v-else
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <path d="M4 9h5V4M20 9h-5V4M4 15h5v5M20 15h-5v5" />
            </svg>
          </button>

          <MarkdownComposer
            v-model="input"
            placeholder="Dein Prompt hier"
            :toolbar-enabled="isComposerExpanded"
            :disabled="isChatCompressionFailed || isSelectingChat"
            @keydown="handleInputKeydown"
          />



        </div>

        <div class="model-selectors">
          <div class="model-selector">
          <label for="llm-select">Modell</label>
          <select
            id="llm-select"
            v-model="selectedLlmKey"
            data-testid="llm-select"
            :disabled="isGenerating || isLlmSwitching"
            @change="switchLlm"
          >
            <option v-for="model in llmModels" :key="model.key" :value="model.key">
              {{ model.key }}
            </option>
          </select>
          </div>
          <div class="model-selector">
            <label for="agent-select">Agent</label>
            <select
              id="agent-select"
              :value="activeAgentKey"
              data-testid="agent-select"
              :disabled="isGenerating || isAgentSwitching || isSelectingChat"
              @change="(event) => {
                const key = (event.target as HTMLSelectElement).value;
                if (selectedChatId === undefined) void selectTransientAgent(key);
                else void switchAgent(key);
              }"
            >
              <option v-for="agent in agents" :key="agent.key" :value="agent.key">
                {{ agent.name }}
              </option>
            </select>
          </div>
          <div class="model-selector">
            <label for="think-select">Think</label>
            <select id="think-select" v-model="thinkMode" data-testid="think-select" :disabled="!thinkSupport">
              <option :value="true">true</option>
              <option :value="false">false</option>
              <option :value="null">null</option>
            </select>
          </div>
        </div>

        <div class="composer-actions">
          <div
            v-if="errorMessage"
            class="error-message"
            data-testid="chat-error"
            role="alert"
          >
            {{ errorMessage }}
          </div>

    <div
      v-if="deleteMessageId !== undefined"
      class="modal-backdrop"
      data-testid="delete-message-dialog"
      @pointerdown.self="closeDeleteMessageDialog"
    >
      <section
        class="chat-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-message-title"
      >
        <h2 id="delete-message-title">Nachrichten löschen</h2>
        <p>Möchtest du diese und alle folgenden Messages löschen?</p>
        <div class="chat-dialog-actions">
          <button
            type="button"
            data-testid="delete-message-cancel"
            :disabled="isDeletingMessages"
            @click="closeDeleteMessageDialog"
          >
            Nein
          </button>
          <button
            type="button"
            data-testid="delete-message-confirm"
            :disabled="isDeletingMessages"
            @click="confirmDeleteMessage"
          >
            Ja
          </button>
        </div>
      </section>
    </div>

          <div
            v-if="isRecording"
            class="recording-status"
            data-testid="recording-status"
            role="status"
          >
            Aufnahme · {{ remainingRecordingSeconds }} s
          </div>

          <button
            class="icon-button audio-record-button"
            :class="{ 'audio-record-button--recording': isRecording }"
            type="button"
            data-testid="record-audio"
            aria-label="Sprachnachricht aufnehmen"
            title="Zum Aufnehmen gedrückt halten"
            :disabled="isGenerating || isDialogActive || isChatCompressionFailed"
            @pointerdown="startAudioRecording"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <rect x="9" y="3" width="6" height="11" rx="3" />
              <path d="M5 11a7 7 0 0 0 14 0M12 18v3M8 21h8" />
            </svg>
          </button>

          <button
            class="icon-button dialog-button"
            :class="{
              'dialog-button--connecting': isDialogConnecting,
              'dialog-button--active':
                isDialogActive && !isDialogSpeaking,
              'dialog-button--stop':
                isDialogSpeaking,
            }"
            type="button"
            data-testid="dialog-call"
            :aria-label="
              isDialogConnecting ? 'Verbindung wird aufgebaut' : !isDialogActive
                ? 'Call Agent'
                : isDialogSpeaking
                  ? 'Sprachausgabe stoppen'
                  : 'Dialog beenden'
            "
            :title="
              isDialogConnecting ? 'Verbindung wird aufgebaut' : !isDialogActive
                ? 'Call Agent'
                : isDialogSpeaking
                  ? 'Sprachausgabe stoppen'
                  : 'Dialog beenden'
            "
            :disabled="isRecording || recordingStartPending || isChatCompressionFailed"
            @click="handleDialogButton"
          >
            <svg
              v-if="isDialogSpeaking"
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <rect x="7" y="7" width="10" height="10" />
            </svg>
            <svg
              v-else
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <path
                d="M7.4 3.5l2.2 4.1-1.7 1.7a15 15 0 0 0 6.8 6.8l1.7-1.7 4.1 2.2c.5.3.7.8.5 1.3l-.9 2.8c-.2.5-.7.8-1.2.8C9.8 21.5 2.5 14.2 2.5 5.1c0-.5.3-1 .8-1.2l2.8-.9c.5-.2 1 .1 1.3.5z"
              />
            </svg>
          </button>


          <button
            v-if="(isGenerating || isTtsSynthesizing) && !isDialogActive"
            class="icon-button"
            type="button"
            data-testid="stop-chat"
            :aria-label="isTtsSynthesizing ? 'Vorlesen stoppen' : 'Antwort stoppen'"
            :title="isTtsSynthesizing ? 'Vorlesen stoppen' : 'Antwort stoppen'"
            @click="isTtsSynthesizing ? replaceCurrentTts() : stop()"
          >
            <svg
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <rect x="7" y="7" width="10" height="10" />
            </svg>
          </button>

          <button
            v-else-if="!isDialogActive"
            class="icon-button"
            type="button"
            data-testid="send-chat"
            aria-label="Nachricht senden"
            title="Nachricht senden"
            :disabled="input.length === 0 || isDialogActive || isBoundCallTurnActive || isChatCompressionFailed || !isChatIdentityReady || isAgentSwitching"
            @click="sendComposerInput"
          >
            <svg
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <path d="M12 19V5M6 11l6-6 6 6" />
            </svg>
          </button>
        </div>
      </footer>
    </section>
  </main>
</template>

<style scoped>
:global(body.tts-waiting), :global(body.tts-waiting *) {
  cursor: wait !important;
}

.chat-window {
  height: 100vh;
  display: flex;
  box-sizing: border-box;
  overflow: hidden;
  font-family: sans-serif;
  background: #f7f7f7;
  color: #1f1f1f;
}

.sidebar {
  flex: 0 0 auto;
  display: flex;
  flex-direction: column;
  box-sizing: border-box;
  overflow: visible;
  background: #eeeeee;
}

.sidebar-header {
  padding: 1rem 1.25rem;
}

.sidebar-header h1 {
  margin: 0;
  font-size: 1.25rem;
}

.sidebar-chat-actions {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin: 0 1rem 1rem;
}

.icon-button {
  width: 2.25rem;
  height: 2.25rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  padding: 0.4rem;
  box-sizing: border-box;
  border: 1px solid #cccccc;
  border-radius: 0.4rem;
  background: #ffffff;
  color: inherit;
  cursor: pointer;
}

.icon-button svg {
  width: 1.1rem;
  height: 1.1rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.icon-button:hover:not(:disabled) {
  background: #f2f2f2;
}

.icon-button:disabled {
  color: #aaaaaa;
  cursor: default;
}

.chat-list-section {
  position: relative;
  flex: 0 0 auto;
  min-height: 0;
}

.chat-list-section--pinned {
  z-index: 2;
}

.chat-list-section--pinned .chat-history {
  overflow: visible;
}

.chat-list-section--history {
  z-index: 1;
  flex: 1;
  display: flex;
  flex-direction: column;
}

.chat-list-heading {
  margin: 0;
  padding: 0.45rem 1rem;
  color: #666666;
  font-size: 0.78rem;
  font-weight: 600;
  text-transform: uppercase;
}

.chat-history-placeholder {
  padding: 0.65rem 1rem 1rem;
  color: #666666;
  font-size: 0.9rem;
}

.chat-history {
  min-height: 0;
  overflow-y: auto;
  padding: 0 0.5rem 0.5rem;
}

.chat-list-section--history .chat-history {
  flex: 1;
}

.chat-history-item {
  position: relative;
  width: 100%;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.65rem 0.75rem;
  box-sizing: border-box;
  border: 0;
  border-radius: 0.4rem;
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
}

.chat-history-item:hover {
  background: #e4e4e4;
}

.chat-history-item--selected {
  background: #dddddd;
}

.chat-history-title {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-menu-container {
  position: relative;
  z-index: 30;
  flex: 0 0 auto;
}

.chat-menu-button {
  width: 1.75rem;
  height: 1.75rem;
  padding: 0;
  border: 0;
  border-radius: 0.3rem;
  background: transparent;
  color: inherit;
  font-size: 1.25rem;
  line-height: 1;
  cursor: pointer;
  opacity: 0;
  visibility: hidden;
}

.chat-history-item:hover .chat-menu-button,
.chat-menu-container:focus-within .chat-menu-button {
  opacity: 1;
  visibility: visible;
}

.chat-menu-button:hover {
  background: #d8d8d8;
}

.chat-menu {
  position: absolute;
  z-index: 20;
  top: calc(100% + 0.2rem);
  right: 0;
  min-width: 9rem;
  padding: 0.25rem;
  border: 1px solid #cccccc;
  border-radius: 0.4rem;
  background: #ffffff;
  box-shadow: 0 0.3rem 0.8rem rgb(0 0 0 / 15%);
}

.chat-menu-submenu-content {
  padding-left: 0.6rem;
}

.chat-menu-submenu-trigger::after {
  content: "›";
  margin-left: auto;
  transform: rotate(0deg);
  transition: transform 0.15s ease;
}

.chat-menu-submenu-trigger[aria-expanded="true"]::after {
  transform: rotate(90deg);
}

.chat-menu-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.45rem 0.55rem;
  border: 0;
  border-radius: 0.3rem;
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
}

.chat-menu-item:hover:not(:disabled) {
  background: #eeeeee;
}

.chat-menu-item:disabled {
  color: #aaaaaa;
  cursor: default;
}

.chat-menu-item--danger {
  color: #a00000;
}

.chat-menu-check {
  width: 1rem;
  flex: 0 0 1rem;
  margin-left: auto;
  text-align: center;
}

.modal-backdrop {
  position: fixed;
  z-index: 100;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgb(0 0 0 / 35%);
}

.chat-dialog {
  width: min(24rem, calc(100vw - 3rem));
  box-sizing: border-box;
  padding: 1.25rem;
  border-radius: 0.6rem;
  background: #ffffff;
  box-shadow: 0 0.6rem 2rem rgb(0 0 0 / 20%);
}

.chat-dialog h2 {
  margin: 0 0 1rem;
  font-size: 1.1rem;
}

.chat-dialog p {
  margin: 0 0 1rem;
}

.attachments-dialog {
  width: min(32rem, calc(100vw - 3rem));
}

.attachment-list {
  display: grid;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.attachment-list li {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-width: 0;
}

.attachment-list span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attachment-list a {
  margin-left: auto;
}

.chat-dialog-input {
  width: 100%;
  box-sizing: border-box;
  padding: 0.55rem 0.65rem;
  border: 1px solid #bbbbbb;
  border-radius: 0.35rem;
  font: inherit;
}

.chat-dialog-validation {
  margin-top: 0.5rem;
  color: #a00000;
  font-size: 0.85rem;
}

.chat-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.5rem;
  margin-top: 1rem;
}

.chat-dialog-actions button {
  padding: 0.45rem 0.8rem;
  border: 1px solid #bbbbbb;
  border-radius: 0.35rem;
  background: #ffffff;
  color: inherit;
  cursor: pointer;
}

.chat-dialog-actions button:hover {
  background: #eeeeee;
}

.chat-search-dialog {
  width: min(42rem, calc(100vw - 3rem));
  max-height: min(40rem, calc(100vh - 3rem));
  display: flex;
  flex-direction: column;
}

.chat-search-header,
.chat-search-input-row,
.chat-search-toolbar,
.chat-search-results button {
  display: flex;
  align-items: center;
}

.chat-search-header {
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 1rem;
}

.chat-search-header h2 {
  margin: 0;
}

.chat-search-input-row {
  gap: 0.5rem;
}

.chat-search-toolbar {
  justify-content: space-between;
  gap: 1rem;
  margin-top: 0.85rem;
  color: #666666;
  font-size: 0.85rem;
}

.chat-search-sort {
  display: flex;
  gap: 0.25rem;
}

.chat-search-sort button {
  padding: 0.3rem 0.55rem;
  border: 0;
  border-radius: 0.3rem;
  background: transparent;
  color: inherit;
  cursor: pointer;
}

.chat-search-sort--active {
  background: #dddddd !important;
  color: #1f1f1f !important;
  font-weight: 600;
}

.chat-search-status {
  margin: 1rem 0 0;
  color: #666666;
}

.chat-search-results {
  display: grid;
  gap: 0.35rem;
  margin: 0.85rem 0 0;
  padding: 0;
  overflow-y: auto;
  list-style: none;
}

.chat-search-results button {
  width: 100%;
  align-items: flex-start;
  flex-direction: column;
  gap: 0.3rem;
  padding: 0.7rem;
  border: 0;
  border-radius: 0.4rem;
  background: #f3f3f3;
  color: inherit;
  cursor: pointer;
  text-align: left;
}

.chat-search-results button:hover {
  background: #e7e7e7;
}

.chat-search-snippet {
  color: #555555;
}

.chat-search-results time {
  color: #666666;
  font-size: 0.8rem;
}

.chat-search-results mark {
  padding: 0;
  background: #ffe58a;
  color: inherit;
}


.chat-running-indicator {
  width: 0.55rem;
  height: 0.55rem;
  flex: 0 0 auto;
  border: 2px solid #a0a0a0;
  border-top-color: #333333;
  border-radius: 50%;
  animation: chat-running-spin 0.8s linear infinite;
}

@keyframes chat-running-spin {
  to {
    transform: rotate(360deg);
  }
}

.sidebar-splitter {
  position: relative;
  flex: 0 0 5px;
  cursor: col-resize;
  background: transparent;
}

.sidebar-splitter::after {
  content: "";
  position: absolute;
  top: 0;
  bottom: 0;
  left: 2px;
  width: 1px;
  background: #d8d8d8;
}

.chat-main {
  min-width: 0;
  flex: 1;
  display: flex;
  flex-direction: column;
}

.messages-shell {
  position: relative;
  min-height: 0;
  flex: 1;
  overflow: hidden;
}

.chat-watermark {
  position: absolute;
  top: 50%;
  left: 50%;
  width: min(90%, 48rem);
  max-height: 90%;
  transform: translate(-50%, -50%);
  object-fit: contain;
  opacity: 0.1;
  pointer-events: none;
  user-select: none;
}

.messages {
  position: relative;
  z-index: 1;
  height: 100%;
  box-sizing: border-box;
  overflow-y: auto;
  padding: 1.5rem;
}

.message-row {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
  max-width: 48rem;
  margin: 0 auto 1.5rem;
}

.message-row--assistant {
  justify-content: flex-start;
}

.message-row--user {
  justify-content: flex-end;
}

.message-portrait {
  width: 100px;
  height: 100px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
}

.message {
  min-width: 0;
}

.message-role {
  margin-bottom: 0.35rem;
  font-weight: 600;
}

.message-content {
  overflow-wrap: anywhere;
}

.message-actions {
  display: flex;
  align-items: center;
  gap: 0.25rem;
  margin-top: 0.4rem;
}

.message-action-button {
  width: 1.9rem;
  height: 1.9rem;
  padding: 0.35rem;
  border-color: transparent;
  background: transparent;
}

.copy-action {
  position: relative;
  display: inline-flex;
}

.copy-feedback {
  position: absolute;
  top: 50%;
  padding: 0.2rem 0.4rem;
  border-radius: 0.25rem;
  background: #333333;
  color: #ffffff;
  font-size: 0.75rem;
  white-space: nowrap;
}

.copy-action--assistant .copy-feedback {
  right: calc(100% + 0.25rem);
  transform: translateY(-50%);
}

.copy-action--user .copy-feedback {
  left: calc(100% + 0.25rem);
  transform: translateY(-50%);
}

.task-source {
  color: #777777;
  font-size: 0.75rem;
  margin-bottom: 0.25rem;
}

.message-time {
  margin: 0 0.2rem;
  color: #777777;
  font-size: 0.75rem;
  white-space: nowrap;
}

.message-user .message-actions {
  justify-content: flex-end;
}

.message-user {
  width: fit-content;
  max-width: min(75%, 42rem);
  padding: 0.75rem 1rem;
  border-radius: 1rem;
  background: #dbeafe;
  text-align: left;
}

.message-user .message-role {
  text-align: right;
}

.message-audio .message-content {
  color: #4b5563;
}

.message-assistant {
  flex: 1;
  text-align: left;
}

.composer {
  position: relative;
  z-index: 2;
  padding: 0.75rem 1.5rem 1rem;
  border-top: 1px solid #e2e2e2;
  background: #ffffff;
}


.composer-input {
  position: relative;
  height: 5.5rem;
  overflow: hidden;
  border: 1px solid #cccccc;
  border-radius: 0.5rem;
  background: #ffffff;
}

.composer--expanded {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.composer--expanded .composer-input {
  flex: 1;
  min-height: 0;
  height: auto;
}

.composer--expanded .composer-expand-button {
  top: 0.35rem;
}

.composer-expand-button {

  position: absolute;
  z-index: 1;
  top: 0.5rem;
  right: 0.5rem;
}

.composer-input:focus-within {
  border-color: #8baee8;
}


.model-selectors {
  display: flex;
  gap: 16px;
}

.model-selector {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  font-size: 12px;
}

.model-selector label {
  color: #6b7280;
}

.model-selector select {
  appearance: none;
  color: #374151;
  background-color: #fff;
  border: 1px solid #d1d5db;
  border-radius: 8px;
  padding: 6px 28px 6px 10px;
  font: inherit;
  cursor: pointer;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%236b7280' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 9px center;
}

.model-selector select:hover {
  border-color: #9ca3af;
}

.model-selector select:focus-visible {
  outline: 2px solid #8baee8;
  outline-offset: 2px;
}

.model-selector select:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.composer-actions {
  min-height: 2rem;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 1rem;
  margin-top: 0.5rem;
}

.error-message {
  margin-right: auto;
  color: #a00000;
}

.recording-status {
  color: #a00000;
  font-size: 0.9rem;
}

.audio-record-button--recording {
  border-color: #b91c1c;
  background: #fee2e2;
  color: #b91c1c;
}

.dialog-button {
  color: #2563eb;
}

.dialog-button--connecting {
  background: #16a34a;
  color: #ffffff;
}

.dialog-button--active,
.dialog-button--stop {
  border-color: #b91c1c;
  background: #fee2e2;
  color: #b91c1c;
}

</style>
