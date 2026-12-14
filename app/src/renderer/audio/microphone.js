import { Segmenter, toPcm16k } from '../lib.js';
import { bytesToBase64 } from '../util/encoding.js';

const encodePcm = (samples, sampleRate) => bytesToBase64(new Uint8Array(toPcm16k(samples, sampleRate).buffer));

/** Hold-to-talk recording. */
export class PushToTalk {
  constructor({ onClip, onStart, onStop, onError }) {
    Object.assign(this, { onClip, onStart, onStop, onError });
    this.recorder = null;
    this.stream = null;
  }

  get recording() {
    return Boolean(this.recorder);
  }

  async start() {
    if (this.recorder) return;
    try {
      this.stream ??= await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    } catch (error) {
      this.onError(error);
      return;
    }
    const chunks = [];
    this.recorder = new MediaRecorder(this.stream);
    this.recorder.ondataavailable = (event) => chunks.push(event.data);
    this.recorder.onstop = () => this.finish(new Blob(chunks));
    this.recorder.start();
    this.onStart();
  }

  stop() {
    if (this.recorder?.state === 'recording') {
      this.recorder.stop();
      this.onStop();
    }
  }

  async finish(blob) {
    this.recorder = null;
    if (blob.size < 2000) return this.onClip(null);
    const audio = await new AudioContext().decodeAudioData(await blob.arrayBuffer());
    return this.onClip(encodePcm(audio.getChannelData(0), audio.sampleRate));
  }

  /** Stop recording without sending, and release the microphone. */
  release() {
    if (this.recorder) {
      this.recorder.onstop = null;
      try {
        this.recorder.stop();
      } catch {
        /* not recording */
      }
      this.recorder = null;
    }
    this.stream?.getTracks().forEach((track) => track.stop());
    this.stream = null;
  }
}

/** Always-on listening: cuts speech into clips; the backend discards any not addressed to us. */
export class WakeListener {
  constructor({ shouldIgnore, allowed, onClip, onChange, onError }) {
    Object.assign(this, { shouldIgnore, allowed, onClip, onChange, onError });
    this.on = false;
    this.level = 0;
  }

  async start() {
    if (this.on || !this.allowed()) return;
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
    } catch (error) {
      this.onError(error);
      return;
    }
    if (!this.allowed()) {
      stream.getTracks().forEach((track) => track.stop()); // switched off while the mic was opening
      return;
    }
    this.stream = stream;
    this.context = new AudioContext({ sampleRate: 16000 });
    const segmenter = new Segmenter({ sr: this.context.sampleRate });
    this.node = this.context.createScriptProcessor(2048, 1, 1);
    this.node.onaudioprocess = (event) => {
      if (this.shouldIgnore()) return segmenter.reset();
      const frame = new Float32Array(event.inputBuffer.getChannelData(0));
      this.level = this.level * 0.6 + segmenter.energy(frame) * 0.4;
      const utterance = segmenter.push(frame);
      if (utterance) this.onClip(encodePcm(utterance, this.context.sampleRate));
    };
    this.context.createMediaStreamSource(stream).connect(this.node);
    this.node.connect(this.context.destination); // needed for the node to run; its output is silent
    this.on = true;
    localStorage.setItem('wake', '1');
    this.onChange(true);
  }

  /** `remember: false` keeps the user's preference, for a temporary stop such as privacy mode. */
  stop({ remember = true } = {}) {
    if (!this.on) return;
    this.node.disconnect();
    this.stream.getTracks().forEach((track) => track.stop());
    this.context.close();
    this.on = false;
    if (remember) localStorage.setItem('wake', '0');
    this.onChange(false);
  }

  get wanted() {
    return localStorage.getItem('wake') !== '0'; // on by default
  }
}
