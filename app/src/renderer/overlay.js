let t;
const r = document.getElementById('r'),
  l = document.getElementById('l');
window.overlay.onMarker((m) => {
  r.style.cssText = `display:block;left:${m.x}px;top:${m.y}px`;
  l.style.cssText = `display:block;left:${m.x}px;top:${m.y}px`;
  l.textContent = m.label || '';
  clearTimeout(t);
  t = setTimeout(() => {
    r.style.display = l.style.display = 'none';
  }, 2600);
});
const halo = document.getElementById('h');
let haloT;
window.overlay.onCursor((c) => {
  halo.style.cssText = `display:block;left:${c.x}px;top:${c.y}px`;
  clearTimeout(haloT);
  haloT = setTimeout(() => {
    halo.style.display = 'none';
  }, 350);
});

const layer = document.getElementById('a');
let layerTimer;
window.overlay.onAnnotate((items) => {
  layer.replaceChildren();
  for (const item of items) {
    const point = item.style === 'point';
    const centreX = item.x + item.w / 2;
    const centreY = item.y + item.h / 2;
    const box = document.createElement('div');
    box.className = point ? 'box point' : 'box';
    if (point) box.style.cssText = `left:${centreX - 22}px;top:${centreY - 22}px`;
    else box.style.cssText = `left:${item.x}px;top:${item.y}px;width:${item.w}px;height:${item.h}px`;
    layer.append(box);
    if (item.note) {
      const note = document.createElement('div');
      note.className = 'note';
      note.textContent = item.note; // text only, never markup
      note.style.cssText = `left:${Math.max(8, item.x)}px;top:${item.y + item.h + 10}px`;
      layer.append(note);
    }
  }
  clearTimeout(layerTimer);
  layerTimer = setTimeout(() => layer.replaceChildren(), 9000);
});
