import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const {nextMondayUtc,nextLocalDay,schedulerHealth,diagnosticUrl}=require('../public/landscape-reports/automation.js');
test('weekly schedule is UTC and strictly after now',()=>{
  assert.equal(nextMondayUtc(new Date('2026-12-24T12:00:00Z')).toISOString(),'2026-12-28T13:30:00.000Z');
  assert.equal(nextMondayUtc(new Date('2026-12-28T13:30:00Z')).toISOString(),'2027-01-04T13:30:00.000Z');
  assert.equal(nextMondayUtc(new Date('2026-12-28T13:30:00Z'),15,30).toISOString(),'2026-12-28T15:30:00.000Z');
});
test('scheduler health never infers success from configuration',()=>{
  const now=new Date('2026-12-28T18:00:00Z');
  const run={status:'completed',conclusion:'success',created_at:'2026-12-28T13:30:00Z'};
  assert.equal(schedulerHealth({state:'active'},undefined,now).tone,'warning');
  assert.equal(schedulerHealth({state:'active'},run,now).tone,'good');
  assert.equal(schedulerHealth({state:'active'},{...run,conclusion:'failure'},now).tone,'bad');
  assert.equal(schedulerHealth({state:'active'},{...run,created_at:'2026-12-14T13:30:00Z'},now).label,'Run overdue');
  assert.equal(schedulerHealth({state:'disabled_manually'},run,now).label,'Scheduler disabled');
});

test('task next expected date respects local day and hour',()=>{
  assert.equal(nextLocalDay(new Date('2026-12-28T12:59:00Z'),1,8,'America/New_York'),'Dec 28, 2026');
  assert.equal(nextLocalDay(new Date('2026-12-28T13:00:00Z'),1,8,'America/New_York'),'Jan 4, 2027');
});

test('diagnostics link uses only a validated GitHub run identifier',()=>{
  assert.equal(diagnosticUrl(52415437042),'https://github.com/messenger8278/bobbert-site/actions/runs/52415437042');
  assert.equal(diagnosticUrl('https://evil.example'),null);
  assert.equal(diagnosticUrl(-1),null);
});
