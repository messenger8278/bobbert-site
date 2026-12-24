import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync, readdirSync } from 'node:fs';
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

test('every Legislative Intelligence issue resolves within the existing Labs access boundary', async () => {
  const slugs = readdirSync(new URL('landscape-reports/', publicDir))
    .filter(slug => /^\d{4}-\d{2}-\d{2}-legislative$/.test(slug));
  assert.ok(slugs.length >= 7);
  for (const slug of slugs) {
    const base = '/landscape-reports/' + slug;
    const asset = base + '/index.html';
    for (const variant of [base, base + '/', asset]) {
      assert.equal((await routed(variant)).pathname, asset, variant);
      assert.ok(existsSync(new URL(asset.slice(1), publicDir)), asset);
    }
  }
});

test('admin resolves with or without slash', async () => {
  for (const path of ['/landscape-reports/admin','/landscape-reports/admin/','/landscape-reports/admin/index.html']) {
    assert.equal((await routed(path)).pathname, '/landscape-reports/admin/index.html');
  }
  assert.ok(existsSync(new URL('landscape-reports/admin/index.html',publicDir)));
});

test('SBIR tracker resolves with or without slash', async () => {
  for (const path of ['/landscape-reports/sbir','/landscape-reports/sbir/','/landscape-reports/sbir/index.html']) {
    assert.equal((await routed(path)).pathname,'/landscape-reports/sbir/index.html');
  }
  assert.ok(existsSync(new URL('landscape-reports/sbir/index.html',publicDir)));
});
