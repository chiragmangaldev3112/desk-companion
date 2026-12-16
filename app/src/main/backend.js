// Starting Ollama and the Python backend, and reading the secret the backend writes.
const { spawn } = require('child_process');
const fs = require('fs');
const http = require('http');
const path = require('path');
const { DATA_DIR, PORT, PYTHON, ROOT } = require('./config');

let child = null;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function answers(port, urlPath) {
  return new Promise((resolve) => {
    const request = http.get({ host: '127.0.0.1', port, path: urlPath, timeout: 800 }, (response) => {
      response.resume();
      resolve(response.statusCode === 200);
    });
    request.on('error', () => resolve(false));
    request.on('timeout', () => {
      request.destroy();
      resolve(false);
    });
  });
}

async function waitFor(check, tries) {
  for (let i = 0; i < tries && !(await check()); i++) await sleep(500);
}

async function ensureOllama() {
  const up = () => answers(11434, '/api/tags');
  if (await up()) return;
  if (process.platform === 'darwin')
    spawn('open', ['-a', 'Ollama'], { stdio: 'ignore' }); // start the Ollama app if it is not running (login case)
  else {
    const server = spawn('ollama', ['serve'], { stdio: 'ignore', detached: true }); // Windows and Linux: the command-line server
    server.on('error', () => {}); // not installed: the backend reports it when a model is needed
    server.unref();
  }
  await waitFor(up, 40);
}

async function start() {
  await ensureOllama();
  const healthy = () => answers(PORT, '/health');
  if (await healthy()) return; // already running (dev)
  child = spawn(PYTHON, ['server.py'], { cwd: path.join(ROOT, 'backend'), stdio: ['ignore', 'inherit', 'inherit'] });
  child.on('exit', (code) => console.log('[backend] exited', code));
  await waitFor(healthy, 60);
}

function stop() {
  child?.kill();
}

/** The backend writes a secret only this user can read; the window must present it to connect. */
function authToken() {
  try {
    return fs.readFileSync(path.join(DATA_DIR, 'ws_token'), 'utf8').trim();
  } catch {
    return '';
  }
}

module.exports = { start, stop, authToken };
