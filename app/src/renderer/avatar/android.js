// The suited android: the fallback for Atlas when no Live2D model is installed.
export function drawAndroid(avatar) {
  const g = avatar.g,
    W = avatar.app.screen.width,
    H = avatar.app.screen.height;
  const cx = W / 2 + Math.sin(avatar.t * 0.9) * 2,
    base = H - 215,
    bob = Math.sin(avatar.t * 1.4) * 2;
  const c = avatar.tint,
    e = avatar.emotion,
    hy = base - 205 + bob,
    hx = cx + avatar.look.x * 10;
  const STEEL = 0xaeb8c6,
    STEEL_D = 0x7d8899,
    DARK = 0x10141f,
    SUIT = 0x1b2236,
    SHIRT = 0xeef1f6;
  g.clear();
  // --- torso: suit jacket, shirt, lapels, tie ---
  g.beginFill(SUIT)
    .moveTo(cx - 130, base + 70)
    .lineTo(cx - 118, base - 70 + bob)
    .quadraticCurveTo(cx - 100, base - 96 + bob, cx - 40, base - 100 + bob)
    .lineTo(cx + 40, base - 100 + bob)
    .quadraticCurveTo(cx + 100, base - 96 + bob, cx + 118, base - 70 + bob)
    .lineTo(cx + 130, base + 70)
    .closePath()
    .endFill();
  g.beginFill(SHIRT)
    .moveTo(cx - 40, base - 100 + bob)
    .lineTo(cx + 40, base - 100 + bob)
    .lineTo(cx, base + 30 + bob)
    .closePath()
    .endFill();
  g.beginFill(0x232c47)
    .moveTo(cx - 40, base - 100 + bob)
    .lineTo(cx - 6, base + 40 + bob)
    .lineTo(cx - 62, base + 70)
    .lineTo(cx - 118, base - 70 + bob)
    .closePath()
    .moveTo(cx + 40, base - 100 + bob)
    .lineTo(cx + 6, base + 40 + bob)
    .lineTo(cx + 62, base + 70)
    .lineTo(cx + 118, base - 70 + bob)
    .closePath()
    .endFill();
  g.beginFill(c)
    .moveTo(cx - 7, base - 92 + bob)
    .lineTo(cx + 7, base - 92 + bob)
    .lineTo(cx + 5, base - 78 + bob)
    .lineTo(cx - 5, base - 78 + bob)
    .closePath()
    .moveTo(cx - 5, base - 78 + bob)
    .lineTo(cx + 5, base - 78 + bob)
    .lineTo(cx + 11, base + 20 + bob)
    .lineTo(cx, base + 34 + bob)
    .lineTo(cx - 11, base + 20 + bob)
    .closePath()
    .endFill();
  g.beginFill(c, 0.9)
    .drawRect(cx - 98, base - 38 + bob, 12, 3)
    .endFill(); // pocket square
  // --- neck (mechanical) ---
  g.beginFill(STEEL_D)
    .drawRoundedRect(cx - 22, hy + 92, 44, 30, 6)
    .endFill();
  for (let i = 0; i < 3; i++)
    g.beginFill(DARK, 0.5)
      .drawRect(cx - 22, hy + 98 + i * 8, 44, 2)
      .endFill();
  // --- head: metal shell ---
  g.beginFill(STEEL_D)
    .drawRoundedRect(hx - 86, hy - 92, 172, 196, 52)
    .endFill();
  g.beginFill(STEEL)
    .drawRoundedRect(hx - 82, hy - 96, 164, 190, 50)
    .endFill();
  g.beginFill(0xd5dce6, 0.6)
    .drawRoundedRect(hx - 70, hy - 90, 70, 20, 10)
    .endFill(); // highlight
  // ear modules + accent rings
  for (const s of [-1, 1]) {
    g.beginFill(STEEL_D)
      .drawRoundedRect(hx + s * 86 - (s > 0 ? 0 : 14), hy - 18, 14, 54, 6)
      .endFill();
    g.beginFill(c, 0.9)
      .drawCircle(hx + s * 93, hy + 9, 4)
      .endFill();
  }
  // face-plate (dark glass) with panel seams
  g.beginFill(DARK)
    .drawRoundedRect(hx - 66, hy - 56, 132, 92, 30)
    .endFill();
  g.lineStyle(1.5, STEEL_D, 0.9)
    .moveTo(hx, hy - 96)
    .lineTo(hx, hy - 58)
    .moveTo(hx - 52, hy + 52)
    .lineTo(hx + 52, hy + 52)
    .lineStyle(0);
  // --- LED eyes ---
  const open = avatar.blink > 0 ? 0.08 : e === 'surprised' ? 1.25 : e === 'sad' ? 0.65 : e === 'angry' ? 0.6 : 1;
  const gx = avatar.look.x * 9,
    gy = avatar.look.y * 5;
  for (const s of [-1, 1]) {
    const ex = hx + s * 30 + gx,
      ey = hy - 20 + gy,
      w = 26,
      h = 16 * open;
    g.beginFill(c, 0.22)
      .drawRoundedRect(ex - w / 2 - 5, ey - h / 2 - 5, w + 10, h + 10, 10)
      .endFill(); // glow
    g.beginFill(c)
      .drawRoundedRect(ex - w / 2, ey - h / 2, w, Math.max(2, h), 6)
      .endFill();
    g.beginFill(0xffffff, 0.8)
      .drawRect(ex - w / 2 + 3, ey - h / 2 + 2, 7, Math.max(1, h / 4))
      .endFill();
    // brow bars carry the emotion
    const tilt = e === 'angry' ? s * -6 : e === 'sad' ? s * 6 : 0,
      lift = e === 'surprised' ? -8 : 0;
    g.lineStyle(4, c, 0.85)
      .moveTo(ex - 15, ey - 18 + lift + tilt)
      .lineTo(ex + 15, ey - 18 + lift - tilt)
      .lineStyle(0);
  }
  // --- mouth: equalizer bars driven by voice level ---
  const bars = 9,
    my = hy + 18;
  for (let i = 0; i < bars; i++) {
    const k = 1 - Math.abs(i - (bars - 1) / 2) / ((bars - 1) / 2 + 0.5); // taller in the middle
    const wob = 0.6 + 0.4 * Math.sin(avatar.t * 22 + i * 1.7);
    const idle = e === 'happy' ? 3 + k * 3 : 2;
    const h = idle + avatar.mouth * 20 * k * wob;
    g.beginFill(c, 0.95)
      .drawRoundedRect(hx - 36 + i * 8.5, my - h / 2, 5, h, 2)
      .endFill();
  }
  // antenna-style status LED on the temple
  g.beginFill(c, 0.5 + 0.5 * Math.sin(avatar.t * 3))
    .drawCircle(hx + 60, hy - 76, 3.5)
    .endFill();
}
