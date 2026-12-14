// Downloads Live2D Cubism Core (proprietary, free for personal use under Live2D's license).
// It is NOT bundled in this repo: review https://www.live2d.com/en/sdk/license/ before use.
const https = require('https'),
  fs = require('fs'),
  path = require('path');
const dest = path.join(__dirname, '..', 'assets', 'live2dcubismcore.min.js');
https
  .get('https://cubism.live2d.com/sdk-web/cubismcore/live2dcubismcore.min.js', (r) => {
    if (r.statusCode !== 200) {
      console.error('HTTP', r.statusCode);
      process.exit(1);
    }
    r.pipe(fs.createWriteStream(dest)).on('finish', () => console.log('saved', dest, fs.statSync(dest).size, 'bytes'));
  })
  .on('error', (e) => {
    console.error(e.message);
    process.exit(1);
  });
