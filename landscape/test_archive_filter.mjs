import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const source = readFileSync(new URL('../public/landscape-reports/archive-filter.js', import.meta.url), 'utf8');

test('archived executive editions are immediately filterable, including within 30 days', () => {
  const fields = new Map();
  for (const id of ['latest-reports', 'archived-reports', 'executive-reports', 'archive-from', 'archive-through', 'archive-type', 'archive-clear', 'latest-empty', 'executive-empty', 'archive-empty', 'archive-status']) {
    fields.set(id, { children: [], value: '', listeners: {}, addEventListener(event, handler) { this.listeners[event] = handler; },
      append(card) {
        for (const field of fields.values()) field.children = field.children.filter(c => c !== card);
        this.children.push(card);
      } });
  }
  const day = offset => {
    const today = new Date();
    const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - offset);
    return [d.getFullYear(), String(d.getMonth()+1).padStart(2,'0'), String(d.getDate()).padStart(2,'0')].join('-');
  };
  const current = { dataset: { type: 'executive', date: day(0) } };
  const superseded = { dataset: { type: 'executive', date: day(7) } };
  const recent = { dataset: { type: 'startup', date: day(7) } };
  const old = { dataset: { type: 'startup', date: day(40) } };
  fields.get('executive-reports').children = [current];
  fields.get('latest-reports').children = [recent];
  fields.get('archived-reports').children = [superseded, old];
  vm.runInNewContext(source, { document: { getElementById: id => fields.get(id) }, Date });
  assert.deepEqual(fields.get('executive-reports').children, [current]);
  assert.deepEqual(fields.get('latest-reports').children, [recent]);
  assert.deepEqual(fields.get('archived-reports').children, [superseded, old]);
  assert.equal(fields.get('archive-through').max, day(7));
  fields.get('archive-type').value = 'executive';
  fields.get('archive-type').listeners.change();
  assert.equal(superseded.hidden, false);
  assert.equal(old.hidden, true);
  assert.equal(current.hidden, false);
  fields.get('archive-from').value = day(7);
  fields.get('archive-through').value = day(7);
  fields.get('archive-through').listeners.change();
  assert.equal(superseded.hidden, false);
  assert.match(fields.get('archive-status').textContent, /Showing 1 of 2/);
});
