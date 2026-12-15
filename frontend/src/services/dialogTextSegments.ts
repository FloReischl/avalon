export class DialogTextSegments {
  private pending = "";

  constructor(private readonly onSegment: (text: string) => void) {}

  add(text: string): void {
    this.pending += text;
    const boundary = /(?:[.!?]["'»”’\)\]}]*(?=\s)|\r?\n)/;
    let match: RegExpExecArray | null;
    while ((match = boundary.exec(this.pending)) !== null) {
      const end = match.index + match[0].length;
      this.emit(this.pending.slice(0, end));
      this.pending = this.pending.slice(end);
    }
  }

  finish(): void {
    this.emit(this.pending);
    this.pending = "";
  }

  private emit(text: string): void {
    const segment = text.trim();
    if (segment) this.onSegment(segment);
  }
}
