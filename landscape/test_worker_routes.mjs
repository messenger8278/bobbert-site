import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import worker from '../labs-worker.mjs';

const publicDir = new URL('../public/', import.meta.url);
const feed = JSON.parse(readFileSync(new URL('landscape-reports/feed.json', publicDir)));
const origin = 'https://labs.bobbert.com';

async function routed(path) {
  const request = new Request(origin + path);
  return worker.fetch(request, { ASSETS: { fetch: r => new URL(r.url) } });
}

test('archive and every generated issue resolve to their existing HTML asset', async () => {
  const urls = ['/landscape-reports/', ...feed.items.map(item => new URL(item.url).pathname)];
  for (const url of urls) {
    const asset = url.replace(/\/$/, '') + '/index.html';
    for (const variant of [url, url.replace(/\/$/, '')]) {
      const served = await routed(variant);
      assert.equal(served.pathname, asset, variant);
      assert.ok(existsSync(new URL(asset.slice(1), publicDir)), asset);
    }
  }
});

test('supports future same-day report slugs without rewriting static files', async () => {
  assert.equal((await routed('/landscape-reports/2027-01-01-employment/')).pathname,
    '/landscape-reports/2027-01-01-employment/index.html');
  for (const path of ['/landscape-reports/employment.css', '/landscape-reports/feed.json',
                      '/landscape-reports/2026-12-22-employment/index.html', '/cwa.html',
                      '/landscape-reports/unknown/']) {
    assert.equal((await routed(path)).pathname, path);
  }
  assert.equal((await routed('/landscape-reports/2026-12-22-employment/?q=1')).search, '?q=1');
});
