import { drawAndroid } from './android.js';
import { ROBOT_SPECS, drawRobot } from './robot.js';

// Avatar: Live2D (Cubism) when a model exists for the persona, otherwise a procedural PixiJS character.
// Both expose: setEmotion(name), setMouth(0..1), setTint(hex), alphaAt(x,y).
export class Avatar {
  constructor(app) {
    this.app = app;
    this.emotion = 'neutral';
    this.mouth = 0;
    this.t = 0;
    this.blink = 0;
    this.nextBlink = 2;
    this.tint = 0x7aa2ff;
    this.live2d = null;
    this.g = null;
    this.look = { x: 0, y: 0 };
    this.lookT = { x: 0, y: 0 };
    this.zoom = Math.max(0.6, Math.min(1.6, parseFloat(localStorage.getItem('zoom')) || 1));
    this.nod = 0;
    this.lastGesture = 0;
  }

  /** Aim at a point in window CSS px (head centre ~ (W/2, 0.42H)). */
  lookAt(x, y) {
    const W = this.app.screen.width,
      H = this.app.screen.height;
    this.lookT.x = Math.max(-1, Math.min(1, (x - W / 2) / (W * 0.7)));
    this.lookT.y = Math.max(-1, Math.min(1, (y - H * 0.42) / (H * 0.5)));
  }

  async load(personaId, tint, modelUrls) {
    const gen = (this.gen = (this.gen || 0) + 1); // newest request wins; a slow older Live2D load must not overwrite it
    this.personaId = personaId;
    this.setTint(tint);
    for (const c of this.app.stage.removeChildren()) {
      try {
        c.destroy({ children: true });
      } catch {}
    }
    this.live2d = null;
    this.g = null;
    const url = modelUrls && modelUrls[personaId];
    if (url && window.PIXI && PIXI.live2d && window.Live2DCubismCore) {
      try {
        const m = await PIXI.live2d.Live2DModel.from(url, { autoInteract: false });
        if (gen !== this.gen) {
          try {
            m.destroy();
          } catch {}
          return 'superseded';
        }
        // Upper-body framing: tall models are cropped by the window bottom, centred inside the HUD rings.
        const s = (this.app.screen.height * 1.4) / m.height;
        this.baseScale = s;
        m.scale.set(s * this.zoom);
        m.anchor.set(0.5, 0);
        m.position.set(this.app.screen.width / 2, 120);
        this.app.stage.addChild(m);
        this.live2d = m;
        m.internalModel.on('beforeModelUpdate', () => {
          const cm = m.internalModel.coreModel,
            L = this.look;
          cm.setParameterValueById('ParamMouthOpenY', this.mouth);
          cm.setParameterValueById('ParamAngleX', L.x * 30);
          cm.setParameterValueById('ParamAngleY', -L.y * 22);
          cm.setParameterValueById('ParamEyeBallX', L.x);
          cm.setParameterValueById('ParamEyeBallY', -L.y);
          cm.setParameterValueById('ParamBodyAngleX', L.x * 8);
        });
        return 'live2d';
      } catch (e) {
        console.warn('Live2D load failed, using procedural avatar:', e);
      }
    }
    if (gen !== this.gen) return 'superseded';
    this.g = new PIXI.Graphics();
    this.applyZoom();
    this.app.stage.addChild(this.g);
    return 'procedural';
  }

  applyZoom() {
    if (this.live2d && this.baseScale) this.live2d.scale.set(this.baseScale * this.zoom);
    if (this.g) {
      const W = this.app.screen.width,
        H = this.app.screen.height;
      this.g.pivot.set(W / 2, H - 215);
      this.g.position.set(W / 2, H - 215);
      this.g.scale.set(this.zoom);
    }
  }
  setZoom(z) {
    this.zoom = Math.max(0.6, Math.min(1.6, z));
    localStorage.setItem('zoom', String(this.zoom));
    this.applyZoom();
    return this.zoom;
  }

  /** A small, occasional gesture while talking: a Live2D hand motion, or a nod for the robots. */
  gesture() {
    const now = Date.now();
    if (now - this.lastGesture < 3500 || Math.random() > 0.5) return;
    this.lastGesture = now;
    if (this.live2d) {
      try {
        this.live2d.motion('TapBody');
      } catch {}
    } else this.nod = 0.45;
  }

  /** Quick visible acknowledgement ("I heard you"). */
  react() {
    this.ack = 0.5;
    if (this.live2d) {
      try {
        this.live2d.motion('TapBody');
      } catch {}
    }
  }

  setTint(hex) {
    this.tint = typeof hex === 'string' ? parseInt(hex.replace('#', ''), 16) : hex;
  }
  setMouth(v) {
    this.mouth = v;
  }
  setEmotion(e) {
    this.emotion = e || 'neutral';
    const m = this.live2d && this.live2d.internalModel && this.live2d.internalModel.motionManager;
    const names = m && m.expressionManager && m.expressionManager.definitions.map((d) => d.Name || d.name || '');
    if (names) {
      // emotion -> common Live2D expression names
      const alias = {
        happy: ['smile', 'happy', 'joy'],
        neutral: ['normal', 'neutral'],
        sad: ['sad'],
        angry: ['angry'],
        surprised: ['surprised', 'surprise'],
      }[this.emotion] || [this.emotion];
      const hit = names.find((n) => alias.some((a) => n.toLowerCase().includes(a)));
      if (hit) this.live2d.expression(hit);
    }
  }

  /** True if the avatar draws an opaque pixel at (x,y) in CSS px — used for pixel-level click-through. */
  alphaAt(x, y) {
    const gl = this.app.renderer.gl;
    if (!gl) return 0;
    const r = this.app.renderer,
      px = new Uint8Array(4);
    const sx = Math.floor(x * r.resolution),
      sy = gl.drawingBufferHeight - 1 - Math.floor(y * r.resolution);
    if (sx < 0 || sy < 0 || sx >= gl.drawingBufferWidth || sy >= gl.drawingBufferHeight) return 0;
    gl.readPixels(sx, sy, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    return px[3];
  }

  update(dt) {
    this.t += dt;
    this.nextBlink -= dt;
    this.ack = Math.max(0, (this.ack || 0) - dt);
    this.nod = Math.max(0, this.nod - dt);
    const k = Math.min(1, dt * 9); // smooth follow
    this.look.x += (this.lookT.x - this.look.x) * k;
    this.look.y += (this.lookT.y - this.look.y) * k;
    if (this.nextBlink <= 0) {
      this.blink = 0.14;
      this.nextBlink = 2 + Math.random() * 3.5;
    }
    this.blink = Math.max(0, this.blink - dt);
    if (this.live2d) {
      const cm = this.live2d.internalModel.coreModel;
      return;
    }
    this.drawProcedural();
  }

  drawProcedural() {
    if (!this.g) return; // still loading
    if (this.personaId === 'atlas') return drawAndroid(this); // suited butler-bot (fallback when no Live2D model)
    return drawRobot(this, ROBOT_SPECS[this.personaId] || ROBOT_SPECS.kai);
  }
}
