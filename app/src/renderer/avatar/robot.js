// The robot characters, drawn in code. Body style and metal colour per persona.
export const ROBOT_SPECS = {
  // body style + metal colour; accent colour comes from the persona tint
  kai: { body: 'sleek', color: 0x8c97a8 },
  leo: { body: 'round', color: 0xdfe6f2 },
  max: { body: 'heavy', color: 0x6b7280 },
  sage: { body: 'elder', color: 0x9a7b4a },
  rex: { body: 'combat', color: 0x2c3140 },
};

/** Parametric robot: sleek | round | heavy | elder | combat. Servo-stepped head, scanning eyes, core pulses with voice. */
export function drawRobot(avatar, sp) {
  const g = avatar.g,
    W = avatar.app.screen.width,
    H = avatar.app.screen.height,
    t = avatar.t;
  const sh = (c, f) => {
    const r = Math.min(255, ((c >> 16) & 255) * f),
      gg = Math.min(255, ((c >> 8) & 255) * f),
      b = Math.min(255, (c & 255) * f);
    return (r << 16) | (gg << 8) | b;
  };
  const acc = avatar.tint,
    m = sp.color,
    mL = sh(m, 1.22),
    mD = sh(m, 0.58),
    DARK = 0x0b0f18;
  const eyeCol = (avatar.ack || 0) > 0.25 ? 0xffffff : { angry: 0xff4d4d, sad: 0x7fa8ff, surprised: 0xffffff }[avatar.emotion] || acc;
  const hover =
      Math.sin(t * 1.6) * 3 -
      Math.sin(Math.min(1, (avatar.ack || 0) / 0.5) * Math.PI) * 10 +
      Math.sin(Math.min(1, avatar.nod / 0.45) * Math.PI) * 7,
    cx = W / 2,
    base = H - 215 + hover;
  // servo: head follows the cursor in discrete steps, like a motor
  const step = (v, n) => Math.round(v * n) / n,
    lx = step(avatar.look.x, 7),
    ly = step(avatar.look.y, 5);
  const hx = cx + lx * 12,
    hy = base - 205 + ly * 4;
  const blinkK = avatar.blink > 0 ? 0.12 : 1,
    talk = avatar.mouth;
  g.clear();
  // hover glow under the bot
  g.beginFill(acc, 0.1)
    .drawEllipse(cx, base + 128, 120 + Math.sin(t * 1.6) * 6, 12)
    .endFill();
  // ---- torso ----
  const tw = { sleek: 150, round: 128, heavy: 178, elder: 148, combat: 158 }[sp.body],
    ty = base - 92;
  g.beginFill(mD)
    .drawRoundedRect(cx - tw / 2, ty, tw, 190, sp.body === 'round' ? 60 : 34)
    .endFill();
  g.beginFill(m)
    .drawRoundedRect(cx - tw / 2 + 4, ty + 2, tw - 8, 180, sp.body === 'round' ? 56 : 30)
    .endFill();
  g.beginFill(mL, 0.55)
    .drawRoundedRect(cx - tw / 2 + 12, ty + 8, 16, 150, 8)
    .endFill(); // rim light
  g.lineStyle(1.5, mD, 0.9)
    .moveTo(cx - tw / 2 + 10, ty + 120)
    .lineTo(cx + tw / 2 - 10, ty + 120)
    .moveTo(cx, ty + 120)
    .lineTo(cx, ty + 186)
    .lineStyle(0); // panel seams
  for (const s of [-1, 1]) {
    // shoulder joints
    const sx = cx + s * (tw / 2 + 6),
      sy = ty + 34;
    g.beginFill(mD)
      .drawCircle(sx, sy, 27)
      .endFill()
      .beginFill(m)
      .drawCircle(sx, sy, 21)
      .endFill()
      .lineStyle(2, acc, 0.8)
      .drawCircle(sx, sy, 13)
      .lineStyle(0)
      .beginFill(acc, 0.9)
      .drawCircle(sx, sy, 4)
      .endFill();
  }
  // chest core: pulses, flares with speech
  const pulse = 0.5 + 0.5 * Math.sin(t * 3) + talk * 0.9;
  g.beginFill(DARK)
    .drawCircle(cx, ty + 70, 30)
    .endFill();
  g.beginFill(eyeCol, 0.16 + 0.12 * pulse)
    .drawCircle(cx, ty + 70, 40 + talk * 8)
    .endFill();
  g.beginFill(eyeCol, 0.55 + 0.35 * Math.min(1, pulse))
    .drawCircle(cx, ty + 70, 17 + talk * 4)
    .endFill();
  g.lineStyle(2, eyeCol, 0.9)
    .drawCircle(cx, ty + 70, 26)
    .lineStyle(0);
  for (let i = 0; i < 6; i++) {
    const a = t * 0.8 + (i * Math.PI) / 3;
    g.beginFill(eyeCol)
      .drawCircle(cx + Math.cos(a) * 26, ty + 70 + Math.sin(a) * 26, 2.2)
      .endFill();
  }
  // ---- neck (pistons) ----
  g.beginFill(mD)
    .drawRoundedRect(cx - 26, hy + 96, 52, 40, 8)
    .endFill();
  for (let i = 0; i < 3; i++)
    g.beginFill(DARK, 0.7)
      .drawRect(cx - 26, hy + 104 + i * 9, 52, 3)
      .endFill();
  for (const s of [-1, 1])
    g.beginFill(0xcfd6e2)
      .drawRect(cx + s * 16 - 2, hy + 96, 4, 22 + Math.sin(t * 2 + s) * 3)
      .endFill();

  // ---- head ----
  const eye = (ex, ey, r) => {
    // glowing lens with shutter-blink + highlight
    g.beginFill(eyeCol, 0.22)
      .drawCircle(ex, ey, r + 7)
      .endFill();
    g.beginFill(DARK)
      .drawEllipse(ex, ey, r + 3, (r + 3) * blinkK)
      .endFill();
    g.beginFill(eyeCol)
      .drawEllipse(ex, ey, r, r * blinkK)
      .endFill();
    if (blinkK > 0.5)
      g.beginFill(0xffffff, 0.85)
        .drawCircle(ex - r * 0.35, ey - r * 0.35, r * 0.28)
        .endFill();
  };
  const grille = (gx, gy, n, w, hMax) => {
    // equalizer mouth
    for (let i = 0; i < n; i++) {
      const k = 1 - Math.abs(i - (n - 1) / 2) / (n / 2 + 0.5),
        wob = 0.55 + 0.45 * Math.sin(t * 24 + i * 1.9);
      const h = 3 + k * 2 + talk * hMax * k * wob;
      g.beginFill(eyeCol, 0.95)
        .drawRoundedRect(gx - (n * (w + 3)) / 2 + i * (w + 3), gy - h / 2, w, h, 1.5)
        .endFill();
    }
  };
  const brows = (ex, ey, s) => {
    const tilt = avatar.emotion === 'angry' ? s * -6 : avatar.emotion === 'sad' ? s * 6 : 0,
      lift = avatar.emotion === 'surprised' ? -8 : 0;
    g.lineStyle(4, eyeCol, 0.8)
      .moveTo(ex - 14, ey - 24 + lift + tilt)
      .lineTo(ex + 14, ey - 24 + lift - tilt)
      .lineStyle(0);
  };
  const shell = (w, h, r) => {
    g.beginFill(mD)
      .drawRoundedRect(hx - w / 2 - 3, hy - h / 2 - 3, w + 6, h + 6, r + 3)
      .endFill();
    g.beginFill(m)
      .drawRoundedRect(hx - w / 2, hy - h / 2 - 6, w, h, r)
      .endFill();
    g.beginFill(mL, 0.55)
      .drawRoundedRect(hx - w / 2 + 10, hy - h / 2 + 2, w * 0.45, 12, 6)
      .endFill();
  };
  switch (sp.body) {
    case 'sleek': {
      shell(156, 132, 48);
      g.beginFill(DARK)
        .drawRoundedRect(hx - 66, hy - 42, 132, 46, 22)
        .endFill(); // visor
      const sx = hx + Math.sin(t * 1.3) * 14 + lx * 16; // scanning eye
      g.beginFill(eyeCol, 0.25)
        .drawRoundedRect(sx - 34, hy - 36, 68, 34, 16)
        .endFill();
      g.beginFill(eyeCol)
        .drawRoundedRect(sx - 26, hy - 24 + (1 - blinkK) * 8, 52, 10 * blinkK + 2, 5)
        .endFill();
      grille(hx, hy + 38, 9, 5, 18);
      brows(hx, hy - 20, 1);
      for (const s of [-1, 1])
        g.beginFill(mD)
          .drawRoundedRect(hx + s * 80 - 7, hy - 28, 14, 46, 6)
          .endFill()
          .beginFill(acc)
          .drawCircle(hx + s * 80, hy - 5, 3.5)
          .endFill();
      break;
    }
    case 'round': {
      g.beginFill(mD)
        .drawCircle(hx, hy - 4, 83)
        .endFill();
      g.beginFill(m)
        .drawCircle(hx, hy - 6, 79)
        .endFill();
      g.beginFill(mL, 0.5)
        .drawEllipse(hx - 28, hy - 48, 34, 14)
        .endFill();
      g.beginFill(DARK)
        .drawEllipse(hx, hy - 2, 62, 52)
        .endFill();
      eye(hx - 27 + lx * 5, hy - 10 + ly * 3, 17);
      eye(hx + 27 + lx * 5, hy - 10 + ly * 3, 17);
      g.beginFill(acc, 0.35)
        .drawCircle(hx - 48, hy + 14, 7)
        .drawCircle(hx + 48, hy + 14, 7)
        .endFill(); // cheeks
      grille(hx, hy + 30, 7, 5, 14);
      g.lineStyle(3, mD)
        .moveTo(hx, hy - 84)
        .lineTo(hx + Math.sin(t * 2) * 5, hy - 108)
        .lineStyle(0); // spring antenna
      g.beginFill(acc, 0.5 + 0.5 * Math.sin(t * 3))
        .drawCircle(hx + Math.sin(t * 2) * 5, hy - 110, 7)
        .endFill();
      break;
    }
    case 'heavy': {
      shell(178, 134, 20);
      for (let i = 0; i < 9; i++)
        g.beginFill(i % 2 ? DARK : acc)
          .drawPolygon([hx - 84 + i * 19, hy - 62, hx - 70 + i * 19, hy - 62, hx - 78 + i * 19, hy - 50, hx - 92 + i * 19, hy - 50])
          .endFill(); // hazard stripe
      g.beginFill(DARK)
        .drawRoundedRect(hx - 70, hy - 40, 140, 58, 12)
        .endFill();
      eye(hx - 32 + lx * 4, hy - 12, 16);
      eye(hx + 32 + lx * 4, hy - 12, 16);
      g.lineStyle(3, eyeCol, 0.8)
        .drawCircle(hx - 32 + lx * 4, hy - 12, 22)
        .drawCircle(hx + 32 + lx * 4, hy - 12, 22)
        .lineStyle(0);
      grille(hx, hy + 42, 11, 6, 16);
      for (const [rx, ry] of [
        [-80, -52],
        [80, -52],
        [-80, 50],
        [80, 50],
      ])
        g.beginFill(mD)
          .drawCircle(hx + rx, hy + ry, 4)
          .endFill()
          .beginFill(mL)
          .drawCircle(hx + rx - 1, hy + ry - 1, 1.5)
          .endFill();
      g.beginFill(mD)
        .drawRect(hx - 6, hy - 92, 12, 18)
        .endFill()
        .beginFill(acc, 0.6 + 0.4 * Math.sin(t * 4))
        .drawCircle(hx, hy - 96, 6)
        .endFill();
      break;
    }
    case 'elder': {
      shell(150, 140, 40);
      g.beginFill(DARK)
        .drawRoundedRect(hx - 62, hy - 48, 124, 70, 24)
        .endFill();
      eye(hx - 28 + lx * 4, hy - 16, 11); // small eye
      const mx = hx + 28 + lx * 4,
        my = hy - 16; // monocle lens with rotating iris
      g.lineStyle(4, 0xd9b45a).drawCircle(mx, my, 27).lineStyle(0);
      eye(mx, my, 17);
      for (let i = 0; i < 4; i++) {
        const a = t * 1.2 + (i * Math.PI) / 2;
        g.lineStyle(2, DARK, 0.7)
          .moveTo(mx + Math.cos(a) * 6, my + Math.sin(a) * 6)
          .lineTo(mx + Math.cos(a) * 15, my + Math.sin(a) * 15)
          .lineStyle(0);
      }
      g.lineStyle(2, 0xd9b45a, 0.9)
        .moveTo(mx + 20, my + 22)
        .lineTo(mx + 34, my + 62)
        .lineStyle(0); // monocle chain
      g.lineStyle(5, eyeCol, 0.8)
        .moveTo(hx - 42, hy - 38)
        .lineTo(hx - 14, hy - 40)
        .lineStyle(0);
      grille(hx, hy + 38, 9, 5, 15);
      for (const s of [-1, 1])
        g.lineStyle(3, 0xd9b45a)
          .drawCircle(hx + s * 82, hy - 6, 11)
          .lineStyle(0)
          .beginFill(acc)
          .drawCircle(hx + s * 82, hy - 6, 3)
          .endFill();
      break;
    }
    case 'combat': {
      const pts = [
        hx - 40,
        hy - 78,
        hx + 40,
        hy - 78,
        hx + 82,
        hy - 30,
        hx + 76,
        hy + 56,
        hx + 36,
        hy + 82,
        hx - 36,
        hy + 82,
        hx - 76,
        hy + 56,
        hx - 82,
        hy - 30,
      ];
      g.beginFill(mD)
        .drawPolygon(pts.map((v, i) => v + (i % 2 ? -1 : 0)))
        .endFill();
      g.beginFill(m)
        .drawPolygon(pts.map((v, i) => (i % 2 ? v - 6 : v)))
        .endFill();
      g.beginFill(mL, 0.5)
        .drawPolygon([hx - 36, hy - 74, hx + 6, hy - 74, hx - 6, hy - 62, hx - 40, hy - 62])
        .endFill();
      g.beginFill(DARK)
        .drawPolygon([hx - 64, hy - 30, hx + 64, hy - 30, hx + 52, hy + 12, hx - 52, hy + 12])
        .endFill();
      const ex = hx + Math.sin(t * 1.7) * 22 + lx * 14; // cyclops scanning left-right
      g.beginFill(eyeCol, 0.25)
        .drawCircle(ex, hy - 9, 24)
        .endFill();
      eye(ex, hy - 9, 13);
      g.lineStyle(1, eyeCol, 0.35)
        .moveTo(hx - 58, hy - 9)
        .lineTo(hx + 58, hy - 9)
        .lineStyle(0);
      grille(hx, hy + 52, 8, 4, 14);
      for (const s of [-1, 1])
        g.beginFill(mD)
          .drawPolygon([hx + s * 84, hy - 40, hx + s * 104, hy - 62, hx + s * 100, hy + 4, hx + s * 84, hy + 10])
          .endFill()
          .beginFill(acc, 0.9)
          .drawRect(hx + s * 92 - 2, hy - 30, 4, 22)
          .endFill();
      break;
    }
  }
}
