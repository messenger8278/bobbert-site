'use strict';
const $ = id => document.getElementById(id);
const val = id => $(id).value;
const num = id => val(id).trim() === '' ? NaN : Number(val(id));
const fmt = (x, digits=2) => Number.isFinite(x) ? x.toLocaleString('en-US',{maximumFractionDigits:digits}) : '—';
const round = (x, digits=4) => Number(x.toFixed(digits));
const valid = id => $(id).checkValidity() && Number.isFinite(num(id));
const put = (id, value) => { $(id).textContent = value; };
const set = (id, value) => { $(id).value = String(value ?? ''); };
const fields = [...document.querySelectorAll('.tool-panel input,.tool-panel select,.tool-panel textarea')];
const keys = {settings:'bobbert-laser-workshop-v1',log:'bobbert-laser-log-v1'};
let logs = [], selected = 0, matrix = [], active = 'calculator';
try {
  const saved = JSON.parse(localStorage.getItem(keys.settings) || '{}');
  fields.forEach(el => { if (Object.prototype.hasOwnProperty.call(saved,el.id)) { if(el.type==="checkbox")el.checked=saved[el.id]===true;else el.value=saved[el.id]; } });
  // Preserve freely entered materials saved by the earlier version.
  if (!$('materialName').value) {
    const previous = String(saved.materialName || '').trim();
    set('materialName',previous?'custom':'Common pine plywood');
    if(previous)set('customMaterial',previous);
  }
  const entries = JSON.parse(localStorage.getItem(keys.log) || '[]');
  if (Array.isArray(entries)) logs = entries;
} catch {}
function persist() {
  try { localStorage.setItem(keys.settings,JSON.stringify(Object.fromEntries(fields.map(el=>[el.id,el.type==="checkbox"?el.checked:el.value])))); } catch {}
}
function openTab(id) {
  active = id;
  document.querySelectorAll('.tool-panel').forEach(el => el.hidden = el.id !== id);
  document.querySelectorAll('[data-tab]').forEach(el => el.setAttribute('aria-selected',String(el.dataset.tab===id)));
  if (id === 'log') renderLog();
}
document.querySelectorAll('[data-tab]').forEach(el=>el.addEventListener('click',()=>openTab(el.dataset.tab)));
function materialLabel() {
  return val('materialName')==='custom' ? val('customMaterial').trim() || 'Custom material (unspecified)' : val('materialName');
}
function renderMaterial() {
  const name=val('materialName');
  $('customMaterialField').hidden=name!=='custom';
  const notes={
    'Common pine plywood':'Construction plywood varies substantially in its core, glue, resin and voids. Use only stock confirmed safe for laser processing; test each batch.',
    'Birch laser plywood':'Birch plywood may have different core veneers and adhesives. Use laser-compatible stock and record the supplier or grade.',
    'Pine':'Light solid wood. Resin pockets, knots and species differences can change scorching and cutting behavior.',
    'Poplar':'Yellow poplar is a relatively light hardwood, grouped with pine here for practical testing.',
    'Red oak':'Medium hardwood grouping is a useful starting point, not a guaranteed cutting difficulty; grain and moisture matter.',
    'American walnut':'Test the actual stock; grain, moisture and individual boards can affect results.',
    'White ash':'Test the actual stock; the coarse grain and board-to-board variation can affect edge quality.',
    'White oak':'Dense hardwood category. Verify settings on scrap rather than extrapolating from a lighter wood.',
    'Hard maple':'Dense hardwood category. Verify settings on scrap rather than extrapolating from a lighter wood.',
    'American beech':'Dense hardwood category. Verify settings on scrap rather than extrapolating from a lighter wood.',
    'Approved cast acrylic':'Verify that the acrylic is compatible with your machine and laser wavelength.',
    'Approved MDF':'Confirm that the panel and binder are approved for laser processing and use suitable extraction.',
    'custom':'Confirm material composition and machine compatibility before testing.'
  };
  put('materialNote',notes[name]||'Choose approved stock. Categories are descriptive, not power or speed presets.');
}
function candidate() {
  const ceiling=num('ceiling'), power=num('power'), watts=num('watts'), speed=num('speed'), passes=num('passes'), length=num('length');
  const safe=['ceiling','power','speed','passes','length','thickness'].every(valid) && power<=ceiling;
  const beam=safe && valid('watts') ? watts*power/ceiling : NaN;
  const dose=beam/speed, total=dose*passes;
  return {ceiling,power,watts,speed,passes,length,safe,beam,dose,total};
}
function reference(c) {
  const w=num('refWatts'), s=num('refSpeed'), p=num('refPasses');
  const ready=['refWatts','refSpeed','refPasses'].every(valid);
  const energy=ready ? w/s*p : NaN;
  if(Number.isFinite(c.beam)&&ready) return {energy,mode:'optical',ratio:c.total/energy,equalSpeed:c.beam*c.passes/energy,equalPasses:energy*c.speed/c.beam};
  if(c.safe && $('sameMachine').checked && ['refCommand','refSpeed','refPasses'].every(valid)) {
    const e=num('refCommand')/s*p;
    return {energy,mode:'command',ratio:(c.power/c.speed*c.passes)/e,equalSpeed:c.power*c.passes/e,equalPasses:e*c.speed/c.power};
  }
  return {energy,mode:'none',ratio:NaN,equalSpeed:NaN,equalPasses:NaN};
}
function renderCalc() {
  const c=candidate(), r=reference(c);
  put('estimateBasis',Number.isFinite(c.beam) ? val('basis')+' ceiling' : 'Output unknown');
  put('totalDose',fmt(c.total,3)); put('beamPower',fmt(c.beam)); put('perDose',fmt(c.dose,3));
  put('convertedSpeed',c.safe ? fmt(c.speed*60) : '—');
  const t=c.length*c.passes/c.speed;
  put('travel',c.safe ? t>=60 ? fmt(t/60,2)+' min' : fmt(t,2)+' s' : '—');
  const note=$('candidateNote');
  note.classList.toggle('error',!c.safe);
  note.textContent=!c.safe ? 'Check candidate fields: command must not exceed the entered ceiling, speed must be positive, and passes must be a whole number.' : 'Planning values only. Confirm speed units and safe machine current, then validate on scrap.';
  $('toMatrix').disabled=!c.safe;
  put('comparisonBasis',r.mode==='command'?'(command proxy)':r.mode==='optical'?'(optical estimate)':'');
  put('doseRatio',Number.isFinite(r.ratio)?fmt(r.ratio,3)+'×':'—');
  put('equalSpeed',Number.isFinite(r.equalSpeed)?fmt(r.equalSpeed,3)+' mm/s':'—');
  put('equalPasses',fmt(r.equalPasses,2));
  const notes=[];
  if(r.mode==='command') notes.push('Command-only comparison assumes proportional response on the same machine under unchanged optics and setup. It is not a measurement of optical watts or line energy.');
  else if (!Number.isFinite(r.energy)) notes.push('Enter the optical power delivered during the reference test. A controller percentage or partial depth alone cannot establish watts.');
  else if (!Number.isFinite(c.beam)) notes.push('Enter optical output at your target machine’s safe ceiling before comparing energy.');
  else notes.push('Equal-energy values compare total nominal line exposure only; they are not cutting recommendations. Pass count is displayed as a mathematical equivalent, not a command.');
  if (val('refResult')==='partial') notes.push('The reference did not cut through. Matching its exposure does not establish a through-cut.');
  if (val('refResult')==='through') notes.push('A through-cut reference is useful only for comparable stock, optics, machine behavior and setup.');
  if (valid('refThickness') && Math.abs(num('thickness')-num('refThickness'))>0.01) notes.push('Stock thickness differs; no thickness extrapolation is made.');
  put('referenceNote',notes.join(' '));
  put('logSnapshot',`${val('machine')} · ${materialLabel()} · ${fmt(num('thickness'))} mm · ${fmt(c.speed)} mm/s · ${fmt(c.power)}% · ${fmt(c.passes)} pass(es)`);
  $('saveLog').disabled=!c.safe;
}
function renderMatrix() {
  const ids=['minSpeed','maxSpeed','minPower','maxPower','rows','cols','cell','gap','testPasses','ceiling'];
  const loS=num('minSpeed'), hiS=num('maxSpeed'), loP=num('minPower'), hiP=num('maxPower'), rows=num('rows'), cols=num('cols'), side=num('cell'), gap=num('gap'), passes=num('testPasses');
  const okay=ids.every(valid) && loS<=hiS && loP<=hiP && hiP<=num('ceiling');
  const grid=$('matrixGrid'); grid.replaceChildren(); matrix=[];
  ['matrixCsv','matrixSvg','couponSvg','useSelected'].forEach(id=>$(id).disabled=!okay);
  $('matrixError').classList.toggle('error',!okay);
  put('matrixError',okay?'All settings are user-defined test candidates. Verify the safe power ceiling for this machine before running.':'Check matrix bounds: lower ≤ upper, valid dimensions/counts, and maximum command at or below the machine ceiling.');
  if (!okay) {put('gridSize','—');put('selectedTitle','Invalid test bounds');put('selectedSettings','—');return;}
  const width=cols*side+(cols-1)*gap, height=rows*side+(rows-1)*gap;
  put('gridSize',fmt(width)+' × '+fmt(height)+' mm');
  grid.style.gridTemplateColumns=`minmax(58px,auto) repeat(${cols},minmax(32px,1fr))`;
  const lab=(label)=>{const d=document.createElement('div');d.className='matrix-label';d.textContent=label;grid.append(d);};
  lab('mm/s ↓  % →');
  const powers=Array.from({length:cols},(_,i)=>round(loP+i*(hiP-loP)/(cols-1),4));
  powers.forEach(p=>lab(fmt(p,4)+'%'));
  const low=loP/hiS, high=hiP/loS;
  for(let i=0;i<rows;i++){
    const speed=round(hiS-i*(hiS-loS)/(rows-1),4); lab(fmt(speed,4));
    for(let j=0;j<cols;j++){
      const power=powers[j], heat=high===low?0:(power/speed-low)/(high-low), index=matrix.length, name=String.fromCharCode(65+i)+(j+1);
      matrix.push({name,speed,power,passes,x:j*(side+gap),y:i*(side+gap),side});
      const button=document.createElement('button');button.type='button';button.className='coupon';button.style.setProperty('--heat',`hsl(28 60% ${91-heat*43}%)`);button.textContent=name;
      button.title=`${name}: ${speed} mm/s, ${power}%`;button.setAttribute('aria-label',button.title);
      button.addEventListener('click',()=>{selected=index;updateSelection();});grid.append(button);
    }
  }
  selected=Math.min(selected,matrix.length-1);updateSelection();
}
function updateSelection() {
  const item=matrix[selected]; if (!item)return;
  [...$('matrixGrid').querySelectorAll('button')].forEach((b,i)=>b.setAttribute('aria-pressed',String(i===selected)));
  put('selectedTitle',item.name+' · '+materialLabel());
  put('selectedSettings',`${fmt(item.speed,4)} mm/s · ${fmt(item.power,4)}% · ${item.passes} pass(es)`);
}
function renderFocus() {
  const l=num('rampLength'), a=num('lowGap'), b=num('highGap'), pos=num('bestPos');
  const okay=['rampLength','lowGap','highGap'].every(valid) && a>b;
  const position=okay && valid('bestPos') && pos>=0 && pos<=l;
  const rise=a-b, focus=position?a-rise*pos/l:NaN;
  put('rampAngle',okay?fmt(Math.atan(rise/l)*180/Math.PI)+'° slope':'Invalid ramp');
  put('rampRise',okay?fmt(rise):'—');put('focalGap',fmt(focus,3));put('focusPosition',position?fmt(pos):'—');
  ['focusSvg','focusCsv'].forEach(id=>$(id).disabled=!okay);
  put('focusNote',!okay?'The low-end nozzle gap must exceed the high-end gap. Enter positive gaps and span.':val('bestPos')!==''&&!position?'Measured position must be within the horizontal test span.':'The narrowest mark is your observable focal position. Repeat a finer ramp or height-step test to confirm. Focal length and nozzle standoff are different measurements.');
  const x=55+(position?pos/l:.5)*340, y=166-(position?pos/l:.5)*68;
  $('rampDiagram').innerHTML=`<svg viewBox="0 0 450 225" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Schematic, not to scale: laser head fixed above ramp rising left to right"><defs><pattern id="dash" width="8" height="8" patternUnits="userSpaceOnUse"><path d="M0 8L8 0" stroke="currentColor" stroke-opacity=".12"/></pattern></defs><rect x="55" y="166" width="340" height="12" fill="url(#dash)"/><path d="M55 166L395 98V178H55Z" fill="#b79b75" fill-opacity=".42" stroke="#a08052"/><path d="M55 166L395 98" stroke="#a08052" stroke-width="3"/><line x1="55" y1="50" x2="395" y2="50" stroke="currentColor" stroke-dasharray="5 5" opacity=".55"/><rect x="198" y="15" width="54" height="24" rx="4" fill="currentColor" opacity=".7"/><path d="M211 39h28l-8 11h-12z" fill="currentColor"/><line x1="55" y1="53" x2="55" y2="163" stroke="currentColor" stroke-dasharray="4 4" opacity=".5"/><line x1="395" y1="53" x2="395" y2="95" stroke="currentColor" stroke-dasharray="4 4" opacity=".5"/><text x="60" y="78" fill="currentColor" font-size="12">${okay?fmt(a)+' mm gap':'Low gap'}</text><text x="390" y="78" text-anchor="end" fill="currentColor" font-size="12">${okay?fmt(b)+' mm gap':'High gap'}</text>${position?`<line x1="${x}" y1="50" x2="${x}" y2="${y}" stroke="#ff7034" stroke-width="2"/><circle cx="${x}" cy="${y}" r="5" fill="#ff7034"/><text x="${x}" y="193" text-anchor="middle" fill="#ff7034" font-size="12" font-weight="bold">FOCUS</text>`:''}<text x="55" y="212" fill="currentColor" font-size="11">LOW / 0</text><text x="395" y="212" text-anchor="end" fill="currentColor" font-size="11">HIGH / ${okay?fmt(l)+' mm':'—'}</text></svg>`;
}
function renderAll(){renderMaterial();renderCalc();renderMatrix();renderFocus();if(active==='log')renderLog();persist();}
fields.forEach(el=>el.addEventListener('input',renderAll));
document.querySelectorAll('[data-power]').forEach(btn=>btn.addEventListener('click',()=>{set('watts',btn.dataset.power);set('basis','Estimated');renderAll();}));
$('clearWatts').addEventListener('click',()=>{set('watts','');renderAll();});
$('walnutReference').addEventListener('click',()=>{
  $('sameMachine').checked=false;Object.entries({refMaterial:'Black walnut · historical aged CO₂ tube test',refWatts:'',refSpeed:20,refPasses:10,refThickness:'',refResult:'partial',refDepth:3.175,refCommand:100}).forEach(([k,v])=>set(k,v));renderAll();
});
$('toMatrix').addEventListener('click',()=>{
  const c=candidate();if(!c.safe)return;
  set('minSpeed',round(c.speed,4));set('maxSpeed',round(Math.min(100000,c.speed*1.5),4));set('minPower',Math.max(1,Math.floor(c.power*.5)));set('maxPower',c.power);set('testPasses',c.passes);set('shape',val('operation')==='Line engraving'?'line':'square');
  selected=0;renderAll();openTab('material');
});
$('useSelected').addEventListener('click',()=>{const m=matrix[selected];if(!m)return;set('speed',m.speed);set('power',m.power);set('passes',m.passes);renderAll();openTab('calculator');});
function download(name,content,type) {
  const blob=new Blob([content],{type});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function csv(rows){return rows.map(row=>row.map(v=>{let s=String(v??'');if(/^[=+@-]/.test(s)&&!/^[-+]?\d+(\.\d+)?$/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';}).join(',')).join('\r\n');}
function svg(w,h,geometry){return `<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="${w}mm" height="${h}mm" viewBox="0 0 ${w} ${h}"><g fill="none" stroke="#000000" stroke-width="0.05">${geometry}</g></svg>`;}
function shape(m,x=m.x,y=m.y){const s=m.side;switch(val('shape')){case 'circle':return `<circle cx="${x+s/2}" cy="${y+s/2}" r="${s/2}"/>`;case 'line':return `<path d="M${x} ${y+s/2}H${x+s}"/>`;default:return `<rect x="${x}" y="${y}" width="${s}" height="${s}"/>`;}}
$('matrixCsv').addEventListener('click',()=>{if(!matrix.length)return;download('laser-material-test.csv',csv([['coupon','material','stock_thickness_mm','speed_mm_s','speed_mm_min','command_percent','passes','x_mm','y_mm','shape','size_mm'],...matrix.map(m=>[m.name,materialLabel(),num('thickness'),m.speed,round(m.speed*60),m.power,m.passes,m.x,m.y,val('shape'),m.side])]),'text/csv');});
$('couponSvg').addEventListener('click',()=>{const m=matrix[selected];if(!m)return;download(`laser-coupon-${m.name}-${m.speed}mm-s-${m.power}pct.svg`,svg(m.side+2,m.side+2,shape(m,1,1)),'image/svg+xml');});
$('matrixSvg').addEventListener('click',()=>{if(!matrix.length)return;const end=matrix[matrix.length-1];download('laser-grid-GEOMETRY-ONLY.svg',svg(end.x+end.side+2,end.y+end.side+2,matrix.map(m=>shape(m,m.x+1,m.y+1)).join('')),'image/svg+xml');});
$('focusSvg').addEventListener('click',()=>{if($('focusSvg').disabled)return;const l=num('rampLength');download('laser-focus-marking-line.svg',svg(l+2,4,`<path d="M1 2H${l+1}"/>`),'image/svg+xml');});
$('focusCsv').addEventListener('click',()=>{if($('focusCsv').disabled)return;const l=num('rampLength'), a=num('lowGap'), b=num('highGap');download('laser-focus-worksheet.csv',csv([['horizontal_mm_from_low_end','nozzle_gap_mm','observations'],...Array.from({length:11},(_,i)=>[round(l*i/10),round(a-(a-b)*i/10),''])]),'text/csv');});
function snapshot(){
  const c=candidate();return {date:new Date().toISOString(),machine:val('machine'),type:val('laserType'),material:materialLabel(),thickness:num('thickness'),lens:valid('lens')?num('lens'):'',speed:c.speed,power:c.power,passes:c.passes,ceiling:c.ceiling,watts:valid('watts')?c.watts:'',basis:val('basis'),beam:Number.isFinite(c.beam)?round(c.beam):'',dose:Number.isFinite(c.total)?round(c.total):'',operation:val('operation'),setup:val('setup'),outcome:val('logResult'),depth:valid('logDepth')?num('logDepth'):'',notes:val('logNotes')};
}
function saveLogs(next) {
  try {localStorage.setItem(keys.log,JSON.stringify(next));logs=next;return true;} catch {put('logStatus','Browser storage unavailable. Test was not saved.');return false;}
}
$('saveLog').addEventListener('click',()=>{if(!candidate().safe)return;if(val('logDepth')!==''&&!valid('logDepth')){put('logStatus','Enter a valid depth or leave it blank.');return;}if(saveLogs([snapshot(),...logs])){set('logNotes','');set('logDepth','');persist();renderLog();put('logStatus','Test saved in this browser.');}});
function renderLog(){
  put('logCount',String(logs.length));$('exportLog').disabled=!logs.length;
  const list=$('logList');list.replaceChildren();
  if(!logs.length){const p=document.createElement('p');p.className='muted compact';p.textContent='No tests recorded yet. Run a controlled material test, then log the result here.';list.append(p);return;}
  logs.forEach((entry,i)=>{
    const item=document.createElement('div');item.className='log-entry';
    const h=document.createElement('h3');h.textContent=`${entry.material} · ${entry.outcome}`;
    const p=document.createElement('p');p.textContent=`${new Date(entry.date).toLocaleDateString()} · ${entry.machine}\n${entry.thickness} mm · ${entry.speed} mm/s · ${entry.power}% · ${entry.passes} pass(es)${entry.depth!==''?' · depth '+entry.depth+' mm':''}`;
    const notes=document.createElement('p');notes.textContent=entry.notes||'';
    const buttons=document.createElement('div');buttons.className='button-row';
    const btn=document.createElement('button');btn.type='button';btn.className='secondary';btn.textContent='Use as reference';btn.addEventListener('click',()=>{$('sameMachine').checked=false;Object.entries({refMaterial:entry.material+' · '+entry.machine,refWatts:entry.beam,refSpeed:entry.speed,refPasses:entry.passes,refThickness:entry.thickness,refResult:['partial','through','mark'].includes(entry.outcome)?entry.outcome:'unknown',refDepth:entry.depth,refCommand:entry.power}).forEach(([k,v])=>set(k,v));renderAll();openTab('calculator');});
    const del=document.createElement('button');del.type='button';del.className='secondary';del.textContent='Delete';del.addEventListener('click',()=>{if(confirm('Delete this saved test?')&&saveLogs(logs.filter((_,j)=>j!==i)))renderLog();});
    buttons.append(btn,del);item.append(h,p,notes,buttons);list.append(item);
  });
}
$('exportLog').addEventListener('click',()=>{if(!logs.length)return;const cols=Object.keys(snapshot());download('laser-test-log.csv',csv([cols,...logs.map(x=>cols.map(k=>x[k]))]),'text/csv');});
renderAll();renderLog();
