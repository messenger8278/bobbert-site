/* Only anonymous, public GitHub Actions metadata. No credentials or private task data. */
const automationApi = 'https://api.github.com/repos/messenger8278/bobbert-site/actions/workflows/';
function nextMondayUtc(now,hour=13,minute=30) {
  const next = new Date(now);
  next.setUTCHours(hour,minute,0,0);
  next.setUTCDate(next.getUTCDate() + (8-next.getUTCDay())%7);
  if (next <= now) next.setUTCDate(next.getUTCDate()+7);
  return next;
}
function nextLocalDay(now,weekday,hour,zone) {
  const parts=Object.fromEntries(new Intl.DateTimeFormat('en-US',{timeZone:zone,year:'numeric',month:'numeric',day:'numeric',hour:'numeric',minute:'numeric',hourCycle:'h23'}).formatToParts(now).map(p=>[p.type,p.value]));
  const day=new Date(Date.UTC(+parts.year,+parts.month-1,+parts.day));
  let delta=(7+weekday-day.getUTCDay())%7;
  if (!delta && +parts.hour>=hour) delta=7;
  day.setUTCDate(day.getUTCDate()+delta);
  return new Intl.DateTimeFormat('en-US',{timeZone:'UTC',month:'short',day:'numeric',year:'numeric'}).format(day);
}
function schedulerHealth(workflow, run, now) {
  if (workflow.state !== 'active') return {label:'Scheduler disabled',tone:'bad'};
  if (!run) return {label:'Awaiting first run',tone:'warning'};
  if (run.status !== 'completed') return {label:'In progress / queued',tone:'neutral'};
  if (run.conclusion !== 'success') return {label:'Last run unsuccessful',tone:'bad'};
  if (now - new Date(run.created_at) > 8*86400000) return {label:'Run overdue',tone:'warning'};
  return {label:'Last run successful',tone:'good'};
}
function diagnosticUrl(id) {
  return Number.isSafeInteger(id) && id > 0 ? 'https://github.com/messenger8278/bobbert-site/actions/runs/'+id : null;
}
if (typeof module !== 'undefined') module.exports = {nextMondayUtc,nextLocalDay,schedulerHealth,diagnosticUrl};
if (typeof document !== 'undefined') {
  for (const task of document.querySelectorAll('.admin-automation tr[data-zone]')) {
    task.querySelector('.automation-next').textContent='Next expected: '+nextLocalDay(new Date(),+task.dataset.weekday,+task.dataset.hour,task.dataset.zone);
  }
  const metric = document.querySelector('#automation-github-state');
  const deploy = document.querySelector('#automation-deploy');
  const date = timestamp => timestamp ? new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',dateStyle:'medium',timeStyle:'short'}).format(new Date(timestamp))+' ET' : 'Not recorded';
  const get = async path => {
    const response = await fetch(automationApi+path,{headers:{Accept:'application/vnd.github+json'},signal:AbortSignal.timeout(7000)});
    if (!response.ok) {const error=new Error('API unavailable');error.status=response.status;throw error;}
    return response.json();
  };
  const rows = Array.from(document.querySelectorAll('.admin-automation tr[data-workflow]'));
  const states = new Map();
  function show(row,label,tone) {
    const badge=row.querySelector('.automation-status');
    badge.textContent=label;badge.className='admin-badge automation-status '+tone;
    states.set(row.dataset.workflow,tone);
    const healthy=[...states.values()].filter(t=>t==='good').length;
    metric.textContent=healthy+' / '+rows.length+(states.size<rows.length?' · checking':'');
  }
  for (const row of rows) {
    const workflow=row.dataset.workflow;
    get(workflow).then(async metadata => {
      if (metadata.state !== 'active') {show(row,'Scheduler disabled','bad');return;}
      const [attempt,good]=await Promise.all([get(workflow+'/runs?branch=main&per_page=1'),get(workflow+'/runs?branch=main&status=success&per_page=1')]);
      const latest=attempt.workflow_runs[0],success=good.workflow_runs[0];
      const health=schedulerHealth(metadata,latest,new Date());
      show(row,health.label,health.tone);
      row.querySelector('.automation-next').textContent=date(nextMondayUtc(new Date(),+row.dataset.utcHour,+row.dataset.utcMinute));
      row.querySelector('.automation-attempt').textContent=date(latest?.created_at);
      const link=row.querySelector('.automation-diagnostics'),url=diagnosticUrl(latest?.id);
      if (link && url) {link.href=url;link.hidden=false;}
      row.querySelector('.automation-success').textContent=date(success?.updated_at);
    }).catch(error => show(row,error.status===404?'Scheduler not verified on main':'Execution status unavailable','warning'));
  }
  get('deploy-labs.yml/runs?branch=labs-site&status=success&per_page=1').then(data => {
    deploy.textContent=date(data.workflow_runs[0]?.updated_at);
    const link=document.querySelector('#automation-deploy-diagnostics'), url=diagnosticUrl(data.workflow_runs[0]?.id);
    if (link && url) {link.href=url;link.hidden=false;}
  }).catch(()=>{deploy.textContent='Status unavailable';});
}
