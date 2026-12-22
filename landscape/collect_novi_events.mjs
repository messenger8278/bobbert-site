// Refresh reviewed events from the centralized signage calendar (no Novi credential needed).
import { readFile, writeFile, rename } from 'node:fs/promises';
import { resolve } from 'node:path';
const FEED = 'https://signage.bobbert.com/api/rbtc-events';
import { pathToFileURL } from 'node:url';

const zone = 'America/New_York';
function localDate(ms) {
  const parts = new Intl.DateTimeFormat('en-US', {timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit'}).formatToParts(ms);
  const part = k => parts.find(p => p.type === k).value;
  return [part('year'), part('month'), part('day')].join('-');
}
const time = ms => new Intl.DateTimeFormat('en-US', {timeZone: zone, hour: 'numeric', minute: '2-digit'}).format(ms);
const matchKey = e => e.date + ':' + e.title.toLowerCase().replace(/[^a-z0-9]+/g, '');
export function combineEvents(slack, novi) {
  const slackCounts = new Map(), noviCounts = new Map();
  for (const e of slack) slackCounts.set(matchKey(e), (slackCounts.get(matchKey(e)) || 0) + 1);
  for (const e of novi) noviCounts.set(matchKey(e), (noviCounts.get(matchKey(e)) || 0) + 1);
  const byKey = new Map(slack.filter(e => slackCounts.get(matchKey(e)) === 1 && noviCounts.get(matchKey(e)) === 1).map(e => [matchKey(e), e]));
  const result = [...slack];
  for (const e of novi) {
    const old = byKey.get(matchKey(e));
    if (old) {
      result.splice(result.indexOf(old), 1);
      byKey.delete(matchKey(e));
      result.push({...e, support: old.support, additional_sources: [old.source]});
    } else result.push(e);
  }
  return result.sort((a,b) => (a.date || '9999').localeCompare(b.date || '9999') || a.title.localeCompare(b.title));
}
export function noviRows(events) {
  return events.map(e => ({
    id: 'novi-' + e.id, title: e.title, organizer: 'RBTC / Novi calendar',
    location: [e.location, e.address].filter(Boolean).join(' · '),
    date: localDate(e.start), end_date: localDate(e.end), date_status: 'Listed',
    time: e.allDay ? 'All day' : time(e.start) + ' – ' + time(e.end) + (localDate(e.end) !== localDate(e.start) ? ' (ends ' + localDate(e.end) + ')' : ''),
    support: 'Listed on RBTC calendar; staff role not specified.',
    summary: e.summary || 'See the event page for details.',
    source: e.url, source_kind: 'novi'
  }));
}
export function snapshotIssue(issue, snapshot, now=Date.now()) {
  if (!Array.isArray(snapshot.events) || !Number.isFinite(snapshot.updatedAt) || snapshot.version !== 2 || snapshot.events.length > 6 || snapshot.status === 'unavailable')
    throw new Error('Incomplete calendar snapshot');
  if (snapshot.events.some(e => !e.id || !e.title || !Number.isFinite(e.start) || !Number.isFinite(e.end) ||
      typeof e.url !== 'string' || !e.url.startsWith('https://member.rbtc.tech/events/')))
    throw new Error('Invalid event');
  const events = snapshot.events.filter(e => e.end > now);
  const slack = issue.slack_events || issue.events.filter(e => e.source_kind !== 'novi');
  return {...issue, slack_events: slack, events: combineEvents(slack, noviRows(events)),
    event_coverage: {...issue.event_coverage, novi: {status: 'partial', count: events.length,
      checked_at: new Date(snapshot.updatedAt).toISOString()}}};
}
export async function refresh(issue, now=Date.now(), fetcher=fetch) {
  const response = await fetcher(FEED, {redirect:'error',signal:AbortSignal.timeout(15000)});
  if (!response.ok) throw new Error('Calendar unavailable');
  return snapshotIssue(issue, await response.json(), now);
}
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const path = process.argv[2];
  if (!path) {
    console.error('Usage: node landscape/collect_novi_events.mjs <issue.json>');
    process.exitCode = 1;
  } else {
    try {
      const issue = JSON.parse(await readFile(path, 'utf8'));
      if (issue.report_type !== 'events') throw new Error('WRONG_REPORT_TYPE');
      const updated = await refresh(issue);
      await writeFile(path + '.tmp', JSON.stringify(updated, null, 2) + '\n');
      await rename(path + '.tmp', path);
      console.log('Novi events collected:', updated.event_coverage.novi.count);
    } catch (err) {
      // Do not echo upstream response bodies, key, or request options.
      console.error('Novi collection failed; existing issue preserved.', err.code || 'ERROR');
      process.exitCode = 1;
    }
  }
}
