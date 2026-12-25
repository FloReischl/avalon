<script setup lang="ts">
import {
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  computed,
  useTemplateRef,
  watch,
} from "vue";
import type { UnlistenFn } from "@tauri-apps/api/event";

import {

  getBackendSnapshot,
  listenToBackendLifecycle,
} from "./services/backendLifecycle";
import { loadUiConfig, loadCompanionConfig, type UiConfig } from "./uiConfig";
import { BACKEND_BASE_URL } from "./services/backend";

import {
  resizeCompanionWindow,
  setWindowInputRegions,
  type InputRegionRect,
} from "./services/inputShape";
import { exitAvalon } from "./services/appLifecycle";
import { showChatWindow } from "./services/chatWindow";
import { showConfirmationWindow } from "./services/confirmationWindow";
import { startCompanionWindowDrag } from "./services/windowDrag";
import { setCompanionWindowTitle } from "./services/windowTitle";
import { loadAgents } from "./services/agents";
import {
  listenToCompanionRuntimeState,
  listenToCompanionAgent,
  listenToChatCallSelection,
  type ChatCallSelection,
  type CompanionRuntimeState,
} from "./services/companionState";
import { useTransientChat } from "./composables/useTransientChat";
import {
  completeAudioCallTurn,
  consumeAudioCallSpeech,
  endAudioCall,
  getAudioCallStatus,
  notifyTtsPlaybackEnded,
  startAudioCall,
  getLlmStatus,
  synthesizeSpeech,
  getPendingAuthorizationRequests,
  getPendingWorkflowConfirmation,
} from "./services/backend";
import { requestRuntimeWarmUp } from "./services/runtimeWarmup";
import { eventBroker, listenToBrokerEvent } from "./services/eventBroker";
import { DialogSpeech } from "./services/dialogSpeech";

const uiConfig = ref<UiConfig>();

const COMPANION_DRAG_THRESHOLD_PX = 5;
const COMPANION_MIN_PERCENT = 50;
const COMPANION_MAX_PERCENT = 150;
const COMPANION_SCALE_STEP_PERCENT = 10;
const COMPANION_WINDOW_MIN_WIDTH_PX = 320;
const COMPANION_WINDOW_PADDING_PX = 48;

const backendStatus = ref("initializing");
const backendLogs = ref<string[]>([]);
const companionScalePercent = ref(100);
const companionRuntimeState = ref<CompanionRuntimeState>({ state: "standard", backendPending: false });
const animationFrame = ref(0);
const pendingPermissionCount = ref(0);
let unlistenAuthorizationRequests: UnlistenFn | undefined;
let unlistenWorkflowConfirmations: UnlistenFn | undefined;
const companionStage = useTemplateRef<HTMLDivElement>("companionStage");
const companionRegion = useTemplateRef<HTMLDivElement>("companionRegion");
const companionImage = useTemplateRef<HTMLImageElement>("companionImage");
const permissionsButton = useTemplateRef<HTMLButtonElement>("permissionsButton");
const audioButton = useTemplateRef<HTMLButtonElement>("audioButton");
const exitButton = useTemplateRef<HTMLButtonElement>("exitButton");

let companionPointerStart: { x: number; y: number } | undefined;
let companionLoaded = false;
let companionSyncRunning = false;
let companionSyncPending = false;
let uiConfigLoading = false;
let unlisten: UnlistenFn | undefined;
let unlistenCompanionState: UnlistenFn | undefined;
let unlistenAudioCallStatus: UnlistenFn | undefined;
let unlistenCompanionChanged: UnlistenFn | undefined;
let unlistenCompanionAgent: UnlistenFn | undefined;
let unlistenChatCallSelection: UnlistenFn | undefined;
let chatCallSelection: ChatCallSelection | null = null;
let callAgentId: number | undefined;
let companionRequest = 0;
let companionLoading: Promise<void> = Promise.resolve();
let companionLoadFailed = false;
let suppressCallAnimation = false;
let animationTimer: number | undefined;
let isUnmounted = false;
let audioStatusSyncPromise: Promise<void> | undefined;
let audioStatusSyncPending = false;
let audioStatusAbortController: AbortController | undefined;
let dialogGreetingAudio: HTMLAudioElement | undefined;
let dialogGreetingCompletion: (() => void) | undefined;
let dialogTtsAudio: HTMLAudioElement | undefined;
let dialogTtsUrl: string | undefined;
let dialogTtsPlaybackId: string | undefined;
let dialogTtsCompletion: (() => void) | undefined;
let dialogSpeech: DialogSpeech | undefined;

async function updateCompanionTitle(key: string, request: number) {
  try {
    const agents = await loadAgents();
    const agent = agents.find((item) => item.key.toLowerCase() === key.toLowerCase());
    if (agent && request === companionRequest && !isUnmounted) {
      await setCompanionWindowTitle(`Avalon: ${agent.name}`);
    }
  } catch (error) {
    console.error("[companion] failed to update window title", error);
  }
}

const {
  messages: dialogMessages,
  errorMessage: dialogError,
  isDialogProcessing,
  isDialogResponding,
  selectedChatId,
  refreshChats,
  selectChat,
  newChat,
  sendDialogAudio,
  abortDialogTurn,
} = useTransientChat();
const isDialogActive = ref(false);
const isDialogConnecting = ref(false);
const isDialogSpeaking = ref(false);
const isDialogThinking = ref(false);

const activeAnimation = computed(() => uiConfig.value?.companion.animations.find(
  (animation) => animation.key === companionRuntimeState.value.state,
));

const companionUrl = computed(() => activeAnimation.value?.spriteSetUrl
  ?? uiConfig.value?.companion.standard.url ?? "");

const activeSprite = computed(() => {
  const sprites = activeAnimation.value?.sprites;
  return sprites?.[animationFrame.value % sprites.length];
});

const companionRegionStyle = computed(() => {
  const sprite = activeSprite.value;
  if (!sprite) return { width: `${24 * companionScalePercent.value / 100}rem` };
  const scale = companionScalePercent.value / 100;
  return {
    width: `${sprite.width * scale}px`,
    height: `${sprite.height * scale}px`,
    overflow: "hidden",
  };
});

const companionImageStyle = computed(() => {
  const sprite = activeSprite.value;
  const scale = companionScalePercent.value / 100;
  if (!sprite) return {
    width: "auto",
    height: `${36 * scale}rem`,
    maxWidth: "none",
    margin: "0 auto",
  };
  return {
    // Override the generic responsive companion rule.  A sprite sheet must keep
    // its intrinsic dimensions so the translated crop exposes one region.
    width: "auto",
    height: "auto",
    maxWidth: "none",
    transform: `scale(${scale}) translate(${-sprite.x}px, ${-sprite.y}px)`,
    transformOrigin: "top left",
  };
});

function resetAnimation() {
  animationFrame.value = 0;
  if (animationTimer !== undefined) window.clearInterval(animationTimer);
  const frameCount = activeAnimation.value?.sprites.length ?? 0;
  animationTimer = frameCount > 0
    ? window.setInterval(() => { animationFrame.value = (animationFrame.value + 1) % frameCount; }, 1000)
    : undefined;
}

watch(() => companionRuntimeState.value.state, resetAnimation, { immediate: true });
watch(animationFrame, () => {
  if (companionLoaded) requestCompanionSync();
});

function addLog(message: string) {

  backendLogs.value.push(message);
}

async function syncCompanionWindowSize(): Promise<boolean> {
  if (!companionLoaded || backendStatus.value !== "ready") {
    return false;
  }

  const stage = companionStage.value;
  if (!stage) {
    return false;
  }

  const bounds = stage.getBoundingClientRect();
  if (bounds.width <= 0 || bounds.height <= 0) {
    return false;
  }

  const width = Math.max(
    COMPANION_WINDOW_MIN_WIDTH_PX,
    Math.ceil(bounds.width + COMPANION_WINDOW_PADDING_PX * 2),
  );
  const height = Math.ceil(
    bounds.height + COMPANION_WINDOW_PADDING_PX * 2,
  );

  if (window.innerWidth === width && window.innerHeight === height) {
    return false;
  }

  try {
    await resizeCompanionWindow(width, height);
    return true;
  } catch (error) {
    console.error("[companion-window] failed to resize companion window", error);
    return false;
  }
}

function requestCompanionSync() {
  companionSyncPending = true;

  if (companionSyncRunning) {
    return;
  }

  companionSyncRunning = true;
  void runCompanionSync();
}

async function runCompanionSync() {
  try {
    do {
      companionSyncPending = false;

      await nextTick();
      const resizeRequested = await syncCompanionWindowSize();

      if (!resizeRequested) {
        await nextTick();
        await applyCompanionInputShape();
      }
    } while (companionSyncPending);
  } finally {
    companionSyncRunning = false;

    if (companionSyncPending) {
      requestCompanionSync();
    }
  }
}

function handleCompanionWindowResize() {
  if (!companionLoaded) {
    return;
  }

  void nextTick().then(() => applyCompanionInputShape());
}

async function changeCompanionScale(delta: number) {
  const nextScale = Math.min(
    COMPANION_MAX_PERCENT,
    Math.max(COMPANION_MIN_PERCENT, companionScalePercent.value + delta),
  );

  if (nextScale === companionScalePercent.value) {
    return;
  }

  companionScalePercent.value = nextScale;
  requestCompanionSync();

  try {
    const response = await fetch(`${BACKEND_BASE_URL}/api/v1/ui/settings`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ companionZoom: nextScale / 100 }),
    });

    if (!response.ok) {
      throw new Error(`Failed to persist companion zoom: ${response.status}`);
    }
  } catch (error) {
    console.error("[ui-settings] failed to persist companion zoom", error);
  }
}

function handleCompanionScaleKeydown(event: KeyboardEvent) {
  if (!event.ctrlKey || event.repeat) {
    return;
  }

  const increase =
    event.key === "+" ||
    event.code === "NumpadAdd";

  const decrease =
    event.key === "-" ||
    event.code === "NumpadSubtract";

  if (!increase && !decrease) {
    return;
  }

  event.preventDefault();

  void changeCompanionScale(
    increase ? COMPANION_SCALE_STEP_PERCENT : -COMPANION_SCALE_STEP_PERCENT,
  );
}

function initializeCompanion() {
  companionLoaded = true;
  requestCompanionSync();
}

async function initializeUiConfig() {
  if (uiConfig.value || uiConfigLoading) {
    return;
  }

  uiConfigLoading = true;
  const request = companionRequest;

  try {
    const config = await loadUiConfig();
    if (request === companionRequest) uiConfig.value = config;
    if (config.companionZoom !== undefined) {
      companionScalePercent.value = Math.round(config.companionZoom * 100);
    }
    if (request === companionRequest) void updateCompanionTitle("default", request);

  } catch (error) {
    console.error("[ui-config] failed to load UI config", error);
    backendStatus.value = "failed";
    addLog(
      error instanceof Error
        ? `Failed to load UI config: ${error.message}`
        : "Failed to load UI config",
    );
  } finally {
    uiConfigLoading = false;
  }
}

async function reloadCompanionConfig() {
  if (uiConfigLoading) {
    return;
  }

  uiConfigLoading = true;
  try {
    uiConfig.value = await loadUiConfig(true);
  } catch (error) {
    console.error("[ui-config] failed to reload companion", error);
  } finally {
    uiConfigLoading = false;
  }
}

function stopDialogGreeting() {
  const complete = dialogGreetingCompletion;
  dialogGreetingCompletion = undefined;
  complete?.();
  dialogGreetingAudio?.pause();
  dialogGreetingAudio = undefined;
}

async function playDialogGreeting() {
  let pending: Promise<void>;
  do {
    pending = companionLoading;
    await pending;
  } while (pending !== companionLoading);
  if (companionLoadFailed || !isDialogActive.value) return;
  const greetingUrl = uiConfig.value?.companion.greetingAudioUrl;
  if (!greetingUrl) {
    console.error("[companion-call] greeting audio URL unavailable");
    return;
  }

  const audio = new Audio(greetingUrl);
  dialogGreetingAudio = audio;

  try {
    await new Promise<void>((resolve, reject) => {
      let settled = false;

      const finish = () => {
        if (settled) return;
        settled = true;
        dialogGreetingCompletion = undefined;
        resolve();
      };

      dialogGreetingCompletion = finish;
      audio.onended = finish;
      audio.onerror = () => {
        if (settled) return;
        settled = true;
        dialogGreetingCompletion = undefined;
        reject(
          audio.error
          ?? new Error("Companion greeting audio playback failed"),
        );
      };

      void audio.play().catch((error) => {
        if (settled) return;
        settled = true;
        dialogGreetingCompletion = undefined;
        reject(error);
      });
    });
  } catch (error) {
    console.error("[companion-call] greeting audio playback failed", error);
  } finally {
    if (dialogGreetingAudio === audio) {
      audio.pause();
      dialogGreetingAudio = undefined;
    }
    dialogGreetingCompletion = undefined;
  }
}

function stopDialogTts() {
  dialogSpeech?.stop();
  stopExternalDialogTts();
}

function stopExternalDialogTts() {
  const complete = dialogTtsCompletion;
  dialogTtsCompletion = undefined;
  complete?.();
  dialogTtsAudio?.pause();
  dialogTtsAudio = undefined;
  if (dialogTtsUrl) URL.revokeObjectURL(dialogTtsUrl);
  dialogTtsUrl = undefined;
  isDialogSpeaking.value = false;
  if (dialogTtsPlaybackId) {
    void notifyTtsPlaybackEnded(dialogTtsPlaybackId).catch((error) =>
      console.error("[companion-call] failed to notify TTS playback end", error),
    );
    dialogTtsPlaybackId = undefined;
  }
}

async function speakDialogResponse(index: number) {
  const text = dialogMessages.value[index]?.content.trim() ?? "";
  if (!text) return;
  isDialogThinking.value = true;
  try {
    const tts = await synthesizeSpeech(text, new AbortController().signal, callAgentId);
    dialogTtsPlaybackId = tts.playbackId;
    const blob = await tts.response.blob();
    dialogTtsUrl = URL.createObjectURL(blob);
    const audio = new Audio(dialogTtsUrl);
    dialogTtsAudio = audio;
    isDialogThinking.value = false;
    isDialogSpeaking.value = true;
    await new Promise<void>((resolve, reject) => {
      dialogTtsCompletion = resolve;
      audio.onended = () => {
        dialogTtsCompletion = undefined;
        resolve();
      };
      audio.onerror = () => {
        dialogTtsCompletion = undefined;
        reject(audio.error);
      };
      void audio.play().catch(reject);
    });
  } catch (error) {
    console.error("[companion-call] TTS playback failed", error);
  } finally {
    stopExternalDialogTts();
    isDialogThinking.value = false;
  }
}

async function runCompanionDialogLoop() {
  while (isDialogActive.value) {
    const selection = chatCallSelection?.chatId === selectedChatId.value ? chatCallSelection : null;
    const speech = new DialogSpeech((waiting) => {
      if (dialogSpeech !== speech || !isDialogActive.value) return;
      isDialogSpeaking.value = !waiting;
      isDialogThinking.value = waiting;
    });
    dialogSpeech = speech;
    const result = await sendDialogAudio((text) => {
      if (dialogSpeech !== speech || !isDialogActive.value) return;
      if (!isDialogSpeaking.value) isDialogThinking.value = true;
      speech.add(text);
    }, selection?.modelKey, selection?.thinkMode);
    if (!result) speech.discardPending();
    let ownsDialog = false;
    try {
      await speech.finish();
    } catch (error) {
      console.error("[companion-call] TTS playback failed", error);
      if (dialogSpeech === speech && isDialogActive.value) {
        dialogError.value = "Sprachausgabe fehlgeschlagen.";
      }
    } finally {
      if (dialogSpeech === speech) {
        ownsDialog = true;
        dialogSpeech = undefined;
        isDialogSpeaking.value = false;
        isDialogThinking.value = false;
      }
    }
    if (!ownsDialog || !isDialogActive.value) return;
    if (!result) {
      if (dialogError.value) {
        await endCompanionDialog();
        return;
      }
      continue;
    }
    try {
      await completeAudioCallTurn();
    } catch (error) {
      console.error("[companion-call] failed to complete call turn", error);
    }
  }
}

watch([isDialogProcessing, isDialogResponding], ([processing, responding]) => {
  if (dialogSpeech && isDialogActive.value && !isDialogSpeaking.value && (processing || responding)) {
    isDialogThinking.value = true;
  }
});

async function startCompanionDialog(alreadyStarted = false, chatId?: number) {
  if (isDialogActive.value || isDialogConnecting.value) return;

  isDialogConnecting.value = true;
  try {
    if (!alreadyStarted) {
      const selection = chatCallSelection;
      if (selection && !selection.ready) throw new Error("Chat model selection is not ready.");
      callAgentId = selection?.agentId;
      const model = selection ? undefined : await getLlmStatus("default");
      chatId = selection?.chatId;
      if (chatId === undefined) newChat();
      await startAudioCall(chatId, selection ? selection.thinkMode : model!.think_mode, selection?.agentKey ?? "default", selection?.modelKey ?? "default");
    }

    const runtimeReady = requestRuntimeWarmUp();

    if (chatId !== undefined) {
      await refreshChats();
      await selectChat(chatId);
      if (selectedChatId.value !== chatId) {
        await endAudioCall();
        return;
      }
    }

    isDialogActive.value = true;
    isDialogConnecting.value = false;
    dialogError.value = undefined;

    if (await runtimeReady) {
      if (!isDialogActive.value) return;
      await playDialogGreeting();
    }

    if (!isDialogActive.value) return;
    void runCompanionDialogLoop();
  } catch (error) {
    console.error("[companion-call] failed to start", error);
  } finally {
    isDialogConnecting.value = false;
  }
}

async function syncExternalCompanionCall(signal: AbortSignal) {
  try {
    const status = await getAudioCallStatus(signal);

    if (
      isUnmounted
      || signal.aborted
      || backendStatus.value !== "ready"
    ) {
      return;
    }

    if (status.active && !isDialogActive.value) {
      await startCompanionDialog(true, status.chat_id ?? undefined);
      if (
        isUnmounted
        || signal.aborted
        || backendStatus.value !== "ready"
      ) {
        return;
      }
    }

    if (
      status.active
      && status.pending_speech
      && !isDialogSpeaking.value
      && !isDialogThinking.value
    ) {
      const text = await consumeAudioCallSpeech(signal);
      if (
        isUnmounted
        || signal.aborted
        || backendStatus.value !== "ready"
      ) {
        return;
      }
      if (text) {
        dialogMessages.value.push({ role: "assistant", content: text });
        await speakDialogResponse(dialogMessages.value.length - 1);
        await completeAudioCallTurn();
      }
    }
  } catch (error) {
    if (signal.aborted) {
      return;
    }
    console.error("[companion-call] failed to sync status", error);
  }
}

function requestExternalCompanionCallSync(): Promise<void> {
  if (
    isUnmounted
    || backendStatus.value !== "ready"
    || !uiConfig.value
  ) {
    return Promise.resolve();
  }

  audioStatusSyncPending = true;
  if (!audioStatusSyncPromise) {
    audioStatusSyncPromise = (async () => {
      while (
        audioStatusSyncPending
        && !isUnmounted
        && backendStatus.value === "ready"
        && uiConfig.value
      ) {
        audioStatusSyncPending = false;
        const controller = new AbortController();
        audioStatusAbortController = controller;
        await syncExternalCompanionCall(controller.signal);
      }
    })().finally(() => {
      audioStatusSyncPromise = undefined;
      audioStatusAbortController = undefined;
    });
  }

  return audioStatusSyncPromise;
}

function handleCompanionFocus() {
  void requestExternalCompanionCallSync();
}

function abortAudioStatusSync() {
  audioStatusSyncPending = false;
  audioStatusAbortController?.abort();
}

async function endCompanionDialog() {
  if (!isDialogActive.value) return;
  isDialogActive.value = false;
  abortDialogTurn();
  stopDialogGreeting();
  stopDialogTts();
  dialogSpeech = undefined;
  isDialogThinking.value = false;
  try {
    await endAudioCall();
  } catch (error) {
    console.error("[companion-call] failed to end", error);
  }
}

function handleDialogButton() {
  if (!isDialogActive.value) {
    void startCompanionDialog();
  } else if (isDialogSpeaking.value) {
    stopDialogTts();
  } else {
    void endCompanionDialog();
  }
}

watch([isDialogActive, isDialogSpeaking, isDialogThinking], () => {
  if (!isDialogActive.value) suppressCallAnimation = false;
  if (suppressCallAnimation) return;
  companionRuntimeState.value = {
    state: isDialogSpeaking.value ? "speaking" : isDialogActive.value ? (
      isDialogThinking.value ? "thinking" : "listening"
    ) : "standard",
    backendPending: isDialogThinking.value,
  };
});

async function applyCompanionInputShape() {
  const image = companionImage.value;
  const region = companionRegion.value;
  if (!image || !region) {
    return;
  }

  const bounds = activeSprite.value
    ? region.getBoundingClientRect()
    : image.getBoundingClientRect();
  if (bounds.width <= 0 || bounds.height <= 0) {
    return;
  }

  const scale = window.devicePixelRatio || 1;
  const renderedWidth = Math.max(1, Math.round(bounds.width * scale));
  const renderedHeight = Math.max(1, Math.round(bounds.height * scale));
  const offsetX = Math.round(bounds.left * scale);
  const offsetY = Math.round(bounds.top * scale);

  const canvas = document.createElement("canvas");
  canvas.width = renderedWidth;
  canvas.height = renderedHeight;

  const context = canvas.getContext("2d", {
    willReadFrequently: true,
  });
  if (!context) {
    return;
  }

  const sprite = activeSprite.value;
  if (sprite) {
    context.drawImage(
      image,
      sprite.x,
      sprite.y,
      sprite.width,
      sprite.height,
      0,
      0,
      renderedWidth,
      renderedHeight,
    );
  } else {
    context.drawImage(image, 0, 0, renderedWidth, renderedHeight);
  }
  const pixels = context.getImageData(
    0,
    0,
    renderedWidth,
    renderedHeight,
  ).data;

  const rectangles: InputRegionRect[] = [];
  let activeRuns = new Map<string, InputRegionRect>();

  for (let y = 0; y < renderedHeight; y += 1) {
    const nextRuns = new Map<string, InputRegionRect>();
    let x = 0;

    while (x < renderedWidth) {
      const alpha = pixels[(y * renderedWidth + x) * 4 + 3];

      if (alpha <= 16) {
        x += 1;
        continue;
      }

      const runStart = x;
      x += 1;

      while (
        x < renderedWidth &&
        pixels[(y * renderedWidth + x) * 4 + 3] > 16
      ) {
        x += 1;
      }

      const runWidth = x - runStart;
      const absoluteX = offsetX + runStart;
      const absoluteY = offsetY + y;
      const key = `${absoluteX}:${runWidth}`;
      const existing = activeRuns.get(key);

      if (
        existing &&
        existing.y + existing.height === absoluteY
      ) {
        existing.height += 1;
        nextRuns.set(key, existing);
      } else {
        const rectangle: InputRegionRect = {
          x: absoluteX,
          y: absoluteY,
          width: runWidth,
          height: 1,
        };
        rectangles.push(rectangle);
        nextRuns.set(key, rectangle);
      }
    }

    activeRuns = nextRuns;
  }

  const controls: Array<HTMLElement | null> = [
    permissionsButton.value,
    audioButton.value,
    exitButton.value,
  ];

  for (const control of controls) {
    if (!control) {
      continue;
    }

    const controlBounds = control.getBoundingClientRect();

    if (controlBounds.width > 0 && controlBounds.height > 0) {
      rectangles.push({
        x: Math.round(controlBounds.left * scale),
        y: Math.round(controlBounds.top * scale),
        width: Math.max(1, Math.round(controlBounds.width * scale)),
        height: Math.max(1, Math.round(controlBounds.height * scale)),
      });
    }
  }

  try {
    await setWindowInputRegions(rectangles);
    //console.info(`[input-shape] applied ${rectangles.length} input rectangles`,);
  } catch (error) {
    console.error("[input-shape] failed to apply X11 input shape", error);
  }
}

function handleCompanionPointerDown(event: PointerEvent) {
  if (event.button !== 0) {
    return;
  }

  companionPointerStart = {
    x: event.clientX,
    y: event.clientY,
  };
}

async function handleCompanionPointerMove(event: PointerEvent) {
  if (!companionPointerStart) {
    return;
  }

  const deltaX = event.clientX - companionPointerStart.x;
  const deltaY = event.clientY - companionPointerStart.y;

  if (Math.hypot(deltaX, deltaY) < COMPANION_DRAG_THRESHOLD_PX) {
    return;
  }

  companionPointerStart = undefined;

  try {
    await startCompanionWindowDrag();
  } catch (error) {
    console.error("[window-drag] failed to start window drag", error);
  }
}

function handleCompanionPointerUp() {
  companionPointerStart = undefined;
}

async function handleCompanionDoubleClick() {
  try {
    await showChatWindow();
  } catch (error) {
    console.error("[chat-window] failed to show chat window", error);
  }
}

async function refreshPendingPermissionCount() {
  if (!uiConfig.value) return;

  try {
    const [requests, confirmation] = await Promise.all([
      getPendingAuthorizationRequests(), getPendingWorkflowConfirmation(),
    ]);
    pendingPermissionCount.value = requests.length + (confirmation === null ? 0 : 1);
  } catch (error) {
    console.error("[permissions] failed to refresh pending requests", error);
  }
}

async function openPermissions() {
  try { await showConfirmationWindow(); } catch (error) { console.error("[confirmations] failed to show window", error); }
}

async function handleExit() {
  try {
    await exitAvalon();
  } catch (error) {
    console.error("[app] failed to exit Avalon", error);
  }
}

onMounted(async () => {
  unlistenChatCallSelection = await listenToChatCallSelection((selection) => { chatCallSelection = selection; });
  window.addEventListener("keydown", handleCompanionScaleKeydown);
  window.addEventListener("resize", handleCompanionWindowResize);
  window.addEventListener("focus", handleCompanionFocus);

  try {
    const unlisten = await listenToBrokerEvent(
      "authorization_requests_changed",
      () => { void refreshPendingPermissionCount(); },
    );
    if (isUnmounted) {
      unlisten();
      return;
    }
    unlistenAuthorizationRequests = unlisten;
  } catch (error) {
    console.error("[event-broker] failed to subscribe to authorization changes", error);
  }

  try {
    const unlisten = await listenToBrokerEvent(
      "workflow_confirmations_changed",
      () => { void refreshPendingPermissionCount(); },
    );
    if (isUnmounted) {
      unlisten();
      return;
    }
    unlistenWorkflowConfirmations = unlisten;
  } catch (error) {
    console.error("[event-broker] failed to subscribe to workflow confirmation changes", error);
  }

  try {
    const unlisten = await listenToBrokerEvent("audio_call_status_changed", () => {
      void requestExternalCompanionCallSync();
    });
    if (isUnmounted) {
      unlisten();
      return;
    }
    unlistenAudioCallStatus = unlisten;
  } catch (error) {
    console.error("[companion-call] failed to subscribe to call changes", error);
  }

  try {
    unlistenCompanionAgent = await listenToCompanionAgent((key) => {
      const request = ++companionRequest;
      if (isDialogActive.value) suppressCallAnimation = true;
      companionRuntimeState.value = { state: "standard", backendPending: false };
      animationFrame.value = 0;
      companionLoading = loadCompanionConfig(key).then((config) => {
        if (request === companionRequest) {
          companionLoadFailed = false;
          uiConfig.value = config;
          void updateCompanionTitle(key, request);
        }
      }).catch((error) => {
        if (request === companionRequest) companionLoadFailed = true;
        console.error("[companion] failed to load agent", error);
      });
    });
  } catch (error) {
    console.error("[companion] failed to subscribe to agent changes", error);
  }

  try {
    const unlisten = await listenToBrokerEvent("companion_changed", () => {
      void reloadCompanionConfig();
    });
    if (isUnmounted) {
      unlisten();
      return;
    }
    unlistenCompanionChanged = unlisten;
  } catch (error) {
    console.error("[companion] failed to subscribe to companion changes", error);
  }

  try {
    const unlistenLifecycle = await listenToBackendLifecycle({
      onStatus: (status) => {
        backendStatus.value = status;
      },
      onLog: addLog,
    });
    if (isUnmounted) {
      unlistenLifecycle();
      return;
    }
    unlisten = unlistenLifecycle;

    const snapshot = await getBackendSnapshot();
    backendStatus.value = snapshot.status;
    backendLogs.value = snapshot.logs;
  } catch (error) {
    console.error(
      "[backend-lifecycle] failed to initialize desktop lifecycle",
      error,
    );
    backendStatus.value = "failed";
    addLog(
      error instanceof Error
        ? `Failed to initialize desktop lifecycle: ${error.message}`
        : "Failed to initialize desktop lifecycle",
    );
  }

  try {
    const unlistenState = await listenToCompanionRuntimeState((state) => {
      if (!suppressCallAnimation) companionRuntimeState.value = state;
    });
    if (isUnmounted) {
      unlistenState();
      return;
    }
    unlistenCompanionState = unlistenState;
  } catch (error) {
    console.error("[companion-state] failed to subscribe", error);
  }
});

watch(
  backendStatus,
  async (status) => {
    if (status !== "ready") {
      eventBroker.stop();
      abortAudioStatusSync();
      return;
    }

    eventBroker.start();

    if (!uiConfig.value) {
      await initializeUiConfig();
    }

    if (!uiConfig.value || backendStatus.value !== "ready") {
      return;
    }

    await refreshPendingPermissionCount();
    await requestExternalCompanionCallSync();

    if (companionLoaded) {
      requestCompanionSync();
    }
  },
  { immediate: true },
);


onBeforeUnmount(() => {
  unlistenChatCallSelection?.();
  window.removeEventListener("keydown", handleCompanionScaleKeydown);
  window.removeEventListener("resize", handleCompanionWindowResize);
  window.removeEventListener("focus", handleCompanionFocus);
  isUnmounted = true;
  abortAudioStatusSync();
  if (isDialogActive.value) void endCompanionDialog();
  unlisten?.();
  unlistenCompanionState?.();
  unlistenAudioCallStatus?.();
  unlistenCompanionChanged?.();
  unlistenCompanionAgent?.();
  unlistenAuthorizationRequests?.();
  unlistenWorkflowConfirmations?.();
  eventBroker.stop();
  if (animationTimer !== undefined) window.clearInterval(animationTimer);
});

</script>

<template>
  <main class="companion-shell">
    <section
      v-if="backendStatus !== 'ready'"
      class="startup-panel"
      data-testid="startup-panel"
    >
      <header class="startup-header">
        <span>AVALON // LOCAL COMPANION</span>
        <span data-testid="backend-status">{{ backendStatus }}</span>
      </header>

      <div class="startup-log" data-testid="startup-log">
        <p v-for="(line, index) in backendLogs" :key="index">
          <span class="prompt">&gt;</span> {{ line }}
        </p>
        <p v-if="backendLogs.length === 0">
          <span class="prompt">&gt;</span> Initializing Avalon …
        </p>
      </div>
    </section>

    <div
      v-if="uiConfig"
      ref="companionStage"
      class="companion-stage"
      data-testid="companion-stage"
    >
      <div
        v-if="companionRuntimeState.backendPending"
        class="companion-balloon"
        data-testid="companion-pending-balloon"
      >
        <span class="companion-spinner" aria-hidden="true" />
        <span>Denke nach …</span>
      </div>

      <div
        ref="companionRegion"
        class="companion-region"
        :style="companionRegionStyle"
        data-testid="companion-region"

        @pointerdown="handleCompanionPointerDown"
        @pointermove="handleCompanionPointerMove"
        @pointerup="handleCompanionPointerUp"
        @pointercancel="handleCompanionPointerUp"
        @dblclick="handleCompanionDoubleClick"
      >
        <img
          ref="companionImage"
          class="companion"
          :src="companionUrl"
          :alt="uiConfig.name"
          :style="companionImageStyle"
          :data-companion-state="companionRuntimeState.state"
          :data-companion-frame="animationFrame"
          crossorigin="anonymous"
          data-testid="companion"
          @load="initializeCompanion"
        />
      </div>

      <div
        class="audio-control"
        :style="{ width: `${24 * companionScalePercent / 100}rem` }"
      >
        <div class="companion-control-buttons">
          <button ref="permissionsButton" class="audio-button permission-button" type="button" data-testid="permissions-button" aria-label="Manage" title="Manage" @click="openPermissions">
            <svg class="audio-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2l8 3v6c0 5-3.4 9.4-8 11-4.6-1.6-8-6-8-11V5l8-3z"/><path d="M8 12h8M10 9v6M14 9v6"/></svg>
            <span v-if="pendingPermissionCount > 0" class="permission-badge">!</span>
          </button>
          <button
            ref="audioButton"
            class="audio-button"
            :class="{ 'audio-button--recording': isDialogActive, 'audio-button--connecting': isDialogConnecting }"
            type="button"
            data-testid="companion-call"
            :aria-label="isDialogConnecting ? 'Verbindung wird aufgebaut' : !isDialogActive ? 'Call Agent' : isDialogSpeaking ? 'Sprachausgabe stoppen' : 'Dialog beenden'"
            :title="isDialogConnecting ? 'Verbindung wird aufgebaut' : !isDialogActive ? 'Call Agent' : isDialogSpeaking ? 'Sprachausgabe stoppen' : 'Dialog beenden'"
            @click="handleDialogButton"
          >
            <svg
              class="audio-icon"
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <g v-if="isDialogActive && isDialogSpeaking" data-testid="speaking-icon">
                <path d="M4 9a3 3 0 0 0 0 6h1a7 7 0 0 0 14 0h1a3 3 0 0 0 0-6h-1a7 7 0 0 0-14 0H4zm4 1a1 1 0 1 1 2 0 1 1 0 0 1-2 0zm6 0a1 1 0 1 1 2 0 1 1 0 0 1-2 0z" fill-rule="evenodd" />
                <path d="M6 15c1-1 2-1 3-.5l3 1 3-1c1-.5 2-.5 3 .5l-1 3-5-1-5 1z" stroke="#cd3741" stroke-width=".7" />
              </g>
              <rect v-else-if="isDialogActive" x="7" y="7" width="10" height="10" />
              <path v-else d="M7.4 3.5l2.2 4.1-1.7 1.7a15 15 0 0 0 6.8 6.8l1.7-1.7 4.1 2.2c.5.3.7.8.5 1.3l-.9 2.8c-.2.5-.7.8-1.2.8C9.8 21.5 2.5 14.2 2.5 5.1c0-.5.3-1 .8-1.2l2.8-.9c.5-.2 1 .1 1.3.5z" />
            </svg>
          </button>

          <button
            ref="exitButton"
            class="audio-button"
            type="button"
            aria-label="Exit"
            title="Exit"
            data-testid="exit-button"
            @click="handleExit"
          >
            <svg
              class="audio-icon"
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <path
                d="M10 5H5v14h5M14 8l4 4-4 4M8 12h10"
              />
            </svg>
          </button>
        </div>

      </div>

    </div>

    <span
      v-if="backendStatus === 'ready'"
      class="backend-ready-marker"
      data-testid="backend-status"
    >
      Backend ready
    </span>
  </main>
</template>
