import test from 'node:test';
import assert from 'node:assert/strict';
import admin from '../public/landscape-reports/admin.js';
const {freshness, easternDay, dependencyHealth}=admin;
const dayAt = n => new Date(Date.UTC(2026, 11, 1+n)).toISOString().slice(0,10);
const at=(age,stale,rotten,inclusive=false)=>freshness('2026-12-01',stale,rotten,inclusive,dayAt(age)).label;
test('weekly has one-day buffer and exact agreed greater-than cutoffs',()=>{
  assert.equal(at(8,8,16),'Fresh');
  assert.equal(at(9,8,16),'Stale');
  assert.equal(at(16,8,16),'Stale');
  assert.equal(at(17,8,16),'Rotten');
});
test('monthly is fresh at 15 days and crosses at 32/64',()=>{
  assert.equal(at(15,32,64,true),'Fresh');
  assert.equal(at(31,32,64,true),'Fresh');
  assert.equal(at(32,32,64,true),'Stale');
  assert.equal(at(63,32,64,true),'Stale');
  assert.equal(at(64,32,64,true),'Rotten');
});
test('exempt and invalid publication dates',()=>{
  assert.equal(at(100,0,0),'As needed');
  assert.equal(freshness('',8,16,false,'2026-12-23').label,'Unverified');
  assert.equal(easternDay(new Date('2026-12-23T02:00:00Z')),'2026-12-22');
});
test('rollup health reflects actual underlying publication freshness and coverage',()=>{
  assert.equal(dependencyHealth([{health:'healthy',freshness:'Fresh'}]),'healthy');
  assert.equal(dependencyHealth([{health:'healthy',freshness:'Stale'}]),'dependency_warning');
  assert.equal(dependencyHealth([{health:'healthy',freshness:'Rotten'}]),'dependency_warning');
  assert.equal(dependencyHealth([{health:'partial',freshness:'Fresh'}]),'dependency_warning');
  assert.equal(dependencyHealth([{health:'unverified',freshness:'Fresh'}]),'unverified');
});

test('source freshness can be unverified, unscheduled, exempt or stale independently',()=>{
  assert.equal(admin.sourceFreshness('',8,16,false,'2026-12-23').label,'Unverified');
  assert.equal(admin.sourceFreshness('',-1,-1,false,'2026-12-23').label,'Not scheduled');
  assert.equal(admin.sourceFreshness('',0,0,false,'2026-12-23').label,'As needed');
  assert.equal(admin.sourceFreshness('2026-12-01',8,16,false,'2026-12-23').label,'Rotten');
  assert.equal(admin.sourceAttention('good','Stale'),true);
  assert.equal(admin.sourceAttention('warning','Fresh'),true);
  assert.equal(admin.sourceAttention('neutral','Unverified'),false);
});
