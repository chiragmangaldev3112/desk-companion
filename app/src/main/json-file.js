// Small JSON files in the user-data folder (window position, last greeting).
const fs = require('fs');
const path = require('path');
const { app } = require('electron');

const file = (name) => path.join(app.getPath('userData'), name);

function read(name) {
  try {
    return JSON.parse(fs.readFileSync(file(name), 'utf8'));
  } catch {
    return null;
  }
}

function write(name, value) {
  try {
    fs.writeFileSync(file(name), JSON.stringify(value));
  } catch {
    /* not important enough to fail over */
  }
}

module.exports = { read, write };
