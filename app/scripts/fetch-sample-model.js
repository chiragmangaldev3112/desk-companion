// Downloads Live2D's official "Mark" sample into assets/live2d/<persona> for local, personal use.
// Subject to the Live2D Free Material License: https://www.live2d.com/eula/live2d-free-material-license-agreement_en.html
const https = require('https'),
  fs = require('fs'),
  path = require('path');
const persona = process.argv[2] || 'kai',
  MODEL = process.argv[3] || 'Mark';
const base = 'https://raw.githubusercontent.com/Live2D/CubismWebSamples/develop/Samples/Resources/' + MODEL + '/';
const out = path.join(__dirname, '..', 'assets', 'live2d', persona);
const get = (u) =>
  new Promise((res, rej) =>
    https
      .get(u, (r) => {
        if (r.statusCode !== 200) return rej(new Error(u + ' -> ' + r.statusCode));
        const c = [];
        r.on('data', (d) => c.push(d));
        r.on('end', () => res(Buffer.concat(c)));
      })
      .on('error', rej),
  );
(async () => {
  const mj = JSON.parse((await get(base + MODEL + '.model3.json')).toString());
  const fr = mj.FileReferences,
    files = new Set([MODEL + '.model3.json']);
  [fr.Moc, fr.Physics, fr.Pose, fr.DisplayInfo, ...(fr.Textures || [])].filter(Boolean).forEach((f) => files.add(f));
  (fr.Expressions || []).forEach((e) => files.add(e.File));
  Object.values(fr.Motions || {})
    .flat()
    .forEach((m) => {
      files.add(m.File);
    });
  for (const f of files) {
    const dest = path.join(out, f);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest, await get(base + f.split('/').map(encodeURIComponent).join('/')));
  }
  console.log('downloaded', files.size, 'files to', out);
})().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
