// npm run dev  →  start Metro over the USB cable (not Wi-Fi).
//
// Why: the dev build remembers Metro by the PC's Wi-Fi IP (e.g. 10.50.244.35).
// That IP changes (new network, router restart, hotspot), and then the app fails
// with "NoRouteToHostException: Host unreachable". Over USB we use
// `adb reverse`, so the phone's localhost:8081 is the PC's port 8081 — no IP at all.
const { spawnSync, spawn } = require('child_process');
const path = require('path');
const fs = require('fs');

const PORT = process.env.RCT_METRO_PORT || '8081';

function findAdb() {
  const exe = process.platform === 'win32' ? 'adb.exe' : 'adb';
  for (const root of [process.env.ANDROID_HOME, process.env.ANDROID_SDK_ROOT]) {
    if (!root) continue;
    const p = path.join(root, 'platform-tools', exe);
    if (fs.existsSync(p)) return p;
  }
  return 'adb'; // hope it is on PATH
}

const adb = findAdb();
const devices = spawnSync(adb, ['devices'], { encoding: 'utf8' });
if (devices.error) {
  console.error(`Could not run adb (${adb}). Set ANDROID_HOME or add platform-tools to PATH.`);
  process.exit(1);
}
const ids = devices.stdout
  .split('\n')
  .slice(1)
  .map((l) => l.trim().split(/\s+/))
  .filter(([id, state]) => id && state === 'device')
  .map(([id]) => id);

if (ids.length === 0) {
  console.error('No phone found. Plug in the USB cable, unlock the phone and allow USB debugging.');
  process.exit(1);
}

for (const id of ids) {
  const r = spawnSync(adb, ['-s', id, 'reverse', `tcp:${PORT}`, `tcp:${PORT}`], { encoding: 'utf8' });
  if (r.status !== 0) {
    console.error(`adb reverse failed on ${id}: ${r.stderr || r.stdout}`);
    process.exit(1);
  }
  console.log(`USB link ready on ${id}: phone localhost:${PORT} -> PC :${PORT}`);
}

// --localhost: Metro tells the app to use localhost:8081 (works through adb reverse).
// --android: opens the dev build on the phone with that URL (no stale Wi-Fi IP).
const extra = process.argv.slice(2);
const child = spawn('npx', ['expo', 'start', '--localhost', '--android', ...extra], {
  stdio: 'inherit',
  shell: true,
});
child.on('exit', (code) => process.exit(code ?? 0));
