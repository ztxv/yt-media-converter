import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, join } from 'node:path';
import { configureTools, windowsBins } from './media-tools.mjs';

test('explicit folder wins, and missing probe is reported', () => {
  const env = { PATH: 'old', YOURIP_FFMPEG_DIR: tmpdir() };
  assert.throws(() => configureTools(env, path => !path.includes('ffprobe')), /FFprobe/);
  configureTools(env, () => true);
  assert.equal(env.PATH, tmpdir() + delimiter + 'old');
});

test('find versioned WinGet bin without aliases', () => {
  const local = mkdtempSync(join(tmpdir(), 'yourip-'));
  try {
    const bin = join(local, 'Microsoft', 'WinGet', 'Packages', 'Gyan.FFmpeg_source', 'ffmpeg-9.1-full_build', 'bin');
    mkdirSync(bin, { recursive: true });
    assert.ok(windowsBins(local).includes(bin));
  } finally { rmSync(local, { recursive: true }); }
});
