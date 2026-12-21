import { AgentState, ClientMsg, ServerMsg } from '../shared/constants.js';
import { PushToTalk, WakeListener } from './audio/microphone.js';
import { VoiceOutput } from './audio/voice-output.js';
import { Avatar } from './avatar/avatar.js';
import { loadLive2D } from './avatar/live2d.js';
import { DemoRunner } from './demo/runner.js';
import { Connection } from './net/connection.js';
import { Hud } from './ui/hud.js';
import { ApprovalCard, Chip, HudToggle, Subtitle } from './ui/panels.js';
import { StatusPill, WAITING_TEXT } from './ui/status-pill.js';
import { WindowControls } from './ui/window-controls.js';
import { $ } from './util/dom.js';

const bridge = window.companion;

/** Wires the window together: the character, the sound, the panels and the backend connection. */
class CompanionApp {
  constructor(config, modelUrls) {
    this.config = config;
    this.modelUrls = modelUrls;
    this.state = AgentState.IDLE;
    this.awaitingDone = false;
    this.replyEnded = true;
    this.personas = {};
    this.chosenPersona = null;
    this.pendingGreet = false;
    this.screenControl = false;
    this.privacy = true; // nothing listens before the backend says privacy mode is off
    this.privacyWasShown = false;
    this.pomodoroOn = false;

    this.createStage();
    this.createPanels();
    this.createAudio();
    this.createConnection();
    this.bindControls();
    if (config.demo) this.demo = new DemoRunner(bridge, this.demoCompanion());
    this.connection.connect();
  }

  // ---------------- setup
  createStage() {
    this.stage = new PIXI.Application({
      view: $('stage'),
      resizeTo: window,
      transparent: true,
      antialias: true,
      resolution: Math.min(window.devicePixelRatio || 1, 1.5),
      autoDensity: true,
      preserveDrawingBuffer: true,
    });
    PIXI.live2d?.Live2DModel?.registerTicker(PIXI.Ticker);
    this.avatar = new Avatar(this.stage);
    this.hud = new Hud($('hud'));
    this.stage.ticker.add(() => {
      const dt = this.stage.ticker.deltaMS / 1000;
      this.avatar.update(dt);
      this.hud.update(dt);
      this.voice.animateMouth();
    });
    // smooth only while something is happening: a still avatar needs few frames (saves GPU, CPU and battery)
    let lastActivity = Date.now();
    const poke = () => {
      lastActivity = Date.now();
    };
    window.addEventListener('mousemove', poke);
    bridge.onCursor(poke);
    bridge.onCursor((cursor) => this.avatar.lookAt(cursor.x, cursor.y));
    this.stage.ticker.maxFPS = 30;
    setInterval(() => {
      const active = this.state !== AgentState.IDLE || this.controls.dragging || Date.now() - lastActivity < 2500;
      this.stage.ticker.maxFPS = active ? 30 : 12;
    }, 500);
  }

  createPanels() {
    this.subtitle = new Subtitle();
    this.chip = new Chip();
    this.hudToggle = new HudToggle(this.hud);
    this.approval = new ApprovalCard((id, value) => {
      this.connection.send(ClientMsg.APPROVE, { id, ok: Boolean(value) && value !== 'stop', value });
      this.pill.sync();
    });
    this.pill = new StatusPill({
      state: () => this.state,
      approvalOpen: () => this.approval.open,
      level: (speaking) => (speaking ? Math.min(1, this.avatar.mouth * 1.4 + 0.05) : Math.min(1, this.wake.level * 14)),
    });
    this.controls = new WindowControls(this.avatar, bridge, {
      demo: this.config.demo,
      onResize: (zoom) => this.chip.show(`↔ Size ${Math.round(zoom * 100)}%`),
    });
  }

  createAudio() {
    this.voice = new VoiceOutput(this.avatar, {
      onSpeak: (sentence) => {
        this.avatar.setEmotion(sentence.emotion);
        this.avatar.gesture();
        this.setState(AgentState.SPEAKING);
      },
      onDrained: () => this.awaitingDone && this.finishReply(),
      onAudioStart: (sentence) => this.demo?.audio(sentence),
    });
    this.talk = new PushToTalk({
      onClip: (data) => (data ? this.connection.send(ClientMsg.AUDIO, { data }) : this.setState(AgentState.IDLE)),
      onStart: () => {
        $('mic').classList.add('on');
        this.setState(AgentState.LISTENING);
      },
      onStop: () => {
        $('mic').classList.remove('on');
        this.setState(AgentState.TRANSCRIBING);
      },
      onError: (error) => this.subtitle.showUser(`⚠ Microphone unavailable: ${error.message}`),
    });
    this.wake = new WakeListener({
      allowed: () => !this.privacy,
      // ignore the room while recording or while Atlas talks, so he never triggers himself
      shouldIgnore: () =>
        this.talk.recording || this.voice.busy || this.state === AgentState.THINKING || Date.now() < this.voice.quietUntil,
      onClip: (data) => this.connection.send(ClientMsg.WAKE_AUDIO, { data }),
      onChange: (on) => $('ear').classList.toggle('on', on),
      onError: (error) => this.subtitle.showUser(`⚠ Wake word needs the microphone: ${error.message}`),
    });
  }

  createConnection() {
    this.connection = new Connection(this.config, () => bridge.config(), {
      [ServerMsg.HELLO]: (m) => this.onHello(m),
      [ServerMsg.PERSONA]: (m) => this.onPersona(m),
      [ServerMsg.PRIVACY]: (m) => this.applyPrivacy(Boolean(m.on)),
      [ServerMsg.TELEMETRY]: (m) => this.hudToggle.telemetry(m),
      [ServerMsg.STATE]: (m) => this.onServerState(m.state),
      [ServerMsg.WAKE]: (m) => this.onWake(m),
      [ServerMsg.TRANSCRIPT]: (m) => this.onTranscript(m.text),
      [ServerMsg.REPLY_START]: () => this.voice.reset(),
      [ServerMsg.TOKEN]: (m) => {
        this.replyEnded = false;
        this.subtitle.append(m.text);
      },
      [ServerMsg.SENTENCE]: (m) => {
        this.replyEnded = false;
        this.voice.enqueue(m);
      },
      [ServerMsg.DONE]: () => this.onDone(),
      [ServerMsg.TOOL]: (m) => this.onTool(m.name),
      [ServerMsg.APPROVAL]: (m) => {
        this.approval.show(m);
        this.pill.show('hearing', WAITING_TEXT);
      },
      [ServerMsg.MARKER]: (m) => {
        bridge.marker({ x: m.x, y: m.y, label: m.label });
        this.demo?.log('marker');
      },
      [ServerMsg.LANGUAGE]: (m) => this.chip.show(`🌐 ${m.name}`),
      [ServerMsg.SCREEN_CONTROL]: (m) => this.showScreenControl(Boolean(m.on)),
      [ServerMsg.WATCH]: (m) => this.showWatch(Boolean(m.on)),
      [ServerMsg.ANNOTATE]: (m) => bridge.annotate(m.items),
      [ServerMsg.AWAKE]: (m) => this.pill.listenFor(m.seconds),
      [ServerMsg.SLEEP]: () => this.pill.sleep(),
      [ServerMsg.ERROR]: (m) => this.subtitle.show(`⚠ ${m.message}`),
      [ServerMsg.QUIT]: () => {
        this.subtitle.show('👋 Shutting down');
        setTimeout(() => bridge.quit(), 600);
      },
    });
    this.connection.onOpen = () => this.chosenPersona && this.connection.send(ClientMsg.PERSONA, { id: this.chosenPersona });
  }

  // ---------------- state
  setState(state) {
    this.state = state;
    this.hud.setState(state);
    this.pill.stateChanged(state);
  }

  acknowledge(text = 'Got it ✓') {
    this.avatar.react();
    if (this.state === AgentState.IDLE) {
      this.state = AgentState.THINKING;
      this.hud.setState(AgentState.THINKING);
    }
    this.pill.acknowledge(text);
  }

  /** The reply has been spoken: tell the backend, which may open the follow-up window. */
  finishReply() {
    this.setState(AgentState.IDLE);
    if (this.replyEnded) return;
    this.replyEnded = true;
    this.connection.send(ClientMsg.SPEECH_END);
  }

  // ---------------- messages from the backend
  async onHello(message) {
    const select = $('persona');
    select.replaceChildren(...Object.entries(message.personas).map(([id, persona]) => new Option(persona.name, id)));
    this.personas = message.personas;
    if (message.cloud) this.chip.show(`☁ ${message.provider}: ${message.model}`);
    // the window is the source of truth: after a reconnect, re-assert the character the user picked
    const chosen = this.chosenPersona;
    if (chosen && chosen !== message.persona && this.personas[chosen]) {
      select.value = chosen;
      this.connection.send(ClientMsg.PERSONA, { id: chosen });
      if (!this.avatar.personaId) await this.loadCharacter(chosen);
      return;
    }
    this.chosenPersona = select.value = message.persona;
    setTimeout(() => this.sendGreet(), 1500);
    this.demo?.ready();
    await this.loadCharacter(message.persona);
  }

  loadCharacter(id) {
    return this.avatar.load(id, this.personas[id].tint, this.modelUrls);
  }

  async onPersona({ id }) {
    const { name } = this.personas[id];
    this.chosenPersona = $('persona').value = id;
    this.chip.show(`🔄 ${name}`);
    this.voice.stop();
    await this.loadCharacter(id);
    this.acknowledge(`Hi, ${name}`);
  }

  onServerState(state) {
    if (state !== AgentState.IDLE || this.voice.idle) this.setState(state);
    this.awaitingDone = state === AgentState.IDLE;
  }

  onWake(message) {
    if (message.waiting) this.pill.show('followup', 'Yes? — go ahead');
    else this.acknowledge();
    this.subtitle.showUser(message.waiting ? '👂 Yes? …' : `👂 ${message.heard}`);
    this.voice.stop();
    this.setState(AgentState.LISTENING);
    $('ear').classList.add('heard');
    setTimeout(() => $('ear').classList.remove('heard'), 1500);
  }

  onTranscript(text) {
    if (!text) return;
    this.subtitle.showUser(`🎙 ${text}`);
    this.acknowledge();
  }

  onTool(name) {
    $('stopbtn').classList.toggle('hidden', !String(name).startsWith('screen'));
    this.chip.show(`⚙ ${name}`);
    this.pill.useTool(name);
    this.setState(AgentState.LOOKING);
  }

  onDone() {
    $('stopbtn').classList.add('hidden');
    this.awaitingDone = true;
    if (this.voice.idle) this.finishReply();
    this.subtitle.end();
  }

  // ---------------- controls
  bindControls() {
    const input = $('text');
    input.addEventListener('keydown', (e) => e.key === 'Enter' && this.submit());
    window.addEventListener('keydown', (e) => e.key === 'Escape' && this.interrupt());
    $('persona').onchange = (e) => {
      this.voice.stop();
      this.pickPersona(e.target.value);
    };
    $('look').onclick = () => {
      this.voice.stop();
      this.acknowledge('On it');
      this.subtitle.showUser('👁 Looking…');
      this.connection.send(ClientMsg.LOOK);
    };
    $('pomo').onclick = () => {
      this.pomodoroOn = !this.pomodoroOn;
      $('pomo').classList.toggle('active', this.pomodoroOn);
      this.connection.send(ClientMsg.POMODORO, { action: this.pomodoroOn ? 'start' : 'stop', minutes: 25 });
    };
    $('quit').onclick = () => bridge.quit();
    $('screenbtn').onclick = () => {
      this.setScreenControl(!this.screenControl);
      this.chip.show(`🖱 Screen control ${this.screenControl ? 'ON' : 'OFF'}`);
    };
    const emergencyStop = () => {
      this.interrupt();
      this.setScreenControl(false);
      this.chip.show('⏹ Stopped');
    };
    $('stopbtn').onclick = emergencyStop;
    bridge.onEmergencyStop(emergencyStop);
    $('mic').addEventListener('mousedown', () => this.startTalking());
    window.addEventListener('mouseup', () => this.talk.stop());
    bridge.onHotkeyTalk(() => (this.talk.recording ? this.talk.stop() : this.startTalking()));
    $('ear').onclick = () => (this.wake.on ? this.wake.stop() : this.wake.start());
    $('watchbtn').onclick = () => this.connection.send(ClientMsg.WATCH, { on: !this.watching });
    $('privbtn').onclick = () => this.connection.send(ClientMsg.PRIVACY, { on: !this.privacy });
    bridge.onGreet(() => {
      this.pendingGreet = true;
      this.sendGreet();
    });
  }

  submit() {
    const input = $('text');
    if (!input.value.trim()) return;
    this.voice.stop();
    this.subtitle.showUser(`🗨 ${input.value}`);
    this.acknowledge();
    this.connection.send(ClientMsg.CHAT, { text: input.value });
    input.value = '';
  }

  interrupt() {
    this.voice.stop();
    this.connection.interrupt();
  }

  startTalking() {
    if (this.privacy || this.talk.recording) return;
    this.interrupt();
    this.talk.start();
  }

  sendGreet() {
    if (!this.pendingGreet || !this.connection.isOpen) return;
    this.pendingGreet = false;
    this.connection.send(ClientMsg.GREET);
  }

  /** Keep asking until the backend confirms (covers a closed or still-connecting socket). */
  pickPersona(id) {
    this.chosenPersona = id;
    clearInterval(this.personaTimer); // an older choice must not keep re-asking and undo this one
    let tries = 0;
    this.personaTimer = setInterval(() => {
      if (this.avatar.personaId === id || ++tries > 8) return clearInterval(this.personaTimer);
      return this.connection.send(ClientMsg.PERSONA, { id });
    }, 1200);
    this.connection.send(ClientMsg.PERSONA, { id });
  }

  showScreenControl(on) {
    this.screenControl = on;
    $('screenbtn').classList.toggle('on', on);
  }

  showWatch(on) {
    if (on !== Boolean(this.watching)) this.chip.show(`🔭 Screen watch ${on ? 'ON' : 'OFF'}`);
    this.watching = on;
    $('watchbtn').classList.toggle('on', on);
  }

  setScreenControl(on) {
    this.showScreenControl(on);
    this.connection.send(ClientMsg.SCREEN_CONTROL, { on });
  }

  applyPrivacy(on) {
    this.privacy = on;
    $('privbtn').classList.toggle('on', on);
    for (const id of ['mic', 'ear', 'look', 'screenbtn', 'watchbtn']) $(id).disabled = on;
    if (on) {
      this.talk.release();
      $('mic').classList.remove('on');
      this.wake.stop({ remember: false });
      this.approval.close();
      this.chip.show('🔒 Privacy mode ON');
      this.privacyWasShown = true;
      return;
    }
    if (this.wake.wanted) this.wake.start();
    if (this.privacyWasShown) this.chip.show('🔓 Privacy mode off');
    this.privacyWasShown = false;
  }

  /** What the demo recorder is allowed to drive. */
  demoCompanion() {
    return {
      approval: this.approval,
      silent: () => this.voice.idle,
      idle: () => this.state === AgentState.IDLE && this.voice.idle && !this.approval.open,
      submit: () => this.submit(),
      pickPersona: (id) => this.pickPersona(id),
      resetScreenControl: () => this.screenControl && this.setScreenControl(false),
    };
  }
}

const models = await bridge.listLive2D();
await loadLive2D(Object.keys(models).length > 0);
new CompanionApp(await bridge.config(), models);
