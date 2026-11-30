'use strict';

const {spawn} = require('node:child_process');
const fs = require('node:fs/promises');
const {constants} = require('node:fs');
const os = require('node:os');
const path = require('node:path');

async function executable(file) {
  try {
    await fs.access(file, constants.X_OK);
    return (await fs.stat(file)).isFile();
  } catch { return false; }
}

async function openAssistantTerminal(provider) {
  if (!['codex', 'claude'].includes(provider)) throw new Error('Unknown assistant.');
  if (process.platform !== 'linux') throw new Error('Terminal assistants require the Linux edition.');
  const terminal = '/usr/bin/x-terminal-emulator';
  if (!await executable(terminal)) throw new Error('Install a Linux terminal such as Konsole to open a coding assistant.');
  const dirs = [...(process.env.PATH || '').split(':'), path.join(os.homedir(), '.local/bin')].filter(dir => path.isAbsolute(dir));
  let program;
  for (const dir of dirs) {
    const file = path.join(dir, provider);
    if (await executable(file)) { program = file; break; }
  }
  if (!program) throw new Error(`Install ${provider === 'codex' ? 'Codex CLI' : 'Claude Code'} on this computer and make the ${provider} command available to desktop apps.`);
  const work = path.join(os.homedir(), '.local/share/kernova-assistants', provider);
  await fs.mkdir(work, {recursive:true, mode:0o700});
  await launch(terminal, ['-e', program], work);
}

async function launch(file, args, cwd) {
  const child = spawn(file, args, {cwd, detached:true, stdio:'ignore', shell:false});
  await new Promise((resolve, reject) => {
    child.once('error', () => reject(new Error('The desktop application could not be opened.')));
    child.once('spawn', resolve);
  });
  child.unref();
}

// The normal profile and its private windows belong to Chromium. Browser forms
// and credentials never cross the KERNOVA IPC bridge.
async function openProfileWindow(page, profilePath, incognito = false, currentUrl = null) {
  let target;
  if (page === 'current') {
    const {safeWebUrl} = require('./navigation.cjs');
    target = safeWebUrl(currentUrl);
    if (!target) throw new Error('Open a website first.');
  } else if (page === 'gmail') {
    target = 'https://mail.google.com/';
  } else if (page === 'new') {
    // Chromium blocks external chrome:// launches. Open our local guide;
    // native settings and personal data stay in the browser's own menus.
    target = incognito ? 'about:blank' : 'file:///usr/share/kernova-browser/profile.html';
  } else {
    throw new Error('Unknown profile destination.');
  }
  if (process.platform !== 'linux' || !await executable('/usr/bin/chromium')) {
    throw new Error('The Linux profile needs Debian Chromium. Install chromium and chromium-sandbox in Discover.');
  }
  await fs.mkdir(profilePath, {recursive:true, mode:0o700});
  const args = ['--user-data-dir=' + profilePath, '--disable-sync', '--deny-permission-prompts',
    '--no-default-browser-check', '--no-first-run', '--new-window'];
  if (incognito) args.push('--incognito');
  args.push(target);
  await launch('/usr/bin/chromium', args, profilePath);
}

module.exports = {openAssistantTerminal, openProfileWindow};
