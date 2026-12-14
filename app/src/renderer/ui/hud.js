// Status dock: slim bars + sparklines for CPU / RAM / battery, a timer bar, and a live state label. No rings.
export class Hud {
  constructor(root) {
    this.root = root;
    this.hist = { cpu: [], ram: [] };
    this.state = 'idle';
    this.t = 0;
    root.innerHTML = `
      <div class="dock-state"><i class="dot"></i><span class="lbl">Idle</span></div>
      ${['cpu', 'ram', 'bat']
        .map(
          (k) => `
      <div class="row" data-k="${k}">
        <div class="head"><b>${k.toUpperCase()}</b><span class="val">–</span></div>
        <div class="bar"><div class="fill"></div></div>
        ${k === 'bat' ? '' : '<svg class="spark" viewBox="0 0 60 14" preserveAspectRatio="none"><polyline points="" fill="none" stroke-width="1.5"/></svg>'}
      </div>`,
        )
        .join('')}
      <div class="row timer hidden"><div class="head"><b>FOCUS</b><span class="val">--:--</span></div><div class="bar"><div class="fill"></div></div></div>`;
    this.q = (s) => root.querySelector(s);
    this.dot = this.q('.dot');
    this.lbl = this.q('.lbl');
  }
  setState(s) {
    this.state = s;
    const names = {
      idle: 'Idle',
      listening: 'Listening…',
      transcribing: 'Hearing you…',
      thinking: 'Thinking…',
      looking: 'Working…',
      speaking: 'Speaking',
    };
    this.lbl.textContent = names[s] || s;
    this.root.dataset.state = s;
  }
  row(k, pct, text, hist) {
    const r = this.q(`.row[data-k="${k}"]`);
    if (!r) return;
    r.querySelector('.val').textContent = text;
    r.querySelector('.fill').style.width = Math.max(0, Math.min(100, pct)) + '%';
    r.dataset.level = pct > 85 ? 'hot' : pct > 60 ? 'warm' : 'ok';
    if (hist) {
      const pts = hist
        .map((v, i) => `${((i / Math.max(1, hist.length - 1)) * 60).toFixed(1)},${(13 - (v / 100) * 12).toFixed(1)}`)
        .join(' ');
      r.querySelector('polyline').setAttribute('points', pts);
    }
  }
  telemetry(m) {
    for (const k of ['cpu', 'ram']) {
      const h = this.hist[k];
      h.push(m[k]);
      if (h.length > 40) h.shift();
    }
    this.row('cpu', m.cpu, m.cpu + '%', this.hist.cpu);
    this.row('ram', m.ram, m.ram + '%', this.hist.ram);
    if (m.battery == null) this.q('.row[data-k="bat"]').classList.add('hidden');
    else this.row('bat', m.battery, m.battery + '%' + (m.charging ? ' ⚡' : ''));
    const bat = this.q('.row[data-k="bat"]');
    if (m.battery != null) bat.dataset.level = m.battery < 20 ? 'hot' : m.battery < 40 ? 'warm' : 'ok';
    const p = m.pomodoro || {},
      tr = this.q('.timer');
    tr.classList.toggle('hidden', !p.running);
    if (p.running) {
      tr.querySelector('.val').textContent =
        `${String(Math.floor(p.remaining / 60)).padStart(2, '0')}:${String(p.remaining % 60).padStart(2, '0')}`;
      tr.querySelector('.fill').style.width = p.progress * 100 + '%';
    }
  }
  update(dt) {
    this.t += dt;
  }
}
