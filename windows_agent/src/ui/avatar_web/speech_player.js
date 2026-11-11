export class SpeechPlayer {
  constructor(sampleRate = 24000) {
    this.sampleRate = sampleRate;
    this.ctx = null;
    this.analyser = null;
    this.gain = null;
    this.sources = new Set();
    this.timers = new Set();
    this.nextTime = 0;
    this.buf = null;
  }

  ensure() {
    if (this.ctx) return;
    this.ctx = new (window.AudioContext || window.webkitAudioContext)();
    this.gain = this.ctx.createGain();
    this.gain.gain.value = 1.0;
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 512;
    this.gain.connect(this.analyser);
    this.analyser.connect(this.ctx.destination);
    this.buf = new Float32Array(this.analyser.fftSize);
  }

  get playing() {
    return this.sources.size > 0;
  }

  level() {
    if (!this.analyser || !this.playing) return 0;
    this.analyser.getFloatTimeDomainData(this.buf);
    let sum = 0;
    for (let i = 0; i < this.buf.length; i++) sum += this.buf[i] * this.buf[i];
    return Math.min(1, Math.sqrt(sum / this.buf.length) * 5.5);
  }

  decode(b64) {
    const bin = atob(b64);
    const n = bin.length >> 1;
    const audio = this.ctx.createBuffer(1, n, this.sampleRate);
    const ch = audio.getChannelData(0);
    for (let i = 0; i < n; i++) {
      let v = bin.charCodeAt(2 * i) | (bin.charCodeAt(2 * i + 1) << 8);
      if (v >= 32768) v -= 65536;
      ch[i] = v / 32768;
    }
    return audio;
  }

  later(fn, ms) {
    const id = setTimeout(() => { this.timers.delete(id); fn(); }, Math.max(0, ms));
    this.timers.add(id);
  }

  enqueue(chunk, onStart, onEnd) {
    this.ensure();
    if (this.ctx.state !== "running") this.ctx.resume();
    const audio = this.decode(chunk.pcm);
    const src = this.ctx.createBufferSource();
    src.buffer = audio;
    src.connect(this.gain);
    const startAt = Math.max(this.ctx.currentTime + 0.02, this.nextTime);
    this.nextTime = startAt + audio.duration + 0.08;
    this.sources.add(src);
    src.onended = () => {
      this.sources.delete(src);
      if (onEnd) onEnd();
    };
    src.start(startAt);
    this.later(() => onStart && onStart(), (startAt - this.ctx.currentTime) * 1000);
  }

  stop() {
    for (const id of this.timers) clearTimeout(id);
    this.timers.clear();
    for (const s of this.sources) {
      s.onended = null;
      try { s.stop(); } catch (e) { /* already stopped */ }
    }
    this.sources.clear();
    this.nextTime = 0;
  }
}
