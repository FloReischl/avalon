import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  abortAudioRecording,
  deleteMessagesFollowing,
  getAgents,
  notifyTtsPlaybackEnded,
  readTtsChunks,
  searchChats,
  startAudioRecording,
  startAudioCall,
  streamAudioResponse,
  streamChatMessage,
  streamAdminLogs,
  synthesizeSpeech,
  synthesizeSpeechStreaming,
  setAgentBearerToken,
} from "../../frontend/src/services/backend";

describe("searchChats", () => {
  afterEach(() => vi.restoreAllMocks());

  it("sends query and sort with the current agent authentication", async () => {
    setAgentBearerToken("test-token");
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ total: 0, results: [] }), { status: 200 }),
    );

    await expect(searchChats("urlaub route", "newest")).resolves.toEqual({ total: 0, results: [] });
    expect(fetchMock).toHaveBeenCalledWith(
      "http://192.168.178.60:8095/api/v1/chats/search?q=urlaub+route&sort=newest",
      expect.objectContaining({ headers: expect.any(Headers) }),
    );
    expect((fetchMock.mock.calls[0][1]!.headers as Headers).get("Authorization")).toBe("Bearer test-token");
  });
});


function createStreamingResponse(parts: string[]): Response {
  const encoder = new TextEncoder();

  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const part of parts) {
        controller.enqueue(encoder.encode(part));
      }
      controller.close();
    },
  });

  return new Response(body, {
    status: 200,
    headers: {
      "Content-Type": "text/event-stream",
    },
  });
}

describe("tts", () => {
  beforeEach(() => setAgentBearerToken("test-token"));
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("reads fragmented streaming frames and reports a later error", async () => {
    const bytes = new Uint8Array([0, 0, 0, 3, 1, 2, 3, 255, 255, 255, 255, 0, 0, 0, 3, 98, 97, 100]);
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        for (const byte of bytes) controller.enqueue(new Uint8Array([byte]));
        controller.close();
      },
    });
    const response = new Response(body, { headers: { "X-Avalon-TTS-Playback-ID": "abc" } });
    vi.spyOn(globalThis, "fetch").mockResolvedValue(response);
    const result = await synthesizeSpeechStreaming("Hallo", new AbortController().signal);
    const chunks: Uint8Array[] = [];
    await expect((async () => {
      for await (const chunk of readTtsChunks(result.response)) chunks.push(chunk);
    })()).rejects.toThrow("bad");
    expect(chunks).toEqual([new Uint8Array([1, 2, 3])]);
    expect(fetch).toHaveBeenCalledWith("http://192.168.178.60:8095/api/v1/tts/streaming", expect.anything());
  });

  it("returns the WAV response as soon as headers and playback ID arrive", async () => {
    const response = new Response(
      new Blob(["wav"], { type: "audio/wav" }),
      {
        status: 200,
        headers: {
          "X-Avalon-TTS-Playback-ID": "playback-123",
        },
      },
    );

    vi.spyOn(globalThis, "fetch").mockResolvedValue(response);

    const result = await synthesizeSpeech(
      "Hallo Flo",
      new AbortController().signal,
      42,
    );

    expect(result).toEqual({
      playbackId: "playback-123",
      response,
    });
    expect(fetch).toHaveBeenCalledWith(
      "http://192.168.178.60:8095/api/v1/tts",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          text: "Hallo Flo",
          agent_id: 42,
        }),
      }),
    );
  });

  it("reports playback completion", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(null, { status: 204 }),
    );

    await notifyTtsPlaybackEnded("playback-123");

    expect(fetch).toHaveBeenCalledWith(
      "http://192.168.178.60:8095/api/v1/tts/playback-ended",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          playback_id: "playback-123",
        }),
      }),
    );
  });

  it("rejects a TTS response without playback ID", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(new Blob(["wav"]), { status: 200 }),
    );

    await expect(
      synthesizeSpeech(
        "Hallo",
        new AbortController().signal,
      ),
    ).rejects.toThrow("TTS response has no playback ID");
  });
});

describe("deleteMessagesFollowing", () => {
  beforeEach(() => setAgentBearerToken("test-token"));
  afterEach(() => vi.restoreAllMocks());

  it("deletes the selected message and following messages", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(null, { status: 204 }),
    );

    await deleteMessagesFollowing(42, 7);

    expect(fetch).toHaveBeenCalledWith(
      "http://192.168.178.60:8095/api/v1/chats/42/messages/7/following",
      expect.objectContaining({ method: "DELETE" }),
    );
  });

  it("rejects unsuccessful delete responses", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(null, { status: 409 }),
    );

    await expect(deleteMessagesFollowing(42, 7)).rejects.toThrow(
      "Message delete request failed with 409",
    );
  });
});

describe("streamChatMessage", () => {
  beforeEach(() => setAgentBearerToken("test-token"));
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it.each([true, false, "auto", null] as const)("serializes think mode %s for chat and call", async (mode) => {
    const fetchMock = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(createStreamingResponse(["event: done\ndata: {}\n\n"]))
      .mockResolvedValueOnce(new Response(JSON.stringify({ active: true }), { status: 200 }));
    await streamChatMessage({ message: "Hallo", thinkMode: mode }, { onChunk: () => {} }, new AbortController().signal);
    await startAudioCall(42, mode);
    expect(JSON.parse(fetchMock.mock.calls[0][1]!.body as string)).toEqual({ message: "Hallo", think_mode: mode });
    expect(JSON.parse(fetchMock.mock.calls[1][1]!.body as string)).toEqual({ chat_id: 42, think_mode: mode, agent_key: "default" });
  });

  it("forwards chunk events in order until done", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      createStreamingResponse([
        'event: chunk\ndata: {"text": "Hallo "}\n',
        '\nevent: chunk\ndata: {"text": "Flo"}\n\n',
        "event: done\ndata: {}\n\n",
      ]),
    );

    const chunks: string[] = [];

    await streamChatMessage(
      { message: "Hallo" },
      {
        onChunk: (text) => chunks.push(text),
      },
      new AbortController().signal,
    );

    expect(chunks).toEqual(["Hallo ", "Flo"]);
    expect(fetch).toHaveBeenCalledWith(
      "http://192.168.178.60:8095/api/v1/chat",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          message: "Hallo",
          think_mode: null,
        }),
      }),
    );
  });

  it("rejects an error event", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      createStreamingResponse([
        "event: error\ndata: {}\n\n",
      ]),
    );

    await expect(
      streamChatMessage(
        { message: "Hallo" },
        {
          onChunk: () => {},
        },
        new AbortController().signal,
      ),
    ).rejects.toThrow("Chat generation failed");
  });

  it("rejects a stream that ends without done", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      createStreamingResponse([
        'event: chunk\ndata: {"text": "Hallo"}\n\n',
      ]),
    );

    await expect(
      streamChatMessage(
        { message: "Hallo" },
        {
          onChunk: () => {},
        },
        new AbortController().signal,
      ),
    ).rejects.toThrow("Chat stream ended without done event");
  });

  it("controls capture and streams audio responses with context", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(createStreamingResponse([
        'event: chat\ndata: {"id": "42"}\n\n',
        'event: transcript_chunk\ndata: {"text": "Gesprochener Text"}\n\n',
        'event: chunk\ndata: {"text": "Hallo"}\n\n',
        "event: done\ndata: {}\n\n",
      ]))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));

    await startAudioRecording();
    const chunks: string[] = [];
    const transcriptChunks: string[] = [];
    const onChat = vi.fn();

    await streamAudioResponse(
      [{ role: "user", content: "Kontext" }],
      {
        onChat,
        onChunk: (text) => chunks.push(text),
        onTranscriptChunk: (text) => transcriptChunks.push(text),
      },
      new AbortController().signal,
      42,
    );
    await abortAudioRecording();

    expect(chunks).toEqual(["Hallo"]);
    expect(transcriptChunks).toEqual(["Gesprochener Text"]);
    expect(onChat).toHaveBeenCalledWith(42);
    expect(fetch).toHaveBeenNthCalledWith(
      2,
      "http://192.168.178.60:8095/api/v1/audio/recording/stop",
      expect.objectContaining({
        body: JSON.stringify({
          chat_id: 42,
          messages: [{ role: "user", content: "Kontext" }],
        }),
      }),
    );
  });
});

describe("getAgents", () => {
  beforeEach(() => setAgentBearerToken("test-token"));
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("fetches and returns the list of agents", async () => {
    const mockAgents = [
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
    ];

    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(mockAgents), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    const result = await getAgents();
    expect(result).toEqual(mockAgents);
    expect(fetch).toHaveBeenCalledWith(
      "http://192.168.178.60:8095/api/v1/agents",
      expect.objectContaining({
        headers: expect.any(Headers),
      }),
    );
  });

  it("throws an error when agent list request fails", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response("Internal Server Error", { status: 500 }),
    );

    await expect(getAgents()).rejects.toThrow(
      "Agent list request failed with 500",
    );
  });
});



describe("admin log stream", () => {
  afterEach(() => vi.restoreAllMocks());
  it("authenticates and parses split SSE records", async () => {
    setAgentBearerToken("test-token");
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(createStreamingResponse([
      'event: log\ndata: {"sequence":2,', '"line":"hello\\nworld"}\n\nevent: reset\ndata: {}\n\n',
    ]));
    const handlers = { onOpen: vi.fn(), onLog: vi.fn(), onReset: vi.fn() };
    const signal = new AbortController().signal;
    await streamAdminLogs(1, signal, handlers);
    expect(fetchMock).toHaveBeenCalledWith("http://192.168.178.60:8095/api/v1/admin/logs/stream?after=1", expect.objectContaining({ signal, headers: expect.any(Headers) }));
    expect((fetchMock.mock.calls[0][1]!.headers as Headers).get("Authorization")).toBe("Bearer test-token");
    expect(handlers.onOpen).toHaveBeenCalledOnce();
    expect(handlers.onLog).toHaveBeenCalledWith({ sequence: 2, line: "hello\nworld" });
    expect(handlers.onReset).toHaveBeenCalledOnce();
  });
});
