// Mic capture: any input rate -> 16 kHz mono Int16, posted in ~100 ms chunks.
class CaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.ratio = sampleRate / 16000;
    this.pos = 0;
    this.out = new Int16Array(1600);
    this.n = 0;
  }
  process(inputs) {
    const ch = inputs[0][0];
    if (!ch) return true;
    while (this.pos < ch.length) {
      const i = Math.floor(this.pos);
      const s = Math.max(-1, Math.min(1, ch[i]));
      this.out[this.n++] = s < 0 ? s * 0x8000 : s * 0x7fff;
      if (this.n === this.out.length) {
        this.port.postMessage(this.out.buffer, [this.out.buffer]);
        this.out = new Int16Array(1600);
        this.n = 0;
      }
      this.pos += this.ratio;
    }
    this.pos -= ch.length;
    return true;
  }
}
registerProcessor("capture-processor", CaptureProcessor);

// Playback: 24 kHz Int16 chunks into a ring buffer. "clear" drops everything queued.
class PlaybackProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buf = new Float32Array(24000 * 180);
    this.r = 0;
    this.w = 0;
    this.ratio = 24000 / sampleRate;
    this.frac = 0;
    this.wasPlaying = false;
    this.port.onmessage = (e) => {
      if (e.data === "clear") { this.r = this.w; return; }
      const pcm = new Int16Array(e.data);
      for (let i = 0; i < pcm.length; i++) {
        this.buf[this.w] = pcm[i] / 32768;
        this.w = (this.w + 1) % this.buf.length;
      }
    };
  }
  process(_, outputs) {
    const out = outputs[0][0];
    const len = this.buf.length;
    for (let i = 0; i < out.length; i++) {
      if (this.r === this.w) { out[i] = 0; continue; }
      out[i] = this.buf[this.r];
      this.frac += this.ratio;
      while (this.frac >= 1 && this.r !== this.w) { this.r = (this.r + 1) % len; this.frac -= 1; }
    }
    const playing = this.r !== this.w;
    if (playing !== this.wasPlaying) { this.wasPlaying = playing; this.port.postMessage({ playing }); }
    return true;
  }
}
registerProcessor("playback-processor", PlaybackProcessor);
