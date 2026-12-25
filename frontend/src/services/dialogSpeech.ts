import { notifyTtsPlaybackEnded, readTtsChunks, synthesizeSpeechStreaming } from "./backend";
import { StreamingAudio } from "./streamingAudio";

/** One dialog response: ordered synthesis, shared playback and cancellation. */
export class DialogSpeech {
  private readonly queue: string[] = [];
  private readonly controller = new AbortController();
  private readonly playbackIds: string[] = [];
  private audio: StreamingAudio | undefined;
  private worker: Promise<void> | undefined;
  private stopped = false;
  private failed = false;
  private error: unknown;

  constructor(private readonly onWaiting: (waiting: boolean) => void) {}

  add(text: string): void {
    if (this.stopped || this.failed) return;
    this.queue.push(text);
    this.startWorker();
  }

  private startWorker(): void {
    if (this.worker) return;
    this.worker = this.drain().finally(() => {
      this.worker = undefined;
      if (this.queue.length && !this.stopped && !this.failed) this.startWorker();
    });
  }

  private async drain(): Promise<void> {
    try {
      while (this.queue.length && !this.stopped) {
        const text = this.queue.shift()!;
        const tts = await synthesizeSpeechStreaming(text, this.controller.signal);
        this.playbackIds.push(tts.playbackId);
        if (this.stopped) break;
        this.audio ??= new StreamingAudio(this.onWaiting);
        for await (const chunk of readTtsChunks(tts.response)) {
          if (this.stopped) break;
          await this.audio.add(chunk);
        }
      }
    } catch (error) {
      if (!this.stopped) {
        this.failed = true;
        this.error = error;
        this.queue.length = 0;
        this.controller.abort();
      }
    }
  }

  discardPending(): void {
    this.queue.length = 0;
  }

  stop(): void {
    this.stopped = true;
    this.queue.length = 0;
    this.controller.abort();
    this.audio?.stop();
  }

  async finish(): Promise<void> {
    try {
      while (this.worker) await this.worker;
      if (!this.stopped) await this.audio?.finish();
    } finally {
      this.audio?.stop();
      for (const id of this.playbackIds) {
        try {
          await notifyTtsPlaybackEnded(id);
        } catch (error) {
          console.error("[companion-call] failed to notify TTS playback end", error);
        }
      }
    }
    if (this.failed) throw this.error;
  }
}
