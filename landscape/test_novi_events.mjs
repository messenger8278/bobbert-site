import {test} from 'node:test';
import assert from 'node:assert/strict';
import {refresh,snapshotIssue} from './collect_novi_events.mjs';
const now=Date.parse('2026-12-22T18:00Z');
const events=Array.from({length:5},(_,i)=>({id:'event-'+i,title:'Event '+i,start:Date.parse('2027-01-10T16:00Z'),end:Date.parse('2027-01-10T17:00Z'),location:'Roanoke',url:'https://member.rbtc.tech/events/event-'+i,summary:'Open event',InternalNotes:'PRIVATE'}));
const snapshot={version:2,updatedAt:now,events};
test('existing signage feed merges duplicate Slack events and excludes extraneous fields',async()=>{
 const slack={date:'2027-01-10',title:'Event 0',source:'https://rbia-rbtc.slack.com/archives/C0BPU68CMEK/p1',support:'Hosting support'};
 const out=await refresh({report_type:'events',events:[slack]},now,async(url,options)=>{
  assert.equal(url,'https://signage.bobbert.com/api/rbtc-events');
  assert.equal(options.headers,undefined);
  return Response.json(snapshot);
 });
 assert.equal(out.events.length,5);
 assert.equal(out.event_coverage.novi.count,5);
 assert.equal(out.events[0].support,'Hosting support');
 assert.deepEqual(out.events[0].additional_sources,[slack.source]);
 assert.ok(!JSON.stringify(out).includes('PRIVATE'));
});
test('limited snapshot is explicitly marked; remote collector rejects incomplete feeds',async()=>{
 const original={events:[]};
 const partial={updatedAt:now,events};
 assert.equal(snapshotIssue(original,snapshot,now).event_coverage.novi.status,'partial');
 await assert.rejects(refresh(original,now,async()=>Response.json(partial)));
 assert.deepEqual(original,{events:[]});
});
