import { nextTick } from "vue";
import { describe, expect, it, vi } from "vitest";

import {
  useTransientChat,
  type AudioStreamer,
  type ChatManagementClient,
  type ChatStreamer,
} from "../../frontend/src/composables/useTransientChat";


function deferred<T>() {
  let resolve!: (value: T) => void;

  const promise = new Promise<T>((promiseResolve) => {
    resolve = promiseResolve;
  });

  return {
    promise,
    resolve,
  };
}


const unusedChatStreamer: ChatStreamer = async () => {
  throw new Error("Text chat must not be used by dialog tests");
};


const unusedAudioStreamer: AudioStreamer = async () => {
  throw new Error("PTT audio must not be used by dialog tests");
};


const chatManagement: ChatManagementClient = {
  getChats: async () => [],
  getChat: async () => {
    throw new Error("getChat must not be used");
  },
  renameChat: async () => {
    throw new Error("renameChat must not be used");
  },
  setChatPinned: async () => {
    throw new Error("setChatPinned must not be used");
  },
  deleteChat: async () => {},
};


describe("useTransientChat dialog turns", () => {
  it("emits completed text sections while the response is still streaming", async () => {
    const firstSection = deferred<void>();
    const release = deferred<void>();
    const sections: string[] = [];
    const streamDialog: AudioStreamer = async (_messages, handlers) => {
      handlers.onChunk("Hallo!");
      handlers.onChunk(" Wie geht");
      handlers.onChunk(" es?\u201d");
      handlers.onChunk("  Gut. Noch eins!\n\nLetzter");
      firstSection.resolve(undefined);
      await release.promise;
      handlers.onChunk(" Rest");
      handlers.onDone?.();
    };
    const chat = useTransientChat(unusedChatStreamer, unusedAudioStreamer, chatManagement, streamDialog);
    const turn = chat.sendDialogAudio((text) => sections.push(text));

    await firstSection.promise;
    expect(sections).toEqual(["Hallo!", "Wie geht es?\u201d", "Gut.", "Noch eins!"]);
    expect(chat.messages.value[1].content).toBe("Hallo! Wie geht es?\u201d  Gut. Noch eins!\n\nLetzter");

    release.resolve(undefined);
    await turn;
    expect(sections).toEqual(["Hallo!", "Wie geht es?\u201d", "Gut.", "Noch eins!", "Letzter Rest"]);
    expect(chat.messages.value[1].content).toBe("Hallo! Wie geht es?\u201d  Gut. Noch eins!\n\nLetzter Rest");
  });

  it("does not emit the unfinished remainder when the stream fails", async () => {
    const sections: string[] = [];
    const streamDialog: AudioStreamer = async (_messages, handlers) => {
      handlers.onChunk("Fertig. Unvollständig");
      throw new Error("stream failed");
    };
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    try {
      const chat = useTransientChat(unusedChatStreamer, unusedAudioStreamer, chatManagement, streamDialog);
      await chat.sendDialogAudio((text) => sections.push(text));
      expect(sections).toEqual(["Fertig."]);
    } finally {
      error.mockRestore();
    }
  });

  it("keeps backend pending through transcript and clears it on assistant output", async () => {
    const transcriptSent = deferred<void>();
    const release = deferred<void>();

    const streamDialog: AudioStreamer = async (_messages, handlers) => {
      handlers.onProcessing?.();
      handlers.onTranscriptChunk?.("Hallo Flo");
      transcriptSent.resolve(undefined);
      await release.promise;
      handlers.onChunk("Guten Tag");
      handlers.onDone?.();
    };

    const chat = useTransientChat(
      unusedChatStreamer,
      unusedAudioStreamer,
      chatManagement,
      streamDialog,
    );

    const turn = chat.sendDialogAudio();
    await transcriptSent.promise;
    await nextTick();

    expect(chat.backendPending.value).toBe(true);
    expect(chat.isDialogProcessing.value).toBe(true);

    release.resolve(undefined);
    await turn;

    expect(chat.backendPending.value).toBe(false);
    expect(chat.isDialogProcessing.value).toBe(false);
  });

  it("clears backend pending when a listening dialog turn is aborted", async () => {
    const started = deferred<void>();
    const streamDialog: AudioStreamer = async (_messages, _handlers, signal) => {
      started.resolve(undefined);
      await new Promise<void>((_resolve, reject) => {
        signal.addEventListener("abort", () => {
          reject(new DOMException("Aborted", "AbortError"));
        });
      });
    };
    const chat = useTransientChat(
      unusedChatStreamer,
      unusedAudioStreamer,
      chatManagement,
      streamDialog,
    );

    const turn = chat.sendDialogAudio();
    await started.promise;
    expect(chat.backendPending.value).toBe(false);

    chat.abortDialogTurn();
    await turn;

    expect(chat.backendPending.value).toBe(false);
  });

  it("waits without reporting generation until the first response chunk", async () => {
    const started = deferred<void>();
    const releaseResponse = deferred<void>();

    const streamDialog: AudioStreamer = async (
      _messages,
      handlers,
    ) => {
      started.resolve(undefined);

      await releaseResponse.promise;

      handlers.onChunk("Hallo");
      handlers.onDone?.();
    };

    const chat = useTransientChat(
      unusedChatStreamer,
      unusedAudioStreamer,
      chatManagement,
      streamDialog,
    );

    const turn = chat.sendDialogAudio();

    await started.promise;
    await nextTick();

    expect(chat.isGenerating.value).toBe(false);
    expect(chat.isDialogResponding.value).toBe(false);
    expect(chat.messages.value).toEqual([]);

    releaseResponse.resolve(undefined);

    const result = await turn;
    await nextTick();

    expect(result).toEqual({
      assistantIndex: 1,
    });
    expect(chat.messages.value).toEqual([
      {
        role: "user",
        content: "🎤 Sprachnachricht",
        kind: "audio",
      },
      {
        role: "assistant",
        content: "Hallo",
      },
    ]);
    expect(chat.isGenerating.value).toBe(false);
    expect(chat.isDialogResponding.value).toBe(false);
  });


  it("marks a dialog turn as responding when the first chunk arrives", async () => {
    const chunkSent = deferred<void>();
    const finish = deferred<void>();

    const streamDialog: AudioStreamer = async (
      _messages,
      handlers,
    ) => {
      handlers.onChunk("Hallo");
      chunkSent.resolve(undefined);

      await finish.promise;

      handlers.onChunk(" Flo");
      handlers.onDone?.();
    };

    const chat = useTransientChat(
      unusedChatStreamer,
      unusedAudioStreamer,
      chatManagement,
      streamDialog,
    );

    const turn = chat.sendDialogAudio();

    await chunkSent.promise;
    await nextTick();

    expect(chat.isGenerating.value).toBe(true);
    expect(chat.isDialogResponding.value).toBe(true);
    expect(chat.messages.value).toEqual([
      {
        role: "user",
        content: "🎤 Sprachnachricht",
        kind: "audio",
      },
      {
        role: "assistant",
        content: "Hallo",
      },
    ]);

    finish.resolve(undefined);
    await turn;

    expect(chat.messages.value[1].content).toBe("Hallo Flo");
  });


  it("aborts a listening turn without creating chat messages", async () => {
    const started = deferred<void>();
    let receivedSignal: AbortSignal | undefined;

    const streamDialog: AudioStreamer = async (
      _messages,
      _handlers,
      signal,
    ) => {
      receivedSignal = signal;
      started.resolve(undefined);

      await new Promise<void>((_resolve, reject) => {
        signal.addEventListener("abort", () => {
          reject(new DOMException("Aborted", "AbortError"));
        });
      });
    };

    const chat = useTransientChat(
      unusedChatStreamer,
      unusedAudioStreamer,
      chatManagement,
      streamDialog,
    );

    const turn = chat.sendDialogAudio();

    await started.promise;

    chat.abortDialogTurn();
    await turn;

    expect(receivedSignal?.aborted).toBe(true);
    expect(chat.messages.value).toEqual([]);
    expect(chat.isGenerating.value).toBe(false);
    expect(chat.isDialogResponding.value).toBe(false);
    expect(chat.errorMessage.value).toBeUndefined();
  });


  it("does not abort the LLM response once a dialog turn is responding", async () => {
    const responding = deferred<void>();
    const finish = deferred<void>();
    let receivedSignal: AbortSignal | undefined;

    const streamDialog: AudioStreamer = async (
      _messages,
      handlers,
      signal,
    ) => {
      receivedSignal = signal;

      handlers.onChunk("Antwort");
      responding.resolve(undefined);

      await finish.promise;

      handlers.onDone?.();
    };

    const chat = useTransientChat(
      unusedChatStreamer,
      unusedAudioStreamer,
      chatManagement,
      streamDialog,
    );

    const turn = chat.sendDialogAudio();

    await responding.promise;

    chat.abortDialogTurn();

    expect(receivedSignal?.aborted).toBe(false);
    expect(chat.isDialogResponding.value).toBe(true);

    finish.resolve(undefined);
    await turn;

    expect(chat.messages.value[1].content).toBe("Antwort");
  });


  it("uses completed audio transcripts in the next dialog context", async () => {
    const contexts: Array<
      Array<{ role: "user" | "assistant"; content: string }>
    > = [];

    const streamDialog: AudioStreamer = async (
      messages,
      handlers,
    ) => {
      contexts.push(messages);

      handlers.onTranscriptChunk?.(
        contexts.length === 1
          ? "Erste Frage"
          : "Zweite Frage",
      );
      handlers.onChunk(
        contexts.length === 1
          ? "Erste Antwort"
          : "Zweite Antwort",
      );
      handlers.onDone?.();
    };

    const chat = useTransientChat(
      unusedChatStreamer,
      unusedAudioStreamer,
      chatManagement,
      streamDialog,
    );

    await chat.sendDialogAudio();
    await chat.sendDialogAudio();

    expect(contexts).toEqual([
      [],
      [
        {
          role: "user",
          content: "Erste Frage",
        },
        {
          role: "assistant",
          content: "Erste Antwort",
        },
      ],
    ]);
  });
});
