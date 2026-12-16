import { describe, expect, it, vi } from "vitest";

import {
  useTransientChat,
  type ChatManagementClient,
  type ChatStreamer,
} from "../../frontend/src/composables/useTransientChat";

function createChatManagement(
  overrides: Partial<ChatManagementClient> = {},
): ChatManagementClient {
  return {
    getChats: vi.fn().mockResolvedValue([]),
    getChat: vi.fn(),
    renameChat: vi.fn(),
    setChatPinned: vi.fn(),
    deleteChat: vi.fn(),
    ...overrides,
  };
}


describe("useTransientChat", () => {
  it("trims outgoing prompts and ignores whitespace-only input", async () => {
    const streamMessage = vi.fn().mockResolvedValue(undefined);
    const chat = useTransientChat(streamMessage, undefined, createChatManagement());
    chat.input.value = "  \n ";
    await chat.send();
    expect(streamMessage).not.toHaveBeenCalled();

    chat.input.value = "  Hallo\n Welt  \n";
    await chat.send();
    expect(streamMessage.mock.calls[0][0].message).toBe("Hallo\n Welt");
    expect(chat.messages.value[0].content).toBe("Hallo\n Welt");
  });
  it("keeps a newer chat-list refresh when an older request finishes later", async () => {
    let resolveFirst: ((value: Array<{ id: number; title: string; pinned: boolean; agent_id: number; created_at: string }>) => void) | undefined;
    const first = new Promise<Array<{ id: number; title: string; pinned: boolean; agent_id: number; created_at: string }>>((resolve) => {
      resolveFirst = resolve;
    });
    const newer = [{ id: 2, title: "Neu", pinned: false, agent_id: 1, created_at: "2026-01-01" }];
    const management = createChatManagement({
      getChats: vi.fn()
        .mockReturnValueOnce(first)
        .mockResolvedValueOnce(newer),
    });
    const chat = useTransientChat(undefined, undefined, management);

    const olderRefresh = chat.refreshChats();
    await chat.refreshChats();
    resolveFirst?.([{ id: 1, title: "Alt", pinned: false, agent_id: 1, created_at: "2026-01-01" }]);
    await olderRefresh;

    expect(chat.chatSummaries.value).toEqual(newer);
  });

  it("loads a fresh token for the effective agent before each chat switch", async () => {
    const management = createChatManagement({
      getChats: vi.fn().mockResolvedValue([
        { id: 1, title: "Direkt", pinned: false, agent_id: 11, agent_name: null, created_at: "2026-09-07T10:00:00" },
        { id: 2, title: "Agent", pinned: false, agent_id: 22, agent_name: "Research", created_at: "2026-09-07T10:00:00" },
      ]),
      getChat: vi.fn().mockImplementation((id: number) => Promise.resolve({
        id, title: `Chat ${id}`, pinned: false, agent_id: id === 1 ? 11 : 22,
        agent_name: id === 1 ? null : "Research", created_at: "2026-09-07T10:00:00", messages: [],
      })),
    });
    const loadAgentToken = vi.fn()
      .mockResolvedValueOnce("token-11")
      .mockResolvedValueOnce("token-22");
    const chat = useTransientChat(undefined, undefined, management, undefined, loadAgentToken);

    await chat.refreshChats();
    await chat.selectChat(1);
    await chat.selectChat(2);

    expect(loadAgentToken).toHaveBeenNthCalledWith(1, 11);
    expect(loadAgentToken).toHaveBeenNthCalledWith(2, 22);
    expect(loadAgentToken.mock.invocationCallOrder[0]).toBeLessThan(
      (management.getChat as ReturnType<typeof vi.fn>).mock.invocationCallOrder[0],
    );
  });

  it("locks a loaded chat with a terminal compression error", async () => {
    const streamMessage = vi.fn();
    const management = createChatManagement({
      getChat: vi.fn().mockResolvedValue({
        id: 42,
        title: "Zu groß",
        pinned: false,
        created_at: "2026-09-07T10:00:00",
        messages: [],
        compression_error_code: "chat_context_compression_failed",
      }),
      getChats: vi.fn().mockResolvedValue([{
        id: 42,
        title: "Zu groß",
        pinned: false,
        agent_id: 1,
        agent_name: null,
        created_at: "2026-09-07T10:00:00",
      }]),
    });
    const chat = useTransientChat(
      streamMessage,
      undefined,
      management,
      undefined,
      vi.fn().mockResolvedValue("token-1"),
    );

    await chat.refreshChats();
    await chat.selectChat(42);
    chat.input.value = "Nicht senden";
    await chat.send();

    expect(chat.isChatCompressionFailed.value).toBe(true);
    expect(chat.errorMessage.value).toBe(
      "Dieser Chat kann wegen eines zu großen Kontextes nicht fortgesetzt werden.",
    );
    expect(streamMessage).not.toHaveBeenCalled();
  });

  it("renames a chat only after the backend succeeds", async () => {
    const management = createChatManagement({
      getChats: vi.fn().mockResolvedValue([
        {
          id: 42,
          title: "Original",
          pinned: false,
          agent_id: 1,
          agent_name: null,
          created_at: "2026-09-07T10:00:00",
        },
      ]),
      renameChat: vi.fn().mockResolvedValue({
        id: 42,
        title: "Neuer Name",
        pinned: false,
        agent_id: 1,
        agent_name: null,
        created_at: "2026-09-07T10:00:00",
      }),
    });

    const chat = useTransientChat(
      undefined,
      undefined,
      management,
    );

    await chat.refreshChats();
    const result = await chat.renameChat(42, "Neuer Name");

    expect(result).toBe(true);
    expect(management.renameChat).toHaveBeenCalledWith(
      42,
      "Neuer Name",
    );
    expect(chat.chatSummaries.value[0].title).toBe("Neuer Name");
  });

  it("keeps the old title when renaming fails", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    const management = createChatManagement({
      getChats: vi.fn().mockResolvedValue([
        {
          id: 42,
          title: "Original",
          pinned: false,
          agent_id: 1,
          agent_name: null,
          created_at: "2026-09-07T10:00:00",
        },
      ]),
      renameChat: vi.fn().mockRejectedValue(
        new Error("failed"),
      ),
    });

    const chat = useTransientChat(
      undefined,
      undefined,
      management,
    );

    await chat.refreshChats();
    const result = await chat.renameChat(42, "Neuer Name");

    expect(result).toBe(false);
    expect(chat.chatSummaries.value[0].title).toBe("Original");
    expect(chat.errorMessage.value).toBe(
      "Chat konnte nicht umbenannt werden.",
    );
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[chat] failed to rename chat",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });

  it("updates pinned state only after the backend succeeds", async () => {
    const management = createChatManagement({
      getChats: vi.fn().mockResolvedValue([
        {
          id: 42,
          title: "Chat",
          pinned: false,
          agent_id: 1,
          agent_name: null,
          created_at: "2026-09-07T10:00:00",
        },
      ]),
      setChatPinned: vi.fn().mockResolvedValue({
        id: 42,
        title: "Chat",
        pinned: true,
        agent_id: 1,
        agent_name: null,
        created_at: "2026-09-07T10:00:00",
      }),
    });

    const chat = useTransientChat(
      undefined,
      undefined,
      management,
    );

    await chat.refreshChats();
    const result = await chat.setChatPinned(42, true);

    expect(result).toBe(true);
    expect(management.setChatPinned).toHaveBeenCalledWith(
      42,
      true,
    );
    expect(chat.chatSummaries.value[0].pinned).toBe(true);
  });

  it("keeps pinned state unchanged when updating it fails", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    const management = createChatManagement({
      getChats: vi.fn().mockResolvedValue([
        {
          id: 42,
          title: "Chat",
          pinned: false,
          agent_id: 1,
          agent_name: null,
          created_at: "2026-09-07T10:00:00",
        },
      ]),
      setChatPinned: vi.fn().mockRejectedValue(
        new Error("failed"),
      ),
    });

    const chat = useTransientChat(
      undefined,
      undefined,
      management,
    );

    await chat.refreshChats();
    const result = await chat.setChatPinned(42, true);

    expect(result).toBe(false);
    expect(chat.chatSummaries.value[0].pinned).toBe(false);
    expect(chat.errorMessage.value).toBe(
      "Pin-Status konnte nicht geändert werden.",
    );
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[chat] failed to update pin state",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });

  it("deletes a chat from local state after the backend succeeds", async () => {
    const management = createChatManagement({
      getChats: vi.fn().mockResolvedValue([
        {
          id: 42,
          title: "Chat",
          pinned: false,
          agent_id: 1,
          agent_name: null,
          created_at: "2026-09-07T10:00:00",
        },
      ]),
      getChat: vi.fn().mockResolvedValue({
        id: 42,
        title: "Chat",
        pinned: false,
        agent_id: 1,
        agent_name: null,
        created_at: "2026-09-07T10:00:00",
        messages: [
          {
            id: 1,
            role: "user",
            content: "Hallo",
            created_at: "2026-09-07T10:00:01",
          },
        ],
      }),
      deleteChat: vi.fn().mockResolvedValue(undefined),
    });

    const loadAgentToken = vi.fn().mockResolvedValue("agent-token");

    const chat = useTransientChat(
      undefined,
      undefined,
      management,
      undefined,
      loadAgentToken,
    );

    await chat.refreshChats();
    await chat.selectChat(42);

    const result = await chat.deleteChat(42);

    expect(result).toBe(true);
    expect(management.deleteChat).toHaveBeenCalledWith(42);
    expect(chat.chatSummaries.value).toEqual([]);
    expect(chat.selectedChatId.value).toBeUndefined();
    expect(chat.messages.value).toEqual([]);
    expect(chat.input.value).toBe("");
  });

  it("keeps a chat unchanged when deleting fails", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    const management = createChatManagement({
      getChats: vi.fn().mockResolvedValue([
        {
          id: 42,
          title: "Chat",
          pinned: false,
          agent_id: 1,
          agent_name: null,
          created_at: "2026-09-07T10:00:00",
        },
      ]),
      deleteChat: vi.fn().mockRejectedValue(
        new Error("failed"),
      ),
    });

    const chat = useTransientChat(
      undefined,
      undefined,
      management,
    );

    await chat.refreshChats();
    const result = await chat.deleteChat(42);

    expect(result).toBe(false);
    expect(chat.chatSummaries.value).toHaveLength(1);
    expect(chat.chatSummaries.value[0].id).toBe(42);
    expect(chat.errorMessage.value).toBe(
      "Chat konnte nicht gelöscht werden.",
    );
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[chat] failed to delete chat",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });

  it("adds the first user turn, accepts its chat ID and streams the response", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    const streamer: ChatStreamer = async (
      request,
      handlers,
    ) => {
      expect(request).toEqual({
        message: "Hallo",
      });

      handlers.onChat?.(42);
      handlers.onChunk("Hallo ");
      handlers.onChunk("Flo");
    };

    const management = createChatManagement({
      getChats: vi.fn().mockResolvedValue([]),
      getChat: vi.fn().mockRejectedValue(new Error("refresh failed")),
    });
    const chat = useTransientChat(streamer, undefined, management);
    chat.input.value = "Hallo";

    await chat.send();

    expect(chat.selectedChatId.value).toBe(42);
    expect(chat.messages.value).toEqual([
      {
        role: "user",
        content: "Hallo",
      },
      {
        role: "assistant",
        content: "Hallo Flo",
      },
    ]);
    expect(chat.input.value).toBe("");
    expect(chat.isGenerating.value).toBe(false);
    expect(chat.errorMessage.value).toBeUndefined();
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[chat] failed to refresh selected chat",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });

  it("rolls back the whole turn without overwriting a new composer draft on stop", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    let resolveStream: (() => void) | undefined;

    const streamer: ChatStreamer = async (
      _request,
      handlers,
      signal,
    ) => {
      handlers.onChat?.(42);
      handlers.onChunk("Teilantwort");

      await new Promise<void>((resolve, reject) => {
        resolveStream = resolve;

        signal.addEventListener("abort", () => {
          reject(new DOMException("Aborted", "AbortError"));
        });
      });
    };

    const management = createChatManagement({
      getChat: vi.fn().mockRejectedValue(new Error("refresh failed")),
    });
    const chat = useTransientChat(streamer, undefined, management);
    chat.input.value = "Zeile 1\nZeile 2";

    const sending = chat.send();

    await vi.waitFor(() => {
      expect(chat.messages.value[1]?.content).toBe("Teilantwort");
    });

    chat.input.value = "Nächster Prompt";
    chat.stop();

    expect(chat.messages.value).toEqual([]);
    expect(chat.input.value).toBe("Nächster Prompt");
    expect(chat.isGenerating.value).toBe(false);

    expect(chat.errorMessage.value).toBeUndefined();

    await sending;
    resolveStream?.();

    expect(chat.errorMessage.value).toBeUndefined();
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[chat] failed to refresh selected chat",
      expect.any(Error),
    );
    consoleErrorSpy.mockRestore();
  });

  it("rolls back and exposes a user-facing error without overwriting a new draft", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    let rejectStream: ((error: Error) => void) | undefined;

    const streamer: ChatStreamer = async (
      _request,
      handlers,
    ) => {
      handlers.onChat?.(42);
      handlers.onChunk("Teilantwort");

      await new Promise<void>((_resolve, reject) => {
        rejectStream = reject;
      });
    };

    const management = createChatManagement({
      getChat: vi.fn().mockRejectedValue(new Error("refresh failed")),
    });
    const chat = useTransientChat(streamer, undefined, management);
    chat.input.value = "Hallo";

    const sending = chat.send();

    await vi.waitFor(() => {
      expect(chat.messages.value[1]?.content).toBe("Teilantwort");
    });

    chat.input.value = "Nächster Prompt";
    rejectStream?.(new Error("technical details"));

    await sending;

    expect(chat.messages.value).toEqual([]);
    expect(chat.input.value).toBe("Nächster Prompt");
    expect(chat.isGenerating.value).toBe(false);
    expect(chat.errorMessage.value).toBe(
      "Antwort konnte nicht erzeugt werden.",
    );
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[chat] response generation failed",
      expect.any(Error),
    );
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[chat] failed to refresh selected chat",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });


  it("replaces an audio placeholder with the streamed transcript", async () => {
    const audioStreamer = vi.fn(async (_messages, handlers) => {
      handlers.onChat?.(42);
      handlers.onTranscriptChunk?.("Mein ");
      handlers.onChunk("**Hallo** ");
      handlers.onTranscriptChunk?.("Text");
      handlers.onChunk("Flo");
      handlers.onDone?.();
    });

    const chat = useTransientChat(undefined, audioStreamer);

    chat.messages.value.push(
      { role: "user", content: "Mein Name ist Flo." },
      { role: "assistant", content: "Hallo Flo." },
    );

    await chat.sendAudio();

    expect(audioStreamer.mock.calls[0][0]).toEqual([
      { role: "user", content: "Mein Name ist Flo." },
      { role: "assistant", content: "Hallo Flo." },
    ]);

    expect(chat.selectedChatId.value).toBe(42);
    expect(chat.messages.value.slice(-2)).toEqual([
      {
        role: "user",
        content: "Mein Text",
        kind: "audio",
      },
      {
        role: "assistant",
        content: "**Hallo** Flo",
      },
    ]);
  });

  it("keeps the audio placeholder when transcription fails", async () => {
    const audioStreamer = vi.fn(async (_messages, handlers) => {
      handlers.onTranscriptChunk?.("Teil");
      handlers.onTranscriptError?.();
      handlers.onChunk("Antwort");
      handlers.onDone?.();
    });
    const chat = useTransientChat(undefined, audioStreamer);

    await chat.sendAudio();

    expect(chat.messages.value).toEqual([
      {
        role: "user",
        content: "🎤 Sprachnachricht",
        kind: "audio",
      },
      {
        role: "assistant",
        content: "Antwort",
      },
    ]);
    expect(chat.errorMessage.value).toBeUndefined();
  });

  it("keeps an audio message when response generation fails", async () => {
    const consoleErrorSpy = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});

    const audioStreamer = vi.fn().mockRejectedValue(
      new Error("failed"),
    );
    const chat = useTransientChat(undefined, audioStreamer);

    await chat.sendAudio();

    expect(chat.messages.value).toEqual([
      {
        role: "user",
        content: "🎤 Sprachnachricht",
        kind: "audio",
      },
    ]);
    expect(chat.errorMessage.value).toBe(
      "Sprachantwort konnte nicht erzeugt werden.",
    );
    expect(consoleErrorSpy).toHaveBeenCalledWith(
      "[audio] response generation failed",
      expect.any(Error),
    );

    consoleErrorSpy.mockRestore();
  });
});
