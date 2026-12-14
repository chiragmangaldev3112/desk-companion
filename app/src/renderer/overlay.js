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
