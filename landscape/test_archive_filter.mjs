import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const source = readFileSync(new URL('../public/landscape-reports/archive-filter.js', import.meta.url), 'utf8');

test('archive starts hidden, keeps latest of both executive-level types, and reveals only searched matches', () => {
  const fields = new Map();
  for (const id of ['latest-reports','archived-reports','executive-reports','event-reports','archive-query','archive-from','archive-through','archive-type','archive-clear','latest-empty','executive-empty','events-empty','archive-empty','archive-status']) {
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
  const card = (type, days, textContent) => ({dataset:{type,date:day(days)},textContent});
  const current = card('executive',0,'Executive Briefing');
  const currentLegislative = card('legislative',4,'Legislative Intelligence');
  const superseded = card('executive',7,'Executive Briefing');
  const previousLegislative = card('legislative',12,'Legislative Intelligence');
  const currentEvent = card('events',1,'Regional Ecosystem Events');
  const previousEvent = card('events',3,'Regional Ecosystem Events');
  const recent = card('startup',7,'Virginia Startup Briefing');
  const old = card('startup',40,'Virginia Startup Briefing funding');
  const archive=fields.get('archived-reports'), executive=fields.get('executive-reports'), latest=fields.get('latest-reports');
  const events=fields.get('event-reports');
  executive.children=[current];
  events.children=[previousEvent];
  latest.children=[currentLegislative,previousLegislative,recent,currentEvent];
  archive.children=[superseded,old];
  vm.runInNewContext(source,{document:{getElementById:id=>fields.get(id)},Date});
  assert.deepEqual(executive.children,[current,currentLegislative]);
  assert.deepEqual(latest.children,[recent]);
  assert.deepEqual(events.children,[currentEvent]);
  assert.equal(currentEvent.hidden,false);
  assert.deepEqual(archive.children,[previousEvent,superseded,previousLegislative,old]);
  assert.equal(fields.get('archive-through').max,day(3));
  assert.equal(archive.hidden,true);
  assert.ok(archive.children.every(c=>c.hidden));
  assert.match(fields.get('archive-status').textContent,/4 archived briefings available/);
  fields.get('archive-type').value='legislative';
  fields.get('archive-type').listeners.change();
  assert.equal(archive.hidden,false);
  assert.equal(previousLegislative.hidden,false);
  assert.equal(superseded.hidden,true);
  assert.equal(old.hidden,true);
  assert.equal(currentLegislative.hidden,false);
  assert.match(fields.get('archive-status').textContent,/Showing 1 of 4/);
  fields.get('archive-clear').listeners.click();
  assert.equal(archive.hidden,true);
  assert.ok(archive.children.every(c=>c.hidden));
  fields.get('archive-type').value='events';
  fields.get('archive-type').listeners.change();
  assert.equal(previousEvent.hidden,false);
  assert.equal(currentEvent.hidden,false);
  assert.equal(superseded.hidden,true);
  fields.get('archive-clear').listeners.click();
  fields.get('archive-query').value='startup funding';
  fields.get('archive-query').listeners.input();
  assert.equal(old.hidden,false);
  assert.equal(previousLegislative.hidden,true);
  fields.get('archive-query').value='does not exist';
  fields.get('archive-query').listeners.input();
  assert.equal(archive.hidden,true);
  assert.match(fields.get('archive-status').textContent,/No archived briefings match/);
  fields.get('archive-clear').listeners.click();
  fields.get('archive-from').value=day(7);
  fields.get('archive-through').value=day(7);
  fields.get('archive-through').listeners.change();
  assert.equal(superseded.hidden,false);
  assert.equal(previousLegislative.hidden,true);
  assert.equal(archive.hidden,false);
  fields.get('archive-clear').listeners.click();
  assert.equal(archive.hidden,true);
});

test('current Investor Digest remains visible beyond 30 days and superseded editions archive immediately', () => {
  const fields = new Map();
  for (const id of ['latest-reports','archived-reports','executive-reports','event-reports','archive-query','archive-from','archive-through','archive-type','archive-clear','latest-empty','executive-empty','events-empty','archive-empty','archive-status']) {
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
  const current = {dataset:{type:'capital',date:day(75)},textContent:'Investor Digest'};
  const previous = {dataset:{type:'capital',date:day(160)},textContent:'Investor Digest'};
  const ordinary = {dataset:{type:'startup',date:day(40)},textContent:'Startup Briefing'};
  fields.get('archived-reports').children=[current,previous,ordinary];
  vm.runInNewContext(source,{document:{getElementById:id=>fields.get(id)},Date});
  assert.deepEqual(fields.get('latest-reports').children,[current]);
  assert.deepEqual(fields.get('archived-reports').children,[ordinary,previous]);
  assert.equal(current.hidden,false);
  fields.get('archive-type').value='capital';
  fields.get('archive-type').listeners.change();
  assert.equal(previous.hidden,false);
  assert.equal(ordinary.hidden,true);
  assert.equal(fields.get('archive-status').textContent,'Showing 1 of 2 archived briefings.');
});

test('persistent SBIR tracker remains in Latest Briefings regardless of its date', () => {
  const fields = new Map();
  for (const id of ['latest-reports','archived-reports','executive-reports','event-reports','archive-query','archive-from','archive-through','archive-type','archive-clear','latest-empty','executive-empty','events-empty','archive-empty','archive-status']) {
    fields.set(id,{children:[],value:'',addEventListener(){},append(card){for(const field of fields.values()) field.children=field.children.filter(c=>c!==card);this.children.push(card);}});
  }
  const tracker={dataset:{type:'sbir-tracker',date:'2020-01-01'},textContent:'Tracker'};
  fields.get('latest-reports').children=[tracker];
  vm.runInNewContext(source,{document:{getElementById:id=>fields.get(id)},Date});
  assert.deepEqual(fields.get('latest-reports').children,[tracker]);
  assert.equal(tracker.hidden,false);
});
