import { $, sleep } from '../util/dom.js';

/** Plays a scripted scenario for the video recorder and reports a timeline of what happened. */
export class DemoRunner {
  constructor(bridge, companion) {
    this.bridge = bridge;
    this.companion = companion; // { idle(), approval, typeAndSend(text), resetScreenControl(), pickPersona(id) }
    bridge.onDemoRun((steps) => this.run(steps));
  }

  ready() {
    setTimeout(() => this.bridge.demoReady(), 2500);
  }

  log(type, extra = {}) {
    this.bridge.demoLog({ t: Date.now(), type, ...extra });
  }

  audio(sentence) {
    this.bridge.demoAudio({ at: Date.now(), b64: sentence.audio }); // the moment the voice (and the lips) actually start
  }

  /** A white flash lets the editor find the exact video frame for a known clock time (lip-sync alignment). */
  async flash() {
    const overlay = document.createElement('div');
    overlay.style.cssText = 'position:fixed;inset:0;background:#fff;z-index:99999';
    document.body.append(overlay);
    await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    this.log('flash');
    await sleep(260);
    overlay.remove();
    await sleep(500);
  }

  /** Wait until the reply is over (or a card is waiting, which the next step handles). */
  async waitForIdle(quietMs, maxMs) {
    const end = Date.now() + maxMs;
    let since = 0;
    while (Date.now() < end) {
      await sleep(150);
      if (this.companion.approval.open && this.companion.silent()) return;
      if (this.companion.idle()) {
        since ||= Date.now();
        if (Date.now() - since >= quietMs) return;
      } else since = 0;
    }
  }

  async say(text) {
    this.log('say', { text });
    this.companion.resetScreenControl(); // every scene starts from "ask first"
    const input = $('text');
    input.focus();
    input.value = '';
    for (const char of text) {
      input.value += char;
      await sleep(38);
    }
    await sleep(350);
    this.companion.submit();
    await sleep(1500);
    await this.waitForIdle(1300, 70000);
  }

  async approve(label) {
    const end = Date.now() + 25000;
    while (Date.now() < end && !this.companion.approval.open) await sleep(150);
    await sleep(2200);
    this.companion.approval.press(label);
    this.log('approved');
    await sleep(1500);
    await this.waitForIdle(1500, 90000);
  }

  async step(step) {
    if (step.caption) this.log('caption', { text: step.caption });
    else if (step.mark) this.log('mark', { name: step.mark });
    else if (step.wait) await sleep(step.wait);
    else if (step.hide) {
      this.bridge.demoHide(step.hide);
      await sleep(600);
    } else if (step.persona) {
      this.companion.pickPersona(step.persona);
      await sleep(2200);
    } else if (step.say) await this.say(step.say);
    else if (step.approve) await this.approve(step.approve);
  }

  async run(steps) {
    await this.flash();
    this.log('start');
    for (const step of steps) await this.step(step);
    this.log('end');
    await sleep(600);
    await this.flash();
    await sleep(300);
    this.bridge.demoDone();
  }
}
