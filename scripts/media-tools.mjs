import { spawnSync } from 'node:child_process';
import { readdirSync } from 'node:fs';
import { delimiter, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = dirname(dirname(fileURLToPath(import.meta.url)));

function directories(path) {
  try {
    return readdirSync(path, { withFileTypes: true }).filter(entry => entry.isDirectory())
      .map(entry => entry.name).sort((a, b) => b.localeCompare(a, 'en', { numeric: true }));
  } catch { return []; }
}

export function windowsBins(local, programs) {
  const bins = ['C:\\ffmpeg\\bin'];
  if (programs) bins.push(join(programs, 'ffmpeg', 'bin'));
  if (local) {
    const winget = join(local, 'Microsoft', 'WinGet');
    bins.push(join(winget, 'Links'));
    const packages = join(winget, 'Packages');
    for (const name of directories(packages).filter(n => /^Gyan\.FFmpeg(?:\.|_)/i.test(n))) {
      const folder = join(packages, name);
      bins.push(join(folder, 'bin'), ...directories(folder).filter(n => /^ffmpeg-/i.test(n)).map(n => join(folder, n, 'bin')));
    }
  }
  return bins;
}

export function configureTools(env = process.env, works = binary =>
  spawnSync(binary, ['-version'], { stdio: 'ignore', timeout: 5000 }).status === 0) {
  const win = process.platform === 'win32';
  const names = ['ffmpeg', 'ffprobe'].map(n => win ? n + '.exe' : n);
  const explicit = env.YOURIP_FFMPEG_DIR;
  const candidates = explicit ? [resolve(explicit)] : [
    ...env.PATH.split(delimiter).filter(Boolean).map(p => p.replace(/^"|"$/g, '')),
    join(root, 'bin'), join(root, 'ffmpeg', 'bin'),
    ...(win ? windowsBins(env.LOCALAPPDATA, env.ProgramFiles) : ['/opt/homebrew/bin', '/usr/local/bin', '/usr/bin']),
  ];
  for (const dir of new Set(candidates)) {
    if (names.every(name => works(join(dir, name)))) {
      env.PATH = dir + delimiter + env.PATH;
      env.YOURIP_FFMPEG_DIR = dir;
      return;
    }
  }
  if (!explicit && names.every(works)) return;
  throw new Error('Both FFmpeg and FFprobe must run. Set YOURIP_FFMPEG_DIR to the bin folder containing both, or install FFmpeg and restart your terminal.');
}
