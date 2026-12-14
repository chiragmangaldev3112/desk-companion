import { $ } from '../util/dom.js';

const EMOTION_TAG = /\[(neutral|happy|sad|angry|surprised)\]\s*/gi;

/** The text bubble above the character. */
export class Subtitle {
  constructor() {
    this.element = $('subtitle');
    this.reply = '';
  }

  show(text) {
    this.element.textContent = text;
    this.element.classList.remove('hidden');
  }

  /** Show what the user said; the next reply starts fresh. */
  showUser(text) {
    this.reply = '';
    this.show(text);
  }

  append(token) {
    this.reply += token;
    this.show(this.reply.replace(EMOTION_TAG, ''));
  }

  end() {
    this.reply = '';
  }
}

/** A short note at the top that fades by itself. */
export class Chip {
  constructor() {
    this.element = $('toolchip');
  }

  show(text) {
    this.element.textContent = text;
    this.element.classList.remove('hidden');
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.element.classList.add('hidden'), 4000);
  }
}

/** Confirmation card: nothing is sent or changed until a button is pressed. */
export class ApprovalCard {
  constructor(onAnswer) {
    this.element = $('approval');
    this.onAnswer = onAnswer;
  }

  get open() {
    return !this.element.classList.contains('hidden');
  }

  close() {
    this.element.classList.add('hidden');
  }

  /** @param {import('../../shared/constants.js').ApprovalMessage} message */
  show(message) {
    const title = document.createElement('b');
    title.textContent = message.title;
    const body = document.createElement('div');
    body.textContent = message.body;
    body.style.cssText = 'margin-top:4px;opacity:.9;user-select:text;white-space:pre-wrap';
    $('apptext').replaceChildren(title, body);
    const choices = message.buttons?.length ? message.buttons : [{ label: message.yes || 'Approve', value: 'yes' }];
    const buttons = [...choices, { label: 'Cancel', value: '' }].map((choice, i) => {
      const button = document.createElement('button');
      button.textContent = choice.label;
      if (i === 0) button.className = 'primary';
      button.onclick = () => {
        this.close();
        this.onAnswer(message.id, choice.value);
      };
      return button;
    });
    $('appbtns').replaceChildren(...buttons);
    this.element.classList.remove('hidden');
  }

  /** Press the button with this label (used by the demo recorder). */
  press(label) {
    [...$('appbtns').children].find((button) => button.textContent === label)?.click();
  }
}

/** The status rings are hidden unless toggled on, or a focus timer is running. */
export class HudToggle {
  constructor(hud) {
    this.hud = hud;
    this.wanted = localStorage.getItem('hud') === '1';
    this.running = false;
    $('hudbtn').onclick = () => {
      this.wanted = !this.wanted;
      localStorage.setItem('hud', this.wanted ? '1' : '0');
      this.apply();
    };
    this.apply();
  }

  telemetry(message) {
    this.hud.telemetry(message);
    this.running = Boolean(message.pomodoro?.running);
    this.apply();
  }

  apply() {
    $('hud').classList.toggle('off', !(this.wanted || this.running));
    $('hudbtn').classList.toggle('on', this.wanted);
  }
}
