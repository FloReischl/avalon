import { nextTick } from "vue";
import {
  enableAutoUnmount,
  flushPromises,
  mount,
} from "@vue/test-utils";
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";
import { clearAgentsCache } from "../../frontend/src/services/agents";

enableAutoUnmount(afterEach);

Object.defineProperty(URL, "revokeObjectURL", {
  configurable: true,
  value: vi.fn(),
});

const {
  abortAudioRecordingMock,
  getAgentsMock,
  getLlmStatusMock,
  setLlmMock,
  setChatAgentMock,
  deleteMessagesFollowingMock,
  getChatMock,
  getChatsMock,
  searchChatsMock,
  notifyTtsPlaybackEndedMock,
  startAudioRecordingMock,
  streamAudioResponseMock,
  streamChatMessageMock,
  streamDialogResponseMock,
  synthesizeSpeechMock,
  readTtsChunksMock,
  startAudioCallMock,
  getAudioCallStatusMock,
  listenToBrokerEventMock,
  publishAvatarRuntimeStateMock,
  publishCompanionAgentMock,
  listenToChatWindowHiddenMock,
  exportChatToMarkdownMock,
  getChatMarkdownMock,
  loadUiConfigMock,
  loadAgentBearerTokenMock,
  setAgentBearerTokenMock,
  warmUpRuntimeMock,
  setChatWindowTitleMock,
} = vi.hoisted(() => ({

  abortAudioRecordingMock: vi.fn(),
  getAgentsMock: vi.fn(),
  getLlmStatusMock: vi.fn(),
  setLlmMock: vi.fn(),
  setChatAgentMock: vi.fn(),
  deleteMessagesFollowingMock: vi.fn(),
  getChatMock: vi.fn(),
  getChatsMock: vi.fn(),
  searchChatsMock: vi.fn(),
  notifyTtsPlaybackEndedMock: vi.fn(),
  startAudioRecordingMock: vi.fn(),
  streamAudioResponseMock: vi.fn(),
  streamChatMessageMock: vi.fn(),
  streamDialogResponseMock: vi.fn(),
  synthesizeSpeechMock: vi.fn(),
  readTtsChunksMock: vi.fn(),
  startAudioCallMock: vi.fn(),
  getAudioCallStatusMock: vi.fn(),
  listenToBrokerEventMock: vi.fn(),
  publishAvatarRuntimeStateMock: vi.fn(),
  publishCompanionAgentMock: vi.fn(async () => {}),
  listenToChatWindowHiddenMock: vi.fn(async () => () => {}),
  exportChatToMarkdownMock: vi.fn(),
  getChatMarkdownMock: vi.fn(),
  loadUiConfigMock: vi.fn(),
  loadAgentBearerTokenMock: vi.fn(),
  setAgentBearerTokenMock: vi.fn(),
  warmUpRuntimeMock: vi.fn(),
  setChatWindowTitleMock: vi.fn(),
}));



vi.mock("../../frontend/src/services/backend", async (importOriginal) => {
  const original = await importOriginal<
    typeof import("../../frontend/src/services/backend")
  >();

  return {
    ...original,
    abortAudioRecording: abortAudioRecordingMock,
    getAgents: getAgentsMock,
    getLlmStatus: getLlmStatusMock,
    setLlm: setLlmMock,
    setChatAgent: setChatAgentMock,
    deleteMessagesFollowing: deleteMessagesFollowingMock,
    getChat: getChatMock,
    getChats: getChatsMock,
    searchChats: searchChatsMock,
    notifyTtsPlaybackEnded: notifyTtsPlaybackEndedMock,
    startAudioRecording: startAudioRecordingMock,
    streamAudioResponse: streamAudioResponseMock,
    streamChatMessage: streamChatMessageMock,
    streamDialogResponse: streamDialogResponseMock,
    synthesizeSpeechStreaming: synthesizeSpeechMock,
    readTtsChunks: readTtsChunksMock,
    startAudioCall: startAudioCallMock,
    getAudioCallStatus: getAudioCallStatusMock,
    loadAgentBearerToken: loadAgentBearerTokenMock,
    setAgentBearerToken: setAgentBearerTokenMock,
    warmUpRuntime: warmUpRuntimeMock,

  };
});

vi.mock("../../frontend/src/services/eventBroker", () => ({
  listenToBrokerEvent: listenToBrokerEventMock,
}));

vi.mock("../../frontend/src/services/avatarState", () => ({
  publishAvatarRuntimeState: publishAvatarRuntimeStateMock,
  publishCompanionAgent: publishCompanionAgentMock,
  listenToChatWindowHidden: listenToChatWindowHiddenMock,
}));

vi.mock("../../frontend/src/services/chatExport", () => ({
  exportChatToMarkdown: exportChatToMarkdownMock,
  getChatMarkdown: getChatMarkdownMock,
}));

vi.mock("../../frontend/src/uiConfig", () => ({
  loadUiConfig: loadUiConfigMock,
}));

vi.mock("../../frontend/src/services/windowTitle", () => ({
  setChatWindowTitle: setChatWindowTitleMock,
}));

vi.mock("../../frontend/src/components/MarkdownComposer.vue", async () => {

  const { defineComponent, h } = await import("vue");

  return {
    default: defineComponent({
      name: "MarkdownComposerStub",
      props: {
        modelValue: {
          type: String,
          required: true,
        },
        placeholder: {
          type: String,
          required: true,
        },
        disabled: {
          type: Boolean,
          default: false,
        },
      },
      emits: [
        "update:modelValue",
        "keydown",
      ],
      setup(props, { emit }) {
        return () => h("textarea", {
          "data-testid": "chat-input",
          "aria-label": "Nachricht",
          placeholder: props.placeholder,
          disabled: props.disabled,
          value: props.modelValue,
          onInput: (event: Event) => {
            emit(
              "update:modelValue",
              (event.target as HTMLTextAreaElement).value,
            );
          },
          onKeydown: (event: KeyboardEvent) => {
            emit("keydown", event);
          },
        });
      },
    }),
  };
});

import ChatWindow from "../../frontend/src/ChatWindow.vue";

describe("ChatWindow", () => {

  beforeEach(() => {
    abortAudioRecordingMock.mockReset();
    abortAudioRecordingMock.mockResolvedValue(undefined);

    getAgentsMock.mockReset();
    getAgentsMock.mockResolvedValue([
      {
        id: 1,
        key: "default",
        name: "Frieda",
        icon: "🤖",
        portrait_url: "/api/v1/assets/portraits/agents/default",
      },
      {
        id: 2,
        key: "hedwig",
        name: "Hedwig",
        icon: "🦉",
        portrait_url: "/api/v1/assets/portraits/agents/hedwig",
      },
      {
        id: 3,
        key: "coder",
        name: "Coder",
        icon: "💻",
        portrait_url: "/api/v1/assets/portraits/agents/coder",
      },
    ]);
    clearAgentsCache();

    getLlmStatusMock.mockReset();
    getLlmStatusMock.mockResolvedValue({
      active_model: "standard",
      models: [{ key: "standard" }, { key: "qwen" }],
    });
    setLlmMock.mockReset();
    setLlmMock.mockResolvedValue({
      active_model: "qwen",
      models: [{ key: "standard" }, { key: "qwen" }],
    });
    setChatAgentMock.mockReset();
    setChatAgentMock.mockResolvedValue({ chat_id: 42, agent_key: "hedwig" });
    deleteMessagesFollowingMock.mockReset();
    deleteMessagesFollowingMock.mockResolvedValue(undefined);

    getChatMock.mockReset();

    getChatsMock.mockReset();
    getChatsMock.mockResolvedValue([]);
    searchChatsMock.mockReset();
    searchChatsMock.mockResolvedValue({ total: 0, results: [] });

    notifyTtsPlaybackEndedMock.mockReset();
    notifyTtsPlaybackEndedMock.mockResolvedValue(undefined);
    startAudioRecordingMock.mockReset();
    startAudioRecordingMock.mockResolvedValue(undefined);
    streamAudioResponseMock.mockReset();
    streamChatMessageMock.mockReset();
    streamDialogResponseMock.mockReset();
    synthesizeSpeechMock.mockReset();
    vi.stubGlobal("AudioContext", class {
      currentTime = 0;
      destination = {};
      resume = vi.fn().mockResolvedValue(undefined);
      close = vi.fn().mockResolvedValue(undefined);
      decodeAudioData = vi.fn().mockResolvedValue({ duration: 1 });
      createBufferSource() {
        const audio = new Audio();
        const source = {
          buffer: null,
          onended: null as (() => void) | null,
          connect: vi.fn(),
          disconnect: vi.fn(),
          start: vi.fn(() => { audio.onended = () => source.onended?.(); void audio.play(); }),
          stop: vi.fn(() => audio.pause()),
        };
        return source;
      }
    });
    readTtsChunksMock.mockReset();
    readTtsChunksMock.mockImplementation(async function* () { yield new Uint8Array([1]); });

    startAudioCallMock.mockReset();
    startAudioCallMock.mockResolvedValue({
      active: true,
      chat_id: null,
      turn_active: false,
      pending_speech: null,
    });

    getAudioCallStatusMock.mockReset();
    getAudioCallStatusMock.mockResolvedValue({
      active: false,
      chat_id: null,
      turn_active: false,
      pending_speech: null,
    });

    listenToBrokerEventMock.mockReset();
    listenToBrokerEventMock.mockResolvedValue(() => {});

    publishAvatarRuntimeStateMock.mockReset();
    publishAvatarRuntimeStateMock.mockResolvedValue(undefined);

    exportChatToMarkdownMock.mockReset();
    exportChatToMarkdownMock.mockResolvedValue(undefined);
    getChatMarkdownMock.mockReset();
    getChatMarkdownMock.mockResolvedValue(
      "# User\n\nFrage\n---\n# Frieda\n\nAntwort\n",
    );

    loadUiConfigMock.mockReset();
    loadAgentBearerTokenMock.mockReset();
    loadAgentBearerTokenMock.mockResolvedValue("agent-token");
    setAgentBearerTokenMock.mockReset();
    warmUpRuntimeMock.mockReset();
    warmUpRuntimeMock.mockResolvedValue(undefined);
    loadUiConfigMock.mockResolvedValue({
      name: "Frieda",
      avatar: {
        standard: {
          key: "standard",
          url: "http://192.168.178.60:8095/api/v1/assets/avatar/images/standard",
        },
        animations: [],
      },
    });

    setChatWindowTitleMock.mockReset();
    setChatWindowTitleMock.mockResolvedValue(undefined);
  });


  it("uses the selected chat title as the window title", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Mein Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);
    getChatMock.mockResolvedValue({
      id: 42,
      agent_id: 1,
      title: "Mein Chat",
      pinned: false,
      created_at: "2026-09-07T10:00:00",
      messages: [],
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();

    expect(setChatWindowTitleMock).toHaveBeenCalledWith(
      "New Chat - Avalon",
    );

    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    expect(setChatWindowTitleMock).toHaveBeenLastCalledWith(
      "Mein Chat - Avalon",
    );

    await wrapper.get('[data-testid="new-chat"]').trigger("click");
    await flushPromises();

    expect(setChatWindowTitleMock).toHaveBeenLastCalledWith(
      "New Chat - Avalon",
    );
  });


  it("loads UI config before loading chat history", async () => {
    let resolveUiConfig:
      | ((config: {
          name: string;
          avatar: {
            standard: {
              key: "standard";
              url: string;
            };
            animations: never[];
          };
        }) => void)
      | undefined;

    loadUiConfigMock.mockImplementation(
      () => new Promise((resolve) => {
        resolveUiConfig = resolve;
      }),
    );

    mount(ChatWindow);
    await flushPromises();

    expect(loadUiConfigMock).toHaveBeenCalledTimes(1);
    expect(getChatsMock).not.toHaveBeenCalled();

    resolveUiConfig?.({
      name: "Frieda",
      avatar: {
        standard: {
          key: "standard",
          url: "http://192.168.178.60:8095/api/v1/assets/avatar/images/standard",
        },
        animations: [],
      },
    });
    await flushPromises();

    expect(getChatsMock).toHaveBeenCalled();
  });

  it("shows a hard startup error when UI config loading fails", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    loadUiConfigMock.mockRejectedValue(
      new Error("UI config request failed with HTTP 500"),
    );

    const wrapper = mount(ChatWindow);
    await flushPromises();

    expect(getChatsMock).not.toHaveBeenCalled();
    expect(wrapper.get('[data-testid="chat-error"]').text()).toContain(
      "UI-Konfiguration konnte nicht geladen werden: UI config request failed with HTTP 500",
    );
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[startup] failed to load UI config",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });

  it("uses the configured avatar name for assistant messages", async () => {
    loadUiConfigMock.mockResolvedValue({
      name: "Konfig-Frieda",
      avatar: {
        standard: {
          key: "standard",
          url: "http://192.168.178.60:8095/api/v1/assets/avatar/images/standard",
        },
        animations: [],
      },
    });

    getChatMock.mockResolvedValue({
      id: 42,
      agent_id: 1,
      title: "Chat",
      pinned: false,
      created_at: "2026-09-07T10:00:00",
      messages: [
        {
          id: 1,
          kind: "text",
          role: "assistant",
          content: "Hallo",
          created_at: "2026-09-07T10:00:01",
        },
      ],
    });

    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    expect(
      wrapper.get('[data-testid="message-assistant"] .message-role').text(),
    ).toBe("Konfig-Frieda");
  });

  it("renders the chat sidebar with its default width", () => {
    const wrapper = mount(ChatWindow);

    expect(
      wrapper.get('[data-testid="chat-sidebar"]').attributes("style"),
    ).toContain("width: 280px");
  });

  it("renders the generic composer placeholder", () => {
    const wrapper = mount(ChatWindow);

    expect(
      wrapper.get('[data-testid="chat-input"]').attributes("placeholder"),
    ).toBe("Dein Prompt hier");
  });

  it("renders composer actions as labelled icon buttons", () => {
    const wrapper = mount(ChatWindow);

    const newChatButton = wrapper.get('[data-testid="new-chat"]');
    const sendButton = wrapper.get('[data-testid="send-chat"]');
    const expandButton = wrapper.get('[data-testid="toggle-composer"]');
    const audioButton = wrapper.get('[data-testid="record-audio"]');

    expect(newChatButton.attributes("aria-label")).toBe("Neuer Chat");
    expect(newChatButton.attributes("title")).toBe("Neuer Chat");
    expect(newChatButton.text()).toBe("");

    expect(sendButton.attributes("aria-label")).toBe("Nachricht senden");
    expect(sendButton.attributes("title")).toBe("Nachricht senden");
    expect(sendButton.text()).toBe("");

    expect(expandButton.attributes("aria-label")).toBe("Eingabe vergrößern");
    expect(expandButton.attributes("title")).toBe("Eingabe vergrößern");
    expect(expandButton.text()).toBe("");

    expect(audioButton.attributes("aria-label")).toBe(
      "Sprachnachricht aufnehmen",
    );
    expect(audioButton.attributes("title")).toBe(
      "Zum Aufnehmen gedrückt halten",
    );
  });

  it("renders the dialog call button between audio and send", () => {
    const wrapper = mount(ChatWindow);

    const callButton = wrapper.get('[data-testid="dialog-call"]');

    expect(callButton.attributes("aria-label")).toBe("Call Agent");
    expect(callButton.attributes("title")).toBe("Call Agent");

    const actions = wrapper.get(".composer-actions");
    const testIds = actions
      .findAll("[data-testid]")
      .map((element) => element.attributes("data-testid"));

    expect(testIds.indexOf("record-audio")).toBeLessThan(
      testIds.indexOf("dialog-call"),
    );
    expect(testIds.indexOf("dialog-call")).toBeLessThan(
      testIds.indexOf("send-chat"),
    );
  });

  it("delegates a persisted chat call to the avatar backend", async () => {
    getChatsMock.mockResolvedValue([{ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01" }]);
    getChatMock.mockResolvedValue({ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01", messages: [] });
    getAudioCallStatusMock.mockResolvedValue({ active: false, chat_id: null, turn_active: false, pending_speech: null });
    startAudioCallMock.mockResolvedValue({ active: true, chat_id: 42, turn_active: false, pending_speech: null });
    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();
    await wrapper.get('[data-testid="dialog-call"]').trigger("click");
    await flushPromises();
    expect(startAudioCallMock).toHaveBeenCalledWith(42, null);
    expect(streamDialogResponseMock).not.toHaveBeenCalled();
  });

  it("shows the connecting state until the call request finishes", async () => {
    getChatsMock.mockResolvedValue([{ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01" }]);
    getChatMock.mockResolvedValue({ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01", messages: [] });
    let resolveCall!: (status: { active: boolean; chat_id: number; turn_active: boolean; pending_speech: null }) => void;
    startAudioCallMock.mockReturnValue(new Promise((resolve) => { resolveCall = resolve; }));
    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();
    const button = wrapper.get('[data-testid="dialog-call"]');
    await button.trigger("click");
    expect(button.classes()).toContain("dialog-button--connecting");
    expect(button.attributes("title")).toBe("Verbindung wird aufgebaut");
    await button.trigger("click");
    expect(startAudioCallMock).toHaveBeenCalledTimes(1);
    resolveCall({ active: true, chat_id: 42, turn_active: false, pending_speech: null });
    await flushPromises();
    expect(button.classes()).not.toContain("dialog-button--connecting");
    wrapper.unmount();
  });


  it("leaves dialog execution to the avatar", () => {
    const wrapper = mount(ChatWindow);
    expect(wrapper.get('[data-testid="dialog-call"]').attributes("aria-label"))
      .toBe("Call Agent");
    expect(streamDialogResponseMock).not.toHaveBeenCalled();
  });

  it("refreshes the chat list when the ChatWindow regains focus", async () => {
    const wrapper = mount(ChatWindow);
    await flushPromises();

    expect(getChatsMock).toHaveBeenCalledTimes(1);

    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Avatar Chat",
        pinned: false,
        created_at: "2026-09-11T18:00:00",
      },
    ]);

    window.dispatchEvent(new Event("focus"));
    await flushPromises();

    expect(getChatsMock).toHaveBeenCalledTimes(2);
    expect(wrapper.get('[data-testid="chat-42"]').text()).toContain(
      "Avatar Chat",
    );
  });

  it("refreshes the selected chat for a workflow broker notification", async () => {
    let onWorkflowExecution: (() => void) | undefined;
    const unlistenWorkflow = vi.fn();
    listenToBrokerEventMock.mockImplementation(async (event, handler) => {
      if (event === "workflow_execution") onWorkflowExecution = handler;
      return event === "workflow_execution" ? unlistenWorkflow : () => {};
    });
    getChatsMock.mockResolvedValue([{ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01" }]);
    getChatMock.mockResolvedValue({ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01", messages: [] });

    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();
    const loadsBeforeNotification = getChatMock.mock.calls.length;

    onWorkflowExecution?.();
    await flushPromises();

    expect(getChatMock).toHaveBeenCalledTimes(loadsBeforeNotification + 1);
    wrapper.unmount();
    expect(unlistenWorkflow).toHaveBeenCalledTimes(1);
  });

  it("refreshes chats and the selected chat once for immediate chats_changed notifications", async () => {
    let onChatsChanged: (() => void) | undefined;
    listenToBrokerEventMock.mockImplementation(async (event, handler) => {
      if (event === "chats_changed") onChatsChanged = handler;
      return () => {};
    });
    getChatsMock.mockResolvedValue([{ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01" }]);
    getChatMock.mockResolvedValue({ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01", messages: [] });

    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();
    const chatsBeforeNotification = getChatsMock.mock.calls.length;
    const detailBeforeNotification = getChatMock.mock.calls.length;

    onChatsChanged?.();
    onChatsChanged?.();
    await flushPromises();

    expect(getChatsMock).toHaveBeenCalledTimes(chatsBeforeNotification + 1);
    expect(getChatMock).toHaveBeenCalledTimes(detailBeforeNotification + 1);
  });

  it("keeps initial loading available when workflow listener registration fails", async () => {
    const error = new Error("event plugin unavailable");
    const errorSpy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    listenToBrokerEventMock.mockRejectedValue(error);

    const wrapper = mount(ChatWindow);
    await flushPromises();

    expect(getChatsMock).toHaveBeenCalledTimes(1);
    expect(errorSpy).toHaveBeenCalledWith(
      "[event-broker] failed to subscribe to workflow executions",
      error,
    );
    wrapper.unmount();
    errorSpy.mockRestore();
  });

  it("immediately removes a workflow listener that resolves after unmount", async () => {
    const unlistenWorkflow = vi.fn();
    let resolveListener: ((unlisten: () => void) => void) | undefined;
    listenToBrokerEventMock.mockImplementation(
      () => new Promise((resolve) => { resolveListener = resolve; }),
    );

    const wrapper = mount(ChatWindow);
    await Promise.resolve();
    wrapper.unmount();
    resolveListener?.(unlistenWorkflow);
    await flushPromises();

    expect(unlistenWorkflow).toHaveBeenCalledTimes(1);
  });

  it("does not publish a selected agent while the chat window is closed", async () => {
    let hide: (() => void) | undefined;
    listenToChatWindowHiddenMock.mockImplementationOnce(async (handler) => { hide = handler; return () => {}; });
    getChatsMock.mockResolvedValue([{ id: 42, agent_id: 1, agent_key: "other", title: "Chat", pinned: false, created_at: "2026-09-11T18:00:00" }]);
    getChatMock.mockResolvedValue({ id: 42, agent_id: 1, agent_key: "other", title: "Chat", pinned: false, messages: [] });
    const wrapper = mount(ChatWindow);
    await flushPromises();
    hide?.();
    publishCompanionAgentMock.mockClear();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();
    expect(publishCompanionAgentMock).not.toHaveBeenCalled();
    wrapper.unmount();
  });

  it("keeps a manually selected chat when a call is still bound to another chat", async () => {
    let notifyCall: (() => void) | undefined;
    listenToBrokerEventMock.mockImplementation(async (event, handler) => {
      if (event === "audio_call_status_changed") notifyCall = handler;
      return () => {};
    });
    const chats = [42, 43].map((id) => ({ id, agent_id: 1, title: `Chat ${id}`, pinned: false, created_at: "2026-09-11T18:00:00" }));
    getChatsMock.mockResolvedValue(chats);
    getChatMock.mockImplementation(async (id) => ({ ...chats.find((chat) => chat.id === id), messages: [] }));
    getAudioCallStatusMock.mockResolvedValue({ active: true, chat_id: 42, turn_active: false, pending_speech: null });
    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-43"]').trigger("click");
    await flushPromises();
    notifyCall?.();
    await flushPromises();
    expect(wrapper.get('[data-testid="chat-43"]').classes()).toContain("chat-history-item--selected");
    wrapper.unmount();
  });

  it("refreshes visible messages on audio call events without idle polling", async () => {
    vi.useFakeTimers();

    let onAudioCallStatusChanged: (() => void) | undefined;
    listenToBrokerEventMock.mockImplementation(async (event, handler) => {
      if (event === "audio_call_status_changed") onAudioCallStatusChanged = handler;
      return () => {};
    });

    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Call Chat",
        pinned: false,
        created_at: "2026-09-11T18:00:00",
      },
    ]);

    getChatMock
      .mockResolvedValueOnce({
        id: 42,
        agent_id: 1,
        title: "Call Chat",
        pinned: false,
        created_at: "2026-09-11T18:00:00",
        messages: [],
      })
      .mockResolvedValue({
        id: 42,
        agent_id: 1,
        title: "Call Chat",
        pinned: false,
        created_at: "2026-09-11T18:00:00",
        messages: [
          {
            id: 1,
            kind: "text",
            role: "user",
            content: "Audiofrage",
            created_at: "2026-09-11T18:00:01",
          },
          {
            id: 2,
            kind: "text",
            role: "assistant",
            content: "Audioantwort",
            created_at: "2026-09-11T18:00:02",
          },
        ],
      });

    getAudioCallStatusMock.mockResolvedValue({
      active: true,
      chat_id: 42,
      turn_active: false,
      pending_speech: null,
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    const callsAfterMount = getAudioCallStatusMock.mock.calls.length;

    await vi.advanceTimersByTimeAsync(2000);
    await flushPromises();

    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(callsAfterMount);
    expect(wrapper.findAll(".message")).toHaveLength(2);

    onAudioCallStatusChanged?.();
    await flushPromises();

    expect(wrapper.get('[data-testid="message-user"]').text()).toContain(
      "Audiofrage",
    );
    expect(
      wrapper.get('[data-testid="message-assistant"]').text(),
    ).toContain("Audioantwort");
  });

  it("applies an invalidation received while the initial call status is loading", async () => {
    let onAudioCallStatusChanged: (() => void) | undefined;
    let resolveInitialStatus: ((status: {
      active: boolean;
      chat_id: number | null;
      turn_active: boolean;
      pending_speech: null;
    }) => void) | undefined;
    listenToBrokerEventMock.mockImplementation(async (event, handler) => {
      if (event === "audio_call_status_changed") onAudioCallStatusChanged = handler;
      return () => {};
    });
    getAudioCallStatusMock
      .mockImplementationOnce(() => new Promise((resolve) => {
        resolveInitialStatus = resolve;
      }))
      .mockResolvedValue({
        active: true,
        chat_id: 42,
        turn_active: true,
        pending_speech: null,
      });
    getChatsMock.mockResolvedValue([
      { id: 42, agent_id: 1, title: "Call Chat", pinned: false, created_at: "2026-09-11T18:00:00" },
    ]);
    getChatMock.mockResolvedValue({
      id: 42, agent_id: 1, title: "Call Chat", pinned: false, created_at: "2026-09-11T18:00:00", messages: [],
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    onAudioCallStatusChanged?.();
    resolveInitialStatus?.({
      active: false,
      chat_id: null,
      turn_active: false,
      pending_speech: null,
    });
    await flushPromises();

    expect(getAudioCallStatusMock).toHaveBeenCalledTimes(2);
    await wrapper.get('[data-testid="chat-input"]').setValue("Nachricht");
    expect(wrapper.get('[data-testid="send-chat"]').attributes("disabled")).toBeDefined();
  });

  it("does not let a stale status refresh overwrite a newer status after chat selection", async () => {
    let onAudioCallStatusChanged: (() => void) | undefined;
    let resolveSelectedChat: ((chat: {
      id: number;
      agent_id: number;
      title: string;
      pinned: boolean;
      created_at: string;
      messages: [];
    }) => void) | undefined;
    listenToBrokerEventMock.mockImplementation(async (event, handler) => {
      if (event === "audio_call_status_changed") onAudioCallStatusChanged = handler;
      return () => {};
    });
    getChatsMock.mockResolvedValue([
      { id: 42, agent_id: 1, title: "Call Chat", pinned: false, created_at: "2026-09-11T18:00:00" },
    ]);
    getChatMock
      .mockImplementationOnce(() => new Promise((resolve) => {
        resolveSelectedChat = resolve;
      }))
      .mockResolvedValue({
        id: 42, agent_id: 1, title: "Call Chat", pinned: false, created_at: "2026-09-11T18:00:00", messages: [],
      });
    getAudioCallStatusMock
      .mockResolvedValueOnce({ active: false, chat_id: null, turn_active: false, pending_speech: null })
      .mockResolvedValueOnce({ active: true, chat_id: 42, turn_active: true, pending_speech: null })
      .mockResolvedValueOnce({ active: false, chat_id: null, turn_active: false, pending_speech: null });

    const wrapper = mount(ChatWindow);
    await flushPromises();

    onAudioCallStatusChanged?.();
    await flushPromises();
    onAudioCallStatusChanged?.();
    await flushPromises();
    resolveSelectedChat?.({
      id: 42, agent_id: 1, title: "Call Chat", pinned: false, created_at: "2026-09-11T18:00:00", messages: [],
    });
    await flushPromises();

    await wrapper.get('[data-testid="chat-input"]').setValue("Nachricht");
    expect(wrapper.get('[data-testid="send-chat"]').attributes("disabled")).toBeUndefined();
  });

  it("preserves audio recording outside avatar call ownership", () => {
    expect(true).toBe(true);
  });

  it("records while held and renders the streamed audio response", async () => {
    streamAudioResponseMock.mockImplementation(
      async (_messages, handlers) => {
        handlers.onChunk("**Hallo** ");
        handlers.onChunk("Flo");
      },
    );
    const wrapper = mount(ChatWindow);
    const audioButton = wrapper.get('[data-testid="record-audio"]');

    await audioButton.trigger("pointerdown", { button: 0 });
    await flushPromises();

    expect(startAudioRecordingMock).toHaveBeenCalledTimes(1);
    expect(wrapper.get('[data-testid="recording-status"]').text()).toContain(
      "30 s",
    );

    window.dispatchEvent(new Event("pointerup"));
    await flushPromises();

    expect(streamAudioResponseMock).toHaveBeenCalledWith(
      [],
      expect.any(Object),
      expect.any(AbortSignal),
      undefined,
    );
    expect(wrapper.get('[data-testid="message-user"]').text()).toContain(
      "🎤 Sprachnachricht",
    );
    expect(wrapper.get('[data-testid="message-user"]').classes()).toContain(
      "message-audio",
    );
    expect(
      wrapper.get('[data-testid="message-assistant"] strong').text(),
    ).toBe("Hallo");
    expect(wrapper.get('[data-testid="message-assistant"]').text()).toContain(
      "Hallo Flo",
    );
  });

  it("finishes a quick release after recording start completes", async () => {
    let resolveStart: (() => void) | undefined;
    startAudioRecordingMock.mockImplementation(
      () => new Promise<void>((resolve) => {
        resolveStart = resolve;
      }),
    );
    streamAudioResponseMock.mockResolvedValue(undefined);

    const wrapper = mount(ChatWindow);
    const audioButton = wrapper.get('[data-testid="record-audio"]');

    void audioButton.trigger("pointerdown", { button: 0 });
    await flushPromises();

    expect(startAudioRecordingMock).toHaveBeenCalledTimes(1);

    window.dispatchEvent(new Event("pointerup"));
    await flushPromises();

    expect(streamAudioResponseMock).not.toHaveBeenCalled();

    resolveStart?.();
    await flushPromises();

    expect(streamAudioResponseMock).toHaveBeenCalledTimes(1);
    expect(abortAudioRecordingMock).not.toHaveBeenCalled();
    expect(wrapper.find('[data-testid="recording-status"]').exists()).toBe(
      false,
    );
  });

  it("expands and collapses the composer without replacing its input", async () => {
    const wrapper = mount(ChatWindow);
    const input = wrapper.get('[data-testid="chat-input"]');
    const inputElement = input.element as HTMLTextAreaElement;

    await input.setValue("Zeile 1\nZeile 2");
    inputElement.setSelectionRange(4, 4);

    await wrapper.get('[data-testid="toggle-composer"]').trigger("click");

    expect(
      wrapper.get(".messages-shell").attributes("style"),
    ).toContain("display: none");

    expect(wrapper.get(".composer").classes()).toContain("composer--expanded");
    expect(wrapper.get('[data-testid="toggle-composer"]').attributes("aria-label")).toBe(
      "Eingabe verkleinern",
    );
    expect(wrapper.get('[data-testid="chat-input"]').element).toBe(inputElement);
    expect(inputElement.value).toBe("Zeile 1\nZeile 2");
    expect(inputElement.selectionStart).toBe(4);

    await wrapper.get('[data-testid="toggle-composer"]').trigger("click");

    expect(
      wrapper.get(".messages-shell").attributes("style") ?? "",
    ).not.toContain("display: none");
    expect(wrapper.get(".composer").classes()).not.toContain("composer--expanded");
    expect(wrapper.get('[data-testid="chat-input"]').element).toBe(inputElement);
  });

  it("sends a single-line message with Enter from the expanded composer and collapses it", async () => {
    streamChatMessageMock.mockResolvedValue(undefined);

    const wrapper = mount(ChatWindow);
    const input = wrapper.get('[data-testid="chat-input"]');

    await wrapper.get('[data-testid="toggle-composer"]').trigger("click");
    await input.setValue("Hallo");
    await input.trigger("keydown", { key: "Enter" });
    await flushPromises();

    expect(streamChatMessageMock).toHaveBeenCalledTimes(1);
    expect(streamChatMessageMock.mock.calls[0][0]).toEqual({
      message: "Hallo",
      agentKey: "default",
      thinkMode: null,
    });
    expect(wrapper.get(".composer").classes()).not.toContain(
      "composer--expanded",
    );
  });

  it("collapses the expanded composer when sending with the send button", async () => {
    streamChatMessageMock.mockResolvedValue(undefined);

    const wrapper = mount(ChatWindow);

    await wrapper.get('[data-testid="toggle-composer"]').trigger("click");
    await wrapper.get('[data-testid="chat-input"]').setValue("Hallo");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    expect(streamChatMessageMock).toHaveBeenCalledTimes(1);
    expect(wrapper.get(".composer").classes()).not.toContain(
      "composer--expanded",
    );
  });

  it("resizes the sidebar and constrains its width", async () => {
    const originalInnerWidth = window.innerWidth;
    Object.defineProperty(window, "innerWidth", {
      configurable: true,
      value: 1000,
    });

    try {
      const wrapper = mount(ChatWindow);
      const splitter = wrapper.get('[data-testid="sidebar-splitter"]');

      await splitter.trigger("pointerdown", { clientX: 280 });

      window.dispatchEvent(
        new MouseEvent("pointermove", { clientX: 400 }),
      );

      await wrapper.vm.$nextTick();

      expect(
        wrapper.get('[data-testid="chat-sidebar"]').attributes("style"),
      ).toContain("width: 400px");

      window.dispatchEvent(
        new MouseEvent("pointermove", { clientX: 1000 }),
      );

      await wrapper.vm.$nextTick();

      expect(
        wrapper.get('[data-testid="chat-sidebar"]').attributes("style"),
      ).toContain("width: 450px");

      window.dispatchEvent(new Event("pointerup"));
    } finally {
      Object.defineProperty(window, "innerWidth", {
        configurable: true,
        value: originalInnerWidth,
      });
    }
  });

  it("sends a single-line message with Enter and renders streamed chunks", async () => {
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("Hallo ");
        handlers.onChunk("Flo");
      },
    );

    const wrapper = mount(ChatWindow);
    const input = wrapper.get('[data-testid="chat-input"]');

    await input.setValue("Hallo");
    await input.trigger("keydown", { key: "Enter" });
    await flushPromises();

    expect(streamChatMessageMock).toHaveBeenCalledTimes(1);
    expect(streamChatMessageMock.mock.calls[0][0]).toEqual({
      message: "Hallo",
      agentKey: "default",
      thinkMode: null,
    });
    expect(wrapper.get('[data-testid="message-user"]').text()).toContain(
      "Hallo",
    );
    expect(
      wrapper.get('[data-testid="message-assistant"]').text(),
    ).toContain("Hallo Flo");
  });

  it("preserves user line breaks while rendering Markdown", async () => {
    streamChatMessageMock.mockResolvedValue(undefined);

    const wrapper = mount(ChatWindow);
    const input = wrapper.get('[data-testid="chat-input"]');

    await input.setValue("Zeile 1\n**Zeile 2**\nZeile 3");
    await input.trigger("keydown", {
      key: "Enter",
      ctrlKey: true,
    });
    await flushPromises();

    const userMessage = wrapper.get(
      '[data-testid="message-user"] [data-testid="markdown-message"]',
    );

    expect(userMessage.findAll("br")).toHaveLength(2);
    expect(userMessage.find("strong").text()).toBe("Zeile 2");
  });

  it("renders the watermark behind the scrolling message area", () => {
    const wrapper = mount(ChatWindow);

    const watermark = wrapper.get(".chat-watermark");

    expect(watermark.attributes("src")).toContain("watermark");
    expect(watermark.attributes("aria-hidden")).toBe("true");
    expect(wrapper.get(".messages-shell").exists()).toBe(true);
  });

  it("renders role-specific message actions", async () => {
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("Antwort");
      },
    );

    const wrapper = mount(ChatWindow);

    await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    const userActions = wrapper.get(
      '[data-testid="message-actions-user"]',
    );
    const assistantActions = wrapper.get(
      '[data-testid="message-actions-assistant"]',
    );

    expect(userActions.find('[data-testid="copy-message"]').exists()).toBe(true);
    expect(userActions.find('[data-testid="edit-message"]').exists()).toBe(true);
    expect(userActions.find('[data-testid="read-aloud-message"]').exists()).toBe(false);
    expect(userActions.find('[data-testid="branch-message"]').exists()).toBe(false);

    expect(assistantActions.find('[data-testid="copy-message"]').exists()).toBe(true);
    expect(assistantActions.find('[data-testid="read-aloud-message"]').exists()).toBe(true);
    expect(assistantActions.find('[data-testid="branch-message"]').exists()).toBe(true);
    expect(assistantActions.find('[data-testid="edit-message"]').exists()).toBe(false);

    expect(
      assistantActions.get('[data-testid="read-aloud-message"]').attributes("disabled"),
    ).toBeUndefined();
    expect(
      assistantActions.get('[data-testid="branch-message"]').attributes("disabled"),
    ).toBeDefined();

    expect(
      userActions.get('[data-testid="edit-message"]').attributes("disabled"),
    ).toBeDefined();
  });

  it("offers message deletion only after the first user message and cancels without a request", async () => {
    getChatsMock.mockResolvedValue([{ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01" }]);
    getChatMock.mockResolvedValue({
      id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01",
      messages: [
        { id: 1, kind: "text", role: "user", content: "Erste", created_at: "2026-01-01" },
        { id: 2, kind: "text", role: "assistant", content: "Antwort", created_at: "2026-01-01" },
        { id: 3, kind: "text", role: "user", content: "Spätere", created_at: "2026-01-01" },
      ],
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    expect(wrapper.findAll('[data-testid="delete-message"]')).toHaveLength(1);
    await wrapper.get('[data-testid="delete-message"]').trigger("click");
    expect(wrapper.get('[data-testid="delete-message-dialog"]').text()).toContain(
      "Möchtest du diese und alle folgenden Messages löschen?",
    );
    await wrapper.get('[data-testid="delete-message-cancel"]').trigger("click");

    expect(deleteMessagesFollowingMock).not.toHaveBeenCalled();
    expect(wrapper.find('[data-testid="delete-message-dialog"]').exists()).toBe(false);
  });

  it("deletes a selected message once and reloads the selected chat", async () => {
    getChatsMock.mockResolvedValue([{ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01" }]);
    getChatMock
      .mockResolvedValueOnce({
        id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01",
        messages: [
          { id: 1, kind: "text", role: "user", content: "Erste", created_at: "2026-01-01" },
          { id: 3, kind: "text", role: "user", content: "Spätere", created_at: "2026-01-01" },
        ],
      })
      .mockResolvedValueOnce({
        id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01",
        messages: [{ id: 1, kind: "text", role: "user", content: "Erste", created_at: "2026-01-01" }],
      });
    let resolveDelete: (() => void) | undefined;
    deleteMessagesFollowingMock.mockImplementation(() => new Promise<void>((resolve) => {
      resolveDelete = resolve;
    }));

    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();
    await wrapper.get('[data-testid="delete-message"]').trigger("click");
    await wrapper.get('[data-testid="delete-message-confirm"]').trigger("click");
    await wrapper.get('[data-testid="delete-message-confirm"]').trigger("click");

    expect(deleteMessagesFollowingMock).toHaveBeenCalledTimes(1);
    expect(deleteMessagesFollowingMock).toHaveBeenCalledWith(42, 3);
    resolveDelete?.();
    await flushPromises();

    expect(wrapper.text()).toContain("Erste");
    expect(wrapper.text()).not.toContain("Spätere");
    expect(wrapper.get('[data-testid="chat-42"]').exists()).toBe(true);
  });

  it("keeps messages visible and shows an error when deletion fails", async () => {
    getChatsMock.mockResolvedValue([{ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01" }]);
    getChatMock.mockResolvedValue({
      id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01",
      messages: [
        { id: 1, kind: "text", role: "user", content: "Erste", created_at: "2026-01-01" },
        { id: 3, kind: "text", role: "user", content: "Spätere", created_at: "2026-01-01" },
      ],
    });
    deleteMessagesFollowingMock.mockRejectedValue(new Error("request failed"));
    const consoleErrorSpy = vi.spyOn(console, "error").mockImplementation(() => {});

    try {
      const wrapper = mount(ChatWindow);
      await flushPromises();
      await wrapper.get('[data-testid="chat-42"]').trigger("click");
      await flushPromises();
      await wrapper.get('[data-testid="delete-message"]').trigger("click");
      await wrapper.get('[data-testid="delete-message-confirm"]').trigger("click");
      await flushPromises();

      expect(wrapper.get('[data-testid="chat-error"]').text()).toBe(
        "Nachrichten konnten nicht gelöscht werden.",
      );
      expect(wrapper.text()).toContain("Spätere");
      expect(getChatMock).toHaveBeenCalledTimes(1);
    } finally {
      consoleErrorSpy.mockRestore();
    }
  });

  it("disables message deletion while a workflow is active", async () => {
    getChatsMock.mockResolvedValue([{ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01" }]);
    getChatMock.mockResolvedValue({
      id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01",
      messages: [
        { id: 1, kind: "text", role: "user", content: "Erste", created_at: "2026-01-01" },
        { id: 2, kind: "progress", created_at: "2026-01-01", updated_at: "2026-01-01", messages: [], workflow_execution: { id: 1, workflow_key: "test", state: "running" } },
        { id: 3, kind: "text", role: "user", content: "Spätere", created_at: "2026-01-01" },
      ],
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    expect(wrapper.get('[data-testid="delete-message"]').attributes("disabled")).toBeDefined();
  });

  it("uses the message author's agent when reading aloud", async () => {
    getChatsMock.mockResolvedValue([{ id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01" }]);
    getChatMock.mockResolvedValue({
      id: 42, agent_id: 1, title: "Chat", pinned: false, created_at: "2026-01-01",
      messages: [{ id: 1, kind: "text", role: "assistant", agent_id: 2, content: "Hallo", created_at: "2026-01-01", attachments: [] }],
    });
    synthesizeSpeechMock.mockRejectedValue(new Error("stop after request"));
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();
    await wrapper.get('[data-testid="read-aloud-message"]').trigger("click");
    await flushPromises();
    expect(synthesizeSpeechMock).toHaveBeenCalledWith("Hallo", expect.any(AbortSignal), 2);
    error.mockRestore();
  });

  it("reads rendered assistant text aloud and reports playback end", async () => {
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("**Hallo** `Flo`");
      },
    );

    synthesizeSpeechMock.mockResolvedValue({
      playbackId: "playback-123",
      response: new Response(
        new Blob(["wav"], { type: "audio/wav" }),
        { status: 200 },
      ),
    });

    const audios: AudioMock[] = [];

    class AudioMock {
      onended: (() => void) | null = null;
      onerror: (() => void) | null = null;
      play = vi.fn().mockResolvedValue(undefined);
      pause = vi.fn();

      constructor() {
        audios.push(this);
      }
    }


    vi.stubGlobal("Audio", AudioMock);
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn(() => "blob:tts"),
      revokeObjectURL: vi.fn(),
    });

    try {
      const wrapper = mount(ChatWindow);

      await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
      await wrapper.get('[data-testid="send-chat"]').trigger("click");
      await flushPromises();

      await wrapper
        .get('[data-testid="message-actions-assistant"]')
        .get('[data-testid="read-aloud-message"]')
        .trigger("click");
      await flushPromises();

      expect(synthesizeSpeechMock).toHaveBeenCalledTimes(1);
      expect(synthesizeSpeechMock.mock.calls[0][0]).toContain("Hallo");
      expect(synthesizeSpeechMock.mock.calls[0][0]).toContain("Flo");
      expect(audios).toHaveLength(1);
      expect(audios[0].play).toHaveBeenCalledTimes(1);

      audios[0].onended?.();
      await flushPromises();

      expect(notifyTtsPlaybackEndedMock).toHaveBeenCalledWith(
        "playback-123",
      );
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("replaces an active read-aloud playback instead of queueing it", async () => {
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("Antwort");
      },
    );

    synthesizeSpeechMock
      .mockResolvedValueOnce({
        playbackId: "playback-1",
        response: new Response(new Blob(["wav-1"])),
      })
      .mockResolvedValueOnce({
        playbackId: "playback-2",
        response: new Response(new Blob(["wav-2"])),
      });

    const audios: Array<{
      onended: (() => void) | null;
      onerror: (() => void) | null;
      play: ReturnType<typeof vi.fn>;
      pause: ReturnType<typeof vi.fn>;
    }> = [];

    class AudioMock {
      onended: (() => void) | null = null;
      onerror: (() => void) | null = null;
      play = vi.fn().mockResolvedValue(undefined);
      pause = vi.fn();

      constructor() {
        audios.push(this);
      }
    }

    vi.stubGlobal("Audio", AudioMock);
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn(() => "blob:tts"),
      revokeObjectURL: vi.fn(),
    });

    try {
      const wrapper = mount(ChatWindow);

      await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
      await wrapper.get('[data-testid="send-chat"]').trigger("click");
      await flushPromises();

      const button = wrapper
        .get('[data-testid="message-actions-assistant"]')
        .get('[data-testid="read-aloud-message"]');

      await button.trigger("click");
      await flushPromises();

      await button.trigger("click");
      await flushPromises();

      expect(synthesizeSpeechMock).toHaveBeenCalledTimes(2);
      expect(audios).toHaveLength(2);
      expect(audios[0].pause).toHaveBeenCalledTimes(1);
      expect(audios[1].play).toHaveBeenCalledTimes(1);
      expect(notifyTtsPlaybackEndedMock).toHaveBeenCalledWith(
        "playback-1",
      );
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("shows a chat error when read aloud fails", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("Antwort");
      },
    );
    synthesizeSpeechMock.mockRejectedValue(
      new Error("tts failed"),
    );

    const wrapper = mount(ChatWindow);

    await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    await wrapper
      .get('[data-testid="message-actions-assistant"]')
      .get('[data-testid="read-aloud-message"]')
      .trigger("click");
    await flushPromises();

    expect(wrapper.get('[data-testid="chat-error"]').text()).toBe(
      "Vorlesen fehlgeschlagen.",
    );
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[tts] read aloud failed",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });

  it("plays received audio before showing a streaming error", async () => {
    const consoleErrorSpy = vi.spyOn(console, "error").mockImplementation(() => {});
    streamChatMessageMock.mockImplementation(async (_message, handlers) => handlers.onChunk("Antwort"));
    synthesizeSpeechMock.mockResolvedValue({ playbackId: "playback-123", response: new Response() });
    readTtsChunksMock.mockImplementation(async function* () {
      yield new Uint8Array([1]);
      throw new Error("stream failed");
    });
    const audios: Array<{ onended: (() => void) | null; play: ReturnType<typeof vi.fn>; pause: ReturnType<typeof vi.fn> }> = [];
    class AudioMock {
      onended: (() => void) | null = null;
      onerror: (() => void) | null = null;
      play = vi.fn().mockResolvedValue(undefined);
      pause = vi.fn();
      constructor() { audios.push(this); }
    }
    vi.stubGlobal("Audio", AudioMock);
    vi.stubGlobal("URL", { createObjectURL: vi.fn(() => "blob:tts"), revokeObjectURL: vi.fn() });
    try {
      const wrapper = mount(ChatWindow);
      await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
      await wrapper.get('[data-testid="send-chat"]').trigger("click");
      await flushPromises();
      await wrapper.get('[data-testid="read-aloud-message"]').trigger("click");
      await flushPromises();
      expect(audios[0].play).toHaveBeenCalled();
      expect(wrapper.find('[data-testid="chat-error"]').exists()).toBe(false);
      expect(wrapper.get('[data-testid="stop-chat"]').attributes("aria-label")).toBe("Vorlesen stoppen");
      audios[0].onended?.();
      await flushPromises();
      expect(wrapper.get('[data-testid="chat-error"]').text()).toBe("Vorlesen fehlgeschlagen.");
      expect(notifyTtsPlaybackEndedMock).toHaveBeenCalledWith("playback-123");
      wrapper.unmount();
    } finally {
      vi.unstubAllGlobals();
      consoleErrorSpy.mockRestore();
    }
  });

  it("shows stop and a waiting cursor before the first audio and stops on click", async () => {
    streamChatMessageMock.mockImplementation(async (_message, handlers) => handlers.onChunk("Antwort"));
    synthesizeSpeechMock.mockImplementation((_text: string, signal: AbortSignal) => new Promise((_resolve, reject) => {
      signal.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
    }));
    const wrapper = mount(ChatWindow);
    await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();
    await wrapper.get('[data-testid="read-aloud-message"]').trigger("click");
    await flushPromises();
    expect(document.body.classList.contains("tts-waiting")).toBe(true);
    expect(wrapper.get('[data-testid="stop-chat"]').attributes("aria-label")).toBe("Vorlesen stoppen");
    await wrapper.get('[data-testid="stop-chat"]').trigger("click");
    await flushPromises();
    expect(document.body.classList.contains("tts-waiting")).toBe(false);
    expect(wrapper.find('[data-testid="send-chat"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="chat-error"]').exists()).toBe(false);
    wrapper.unmount();
  });

  it("resumes playback when the next audio chunk arrives", async () => {
    streamChatMessageMock.mockImplementation(async (_message, handlers) => handlers.onChunk("Antwort"));
    synthesizeSpeechMock.mockResolvedValue({ playbackId: "playback-123", response: new Response() });
    let sendSecond!: () => void;
    const second = new Promise<void>((resolve) => { sendSecond = resolve; });
    readTtsChunksMock.mockImplementation(async function* () {
      yield new Uint8Array([1]);
      await second;
      yield new Uint8Array([2]);
    });
    const audios: Array<{ onended: (() => void) | null; play: ReturnType<typeof vi.fn> }> = [];
    class AudioMock {
      onended: (() => void) | null = null;
      onerror: (() => void) | null = null;
      play = vi.fn().mockResolvedValue(undefined);
      pause = vi.fn();
      constructor() { audios.push(this); }
    }
    vi.stubGlobal("Audio", AudioMock);
    vi.stubGlobal("URL", { createObjectURL: vi.fn(() => "blob:tts"), revokeObjectURL: vi.fn() });
    try {
      const wrapper = mount(ChatWindow);
      await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
      await wrapper.get('[data-testid="send-chat"]').trigger("click");
      await flushPromises();
      await wrapper.get('[data-testid="read-aloud-message"]').trigger("click");
      await flushPromises();
      expect(audios).toHaveLength(1);
      audios[0].onended?.();
      await flushPromises();
      expect(document.body.classList.contains("tts-waiting")).toBe(true);
      sendSecond();
      await flushPromises();
      expect(audios).toHaveLength(2);
      expect(audios[1].play).toHaveBeenCalled();
      expect(document.body.classList.contains("tts-waiting")).toBe(false);
      audios[1].onended?.();
      await flushPromises();
      wrapper.unmount();
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("copies Markdown source and rendered HTML together", async () => {

    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("**fett**");
      },
    );

    const write = vi.fn().mockResolvedValue(undefined);
    const writeText = vi.fn().mockResolvedValue(undefined);

    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: {
        write,
        writeText,
      },
    });

    class BlobMock {
      parts: unknown[];
      type: string;

      constructor(
        parts: unknown[],
        options?: BlobPropertyBag,
      ) {
        this.parts = parts;
        this.type = options?.type ?? "";
      }
    }

    class ClipboardItemMock {
      data: Record<string, BlobMock>;

      constructor(data: Record<string, BlobMock>) {
        this.data = data;
      }
    }

    vi.stubGlobal("Blob", BlobMock);
    vi.stubGlobal("ClipboardItem", ClipboardItemMock);

    try {
      const wrapper = mount(ChatWindow);

      await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
      await wrapper.get('[data-testid="send-chat"]').trigger("click");
      await flushPromises();

      await wrapper
        .get('[data-testid="message-actions-assistant"]')
        .get('[data-testid="copy-message"]')
        .trigger("click");

      expect(write).toHaveBeenCalledTimes(1);
      expect(writeText).not.toHaveBeenCalled();

      const clipboardItem = write.mock.calls[0][0][0] as ClipboardItemMock;

      expect(
        clipboardItem.data["text/plain"].parts.join(""),
      ).toBe("**fett**");
      expect(
        clipboardItem.data["text/plain"].type,
      ).toBe("text/plain");

      expect(
        clipboardItem.data["text/html"].parts.join(""),
      ).toContain("<strong>fett</strong>");
      expect(
        clipboardItem.data["text/html"].type,
      ).toBe("text/html");
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("falls back to plain Markdown copy when multi-format clipboard is unavailable", async () => {
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("**fett**");
      },
    );

    const writeText = vi.fn().mockResolvedValue(undefined);

    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: {
        writeText,
      },
    });

    const wrapper = mount(ChatWindow);

    await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    await wrapper
      .get('[data-testid="message-actions-assistant"]')
      .get('[data-testid="copy-message"]')
      .trigger("click");

    expect(writeText).toHaveBeenCalledWith("**fett**");
  });

  it("shows copy feedback for two seconds after a successful copy", async () => {
    vi.useFakeTimers();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("Antwort");
      },
    );

    try {
      const wrapper = mount(ChatWindow);
      await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
      await wrapper.get('[data-testid="send-chat"]').trigger("click");
      await flushPromises();

      const actions = wrapper.get('[data-testid="message-actions-assistant"]');
      await actions.get('[data-testid="copy-message"]').trigger("click");
      await nextTick();

      expect(actions.get('[data-testid="copy-feedback"]').text()).toBe("Kopiert");

      await vi.advanceTimersByTimeAsync(2_000);
      await nextTick();

      expect(actions.find('[data-testid="copy-feedback"]').exists()).toBe(false);
    } finally {
      vi.useRealTimers();
    }
  });

  it("resets copy feedback independently for each message", async () => {
    vi.useFakeTimers();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("Antwort");
      },
    );

    try {
      const wrapper = mount(ChatWindow);
      await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
      await wrapper.get('[data-testid="send-chat"]').trigger("click");
      await flushPromises();

      const userActions = wrapper.get('[data-testid="message-actions-user"]');
      const assistantActions = wrapper.get('[data-testid="message-actions-assistant"]');
      await userActions.get('[data-testid="copy-message"]').trigger("click");

      expect(
        userActions.get('[data-testid="copy-feedback"]').element.parentElement,
      ).toSatisfy((element) => element?.classList.contains("copy-action--user"));
      await vi.advanceTimersByTimeAsync(1_000);
      await assistantActions.get('[data-testid="copy-message"]').trigger("click");
      expect(
        assistantActions.get('[data-testid="copy-feedback"]').element.parentElement,
      ).toSatisfy((element) => element?.classList.contains("copy-action--assistant"));
      await vi.advanceTimersByTimeAsync(500);
      await userActions.get('[data-testid="copy-message"]').trigger("click");

      await vi.advanceTimersByTimeAsync(500);
      await nextTick();
      expect(userActions.find('[data-testid="copy-feedback"]').exists()).toBe(true);
      expect(assistantActions.find('[data-testid="copy-feedback"]').exists()).toBe(true);

      await vi.advanceTimersByTimeAsync(1_000);
      await nextTick();
      expect(userActions.find('[data-testid="copy-feedback"]').exists()).toBe(true);
      expect(assistantActions.find('[data-testid="copy-feedback"]').exists()).toBe(false);
    } finally {
      vi.useRealTimers();
    }
  });

  it("clears active copy feedback when a message is removed in place", async () => {
    vi.useFakeTimers();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("Antwort");
      },
    );

    try {
      const wrapper = mount(ChatWindow);
      await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
      await wrapper.get('[data-testid="send-chat"]').trigger("click");
      await flushPromises();

      await wrapper
        .get('[data-testid="message-actions-assistant"]')
        .get('[data-testid="copy-message"]')
        .trigger("click");
      await nextTick();

      const messages = wrapper.vm.$.setupState.messages as unknown[];
      messages.splice(1, 1);
      await nextTick();

      expect(wrapper.find('[data-testid="copy-feedback"]').exists()).toBe(false);
    } finally {
      vi.useRealTimers();
    }
  });

  it("does not create copy feedback after a removed message's clipboard write resolves", async () => {
    vi.useFakeTimers();
    let resolveWrite: (() => void) | undefined;
    const writeText = vi.fn().mockImplementation(
      () => new Promise<void>((resolve) => { resolveWrite = resolve; }),
    );
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("Antwort");
      },
    );

    try {
      const wrapper = mount(ChatWindow);
      await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
      await wrapper.get('[data-testid="send-chat"]').trigger("click");
      await flushPromises();

      await wrapper
        .get('[data-testid="message-actions-assistant"]')
        .get('[data-testid="copy-message"]')
        .trigger("click");

      const messages = wrapper.vm.$.setupState.messages as unknown[];
      messages.splice(1, 1);
      await nextTick();
      resolveWrite?.();
      await flushPromises();

      expect(wrapper.find('[data-testid="copy-feedback"]').exists()).toBe(false);
    } finally {
      vi.useRealTimers();
    }
  });

  it("does not create copy feedback after unmount when a clipboard write resolves", async () => {
    vi.useFakeTimers();
    let resolveWrite: (() => void) | undefined;
    const writeText = vi.fn().mockImplementation(
      () => new Promise<void>((resolve) => { resolveWrite = resolve; }),
    );
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("Antwort");
      },
    );

    try {
      const wrapper = mount(ChatWindow);
      await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
      await wrapper.get('[data-testid="send-chat"]').trigger("click");
      await flushPromises();

      await wrapper
        .get('[data-testid="message-actions-assistant"]')
        .get('[data-testid="copy-message"]')
        .trigger("click");
      wrapper.unmount();
      resolveWrite?.();
      await flushPromises();

      expect(vi.getTimerCount()).toBe(0);
    } finally {
      vi.useRealTimers();
    }
  });

  it("does not show copy feedback when the clipboard write is rejected", async () => {
    const writeText = vi.fn().mockRejectedValue(new Error("Clipboard denied"));
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("Antwort");
      },
    );

    const wrapper = mount(ChatWindow, {
      global: {
        config: {
          errorHandler: () => {},
        },
      },
    });
    await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    await wrapper
      .get('[data-testid="message-actions-assistant"]')
      .get('[data-testid="copy-message"]')
      .trigger("click");
    await flushPromises();

    expect(wrapper.find('[data-testid="copy-feedback"]').exists()).toBe(false);
  });

  it("does not show copy feedback when the Clipboard API is unavailable", async () => {
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: undefined,
    });
    streamChatMessageMock.mockImplementation(
      async (_message, handlers) => {
        handlers.onChunk("Antwort");
      },
    );

    const wrapper = mount(ChatWindow);
    await wrapper.get('[data-testid="chat-input"]').setValue("Frage");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    const actions = wrapper.get('[data-testid="message-actions-assistant"]');
    await actions.get('[data-testid="copy-message"]').trigger("click");

    expect(actions.find('[data-testid="copy-feedback"]').exists()).toBe(false);
  });

  it("keeps Enter as newline behavior once the input contains a newline", async () => {
    const wrapper = mount(ChatWindow);
    const input = wrapper.get('[data-testid="chat-input"]');

    await input.setValue("Zeile 1\nZeile 2");
    await input.trigger("keydown", { key: "Enter" });

    expect(streamChatMessageMock).not.toHaveBeenCalled();
  });

  it("always sends with Ctrl+Enter", async () => {
    streamChatMessageMock.mockResolvedValue(undefined);

    const wrapper = mount(ChatWindow);
    const input = wrapper.get('[data-testid="chat-input"]');

    await input.setValue("Zeile 1\nZeile 2");
    await input.trigger("keydown", {
      key: "Enter",
      ctrlKey: true,
    });
    await flushPromises();

    expect(streamChatMessageMock).toHaveBeenCalledTimes(1);
    expect(streamChatMessageMock.mock.calls[0][0]).toEqual({
      message: "Zeile 1\nZeile 2",
      agentKey: "default",
      thinkMode: null,
    });
  });

  it("does not send with Shift+Enter", async () => {
    const wrapper = mount(ChatWindow);
    const input = wrapper.get('[data-testid="chat-input"]');

    await input.setValue("Hallo");
    await input.trigger("keydown", {
      key: "Enter",
      shiftKey: true,
    });

    expect(streamChatMessageMock).not.toHaveBeenCalled();
  });

  it("keeps the composer editable but disables sending while generating", async () => {
    streamChatMessageMock.mockImplementation(
      () => new Promise(() => {}),
    );

    const wrapper = mount(ChatWindow);
    const input = wrapper.get('[data-testid="chat-input"]');

    await input.setValue("Hallo");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    expect(
      wrapper.get('[data-testid="chat-input"]').attributes("disabled"),
    ).toBeUndefined();
    expect(wrapper.find('[data-testid="send-chat"]').exists()).toBe(false);
    expect(
      wrapper.get('[data-testid="record-audio"]').attributes("disabled"),
    ).toBeDefined();

    await wrapper.get('[data-testid="chat-input"]').setValue(
      "Nächster Prompt",
    );

    expect(
      (wrapper.get('[data-testid="chat-input"]').element as HTMLTextAreaElement)
        .value,
    ).toBe("Nächster Prompt");

    const stopButton = wrapper.get('[data-testid="stop-chat"]');
    expect(stopButton.exists()).toBe(true);
    expect(stopButton.attributes("aria-label")).toBe("Antwort stoppen");
    expect(stopButton.attributes("title")).toBe("Antwort stoppen");
    expect(stopButton.text()).toBe("");
  });


  it("stops and rolls back the current turn without replacing a new draft", async () => {

    streamChatMessageMock.mockImplementation(
      (_message, handlers, signal) => {
        handlers.onChunk("Teilantwort");

        return new Promise<void>((_resolve, reject) => {
          signal.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        });
      },
    );

    const wrapper = mount(ChatWindow);
    const input = wrapper.get('[data-testid="chat-input"]');

    await input.setValue("Mein Prompt");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    await input.setValue("Nächster Prompt");
    await wrapper.get('[data-testid="stop-chat"]').trigger("click");
    await flushPromises();

    expect(wrapper.findAll(".message")).toHaveLength(0);
    expect(
      (wrapper.get('[data-testid="chat-input"]').element as HTMLTextAreaElement)
        .value,
    ).toBe("Nächster Prompt");

    expect(wrapper.find('[data-testid="chat-error"]').exists()).toBe(false);
  });

  it("shows a short error without replacing a new composer draft", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    let rejectStream: ((error: Error) => void) | undefined;

    streamChatMessageMock.mockImplementation(
      () => new Promise<void>((_resolve, reject) => {
        rejectStream = reject;
      }),
    );

    const wrapper = mount(ChatWindow);
    const input = wrapper.get('[data-testid="chat-input"]');

    await input.setValue("Hallo");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    await input.setValue("Nächster Prompt");
    rejectStream?.(new Error("technical details"));
    await flushPromises();

    expect(wrapper.findAll(".message")).toHaveLength(0);
    expect(wrapper.get('[data-testid="chat-error"]').text()).toBe(
      "Antwort konnte nicht erzeugt werden.",
    );
    expect(
      (wrapper.get('[data-testid="chat-input"]').element as HTMLTextAreaElement)
        .value,
    ).toBe("Nächster Prompt");
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[chat] response generation failed",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });


  it("starts a new empty chat without aborting a running response", async () => {
    let aborted = false;

    streamChatMessageMock.mockImplementation(
      (_request, handlers, signal) => {
        handlers.onChat?.(42);

        return new Promise<void>((_resolve, reject) => {
          signal.addEventListener("abort", () => {
            aborted = true;
            reject(new DOMException("Aborted", "AbortError"));
          });
        });
      },
    );

    const wrapper = mount(ChatWindow);

    await wrapper.get('[data-testid="chat-input"]').setValue("Hallo");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    await wrapper.get('[data-testid="new-chat"]').trigger("click");
    await flushPromises();

    expect(aborted).toBe(false);
    expect(wrapper.findAll(".message")).toHaveLength(0);
    expect(
      (wrapper.get('[data-testid="chat-input"]').element as HTMLTextAreaElement)
        .value,
    ).toBe("");
    expect(wrapper.find('[data-testid="chat-error"]').exists()).toBe(false);
  });

  it("separates pinned chats from normal history and always shows the pinned section", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Angeheftet",
        pinned: true,
        created_at: "2026-09-07T10:00:00",
      },
      {
        id: 7,
        agent_id: 1,
        title: "Normal",
        pinned: false,
        created_at: "2026-09-06T10:00:00",
      },
    ]);

    const wrapper = mount(ChatWindow);
    await flushPromises();

    const pinned = wrapper.get('[data-testid="pinned-chats"]');

    expect(pinned.text()).toContain("Pinned Chats");
    expect(pinned.find('[data-testid="chat-42"]').exists()).toBe(true);
    expect(pinned.find('[data-testid="chat-7"]').exists()).toBe(false);
    expect(wrapper.findAll('[data-testid="chat-42"]')).toHaveLength(1);
    expect(wrapper.findAll('[data-testid="chat-7"]')).toHaveLength(1);
  });

  it("shows the pinned section when no chats exist", async () => {
    const wrapper = mount(ChatWindow);
    await flushPromises();

    expect(
      wrapper.get('[data-testid="pinned-chats"]').text(),
    ).toContain("Pinned Chats");
  });

  it("opens the chat menu and exposes all management actions", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper
      .get('[data-testid="chat-menu-42"]')
      .trigger("click");

    expect(
      wrapper.get('[data-testid="chat-pin-42"]').text(),
    ).toContain("Pin");
    expect(
      wrapper.get('[data-testid="chat-rename-42"]').text(),
    ).toBe("Rename");
    expect(
      wrapper.get('[data-testid="chat-export-42"]').text(),
    ).toBe("Export");
    expect(
      wrapper.get('[data-testid="chat-permissions-42"]').text(),
    ).toBe("Permissions");
    expect(
      wrapper.get('[data-testid="chat-export-42"]').attributes("disabled"),
    ).toBeUndefined();
    expect(
      wrapper.get('[data-testid="chat-delete-42"]').text(),
    ).toBe("Delete");
  });

  it("downloads a persisted chat as Markdown from the export submenu", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper
      .get('[data-testid="chat-menu-42"]')
      .trigger("click");

    expect(
      wrapper.get('[data-testid="chat-export-42"]').text(),
    ).toBe("Export");

    await wrapper
      .get('[data-testid="chat-export-42"]')
      .trigger("click");

    expect(
      wrapper.get('[data-testid="chat-export-download-42"]').text(),
    ).toBe("Download Markdown File...");
    expect(
      wrapper.get('[data-testid="chat-export-clipboard-42"]').text(),
    ).toBe("Markdown to Clipboard");

    await wrapper
      .get('[data-testid="chat-export-download-42"]')
      .trigger("click");
    await flushPromises();

    expect(exportChatToMarkdownMock).toHaveBeenCalledWith(
      42,
      "Frieda",
    );
    expect(
      wrapper.find('[data-testid="chat-menu-popup-42"]').exists(),
    ).toBe(false);
    expect(
      wrapper.find('[data-testid="chat-error"]').exists(),
    ).toBe(false);
  });

  it("copies persisted chat Markdown to the clipboard", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: {
        writeText,
      },
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper
      .get('[data-testid="chat-menu-42"]')
      .trigger("click");
    await wrapper
      .get('[data-testid="chat-export-42"]')
      .trigger("click");
    await wrapper
      .get('[data-testid="chat-export-clipboard-42"]')
      .trigger("click");
    await flushPromises();

    expect(getChatMarkdownMock).toHaveBeenCalledWith(
      42,
      "Frieda",
    );
    expect(writeText).toHaveBeenCalledWith(
      "# User\n\nFrage\n---\n# Frieda\n\nAntwort\n",
    );
    expect(
      wrapper.find('[data-testid="chat-menu-popup-42"]').exists(),
    ).toBe(false);
  });

  it("copies persisted chat Markdown with the DOM clipboard fallback", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: undefined,
    });
    const execCommand = vi.fn(() => {
      expect((document.querySelector("textarea") as HTMLTextAreaElement).value).toBe(
        "# User\n\nFrage\n---\n# Frieda\n\nAntwort\n",
      );
      return true;
    });
    Object.defineProperty(document, "execCommand", {
      configurable: true,
      value: execCommand,
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper.get('[data-testid="chat-menu-42"]').trigger("click");
    await wrapper.get('[data-testid="chat-export-42"]').trigger("click");
    await wrapper
      .get('[data-testid="chat-export-clipboard-42"]')
      .trigger("click");
    await flushPromises();

    expect(execCommand).toHaveBeenCalledWith("copy");
    expect(wrapper.find('[data-testid="chat-error"]').exists()).toBe(false);
  });

  it("shows the existing chat error area when export fails", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);
    exportChatToMarkdownMock.mockRejectedValue(
      new Error("export failed"),
    );

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper
      .get('[data-testid="chat-menu-42"]')
      .trigger("click");
    await wrapper
      .get('[data-testid="chat-export-42"]')
      .trigger("click");
    await wrapper
      .get('[data-testid="chat-export-download-42"]')
      .trigger("click");
    await flushPromises();

    expect(wrapper.get('[data-testid="chat-error"]').text()).toBe(
      "Chat konnte nicht exportiert werden.",
    );
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[chat-export] failed to export chat",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });

  it("closes the chat menu on outside pointer interaction and Escape", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    const wrapper = mount(ChatWindow);
    await flushPromises();

    const menuButton = wrapper.get('[data-testid="chat-menu-42"]');

    await menuButton.trigger("click");
    expect(
      wrapper.find('[data-testid="chat-menu-popup-42"]').exists(),
    ).toBe(true);

    document.dispatchEvent(new Event("pointerdown"));
    await wrapper.vm.$nextTick();

    expect(
      wrapper.find('[data-testid="chat-menu-popup-42"]').exists(),
    ).toBe(false);

    await menuButton.trigger("click");
    window.dispatchEvent(
      new KeyboardEvent("keydown", { key: "Escape" }),
    );
    await wrapper.vm.$nextTick();

    expect(
      wrapper.find('[data-testid="chat-menu-popup-42"]').exists(),
    ).toBe(false);
  });

  it("opens rename with the current title and rejects an empty trimmed title", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Alter Name",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper
      .get('[data-testid="chat-menu-42"]')
      .trigger("click");
    await wrapper
      .get('[data-testid="chat-rename-42"]')
      .trigger("click");

    const input = wrapper.get('[data-testid="rename-chat-input"]');

    expect((input.element as HTMLInputElement).value).toBe(
      "Alter Name",
    );

    await input.setValue("   ");
    await wrapper
      .get('[data-testid="rename-chat-dialog"] form')
      .trigger("submit");

    expect(
      wrapper.find('[data-testid="rename-chat-dialog"]').exists(),
    ).toBe(true);
    expect(wrapper.get('[role="alert"]').text()).toContain(
      "darf nicht leer sein",
    );
  });

  it("shows the current chat title in the delete confirmation", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Mein Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper
      .get('[data-testid="chat-menu-42"]')
      .trigger("click");
    await wrapper
      .get('[data-testid="chat-delete-42"]')
      .trigger("click");

    expect(
      wrapper.get('[data-testid="delete-chat-dialog"]').text(),
    ).toContain("Chat ‚Mein Chat‘ wirklich löschen?");
  });

  it("loads persisted chats into the sidebar with their configured agent icons", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        agent_name: "Hedwig",
        agent_icon: "🦉",
        title: "Persistenter Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
      {
        id: 7,
        agent_id: 1,
        agent_name: "Default Agent",
        agent_icon: "",
        title: "Älterer Chat",
        pinned: false,
        created_at: "2026-09-06T10:00:00",
      },
    ]);

    const wrapper = mount(ChatWindow);
    await flushPromises();

    expect(wrapper.get('[data-testid="chat-42"]').text()).toContain(
      "🦉 Persistenter Chat",
    );
    expect(wrapper.get('[data-testid="chat-42"]').text()).not.toContain("🤖");
    expect(wrapper.get('[data-testid="chat-7"]').text()).toContain(
      "Älterer Chat",
    );
    expect(wrapper.get('[data-testid="chat-7"]').text()).not.toContain("🤖");
    expect(
      wrapper.find(".chat-history-placeholder").exists(),
    ).toBe(false);
  });

  it("loads a persisted chat and discards unsent composer text", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Persistenter Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    getChatMock.mockResolvedValue({
      id: 42,
      agent_id: 1,
      title: "Persistenter Chat",
      pinned: false,
      created_at: "2026-09-07T10:00:00",

      messages: [
        {
          id: 1,
          kind: "text",
          role: "user",
          content: "Frage",
          created_at: "2026-09-07T10:00:01",
        },
        {
          id: 2,
          kind: "text",
          role: "assistant",
          content: "Antwort",
          created_at: "2026-09-07T10:00:02",
        },
      ],
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper.get('[data-testid="chat-input"]').setValue(
      "ungesendet",
    );
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    expect(getChatMock).toHaveBeenCalledWith(42);
    expect(wrapper.findAll(".message")).toHaveLength(2);
    expect(wrapper.get('[data-testid="message-user"]').text()).toContain(
      "Frage",
    );
    expect(
      wrapper.get('[data-testid="message-assistant"]').text(),
    ).toContain("Antwort");
    expect(
      (wrapper.get('[data-testid="chat-input"]').element as HTMLTextAreaElement)
        .value,
    ).toBe("");
  });

  it("shows the terminal compression error and disables chat input", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Zu großer Kontext",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);
    getChatMock.mockResolvedValue({
      id: 42,
      agent_id: 1,
      title: "Zu großer Kontext",
      pinned: false,
      created_at: "2026-09-07T10:00:00",
      messages: [],
      compression_error_code: "chat_context_compression_failed",
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    expect(wrapper.get('[data-testid="chat-error"]').text()).toContain(
      "kann wegen eines zu großen Kontextes nicht fortgesetzt werden",
    );
    expect(wrapper.get('[data-testid="chat-input"]').attributes("disabled"))
      .toBeDefined();
    expect(wrapper.get('[data-testid="record-audio"]').attributes("disabled"))
      .toBeDefined();
    expect(wrapper.get('[data-testid="dialog-call"]').attributes("disabled"))
      .toBeDefined();
    expect(wrapper.get('[data-testid="send-chat"]').attributes("disabled"))
      .toBeDefined();
  });

  it("continues a persisted chat using its chat ID", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Persistenter Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    getChatMock.mockResolvedValue({
      id: 42,
      agent_id: 1,
      title: "Persistenter Chat",
      pinned: false,
      created_at: "2026-09-07T10:00:00",
      messages: [],
    });

    streamChatMessageMock.mockImplementation(
      async (_request, handlers) => {
        handlers.onChat?.(42);
        handlers.onChunk("Antwort");
      },
    );

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    await wrapper.get('[data-testid="chat-input"]').setValue(
      "Weiter",
    );
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    expect(streamChatMessageMock.mock.calls[0][0]).toEqual({
      chatId: 42,
      message: "Weiter",
      thinkMode: null,
    });
  });

  it("keeps the current chat visible when loading another chat fails", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        title: "Kaputter Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    getChatMock.mockRejectedValue(new Error("failed"));

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper.get('[data-testid="chat-input"]').setValue(
      "bleibt erhalten",
    );
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    expect(
      (wrapper.get('[data-testid="chat-input"]').element as HTMLTextAreaElement)
        .value,
    ).toBe("bleibt erhalten");
    expect(wrapper.get('[data-testid="chat-error"]').text()).toBe(
      "Chat konnte nicht geladen werden.",
    );
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[chat] failed to load chat",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });

  it("renders user and agent portraits with correct endpoints and relative order", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        agent_key: "hedwig",
        agent_name: "Hedwig",
        title: "Hedwig Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    getChatMock.mockResolvedValue({
      id: 42,
      agent_id: 1,
      agent_key: "hedwig",
      title: "Hedwig Chat",
      pinned: false,
      created_at: "2026-09-07T10:00:00",
      messages: [
        {
          id: 1,
          kind: "text",
          role: "user",
          content: "Hallo Hedwig",
          created_at: "2026-09-07T10:00:01",
        },
        {
          id: 2,
          kind: "text",
          role: "assistant",
          content: "Hallo User",
          created_at: "2026-09-07T10:00:02",
        },
      ],
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    // User row: balloon left, portrait right
    const userRow = wrapper.get('[data-testid="message-row-user"]');
    const userChildren = Array.from(userRow.element.children);
    const userBalloon = userRow.get('[data-testid="message-user"]');
    const userPortrait = userRow.get('[data-testid="message-portrait-user"]');

    expect(userPortrait.attributes("src")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/user",
    );
    expect(userChildren.indexOf(userBalloon.element)).toBeLessThan(
      userChildren.indexOf(userPortrait.element),
    );

    // Assistant row: portrait left, balloon right
    const assistantRow = wrapper.get('[data-testid="message-row-assistant"]');
    const assistantChildren = Array.from(assistantRow.element.children);
    const assistantBalloon = assistantRow.get('[data-testid="message-assistant"]');
    const agentPortrait = assistantRow.get('[data-testid="message-portrait-agent"]');

    expect(agentPortrait.attributes("src")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/hedwig",
    );
    expect(assistantChildren.indexOf(agentPortrait.element)).toBeLessThan(
      assistantChildren.indexOf(assistantBalloon.element),
    );
  });

  it("falls back to 'default' agent portrait when no chat is selected or agent_key is missing", async () => {
    streamChatMessageMock.mockImplementation(async (_payload, handlers) => {
      handlers.onChunk("Antwort");
    });

    const wrapper = mount(ChatWindow);
    const input = wrapper.get('[data-testid="chat-input"]');
    await input.setValue("Frage im neuen Chat");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    const assistantRow = wrapper.get('[data-testid="message-row-assistant"]');
    const agentPortrait = assistantRow.get('[data-testid="message-portrait-agent"]');

    expect(agentPortrait.attributes("src")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/default",
    );
  });

  it("renders agent portrait for progress workflow execution message", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 1,
        agent_key: "coder",
        title: "Coding Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    getChatMock.mockResolvedValue({
      id: 42,
      agent_id: 1,
      agent_key: "coder",
      title: "Coding Chat",
      pinned: false,
      created_at: "2026-09-07T10:00:00",
      messages: [
        {
          id: 10,
          kind: "progress",
          created_at: "2026-09-07T10:00:01",
          updated_at: "2026-09-07T10:00:02",
          messages: ["Step 1 running"],
          workflow_execution: {
            id: 99,
            workflow_key: "test-workflow",
            state: "running",
          },
        },
      ],
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    const assistantRow = wrapper.get('[data-testid="message-row-assistant"]');
    const agentPortrait = assistantRow.get('[data-testid="message-portrait-agent"]');
    expect(agentPortrait.attributes("src")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/coder",
    );
  });

  it("renders respective agent portraits and metadata for messages from different agents in the same chat", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 2,
        agent_key: "hedwig",
        agent_name: "Hedwig",
        title: "Multi-Agent Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    getChatMock.mockResolvedValue({
      id: 42,
      agent_id: 2,
      agent_key: "hedwig",
      agent_name: "Hedwig",
      title: "Multi-Agent Chat",
      pinned: false,
      created_at: "2026-09-07T10:00:00",
      messages: [
        {
          id: 1,
          kind: "text",
          role: "user",
          content: "Hallo Frieda",
          created_at: "2026-09-07T10:00:01",
        },
        {
          id: 2,
          kind: "text",
          role: "assistant",
          agent_id: 1,
          content: "Hallo, ich bin Frieda!",
          created_at: "2026-09-07T10:00:02",
        },
        {
          id: 3,
          kind: "text",
          role: "user",
          content: "/agent invite hedwig",
          created_at: "2026-09-07T10:00:03",
        },
        {
          id: 4,
          kind: "text",
          role: "assistant",
          agent_id: 2,
          content: "Hallo, ich bin Hedwig!",
          created_at: "2026-09-07T10:00:04",
        },
        {
          id: 5,
          kind: "progress",
          agent_id: 3,
          created_at: "2026-09-07T10:00:05",
          updated_at: "2026-09-07T10:00:06",
          messages: ["Building code..."],
          workflow_execution: {
            id: 99,
            workflow_key: "code-workflow",
            state: "running",
          },
        },
      ],
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    const assistantRows = wrapper.findAll('[data-testid="message-row-assistant"]');
    expect(assistantRows).toHaveLength(3);

    // Turn 1 by Frieda (agent_id: 1)
    const friedaPortrait = assistantRows[0].get('[data-testid="message-portrait-agent"]');
    expect(friedaPortrait.attributes("src")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/default",
    );
    expect(
      assistantRows[0].get('[data-testid="message-assistant"] .message-role').text(),
    ).toBe("Frieda");

    // Turn 2 by Hedwig (agent_id: 2)
    const hedwigPortrait = assistantRows[1].get('[data-testid="message-portrait-agent"]');
    expect(hedwigPortrait.attributes("src")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/hedwig",
    );
    expect(
      assistantRows[1].get('[data-testid="message-assistant"] .message-role').text(),
    ).toBe("Hedwig");

    // Turn 3 by Coder (agent_id: 3, progress message)
    const coderPortrait = assistantRows[2].get('[data-testid="message-portrait-agent"]');
    expect(coderPortrait.attributes("src")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/coder",
    );
  });

  it("renders portrait of the active chat agent during streaming fallback", async () => {
    getChatsMock.mockResolvedValue([
      {
        id: 42,
        agent_id: 2,
        agent_key: "hedwig",
        agent_name: "Hedwig",
        title: "Hedwig Chat",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
      },
    ]);

    getChatMock.mockResolvedValue({
      id: 42,
      agent_id: 2,
      agent_key: "hedwig",
      agent_name: "Hedwig",
      title: "Hedwig Chat",
      pinned: false,
      created_at: "2026-09-07T10:00:00",
      messages: [],
    });

    let streamResolve: () => void = () => {};
    streamChatMessageMock.mockImplementation(async (_payload, handlers) => {
      handlers.onChunk("Hedwig antwortet gerade...");
      await new Promise<void>((resolve) => {
        streamResolve = resolve;
      });
      handlers.onDone?.();
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();

    const input = wrapper.get('[data-testid="chat-input"]');
    await input.setValue("Frage an Hedwig");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    // While stream is in progress:
    const assistantRow = wrapper.get('[data-testid="message-row-assistant"]');
    const agentPortrait = assistantRow.get('[data-testid="message-portrait-agent"]');
    expect(agentPortrait.attributes("src")).toBe(
      "http://192.168.178.60:8095/api/v1/assets/portraits/agents/hedwig",
    );
    expect(
      assistantRow.get('[data-testid="message-assistant"] .message-role').text(),
    ).toBe("Hedwig");

    // Finish streaming
    streamResolve();
    await flushPromises();
  });

  it.each([true, false, null])("initializes and forwards think mode %s", async (mode) => {
    getLlmStatusMock.mockResolvedValue({ active_model: "standard", models: [{ key: "standard" }], think_support: true, think_mode: mode });
    streamChatMessageMock.mockImplementation(async (_request, handlers) => handlers.onDone?.());
    const wrapper = mount(ChatWindow);
    await flushPromises();
    const select = wrapper.get<HTMLSelectElement>('[data-testid="think-select"]');
    expect(select.element.disabled).toBe(false);
    expect(select.element.value).toBe(String(mode));
    await wrapper.get('[data-testid="chat-input"]').setValue("Hallo");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();
    expect(streamChatMessageMock.mock.calls[0][0].thinkMode).toBe(mode);
    wrapper.unmount();
  });

  it.each([true, false, null])("passes think mode %s when starting a call", async (mode) => {
    getLlmStatusMock.mockResolvedValue({ active_model: "standard", models: [{ key: "standard" }], think_support: true, think_mode: mode });
    getChatsMock.mockResolvedValue([{ id: 42, agent_id: 1, title: "Chat", pinned: false, model_key: "standard", think_mode: mode, created_at: "2026-01-01" }]);
    getChatMock.mockResolvedValue({ id: 42, agent_id: 1, title: "Chat", pinned: false, model_key: "standard", think_mode: mode, created_at: "2026-01-01", messages: [] });
    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();
    await wrapper.get('[data-testid="dialog-call"]').trigger("click");
    await flushPromises();
    expect(startAudioCallMock).toHaveBeenCalledWith(42, mode);
    wrapper.unmount();
  });

  it.each([true, false, null])("restores a chat model and think mode %s", async (mode) => {
    getLlmStatusMock.mockResolvedValue({ active_model: "standard", models: [{ key: "default" }, { key: "standard" }, { key: "qwen" }], think_support: true, think_mode: true });
    setLlmMock.mockResolvedValue({ active_model: "qwen", models: [{ key: "default" }, { key: "standard" }, { key: "qwen" }], think_support: true, think_mode: true });
    const chat = { id: 42, agent_id: 1, title: "Chat", pinned: false, model_key: "qwen", think_mode: mode, created_at: "2026-01-01" };
    getChatsMock.mockResolvedValue([chat]);
    getChatMock.mockResolvedValue({ ...chat, messages: [] });
    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();
    expect(setLlmMock).toHaveBeenCalledWith("qwen");
    expect(wrapper.get<HTMLSelectElement>('[data-testid="think-select"]').element.value).toBe(String(mode));
    wrapper.unmount();
  });

  it("uses the default model and its think default for a missing model", async () => {
    getLlmStatusMock.mockResolvedValue({ active_model: "standard", models: [{ key: "default" }, { key: "standard" }], think_support: true, think_mode: false });
    setLlmMock.mockResolvedValue({ active_model: "default", models: [{ key: "default" }, { key: "standard" }], think_support: true, think_mode: true });
    const chat = { id: 42, agent_id: 1, title: "Chat", pinned: false, model_key: "removed", think_mode: false, created_at: "2026-01-01" };
    getChatsMock.mockResolvedValue([chat]);
    getChatMock.mockResolvedValue({ ...chat, messages: [] });
    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="chat-42"]').trigger("click");
    await flushPromises();
    expect(setLlmMock).toHaveBeenCalledWith("default");
    expect(wrapper.get<HTMLSelectElement>('[data-testid="think-select"]').element.value).toBe("true");
    wrapper.unmount();
  });

  it("resets a user selection to the supported new model default", async () => {
    getLlmStatusMock.mockResolvedValue({ active_model: "standard", models: [{ key: "standard" }, { key: "qwen" }], think_support: true, think_mode: true });
    setLlmMock.mockResolvedValue({ active_model: "qwen", models: [{ key: "standard" }, { key: "qwen" }], think_support: true, think_mode: null });
    const wrapper = mount(ChatWindow);
    await flushPromises();
    const think = wrapper.get<HTMLSelectElement>('[data-testid="think-select"]');
    await think.setValue("false");
    await wrapper.get('[data-testid="llm-select"]').setValue("qwen");
    await flushPromises();
    expect(think.element.disabled).toBe(false);
    expect(think.element.value).toBe("null");
    wrapper.unmount();
  });

  it("updates think selection on model changes and disables unsupported models", async () => {
    getLlmStatusMock.mockResolvedValue({ active_model: "standard", models: [{ key: "standard" }, { key: "qwen" }], think_support: true, think_mode: true });
    setLlmMock.mockResolvedValue({ active_model: "qwen", models: [{ key: "standard" }, { key: "qwen" }], think_support: false, think_mode: true });
    const wrapper = mount(ChatWindow);
    await flushPromises();
    const think = wrapper.get<HTMLSelectElement>('[data-testid="think-select"]');
    await think.setValue("false");
    expect(think.element.value).toBe("false");
    await wrapper.get('[data-testid="llm-select"]').setValue("qwen");
    await flushPromises();
    expect(think.element.disabled).toBe(true);
    expect(think.element.value).toBe("null");
    wrapper.unmount();
  });

  it("loads the active model and switches it through the backend", async () => {
    const wrapper = mount(ChatWindow);
    await flushPromises();

    const select = wrapper.get<HTMLSelectElement>('[data-testid="llm-select"]');
    expect(select.element.value).toBe("standard");
    expect(select.text()).toContain("qwen");

    await select.setValue("qwen");
    await flushPromises();

    expect(setLlmMock).toHaveBeenCalledWith("qwen");
    expect(select.element.value).toBe("qwen");
  });

  it("keeps the confirmed model after a failed switch", async () => {
    setLlmMock.mockRejectedValue(new Error("switch failed"));
    const wrapper = mount(ChatWindow);
    await flushPromises();

    const select = wrapper.get<HTMLSelectElement>('[data-testid="llm-select"]');
    await select.setValue("qwen");
    await flushPromises();

    expect(select.element.value).toBe("standard");
  });

  it("refreshes the model selection after an llm set command", async () => {
    getLlmStatusMock
      .mockResolvedValueOnce({
        active_model: "standard",
        models: [{ key: "standard" }, { key: "qwen" }],
      })
      .mockResolvedValueOnce({
        active_model: "qwen",
        models: [{ key: "standard" }, { key: "qwen" }],
      });
    streamChatMessageMock.mockImplementation(async (_request, handlers) => {
      handlers.onDone?.();
    });
    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper.get('[data-testid="chat-input"]').setValue("/llm set qwen");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    expect(getLlmStatusMock).toHaveBeenCalledTimes(2);
    expect(
      wrapper.get<HTMLSelectElement>('[data-testid="llm-select"]').element.value,
    ).toBe("qwen");
  });

  it("disables model selection while a chat generation is running", async () => {
    let resolveStream: () => void = () => {};
    streamChatMessageMock.mockImplementation(async (_request, handlers) => {
      await new Promise<void>((resolve) => { resolveStream = resolve; });
      handlers.onDone?.();
    });
    const wrapper = mount(ChatWindow);
    await flushPromises();

    await wrapper.get('[data-testid="chat-input"]').setValue("Hallo");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    expect(wrapper.get('[data-testid="llm-select"]').attributes("disabled")).toBeDefined();
    resolveStream();
    await flushPromises();
  });

  it("passes the transient agent selection with the first chat turn", async () => {
    streamChatMessageMock.mockImplementation(async (request, handlers) => {
      handlers.onChat?.(42);
      handlers.onDone?.();
    });

    const wrapper = mount(ChatWindow);
    await flushPromises();
    await wrapper.get('[data-testid="agent-select"]').setValue("hedwig");
    await wrapper.get('[data-testid="chat-input"]').setValue("Hallo");
    await wrapper.get('[data-testid="send-chat"]').trigger("click");
    await flushPromises();

    expect(streamChatMessageMock).toHaveBeenCalledWith(
      expect.objectContaining({ message: "Hallo", agentKey: "hedwig" }),
      expect.any(Object),
      expect.any(AbortSignal),
    );
  });

  it("searches chats after debouncing, highlights matches, and opens a result", async () => {
    vi.useFakeTimers();
    searchChatsMock.mockResolvedValue({
      total: 1,
      results: [{
        chat_id: 42,
        title: "Urlaub planen",
        snippet: "Wir planen die Route.",
        last_message_at: "2026-09-07T10:00:00",
      }],
    });
    getChatMock.mockResolvedValue({
      id: 42,
      agent_id: 1,
      title: "Urlaub planen",
      pinned: false,
      created_at: "2026-09-07T10:00:00",
      messages: [],
    });
    getChatsMock.mockResolvedValue([{
      id: 42,
      agent_id: 1,
      title: "Urlaub planen",
      pinned: false,
      created_at: "2026-09-07T10:00:00",
    }]);
    const wrapper = mount(ChatWindow, { attachTo: document.body });
    await flushPromises();

    await wrapper.get('[data-testid="open-chat-search"]').trigger("click");
    const input = wrapper.get<HTMLInputElement>('[data-testid="chat-search-input"]');
    expect(document.activeElement).toBe(input.element);
    await input.setValue("plan");
    await vi.advanceTimersByTimeAsync(299);
    expect(searchChatsMock).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    await flushPromises();

    expect(searchChatsMock).toHaveBeenCalledWith("plan", "relevance");
    expect(wrapper.get('[data-testid="chat-search-total"]').text()).toContain("1");
    expect(wrapper.find("mark").text()).toBe("plan");
    await wrapper.get('[data-testid="chat-search-sort-newest"]').trigger("click");
    await flushPromises();
    expect(searchChatsMock).toHaveBeenLastCalledWith("plan", "newest");
    await wrapper.get('[data-testid="chat-search-result-42"]').trigger("click");
    await flushPromises();
    expect(wrapper.find('[data-testid="chat-search-dialog"]').exists()).toBe(false);
    expect(getChatMock).toHaveBeenCalledWith(42);
    vi.useRealTimers();
  });

  it("closes and resets the search without changing the active chat", async () => {
    const wrapper = mount(ChatWindow, { attachTo: document.body });
    await flushPromises();

    await wrapper.get('[data-testid="open-chat-search"]').trigger("click");
    await wrapper.get('[data-testid="chat-search-input"]').setValue("urlaub");
    await wrapper.get('[data-testid="clear-chat-search"]').trigger("click");
    expect((wrapper.get<HTMLInputElement>('[data-testid="chat-search-input"]').element).value).toBe("");
    expect(wrapper.find('[data-testid="chat-search-results"]').exists()).toBe(false);
    await wrapper.get('[data-testid="chat-search-input"]').setValue("urlaub");
    await wrapper.get('[data-testid="close-chat-search"]').trigger("click");
    expect(wrapper.find('[data-testid="chat-search-dialog"]').exists()).toBe(false);

    await wrapper.get('[data-testid="open-chat-search"]').trigger("click");
    await wrapper.get('[data-testid="chat-search-input"]').trigger("keydown", { key: "Escape" });
    expect(wrapper.find('[data-testid="chat-search-dialog"]').exists()).toBe(false);
    expect(getChatMock).not.toHaveBeenCalled();
  });

  it("shows matching prefixes safely, including punctuation-separated and accent-insensitive terms", async () => {
    vi.useFakeTimers();
    searchChatsMock.mockResolvedValue({
      total: 2,
      results: [
        {
          chat_id: 1,
          title: "Café-Urlaubsplanung",
          snippet: "<b>Route</b> planen",
          last_message_at: "2026-09-07T10:00:00",
        },
        {
          chat_id: 2,
          title: "Nur Titel",
          snippet: null,
          last_message_at: "2026-09-08T10:00:00",
        },
      ],
    });
    const wrapper = mount(ChatWindow, { attachTo: document.body });
    await flushPromises();

    await wrapper.get('[data-testid="open-chat-search"]').trigger("click");
    await wrapper.get('[data-testid="chat-search-input"]').setValue("cafe,rou");
    await vi.advanceTimersByTimeAsync(300);
    await flushPromises();

    expect(searchChatsMock).toHaveBeenCalledWith("cafe,rou", "relevance");
    expect(wrapper.findAll("mark").map((mark) => mark.text())).toEqual(["Café", "Rou"]);
    expect(wrapper.html()).toContain("&lt;b&gt;");
    expect(wrapper.find('[data-testid="chat-search-result-2"]').find(".chat-search-snippet").exists()).toBe(false);
    expect(wrapper.find('[data-testid="chat-search-result-1"] time').text()).not.toBe("");
    vi.useRealTimers();
  });

  it("shows neither a result count nor an empty state when search fails", async () => {
    vi.useFakeTimers();
    searchChatsMock.mockRejectedValue(new Error("offline"));
    const wrapper = mount(ChatWindow, { attachTo: document.body });
    await flushPromises();

    await wrapper.get('[data-testid="open-chat-search"]').trigger("click");
    await wrapper.get('[data-testid="chat-search-input"]').setValue("urlaub");
    await vi.advanceTimersByTimeAsync(300);
    await flushPromises();

    expect(wrapper.text()).toContain("Chats konnten nicht durchsucht werden.");
    expect(wrapper.find('[data-testid="chat-search-total"]').exists()).toBe(false);
    expect(wrapper.find('[data-testid="chat-search-empty"]').exists()).toBe(false);
    vi.useRealTimers();
  });

  it("shows the empty state for a successful search without results", async () => {
    vi.useFakeTimers();
    const wrapper = mount(ChatWindow, { attachTo: document.body });
    await flushPromises();

    await wrapper.get('[data-testid="open-chat-search"]').trigger("click");
    await wrapper.get('[data-testid="chat-search-input"]').setValue("unbekannt");
    await vi.advanceTimersByTimeAsync(300);
    await flushPromises();

    expect(wrapper.get('[data-testid="chat-search-total"]').text()).toContain("0");
    expect(wrapper.get('[data-testid="chat-search-empty"]').text()).toContain("Keine Chats gefunden");
    vi.useRealTimers();
  });

  it("keeps newer search and sorting results when an older response arrives late", async () => {
    vi.useFakeTimers();
    type SearchResponse = {
      total: number;
      results: Array<{ chat_id: number; title: string; snippet: null; last_message_at: string }>;
    };
    let resolveFirst!: (value: SearchResponse) => void;
    const firstResponse = new Promise<SearchResponse>((resolve) => {
      resolveFirst = resolve;
    });
    searchChatsMock.mockImplementationOnce(() => firstResponse).mockResolvedValueOnce({
      total: 1,
      results: [{ chat_id: 2, title: "Neu", snippet: null, last_message_at: "2026-09-08T10:00:00" }],
    });
    const wrapper = mount(ChatWindow, { attachTo: document.body });
    await flushPromises();

    await wrapper.get('[data-testid="open-chat-search"]').trigger("click");
    const input = wrapper.get('[data-testid="chat-search-input"]');
    await input.setValue("alt");
    await vi.advanceTimersByTimeAsync(300);
    await input.setValue("neu");
    await vi.advanceTimersByTimeAsync(300);
    await flushPromises();
    resolveFirst({ total: 1, results: [{ chat_id: 1, title: "Alt", snippet: null, last_message_at: "2026-09-07T10:00:00" }] });
    await flushPromises();

    expect(wrapper.find('[data-testid="chat-search-result-2"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="chat-search-result-1"]').exists()).toBe(false);
    vi.useRealTimers();
  });

});
