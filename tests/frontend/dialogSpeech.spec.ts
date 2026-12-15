import { beforeEach, describe, expect, it, vi } from "vitest";

const { synthesize, notify, read, add, finish, stop } = vi.hoisted(() => ({
  synthesize: vi.fn(), notify: vi.fn(), read: vi.fn(),
  add: vi.fn(), finish: vi.fn(), stop: vi.fn(),
}));

vi.mock("../../frontend/src/services/backend", () => ({
  synthesizeSpeechStreaming: synthesize,
  notifyTtsPlaybackEnded: notify,
  readTtsChunks: read,
}));
vi.mock("../../frontend/src/services/streamingAudio", () => ({
  StreamingAudio: class {
    add = add;
    finish = finish;
    stop = stop;
  },
}));

import { DialogSpeech } from "../../frontend/src/services/dialogSpeech";

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

describe("dialog speech", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    notify.mockResolvedValue(undefined);
    add.mockResolvedValue(undefined);
    finish.mockResolvedValue(undefined);
  });

  it("plays the first chunk before synthesis completes and serializes sections", async () => {
    const release = deferred<void>();
    const firstPlayed = deferred<void>();
    synthesize.mockImplementation(async (text: string) => ({ playbackId: text, response: text }));
    read.mockImplementation(async function* (response: string) {
      yield new Uint8Array([response === "first" ? 1 : 2]);
      if (response === "first") await release.promise;
    });
    add.mockImplementation(async () => { firstPlayed.resolve(undefined); });
    const speech = new DialogSpeech(() => {});
    speech.add("first");
    speech.add("second");
    await firstPlayed.promise;
    expect(synthesize).toHaveBeenCalledTimes(1);
    expect(add).toHaveBeenCalledWith(new Uint8Array([1]));
    release.resolve(undefined);
    await speech.finish();
    expect(synthesize.mock.calls.map(([text]) => text)).toEqual(["first", "second"]);
    expect(add.mock.calls.map(([chunk]) => chunk[0])).toEqual([1, 2]);
    expect(notify.mock.calls.map(([id]) => id)).toEqual(["first", "second"]);
  });

  it("does not play a late response after stop and releases its playback id", async () => {
    const response = deferred<{ playbackId: string; response: string }>();
    synthesize.mockReturnValue(response.promise);
    const speech = new DialogSpeech(() => {});
    speech.add("first");
    speech.add("second");
    speech.stop();
    response.resolve({ playbackId: "late", response: "late" });
    await speech.finish();
    expect(synthesize).toHaveBeenCalledTimes(1);
    expect(add).not.toHaveBeenCalled();
    expect(notify).toHaveBeenCalledWith("late");
  });

  it("stops active playback and discards later sections", async () => {
    const chunkPlayed = deferred<void>();
    const release = deferred<void>();
    synthesize.mockResolvedValue({ playbackId: "id", response: "first" });
    read.mockImplementation(async function* () {
      yield new Uint8Array([1]);
      await release.promise;
      yield new Uint8Array([2]);
    });
    add.mockImplementation(async () => { chunkPlayed.resolve(undefined); });
    const speech = new DialogSpeech(() => {});
    speech.add("first");
    await chunkPlayed.promise;
    speech.add("queued");
    speech.stop();
    speech.add("late");
    release.resolve(undefined);
    await speech.finish();
    expect(synthesize).toHaveBeenCalledTimes(1);
    expect(add).toHaveBeenCalledTimes(1);
    expect(stop).toHaveBeenCalled();
    expect(notify).toHaveBeenCalledWith("id");
  });

  it("plays received chunks and reports an error without starting later sections", async () => {
    synthesize.mockResolvedValue({ playbackId: "id", response: "first" });
    read.mockImplementation(async function* () {
      yield new Uint8Array([1]);
      throw new Error("stream failed");
    });
    const speech = new DialogSpeech(() => {});
    speech.add("first");
    speech.add("second");
    await expect(speech.finish()).rejects.toThrow("stream failed");
    expect(synthesize).toHaveBeenCalledTimes(1);
    expect(finish).toHaveBeenCalledOnce();
    expect(notify).toHaveBeenCalledWith("id");
  });
});
