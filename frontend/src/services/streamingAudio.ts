export class StreamingAudio {
  private readonly context = new AudioContext();
  private readonly resumed = this.context.resume();
  private readonly sources = new Set<AudioBufferSourceNode>();
  private nextStart = 0;
  private finished = false;
  private stopped = false;
  private resolveDone!: () => void;
  private readonly done = new Promise<void>((resolve) => { this.resolveDone = resolve; });

  constructor(private readonly onWaiting: (waiting: boolean) => void) {
    // The stream may be stopped before add() awaits the resume result.
    void this.resumed.catch(() => {});
  }

  async add(chunk: Uint8Array): Promise<void> {
    await this.resumed;
    const audio = await this.context.decodeAudioData(new Uint8Array(chunk).buffer);
    if (this.stopped) return;
    const source = this.context.createBufferSource();
    source.buffer = audio;
    source.connect(this.context.destination);
    const start = this.nextStart > this.context.currentTime
      ? this.nextStart
      : this.context.currentTime + 0.08;
    this.nextStart = start + audio.duration;
    this.sources.add(source);
    source.onended = () => {
      this.sources.delete(source);
      source.disconnect();
      if (this.sources.size === 0) {
        if (this.finished) this.resolveDone();
        else this.onWaiting(true);
      }
    };
    source.start(start);
    this.onWaiting(false);
  }

  async finish(): Promise<void> {
    this.finished = true;
    if (this.sources.size === 0) this.resolveDone();
    await this.done;
  }

  stop(): void {
    if (this.stopped) return;
    this.stopped = true;
    for (const source of this.sources) {
      source.onended = null;
      source.stop();
      source.disconnect();
    }
    this.sources.clear();
    this.resolveDone();
    void this.context.close();
  }
}
