import { mouthTarget, rms } from '../lib.js';
import { base64ToBytes } from '../util/encoding.js';

/** Plays spoken sentences in order and drives the lip-sync from what is actually playing. */
export class VoiceOutput {
  constructor(avatar, { onSpeak, onDrained, onAudioStart }) {
    this.avatar = avatar;
    this.onSpeak = onSpeak;
    this.onDrained = onDrained;
    this.onAudioStart = onAudioStart;
    this.context = new AudioContext();
    this.analyser = this.context.createAnalyser();
    this.analyser.fftSize = 512;
    this.analyser.connect(this.context.destination);
    this.samples = new Uint8Array(this.analyser.fftSize);
    this.playing = false;
    this.busy = false;
    this.source = null;
    this.quietUntil = 0; // the microphone ignores the room until then, so Atlas never hears himself
    this.reset();
  }

  get idle() {
    return !this.busy && this.queue.length === 0;
  }

  /** A new reply numbers its sentences from 0. */
  reset() {
    this.queue = [];
    this.pending = new Map();
    this.expected = 0;
  }

  enqueue(sentence) {
    // sentences cannot arrive out of order on one socket, but guard anyway
    this.pending.set(sentence.idx, sentence);
    while (this.pending.has(this.expected)) {
      this.queue.push(this.pending.get(this.expected));
      this.pending.delete(this.expected);
      this.expected++;
    }
    this.playNext();
  }

  stop() {
    this.reset();
    if (this.source) {
      this.source.onended = null;
      try {
        this.source.stop();
      } catch {
        /* already stopped */
      }
    }
    this.playing = this.busy = false;
    this.source = null;
  }

  async playNext() {
    if (this.busy) return;
    const sentence = this.queue.shift();
    if (!sentence) {
      this.onDrained();
      return;
    }
    this.busy = true;
    this.onSpeak(sentence);
    if (!sentence.audio) {
      this.busy = false;
      this.playNext();
      return;
    }
    try {
      if (this.context.state !== 'running') await this.context.resume();
      const buffer = await this.context.decodeAudioData(base64ToBytes(sentence.audio).buffer);
      this.source = this.context.createBufferSource();
      this.source.buffer = buffer;
      this.source.connect(this.analyser);
      this.playing = true;
      this.source.onended = () => {
        this.playing = this.busy = false;
        this.source = null;
        this.quietUntil = Date.now() + 700;
        this.playNext();
      };
      this.source.start();
      this.onAudioStart(sentence);
    } catch (error) {
      console.warn('audio decode failed', error);
      this.playing = this.busy = false;
      this.playNext();
    }
  }

  /** Called every frame: open the mouth as far as the current sound is loud. */
  animateMouth() {
    let level = 0;
    if (this.playing) {
      this.analyser.getByteTimeDomainData(this.samples);
      level = rms(this.samples);
    }
    this.avatar.setMouth(mouthTarget(level, this.avatar.mouth));
  }
}
