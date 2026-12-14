import { shouldIgnore } from '../lib.js';
import { onUi } from '../util/dom.js';

/** Resizing, dragging and click-through for the transparent window. */
export class WindowControls {
  constructor(avatar, bridge, { demo, onResize }) {
    this.avatar = avatar;
    this.bridge = bridge;
    this.demo = demo;
    this.onResize = onResize;
    this.drag = null;
    this.ignoring = true;
    this.lastHitTest = 0;
    window.addEventListener('wheel', (e) => this.wheel(e), { passive: false });
    window.addEventListener('dblclick', (e) => this.overCharacter(e) && this.resize(1));
    window.addEventListener('mousedown', (e) => this.startDrag(e));
    window.addEventListener('mousemove', (e) => this.move(e));
    window.addEventListener('mouseup', () => this.endDrag());
  }

  get dragging() {
    return Boolean(this.drag);
  }

  overCharacter(event) {
    return !onUi(event) && this.avatar.alphaAt(event.clientX, event.clientY) > 10;
  }

  resize(zoom) {
    this.onResize(this.avatar.setZoom(zoom));
  }

  wheel(event) {
    if (!this.overCharacter(event)) return;
    event.preventDefault();
    this.resize(this.avatar.zoom * (event.deltaY < 0 ? 1.06 : 1 / 1.06));
  }

  /** Grab the character (opaque pixels) or the grip. */
  startDrag(event) {
    if (event.button !== 0) return;
    const onGrip = Boolean(event.target.closest('#grip'));
    if (!onGrip && !this.overCharacter(event)) return;
    this.drag = { x: event.screenX, y: event.screenY };
    document.body.classList.add('dragging');
    this.bridge.dragStart();
    event.preventDefault();
  }

  endDrag() {
    if (!this.drag) return;
    this.drag = null;
    document.body.classList.remove('dragging');
    this.bridge.dragEnd();
  }

  /** Drag, or decide whether clicks should fall through to whatever is behind the window. */
  move(event) {
    if (this.drag) return this.bridge.dragMove(event.screenX - this.drag.x, event.screenY - this.drag.y);
    const now = performance.now();
    if (this.demo || now - this.lastHitTest < 60) return undefined; // recording: always click-through
    this.lastHitTest = now;
    const over = onUi(event);
    const ignore = shouldIgnore(over, over ? 255 : this.avatar.alphaAt(event.clientX, event.clientY));
    if (ignore !== this.ignoring) {
      this.ignoring = ignore;
      this.bridge.setIgnoreMouse(ignore);
    }
    return undefined;
  }
}
