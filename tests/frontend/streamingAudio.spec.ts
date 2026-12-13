import { afterEach, expect, it, vi } from "vitest";
import { StreamingAudio } from "../../frontend/src/services/streamingAudio";

afterEach(() => vi.unstubAllGlobals());

it("schedules consecutive chunks without gaps and waits for their playback", async () => {
  const sources: Array<{ onended: (() => void) | null; start: ReturnType<typeof vi.fn>; stop: ReturnType<typeof vi.fn> }> = [];
  let context!: { currentTime: number };
  vi.stubGlobal("AudioContext", class {
    currentTime = 1;
    destination = {};
    resume = vi.fn().mockResolvedValue(undefined);
    close = vi.fn().mockResolvedValue(undefined);
    decodeAudioData = vi.fn().mockResolvedValue({ duration: 1 });
    constructor() { context = this; }
    createBufferSource() {
      const source = { buffer: null, onended: null, connect: vi.fn(), disconnect: vi.fn(), start: vi.fn(), stop: vi.fn() };
      sources.push(source);
      return source;
    }
  });
  const waiting = vi.fn();
  const player = new StreamingAudio(waiting);
  await player.add(new Uint8Array([1]));
  context.currentTime = 2.03;
  await player.add(new Uint8Array([2]));
  expect(sources[0].start).toHaveBeenCalledWith(1.08);
  expect(sources[1].start).toHaveBeenCalledWith(2.08);
  const done = vi.fn();
  const finished = player.finish().then(done);
  sources[0].onended?.();
  await Promise.resolve();
  expect(done).not.toHaveBeenCalled();
  sources[1].onended?.();
  await finished;
  expect(done).toHaveBeenCalledOnce();
  player.stop();
});

it("stops every scheduled source and releases a waiting finish", async () => {
  const sources: Array<{ stop: ReturnType<typeof vi.fn> }> = [];
  vi.stubGlobal("AudioContext", class {
    currentTime = 0;
    destination = {};
    resume = vi.fn().mockResolvedValue(undefined);
    close = vi.fn().mockResolvedValue(undefined);
    decodeAudioData = vi.fn().mockResolvedValue({ duration: 1 });
    createBufferSource() {
      const source = { buffer: null, onended: null, connect: vi.fn(), disconnect: vi.fn(), start: vi.fn(), stop: vi.fn() };
      sources.push(source);
      return source;
    }
  });
  const player = new StreamingAudio(() => {});
  await player.add(new Uint8Array([1]));
  await player.add(new Uint8Array([2]));
  const finished = player.finish();
  player.stop();
  await finished;
  expect(sources.every((source) => source.stop.mock.calls.length === 1)).toBe(true);
});
