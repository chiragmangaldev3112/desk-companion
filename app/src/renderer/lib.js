// Pure helpers (no DOM), shared by the window and the node tests.
const TAU = Math.PI * 2;
/** SVG path for an arc starting at 12 o'clock, clockwise, covering `frac` (0..1) of a circle of radius r. */
export function arcPath(r, frac) {
  frac = Math.max(0, Math.min(1, frac || 0));
  if (frac <= 0) return '';
  if (frac >= 0.9999) frac = 0.9999;
  const a = -Math.PI / 2 + frac * TAU;
  const x = r * Math.cos(a),
    y = r * Math.sin(a);
  return `M 0 ${-r} A ${r} ${r} 0 ${frac > 0.5 ? 1 : 0} 1 ${x.toFixed(2)} ${y.toFixed(2)}`;
}
/** RMS (0..1) of a time-domain byte buffer from an AnalyserNode (128 = silence). */
export function rms(bytes) {
  let s = 0;
  for (let i = 0; i < bytes.length; i++) {
    const v = (bytes[i] - 128) / 128;
    s += v * v;
  }
  return Math.sqrt(s / bytes.length);
}
/** Map RMS to a mouth-open value with a noise gate and attack/release smoothing. */
export function mouthTarget(level, prev, gate = 0.02, gain = 4.5) {
  const t = Math.min(1, Math.max(0, (level - gate) * gain));
  return t > prev ? prev + (t - prev) * 0.6 : prev + (t - prev) * 0.25;
}
/** Decide whether the window should ignore mouse events at a point. */
export function shouldIgnore(overHitElement, avatarAlpha) {
  return !(overHitElement || avatarAlpha > 10);
}
/** Float32 mono at srcRate -> little-endian Int16 PCM at 16 kHz (linear resample). */
export function toPcm16k(f32, srcRate) {
  const ratio = srcRate / 16000,
    n = Math.floor(f32.length / ratio),
    out = new Int16Array(n);
  for (let i = 0; i < n; i++) {
    const p = i * ratio,
      i0 = Math.floor(p),
      i1 = Math.min(i0 + 1, f32.length - 1),
      f = p - i0;
    const v = f32[i0] * (1 - f) + f32[i1] * f;
    out[i] = Math.max(-1, Math.min(1, v)) * 32767;
  }
  return out;
}
/** Energy-based utterance segmenter with adaptive noise floor. push(frame) returns a Float32Array when an utterance ends. */
export class Segmenter {
  constructor(o = {}) {
    this.sr = o.sr || 16000;
    this.preRoll = o.preRoll ?? 0.35;
    this.endSil = o.endSilence ?? 0.7;
    this.minLen = o.minLen ?? 0.5;
    this.maxLen = o.maxLen ?? 8;
    this.minThr = o.minThreshold ?? 0.02;
    this.mult = o.noiseMult ?? 4;
    this.floor = 0.004;
    this.reset();
  }
  reset() {
    this.pre = [];
    this.preN = 0;
    this.buf = [];
    this.n = 0;
    this.speaking = false;
    this.sil = 0;
    this.voiced = 0;
  }
  energy(f) {
    let s = 0;
    for (let i = 0; i < f.length; i++) s += f[i] * f[i];
    return Math.sqrt(s / f.length);
  }
  push(f) {
    const e = this.energy(f),
      dur = f.length / this.sr,
      thr = Math.max(this.minThr, this.floor * this.mult);
    const loud = e > thr;
    if (!this.speaking) {
      if (!loud) this.floor = this.floor * 0.97 + e * 0.03; // learn the room
      this.pre.push(f);
      this.preN += f.length;
      while (this.preN > this.preRoll * this.sr && this.pre.length > 1) this.preN -= this.pre.shift().length;
      if (loud) {
        this.speaking = true;
        this.buf = this.pre.slice();
        this.n = this.preN;
        this.pre = [];
        this.preN = 0;
        this.sil = 0;
        this.voiced = dur;
      }
      return null;
    }
    this.buf.push(f);
    this.n += f.length;
    if (loud) {
      this.sil = 0;
      this.voiced += dur;
    } else this.sil += dur;
    if (this.sil >= this.endSil || this.n / this.sr >= this.maxLen) {
      const tooLong = this.n / this.sr >= this.maxLen && this.sil < this.endSil;
      if (tooLong) this.floor = Math.max(this.floor, this.energy(f) * 0.8); // sustained loudness = ambient noise
      const ok = this.voiced >= this.minLen && !tooLong,
        out = new Float32Array(this.n);
      let o = 0;
      for (const b of this.buf) {
        out.set(b, o);
        o += b.length;
      }
      this.reset();
      return ok ? out : null;
    }
    return null;
  }
}
