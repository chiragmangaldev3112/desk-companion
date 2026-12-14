import { ToolName } from '../../shared/constants.js';
import { $ } from '../util/dom.js';

const BY_STATE = {
  listening: ['listening', 'Listening…'],
  transcribing: ['hearing', 'Hearing you…'],
  thinking: ['thinking', 'Thinking'],
  looking: ['working', 'Working on it…'],
  speaking: ['speaking', 'Speaking'],
};

const TOOL_LABELS = {
  [ToolName.OPEN_APP]: 'Opening the app…',
  [ToolName.OPEN_URL]: 'Opening the page…',
  [ToolName.WEB_SEARCH]: 'Searching the web…',
  [ToolName.LOOK_AT_SCREEN]: 'Looking at your screen…',
  [ToolName.READ_CLIPBOARD]: 'Reading the clipboard…',
  [ToolName.SYSTEM_STATS]: 'Checking your system…',
  [ToolName.POMODORO]: 'Setting the timer…',
  [ToolName.REMEMBER]: 'Saving that…',
  [ToolName.RECALL]: 'Checking memory…',
  [ToolName.DRAFT_MESSAGE]: 'Drafting…',
  [ToolName.SEND_MESSAGE]: 'Preparing to send…',
  [ToolName.OPEN_PROJECT]: 'Opening the project…',
  [ToolName.ASK_CLAUDE]: 'Asking Claude…',
  [ToolName.WINDOW_CONTROL]: 'Controlling the window…',
};

export const WAITING_TEXT = 'Waiting for your OK — click or say yes / cancel';

/** The pill that always shows what he is doing. `source` supplies the live state it draws from. */
export class StatusPill {
  constructor(source) {
    this.source = source; // { state(), approvalOpen(), level() }
    this.element = $('pill');
    this.kind = '';
    this.toolText = '';
    this.awakeUntil = 0;
    this.awakeTotal = 20000;
    this.ackUntil = 0;
    setInterval(() => this.animate(), 80);
  }

  show(kind, text, ms) {
    this.kind = kind;
    this.element.dataset.k = kind;
    this.element.querySelector('.txt').textContent = text;
    this.element.classList.remove('hidden');
    clearTimeout(this.timer);
    if (ms) this.timer = setTimeout(() => this.kind === kind && this.sync(), ms);
  }

  /** Show the "Got it ✓" flash for a moment. */
  acknowledge(text) {
    this.ackUntil = Date.now() + 900;
    this.show('ack', text, 900);
  }

  useTool(name) {
    this.toolText = TOOL_LABELS[name] ?? `Using ${name}…`;
  }

  listenFor(seconds) {
    this.awakeUntil = Date.now() + seconds * 1000;
    this.awakeTotal = seconds * 1000;
  }

  sleep() {
    this.awakeUntil = 0;
  }

  stateChanged(state) {
    if (state !== 'looking') this.toolText = '';
    if (this.kind !== 'ack' || state !== 'idle') this.sync();
  }

  sync() {
    const state = this.source.state();
    if (Date.now() < this.ackUntil && state !== 'speaking') return; // let the flash finish
    if (this.source.approvalOpen() && state === 'idle') return this.show('hearing', WAITING_TEXT);
    if (BY_STATE[state]) {
      const [kind, text] = BY_STATE[state];
      return this.show(kind, kind === 'working' && this.toolText ? this.toolText : text);
    }
    if (this.awakeUntil > Date.now()) return this.show('followup', 'Listening — go ahead');
    this.kind = '';
    return this.element.classList.add('hidden');
  }

  animate() {
    const now = Date.now();
    if (['listening', 'followup', 'speaking'].includes(this.kind)) {
      const level = this.source.level(this.kind === 'speaking');
      this.element.querySelectorAll('.bars i').forEach((bar, i) => {
        bar.style.height = `${3 + level * 13 * (0.55 + 0.45 * Math.sin(now / 90 + i * 1.3))}px`;
      });
    }
    if (this.kind === 'followup') {
      const left = this.awakeUntil - now;
      if (left <= 0) this.sync();
      else this.element.querySelector('.cd u').style.width = `${Math.max(0, (left / this.awakeTotal) * 100)}%`;
    } else if (!this.kind && this.awakeUntil > now && this.source.state() === 'idle') this.sync();
  }
}
