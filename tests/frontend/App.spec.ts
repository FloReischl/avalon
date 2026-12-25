import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const {
  exitAvalonMock,
  getBackendSnapshotMock,
  listenToBackendLifecycleMock,
  showChatWindowMock,
  startDraggingMock,
  resizeCompanionWindowMock,
  setWindowInputRegionsMock,
  loadUiConfigMock,
  loadCompanionConfigMock,
  setCompanionWindowTitleMock,
  listenToCompanionRuntimeStateMock,
  listenToCompanionAgentMock,
  listenToChatCallSelectionMock,
  setLlmMock,
  getAudioCallStatusMock,
  startAudioCallMock,
  endAudioCallMock,
  getPendingAuthorizationRequestsMock,
  getPendingWorkflowConfirmationMock,
  requestRuntimeWarmUpMock,
  startEventBrokerMock,
  stopEventBrokerMock,
  listenToBrokerEventMock,
  streamAudioAddMock,
  streamAudioFinishMock,
  streamAudioStopMock,
} = vi.hoisted(() => ({



  exitAvalonMock: vi.fn(),
  getBackendSnapshotMock: vi.fn(),
  listenToBackendLifecycleMock: vi.fn(),
  showChatWindowMock: vi.fn(),
  startDraggingMock: vi.fn(),
  resizeCompanionWindowMock: vi.fn(),
  setWindowInputRegionsMock: vi.fn(),
  loadUiConfigMock: vi.fn(),
  loadCompanionConfigMock: vi.fn(),
  setCompanionWindowTitleMock: vi.fn(),
  listenToCompanionRuntimeStateMock: vi.fn(),
  listenToCompanionAgentMock: vi.fn(async () => () => {}),
  listenToChatCallSelectionMock: vi.fn(async (_handler: (selection: any) => void) => () => {}),
  setLlmMock: vi.fn(async () => ({ think_mode: null })),
  getAudioCallStatusMock: vi.fn(),
  startAudioCallMock: vi.fn(),
  endAudioCallMock: vi.fn(),
  getPendingAuthorizationRequestsMock: vi.fn(),
  getPendingWorkflowConfirmationMock: vi.fn(),
  requestRuntimeWarmUpMock: vi.fn(),
  startEventBrokerMock: vi.fn(),
  stopEventBrokerMock: vi.fn(),
  listenToBrokerEventMock: vi.fn(),
  streamAudioAddMock: vi.fn(),
  streamAudioFinishMock: vi.fn(),
  streamAudioStopMock: vi.fn(),
}));

vi.mock("../../frontend/src/services/streamingAudio", () => ({
  StreamingAudio: class {
    constructor(private onWaiting: (waiting: boolean) => void) {}
    async add(chunk: Uint8Array) { await streamAudioAddMock(chunk); this.onWaiting(false); }
    finish = streamAudioFinishMock;
    stop = streamAudioStopMock;
  },
}));

vi.mock("../../frontend/src/services/eventBroker", () => ({
  eventBroker: {
    start: startEventBrokerMock,
    stop: stopEventBrokerMock,
  },
  listenToBrokerEvent: listenToBrokerEventMock,
}));

vi.mock("../../frontend/src/services/windowTitle", () => ({
  setCompanionWindowTitle: setCompanionWindowTitleMock,
}));

vi.mock("../../frontend/src/services/agents", () => ({
  loadAgents: vi.fn(async () => [
    { key: "default", name: "Frieda" },
    { key: "other", name: "Other" },
  ]),
}));

vi.mock("../../frontend/src/services/companionState", () => ({
  listenToCompanionRuntimeState: listenToCompanionRuntimeStateMock,
  listenToCompanionAgent: listenToCompanionAgentMock,
  listenToChatCallSelection: listenToChatCallSelectionMock,
}));

vi.mock("../../frontend/src/services/backend", async (importOriginal) => {
  const original = await importOriginal<
    typeof import("../../frontend/src/services/backend")
  >();

  return {
    ...original,
    getAudioCallStatus: getAudioCallStatusMock,
    getLlmStatus: setLlmMock,
    startAudioCall: startAudioCallMock,
    setLlm: setLlmMock,
    endAudioCall: endAudioCallMock,
    getPendingAuthorizationRequests: getPendingAuthorizationRequestsMock,
    getPendingWorkflowConfirmation: getPendingWorkflowConfirmationMock,
  };
});

vi.mock("../../frontend/src/services/runtimeWarmup", () => ({
  requestRuntimeWarmUp: requestRuntimeWarmUpMock,
}));

vi.mock("../../frontend/src/services/backendLifecycle", () => ({


  getBackendSnapshot: getBackendSnapshotMock,
  listenToBackendLifecycle: listenToBackendLifecycleMock,
}));

vi.mock("../../frontend/src/services/chatWindow", () => ({
  showChatWindow: showChatWindowMock,
}));

vi.mock("../../frontend/src/services/appLifecycle", () => ({
  exitAvalon: exitAvalonMock,
}));

vi.mock("../../frontend/src/services/windowDrag", () => ({
  startCompanionWindowDrag: startDraggingMock,
}));

vi.mock("../../frontend/src/services/inputShape", () => ({
  resizeCompanionWindow: resizeCompanionWindowMock,
  setWindowInputRegions: setWindowInputRegionsMock,
}));

vi.mock("../../frontend/src/uiConfig", () => ({
  loadUiConfig: loadUiConfigMock,
  loadCompanionConfig: loadCompanionConfigMock,
}));

import App from "../../frontend/src/App.vue";
import { setAgentBearerToken } from "../../frontend/src/services/backend";


describe("App", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    fetchMock.mockReset();
    streamAudioAddMock.mockReset().mockResolvedValue(undefined);
    streamAudioFinishMock.mockReset().mockResolvedValue(undefined);
    streamAudioStopMock.mockReset();
    fetchMock.mockResolvedValue(
      new Response(null, { status: 200 }),
    );
    exitAvalonMock.mockReset();
    getBackendSnapshotMock.mockReset();
    exitAvalonMock.mockResolvedValue(undefined);
    showChatWindowMock.mockReset();
    startDraggingMock.mockReset();
    resizeCompanionWindowMock.mockReset();
    setWindowInputRegionsMock.mockReset();
    loadUiConfigMock.mockReset();
    setCompanionWindowTitleMock.mockReset();
    listenToCompanionRuntimeStateMock.mockReset();
    getAudioCallStatusMock.mockReset();
    startAudioCallMock.mockReset();
    listenToChatCallSelectionMock.mockReset().mockResolvedValue(() => {});
    setLlmMock.mockReset().mockResolvedValue({ think_mode: null });
    endAudioCallMock.mockReset();
    getPendingAuthorizationRequestsMock.mockReset();
    getPendingAuthorizationRequestsMock.mockResolvedValue([]);
    getPendingWorkflowConfirmationMock.mockReset();
    getPendingWorkflowConfirmationMock.mockResolvedValue(null);
    requestRuntimeWarmUpMock.mockReset();
    startEventBrokerMock.mockReset();
    stopEventBrokerMock.mockReset();
    listenToBrokerEventMock.mockReset();
    listenToBrokerEventMock.mockResolvedValue(() => {});
    exitAvalonMock.mockResolvedValue(undefined);
    setCompanionWindowTitleMock.mockResolvedValue(undefined);
    listenToCompanionRuntimeStateMock.mockResolvedValue(() => {});
    getAudioCallStatusMock.mockResolvedValue({
      active: false,
      chat_id: null,
      turn_active: false,
      pending_speech: null,
    });
    startAudioCallMock.mockResolvedValue({
      active: true,
      chat_id: null,
      turn_active: false,
      pending_speech: null,
    });
    endAudioCallMock.mockResolvedValue({
      active: false,
      chat_id: null,
      turn_active: false,
      pending_speech: null,
    });
    requestRuntimeWarmUpMock.mockResolvedValue(true);

    listenToBackendLifecycleMock.mockResolvedValue(() => {});

    showChatWindowMock.mockResolvedValue(undefined);
    startDraggingMock.mockResolvedValue(undefined);
    resizeCompanionWindowMock.mockResolvedValue(undefined);
    setWindowInputRegionsMock.mockResolvedValue(undefined);
    loadUiConfigMock.mockResolvedValue({
      name: "Frieda",
      companion: {
        greetingAudioUrl:
          "http://192.168.178.60:8095/api/v1/assets/companion/greeting",
        standard: {
          key: "standard",
          url: "http://192.168.178.60:8095/api/v1/assets/companion/images/standard",
        },
        animations: [],
      },
    });
  });


  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("shows the startup snapshot while checking the backend", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "waiting-for-health",
      logs: ["Waiting for backend health endpoint"],
    });

    const wrapper = mount(App);
    await flushPromises();

    expect(wrapper.get('[data-testid="backend-status"]').text()).toBe(
      "waiting-for-health",
    );
    expect(wrapper.get('[data-testid="startup-log"]').text()).toContain(
      "Waiting for backend health endpoint",
    );
  });

  it("shows the failure when the backend is unavailable", async () => {
    const message = "Backend at 192.168.178.60:8095 is unavailable. Start the backend before starting Avalon.";
    getBackendSnapshotMock.mockResolvedValue({ status: "failed", logs: [message] });

    const wrapper = mount(App);
    await flushPromises();

    expect(wrapper.get('[data-testid="backend-status"]').text()).toBe("failed");
    expect(wrapper.get('[data-testid="startup-log"]').text()).toContain(message);
    expect(loadUiConfigMock).not.toHaveBeenCalled();
  });

  it("shows the companion view when the snapshot is already ready", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    const wrapper = mount(App);
    await flushPromises();

    expect(wrapper.get('[data-testid="backend-status"]').text()).toBe(
      "Backend ready",
    );
    expect(wrapper.find('[data-testid="startup-log"]').exists()).toBe(false);
    expect(wrapper.get('[data-testid="companion"]').attributes("alt")).toBe(
      "Frieda",
    );
    expect(wrapper.find('[data-testid="active-panel"]').exists()).toBe(false);
  });

  it("waits for backend readiness before loading UI config", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "waiting-for-health",
      logs: ["Waiting for backend health endpoint"],
    });

    const wrapper = mount(App);
    await flushPromises();

    expect(loadUiConfigMock).not.toHaveBeenCalled();
    expect(wrapper.find('[data-testid="companion"]').exists()).toBe(false);
    expect(wrapper.get('[data-testid="startup-panel"]').exists()).toBe(true);
  });

  it("uses broker notifications for the pending count without opening consumer streams", async () => {
    const brokerHandlers = new Map<string, () => void>();
    listenToBrokerEventMock.mockImplementation(async (event, handler) => {
      brokerHandlers.set(event, handler);
      return () => {};
    });
    let onBackendStatus: ((status: string) => void) | undefined;
    listenToBackendLifecycleMock.mockImplementation(async (handlers) => {
      onBackendStatus = handlers.onStatus;
      return () => {};
    });
    getBackendSnapshotMock.mockResolvedValue({
      status: "waiting-for-health",
      logs: ["Waiting for backend health endpoint"],
    });

    const wrapper = mount(App);
    await flushPromises();

    expect(stopEventBrokerMock).toHaveBeenCalled();
    const stopsBeforeReadiness = stopEventBrokerMock.mock.calls.length;

    onBackendStatus?.("ready");
    await flushPromises();

    expect(listenToBrokerEventMock).toHaveBeenCalledWith(
      "authorization_requests_changed",
      expect.any(Function),
    );
    expect(listenToBrokerEventMock).toHaveBeenCalledWith(
      "workflow_confirmations_changed",
      expect.any(Function),
    );
    expect(listenToBrokerEventMock).toHaveBeenCalledWith(
      "companion_changed",
      expect.any(Function),
    );
    expect(startEventBrokerMock).toHaveBeenCalledTimes(1);
    const startsAfterFirstReadiness = startEventBrokerMock.mock.calls.length;

    const pendingLoadsBeforeNotification = getPendingAuthorizationRequestsMock.mock.calls.length;
    brokerHandlers.get("authorization_requests_changed")?.();
    await flushPromises();
    expect(getPendingAuthorizationRequestsMock).toHaveBeenCalledTimes(
      pendingLoadsBeforeNotification + 1,
    );

    onBackendStatus?.("ready");
    await flushPromises();
    expect(startEventBrokerMock).toHaveBeenCalledTimes(startsAfterFirstReadiness);

    onBackendStatus?.("waiting-for-health");
    await flushPromises();
    expect(stopEventBrokerMock).toHaveBeenCalledTimes(stopsBeforeReadiness + 1);

    onBackendStatus?.("ready");
    await flushPromises();
    expect(startEventBrokerMock).toHaveBeenCalledTimes(startsAfterFirstReadiness + 1);

    wrapper.unmount();
    expect(stopEventBrokerMock).toHaveBeenCalledTimes(stopsBeforeReadiness + 2);
  });


  it("loads UI config when the backend is ready", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    const wrapper = mount(App);
    await flushPromises();

    expect(loadUiConfigMock).toHaveBeenCalledTimes(1);
    expect(wrapper.get('[data-testid="companion"]').attributes("src")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/companion/images/standard",
    );
    expect(wrapper.get('[data-testid="companion"]').attributes("alt")).toBe(
      "Frieda",
    );
    expect(setCompanionWindowTitleMock).toHaveBeenCalledWith("Avalon: Frieda");

  });

  it("switches the companion image when the active agent changes", async () => {
    let changeAgent: ((key: string) => void) | undefined;
    listenToCompanionAgentMock.mockImplementation(async (handler) => {
      changeAgent = handler;
      return () => {};
    });
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });
    loadCompanionConfigMock.mockResolvedValue({
      name: "Other", companion: { greetingAudioUrl: "greeting.wav", standard: { key: "standard", url: "other.png" }, animations: [] },
    });
    const wrapper = mount(App);
    await flushPromises();
    changeAgent?.("other");
    await flushPromises();
    expect(loadCompanionConfigMock).toHaveBeenCalledWith("other");
    expect(setCompanionWindowTitleMock).toHaveBeenLastCalledWith("Avalon: Other");
    expect(wrapper.get('[data-testid="companion"]').attributes("src")).toBe("other.png");
    expect(wrapper.get('[data-testid="companion"]').element.style.height).toBe("36rem");
    expect(wrapper.get('[data-testid="companion"]').element.style.width).toBe("auto");
  });

  it("waits for the selected companion before playing a new call greeting", async () => {
    let changeAgent: ((key: string) => void) | undefined;
    let finishLoad: ((config: unknown) => void) | undefined;
    listenToCompanionAgentMock.mockImplementation(async (handler) => {
      changeAgent = handler;
      return () => {};
    });
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });
    loadCompanionConfigMock.mockReturnValue(new Promise((resolve) => { finishLoad = resolve; }));
    const audioMock = vi.fn().mockImplementation(() => ({ play: vi.fn().mockResolvedValue(undefined), pause: vi.fn(), onended: null, onerror: null }));
    const originalAudio = globalThis.Audio;
    globalThis.Audio = audioMock as unknown as typeof Audio;
    const wrapper = mount(App);
    try {
      await flushPromises();
      changeAgent?.("other");
      await wrapper.get('[data-testid="companion-call"]').trigger("click");
      await flushPromises();
      expect(audioMock).not.toHaveBeenCalled();
      finishLoad?.({ name: "Other", companion: { greetingAudioUrl: "other.wav", standard: { key: "standard", url: "other.png" }, animations: [] } });
      await flushPromises();
      expect(audioMock).toHaveBeenCalledWith("other.wav");
    } finally {
      wrapper.unmount();
      globalThis.Audio = originalAudio;
    }
  });

  it("stops the old animation when changing companion during a call", async () => {
    let changeAgent: ((key: string) => void) | undefined;
    let updateState: ((state: { state: string; backendPending: boolean }) => void) | undefined;
    listenToCompanionAgentMock.mockImplementation(async (handler) => { changeAgent = handler; return () => {}; });
    listenToCompanionRuntimeStateMock.mockImplementation(async (handler) => { updateState = handler; return () => {}; });
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });
    requestRuntimeWarmUpMock.mockReturnValue(new Promise(() => {}));
    loadCompanionConfigMock.mockResolvedValue({ name: "Other", companion: { greetingAudioUrl: "other.wav", standard: { key: "standard", url: "other.png" }, animations: [] } });
    const wrapper = mount(App);
    await flushPromises();
    await wrapper.get('[data-testid="companion-call"]').trigger("click");
    await flushPromises();
    changeAgent?.("other");
    await flushPromises();
    updateState?.({ state: "speaking", backendPending: false });
    await flushPromises();
    expect(wrapper.get('[data-testid="companion"]').attributes("data-companion-state")).toBe("standard");
    expect(wrapper.get('[data-testid="companion"]').attributes("src")).toBe("other.png");
    expect(endAudioCallMock).not.toHaveBeenCalled();
    wrapper.unmount();
  });

  it("reloads the companion configuration after an companion broker notification", async () => {
    let onCompanionChanged: (() => void) | undefined;
    listenToBrokerEventMock.mockImplementation(async (event, handler) => {
      if (event === "companion_changed") onCompanionChanged = handler;
      return () => {};
    });
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: ["Backend ready"] });
    loadUiConfigMock
      .mockResolvedValueOnce({
        name: "Frieda",
        companion: { greetingAudioUrl: "greeting.wav", standard: { key: "standard", url: "first.png" }, animations: [] },
      })
      .mockResolvedValueOnce({
        name: "Josie",
        companion: { greetingAudioUrl: "greeting.wav", standard: { key: "standard", url: "second.png" }, animations: [] },
      });

    const wrapper = mount(App);
    await flushPromises();
    onCompanionChanged?.();
    await flushPromises();

    expect(loadUiConfigMock).toHaveBeenLastCalledWith(true);
    expect(wrapper.get('[data-testid="companion"]').attributes("src")).toBe("second.png");
  });

  it("waits for UI config before making authenticated startup requests", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    let resolveUiConfig: ((config: {
      name: string;
      companion: {
        greetingAudioUrl: string;
        standard: { key: "standard"; url: string };
        animations: never[];
      };
    }) => void) | undefined;

    loadUiConfigMock.mockReturnValue(
      new Promise((resolve) => {
        resolveUiConfig = resolve;
      }),
    );

    mount(App);
    await flushPromises();

    expect(loadUiConfigMock).toHaveBeenCalledTimes(1);
    expect(getPendingAuthorizationRequestsMock).not.toHaveBeenCalled();
    expect(getAudioCallStatusMock).not.toHaveBeenCalled();

    resolveUiConfig?.({
      name: "Frieda",
      companion: {
        greetingAudioUrl: "greeting.wav",
        standard: { key: "standard", url: "standard.png" },
        animations: [],
      },
    });
    await flushPromises();

    expect(getPendingAuthorizationRequestsMock).toHaveBeenCalled();
    expect(getAudioCallStatusMock).toHaveBeenCalled();
  });

  it("renders the received runtime state and independent pending balloon", async () => {
    vi.useFakeTimers();
    let onRuntimeState:
      | ((state: { state: string; backendPending: boolean }) => void)
      | undefined;
    listenToCompanionRuntimeStateMock.mockImplementation(
      async (handler) => {
        onRuntimeState = handler;
        return () => {};
      },
    );
    loadUiConfigMock.mockResolvedValue({
      name: "Frieda",
      companion: {
        standard: { key: "standard", url: "standard.png" },
        animations: [
          {
            key: "listening",
            category: "state",
            spriteSetUrl: "listening.png",
            sprites: [
              { x: 10, y: 0, width: 200, height: 500 },
              { x: 220, y: 0, width: 200, height: 500 },
            ],
          },
        ],
      },
    });
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });

    const wrapper = mount(App);
    await flushPromises();

    onRuntimeState?.({ state: "listening", backendPending: true });
    await flushPromises();

    expect(wrapper.get('[data-testid="companion-pending-balloon"]').text())
      .toContain("Denke nach");
    expect(wrapper.get('[data-testid="companion"]').attributes("data-companion-state"))
      .toBe("listening");
    expect(wrapper.get('[data-testid="companion"]').attributes("src"))
      .toBe("listening.png");
    expect(wrapper.get('[data-testid="companion"]').attributes("data-companion-frame"))
      .toBe("0");
    expect(wrapper.get('[data-testid="companion"]').element.style.width)
      .toBe("auto");

    await vi.advanceTimersByTimeAsync(1000);
    expect(wrapper.get('[data-testid="companion"]').attributes("data-companion-frame"))
      .toBe("1");
  });

  it("syncs audio call state on events without idle polling", async () => {
    vi.useFakeTimers();

    let onAudioCallStatusChanged: (() => void) | undefined;
    listenToBrokerEventMock.mockImplementation(async (event, handler) => {
      if (event === "audio_call_status_changed") onAudioCallStatusChanged = handler;
      return () => {};
    });
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    mount(App);
    await flushPromises();

    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(2000);
    await flushPromises();

    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(1);

    onAudioCallStatusChanged?.();
    await flushPromises();

    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(2);
  });

  it("serializes concurrent audio-status triggers and performs a trailing sync", async () => {
    let onAudioCallStatusChanged: (() => void) | undefined;
    let resolveFirst: (() => void) | undefined;
    let resolveSecond: (() => void) | undefined;
    const inactiveStatus = {
      active: false,
      chat_id: null,
      turn_active: false,
      pending_speech: null,
    };

    listenToBrokerEventMock.mockImplementation(async (event, handler) => {
      if (event === "audio_call_status_changed") onAudioCallStatusChanged = handler;
      return () => {};
    });
    getAudioCallStatusMock
      .mockImplementationOnce(() => new Promise((resolve) => {
        resolveFirst = () => resolve(inactiveStatus);
      }))
      .mockImplementationOnce(() => new Promise((resolve) => {
        resolveSecond = () => resolve(inactiveStatus);
      }));
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });

    mount(App);
    await flushPromises();
    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(1);

    onAudioCallStatusChanged?.();
    onAudioCallStatusChanged?.();
    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(1);

    resolveFirst?.();
    await flushPromises();
    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(2);

    resolveSecond?.();
    await flushPromises();
    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(2);
  });

  it("aborts a status request on readiness loss and syncs freshly after recovery", async () => {
    let onBackendStatus: ((status: string) => void) | undefined;
    let firstSignal: AbortSignal | undefined;
    let resolveFirst: ((status: {
      active: boolean;
      chat_id: null;
      turn_active: boolean;
      pending_speech: null;
    }) => void) | undefined;
    const inactiveStatus = {
      active: false,
      chat_id: null,
      turn_active: false,
      pending_speech: null,
    };

    listenToBackendLifecycleMock.mockImplementation(async (handlers) => {
      onBackendStatus = handlers.onStatus;
      return () => {};
    });
    getAudioCallStatusMock
      .mockImplementationOnce((signal: AbortSignal) => {
        firstSignal = signal;
        return new Promise((resolve) => {
          resolveFirst = resolve;
        });
      })
      .mockResolvedValueOnce(inactiveStatus);
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });

    mount(App);
    await flushPromises();
    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(1);

    onBackendStatus?.("waiting-for-health");
    await flushPromises();
    expect(firstSignal?.aborted).toBe(true);

    onBackendStatus?.("ready");
    await flushPromises();
    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(1);

    resolveFirst?.(inactiveStatus);
    await flushPromises();
    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(2);
  });

  it("aborts a running audio-status request when unmounted", async () => {
    let statusSignal: AbortSignal | undefined;
    let resolveStatus: ((status: {
      active: boolean;
      chat_id: null;
      turn_active: boolean;
      pending_speech: null;
    }) => void) | undefined;
    getAudioCallStatusMock.mockImplementation((signal: AbortSignal) => {
      statusSignal = signal;
      return new Promise((resolve) => {
        resolveStatus = resolve;
      });
    });
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });

    const wrapper = mount(App);
    await flushPromises();
    wrapper.unmount();

    expect(statusSignal?.aborted).toBe(true);

    resolveStatus?.({
      active: true,
      chat_id: null,
      turn_active: false,
      pending_speech: null,
    });
    await flushPromises();

    expect(requestRuntimeWarmUpMock).not.toHaveBeenCalled();
  });

  it("keeps real audio-status failures visible", async () => {
    const error = new TypeError("Load failed");
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});
    getAudioCallStatusMock.mockRejectedValue(error);
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });

    mount(App);
    await flushPromises();

    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[companion-call] failed to sync status",
      error,
    );
  });

  it("shows a hard startup failure when UI config loading fails", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });
    loadUiConfigMock.mockRejectedValue(
      new Error("UI config request failed with HTTP 500"),
    );

    const wrapper = mount(App);
    await flushPromises();

    expect(wrapper.get('[data-testid="backend-status"]').text()).toBe(
      "failed",
    );
    expect(wrapper.get('[data-testid="startup-log"]').text()).toContain(
      "Failed to load UI config: UI config request failed with HTTP 500",
    );
    expect(wrapper.find('[data-testid="companion"]').exists()).toBe(false);
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[ui-config] failed to load UI config",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });

  it("opens the chat window when Companion is double-clicked", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    const wrapper = mount(App);
    await flushPromises();

    const companionRegion = wrapper.get('[data-testid="companion-region"]');

    await companionRegion.trigger("pointerdown", {
      button: 0,
      clientX: 100,
      clientY: 100,
    });
    await companionRegion.trigger("pointerup");
    await companionRegion.trigger("pointerdown", {
      button: 0,
      clientX: 100,
      clientY: 100,
    });
    await companionRegion.trigger("pointerup");
    await companionRegion.trigger("dblclick");

    expect(startDraggingMock).not.toHaveBeenCalled();
    expect(showChatWindowMock).toHaveBeenCalledTimes(1);
  });

  it("keeps double-click working after Companion has been dragged", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    const wrapper = mount(App);
    await flushPromises();

    const companionRegion = wrapper.get('[data-testid="companion-region"]');

    companionRegion.element.dispatchEvent(
      new MouseEvent("pointerdown", {
        bubbles: true,
        button: 0,
        clientX: 100,
        clientY: 100,
      }),
    );
    companionRegion.element.dispatchEvent(
      new MouseEvent("pointermove", {
        bubbles: true,
        buttons: 1,
        clientX: 120,
        clientY: 100,
      }),
    );
    await flushPromises();

    expect(startDraggingMock).toHaveBeenCalledTimes(1);

    await companionRegion.trigger("pointerdown", {
      button: 0,
      clientX: 100,
      clientY: 100,
    });
    await companionRegion.trigger("pointerup");
    await companionRegion.trigger("pointerdown", {
      button: 0,
      clientX: 100,
      clientY: 100,
    });
    await companionRegion.trigger("pointerup");
    await companionRegion.trigger("dblclick");

    expect(showChatWindowMock).toHaveBeenCalledTimes(1);
  });

  it("rebuilds the Companion input shape immediately when the WebView already has the target size", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    const getContextSpy = vi
      .spyOn(HTMLCanvasElement.prototype, "getContext")
      .mockReturnValue({
        drawImage: vi.fn(),
        getImageData: vi.fn(() => ({
          data: new Uint8ClampedArray(16).fill(255),
        })),
      } as unknown as CanvasRenderingContext2D);

    const originalInnerWidth = window.innerWidth;
    const originalInnerHeight = window.innerHeight;

    Object.defineProperty(window, "innerWidth", {
      configurable: true,
      value: 320,
    });
    Object.defineProperty(window, "innerHeight", {
      configurable: true,
      value: 116,
    });

    const wrapper = mount(App);

    try {
      await flushPromises();

      wrapper.get('[data-testid="companion-stage"]').element.getBoundingClientRect =
        vi.fn(() => ({
          x: 0,
          y: 0,
          top: 0,
          right: 10,
          bottom: 20,
          left: 0,
          width: 10,
          height: 20,
          toJSON: () => ({}),
        }));

      const companion = wrapper.get('[data-testid="companion"]');
      companion.element.getBoundingClientRect = vi.fn(() => ({
        x: 10,
        y: 20,
        top: 20,
        right: 12,
        bottom: 22,
        left: 10,
        width: 2,
        height: 2,
        toJSON: () => ({}),
      }));

      await companion.trigger("load");
      await flushPromises();

      expect(resizeCompanionWindowMock).not.toHaveBeenCalled();
      expect(setWindowInputRegionsMock).toHaveBeenCalledTimes(1);

      const latestRectangles =
        setWindowInputRegionsMock.mock.calls.at(-1)?.[0];

      expect(latestRectangles?.[0]).toMatchObject({
        x: 10,
        y: 20,
        width: 2,
        height: 2,
      });
    } finally {
      wrapper.unmount();
      getContextSpy.mockRestore();

      Object.defineProperty(window, "innerWidth", {
        configurable: true,
        value: originalInnerWidth,
      });
      Object.defineProperty(window, "innerHeight", {
        configurable: true,
        value: originalInnerHeight,
      });
    }
  });

  it("waits for the WebView resize event before rebuilding the Companion input shape", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    const getContextSpy = vi
      .spyOn(HTMLCanvasElement.prototype, "getContext")
      .mockReturnValue({
        drawImage: vi.fn(),
        getImageData: vi.fn(() => ({
          data: new Uint8ClampedArray(16).fill(255),
        })),
      } as unknown as CanvasRenderingContext2D);

    const wrapper = mount(App);

    try {
      await flushPromises();

      wrapper.get('[data-testid="companion-stage"]').element.getBoundingClientRect =
        vi.fn(() => ({
          x: 0,
          y: 0,
          top: 0,
          right: 10,
          bottom: 20,
          left: 0,
          width: 10,
          height: 20,
          toJSON: () => ({}),
        }));

      const companion = wrapper.get('[data-testid="companion"]');
      companion.element.getBoundingClientRect = vi.fn(() => ({
        x: 10,
        y: 20,
        top: 20,
        right: 12,
        bottom: 22,
        left: 10,
        width: 2,
        height: 2,
        toJSON: () => ({}),
      }));

      await companion.trigger("load");
      await flushPromises();

      expect(resizeCompanionWindowMock).toHaveBeenCalledTimes(1);
      expect(setWindowInputRegionsMock).not.toHaveBeenCalled();

      window.dispatchEvent(new Event("resize"));
      await flushPromises();

      expect(setWindowInputRegionsMock).toHaveBeenCalledTimes(1);

      const latestRectangles =
        setWindowInputRegionsMock.mock.calls.at(-1)?.[0];

      expect(latestRectangles?.[0]).toMatchObject({
        x: 10,
        y: 20,
        width: 2,
        height: 2,
      });
    } finally {
      wrapper.unmount();
      getContextSpy.mockRestore();
    }
  });

  it("resizes the Companion in ten percent steps with Ctrl+ and Ctrl-", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    const wrapper = mount(App);
    await flushPromises();

    await wrapper.get('[data-testid="companion"]').trigger("load");
    await flushPromises();

    const stage = wrapper.get('[data-testid="companion-stage"]');
    stage.element.getBoundingClientRect = vi.fn(() => ({
      x: 0,
      y: 0,
      top: 0,
      right: 480,
      bottom: 600,
      left: 0,
      width: 480,
      height: 600,
      toJSON: () => ({}),
    }));

    window.dispatchEvent(
      new KeyboardEvent("keydown", {
        key: "+",
        ctrlKey: true,
        bubbles: true,
      }),
    );
    await flushPromises();

    expect(
      wrapper.get('[data-testid="companion-region"]').attributes("style"),
    ).toContain("26.4rem");
    expect(resizeCompanionWindowMock).toHaveBeenLastCalledWith(576, 696);

    window.dispatchEvent(
      new KeyboardEvent("keydown", {
        key: "-",
        ctrlKey: true,
        bubbles: true,
      }),
    );
    await flushPromises();

    expect(
      wrapper.get('[data-testid="companion-region"]').attributes("style"),
    ).toContain("24rem");
    expect(resizeCompanionWindowMock).toHaveBeenLastCalledWith(576, 696);
  });

  it("limits Companion keyboard resizing to fifty through one hundred fifty percent", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    const wrapper = mount(App);
    await flushPromises();

    for (let index = 0; index < 10; index += 1) {
      window.dispatchEvent(
        new KeyboardEvent("keydown", {
          key: "-",
          ctrlKey: true,
          bubbles: true,
        }),
      );
      await wrapper.vm.$nextTick();
    }

    expect(
      wrapper.get('[data-testid="companion-region"]').attributes("style"),
    ).toContain("12rem");

    for (let index = 0; index < 20; index += 1) {
      window.dispatchEvent(
        new KeyboardEvent("keydown", {
          key: "+",
          ctrlKey: true,
          bubbles: true,
        }),
      );
      await wrapper.vm.$nextTick();
    }

    expect(
      wrapper.get('[data-testid="companion-region"]').attributes("style"),
    ).toContain("36rem");
  });

  it("exits Avalon from the exit button", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    const wrapper = mount(App);
    await flushPromises();

    const exitButton = wrapper.get('[data-testid="exit-button"]');

    expect(exitButton.attributes("aria-label")).toBe("Exit");
    expect(exitButton.attributes("title")).toBe("Exit");

    await exitButton.trigger("click");

    expect(exitAvalonMock).toHaveBeenCalledTimes(1);
  });

  it("renders the companion-owned call button", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    const wrapper = mount(App);
    await flushPromises();

    const callButton = wrapper.get('[data-testid="companion-call"]');

    expect(callButton.attributes("aria-label")).toBe("Call Agent");
    expect(callButton.attributes("title")).toBe("Call Agent");
    expect(callButton.classes()).not.toContain("audio-button--recording");
  });

  it("starts a call with the transient chat selection", async () => {
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });
    let updateSelection!: (selection: any) => void;
    listenToChatCallSelectionMock.mockImplementation(async (handler) => {
      updateSelection = handler;
      return () => {};
    });
    requestRuntimeWarmUpMock.mockReturnValue(new Promise(() => {}));
    const wrapper = mount(App);
    await flushPromises();
    updateSelection({ agentKey: "other", agentId: 2, modelKey: "qwen", thinkMode: false, ready: true });
    await wrapper.get('[data-testid="companion-call"]').trigger("click");
    await flushPromises();
    expect(setLlmMock).not.toHaveBeenCalled();
    expect(startAudioCallMock).toHaveBeenCalledWith(undefined, false, "other", "qwen");
    wrapper.unmount();
  });

  it("shows the connecting state while starting an companion call", async () => {
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });
    let resolveCall!: (value: any) => void;
    startAudioCallMock.mockReturnValue(new Promise((resolve) => { resolveCall = resolve; }));
    requestRuntimeWarmUpMock.mockReturnValue(new Promise(() => {}));
    const wrapper = mount(App);
    await flushPromises();
    const button = wrapper.get('[data-testid="companion-call"]');
    await button.trigger("click");
    expect(button.classes()).toContain("audio-button--connecting");
    expect(button.attributes("title")).toBe("Verbindung wird aufgebaut");
    await button.trigger("click");
    expect(startAudioCallMock).toHaveBeenCalledTimes(1);
    resolveCall({ active: true, chat_id: null, turn_active: false, pending_speech: null });
    await flushPromises();
    expect(button.classes()).not.toContain("audio-button--connecting");
    expect(button.classes()).toContain("audio-button--recording");
    wrapper.unmount();
  });

  it("starts synthesis and playback while the dialog text stream is still open", async () => {
    setAgentBearerToken("initial-token");
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });
    let textStream!: ReadableStreamDefaultController<Uint8Array>;
    let audioStream!: ReadableStreamDefaultController<Uint8Array>;
    const textBody = new ReadableStream<Uint8Array>({ start(controller) { textStream = controller; } });
    const audioBody = new ReadableStream<Uint8Array>({ start(controller) { audioStream = controller; } });
    fetchMock.mockImplementation(async (url: string) => {
      if (url.endsWith("/audio/dialog/turn")) return new Response(textBody);
      if (url.endsWith("/tts/streaming")) {
        return new Response(audioBody, { headers: { "X-Avalon-TTS-Playback-ID": "playback-1" } });
      }
      return new Response(null, { status: 200 });
    });
    const originalAudio = globalThis.Audio;
    globalThis.Audio = class {
      onended: (() => void) | null = null;
      onerror = null;
      error = null;
      async play() { queueMicrotask(() => this.onended?.()); }
      pause() {}
    } as unknown as typeof Audio;
    const wrapper = mount(App);
    try {
      await flushPromises();
      await wrapper.get('[data-testid="companion-call"]').trigger("click");
      await flushPromises();
      textStream.enqueue(new TextEncoder().encode('event: chunk\ndata: {"text":"Erster Satz. "}\n\n'));
      await flushPromises();
      expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/tts/streaming"))).toBe(true);
      audioStream.enqueue(new Uint8Array([0, 0, 0, 1, 42]));
      await flushPromises();
      expect(streamAudioAddMock).toHaveBeenCalledWith(new Uint8Array([42]));
      const callButton = wrapper.get('[data-testid="companion-call"]');
      expect(callButton.classes()).toContain("audio-button--recording");
      expect(callButton.attributes("aria-label")).toBe("Sprachausgabe stoppen");
      expect(callButton.find('[data-testid="speaking-icon"]').exists()).toBe(true);
      await callButton.trigger("click");
      expect(streamAudioStopMock).toHaveBeenCalled();
      expect(endAudioCallMock).not.toHaveBeenCalled();
      audioStream.enqueue(new Uint8Array([0, 0, 0, 0]));
      audioStream.close();
    } finally {
      wrapper.unmount();
      textStream.enqueue(new TextEncoder().encode('event: done\ndata: {}\n\n'));
      textStream.close();
      await flushPromises();
      globalThis.Audio = originalAudio;
    }
  });

  it("loads and selects the chat before starting a delegated call", async () => {
    setAgentBearerToken("initial-token");
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });
    getAudioCallStatusMock.mockResolvedValue({
      active: true, chat_id: 42, turn_active: false, pending_speech: null,
    });
    requestRuntimeWarmUpMock.mockReturnValue(new Promise(() => {}));
    const chat = { id: 42, agent_id: 7, messages: [] };
    fetchMock.mockImplementation(async (url: string) => {
      if (url.includes("/ui/token")) return Response.json({ agentBearerToken: "chat-token" });
      if (url.endsWith("/chats/42")) return Response.json(chat);
      if (url.endsWith("/chats")) return Response.json([chat]);
      return new Response(null, { status: 200 });
    });

    const wrapper = mount(App);
    await flushPromises();

    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/chats/42"))).toBe(true);
    expect(wrapper.get('[data-testid="companion-call"]').attributes("aria-label")).toBe("Dialog beenden");
    expect(wrapper.get('[data-testid="companion-call"]').classes()).toContain("audio-button--recording");
    expect(wrapper.get('[data-testid="companion-call"] rect').exists()).toBe(true);
    wrapper.unmount();
  });

  it("ends a delegated call when its chat cannot be selected", async () => {
    setAgentBearerToken("initial-token");
    getBackendSnapshotMock.mockResolvedValue({ status: "ready", logs: [] });
    getAudioCallStatusMock.mockResolvedValue({
      active: true, chat_id: 42, turn_active: false, pending_speech: null,
    });
    requestRuntimeWarmUpMock.mockReturnValue(new Promise(() => {}));
    fetchMock.mockResolvedValue(Response.json([]));
    const error = vi.spyOn(console, "error").mockImplementation(() => {});

    const wrapper = mount(App);
    await flushPromises();

    expect(endAudioCallMock).toHaveBeenCalledOnce();
    expect(wrapper.get('[data-testid="companion-call"]').attributes("aria-label")).toBe("Call Agent");
    wrapper.unmount();
    error.mockRestore();
  });

  it("plays the companion greeting only after runtime warm-up is ready", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });

    let resolveWarmUp: ((ready: boolean) => void) | undefined;
    requestRuntimeWarmUpMock.mockReturnValue(
      new Promise<boolean>((resolve) => {
        resolveWarmUp = resolve;
      }),
    );

    const playMock = vi.fn().mockResolvedValue(undefined);
    const pauseMock = vi.fn();
    const originalAudio = globalThis.Audio;
    const audioMock = vi.fn().mockImplementation(() => ({
      play: playMock,
      pause: pauseMock,
      onended: null,
      onerror: null,
      error: null,
    }));

    globalThis.Audio = audioMock as unknown as typeof Audio;

    const wrapper = mount(App);

    try {
      await flushPromises();

      await wrapper.get('[data-testid="companion-call"]').trigger("click");
      await flushPromises();

      expect(startAudioCallMock).toHaveBeenCalledTimes(1);
      expect(audioMock).not.toHaveBeenCalled();

      resolveWarmUp?.(true);
      await flushPromises();

      expect(audioMock).toHaveBeenCalledTimes(1);
      expect(audioMock).toHaveBeenCalledWith(
        "http://192.168.178.60:8095/api/v1/assets/companion/greeting",
      );
      expect(playMock).toHaveBeenCalledTimes(1);
    } finally {
      wrapper.unmount();
      globalThis.Audio = originalAudio;
    }
  });

  it("applies saved zoom from uiConfig on startup", async () => {
    getBackendSnapshotMock.mockResolvedValue({
      status: "ready",
      logs: ["Backend ready"],
    });
    loadUiConfigMock.mockResolvedValue({
      name: "Frieda",
      companionZoom: 1.25,
      companion: {
        greetingAudioUrl:
          "http://192.168.178.60:8095/api/v1/assets/companion/greeting",
        standard: {
          key: "standard",
          url: "http://192.168.178.60:8095/api/v1/assets/companion/images/standard",
        },
        animations: [],
      },
    });

    const wrapper = mount(App);
    await flushPromises();

    expect(
      wrapper.get('[data-testid="companion-region"]').attributes("style"),
    ).toContain("30rem");
  });

  it.todo("sends a text message and renders the complete response");
  it.todo("records and submits a push-to-talk audio clip");
  it.todo("plays synthesized speech for an assistant response");
});
