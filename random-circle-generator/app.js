'use strict';
const G=CircleGeometry,$=id=>document.getElementById(id),keys=Object.keys(G.defaults);
let params={...G.defaults},circles=[],zoom=false,exportingPng=false;
const numberKeys=keys.filter(k=>k!=='clip');
function read(){
 const next={...params};for(const key of numberKeys){const el=$(key);if(el.value.trim()===''||!Number.isFinite(el.valueAsNumber))continue;const n=el.valueAsNumber;next[key]=Math.min(Number(el.max),Math.max(Number(el.min),n))}
 next.count=Math.round(next.count);next.seed=Math.round(next.seed)>>>0;next.clip=$('clip').checked;return next;
}
function write(){for(const key of keys){if(key==='clip')$(key).checked=params[key];else $(key).value=params[key]}$('countNum').value=params.count}
function refresh(changed){
 params=read();
 if(params.minD>params.maxD){if(changed==='maxD'){params.minD=params.maxD;$('minD').value=params.minD}else{params.maxD=params.minD;$('maxD').value=params.maxD}}
 if(params.minT>params.maxT){if(changed==='maxT'){params.minT=params.maxT;$('minT').value=params.minT}else{params.maxT=params.minT;$('maxT').value=params.maxT}}
 circles=G.generate(params);const W=params.width*10,H=params.height*10;
 const artwork=$('artwork');artwork.setAttribute('viewBox','0 0 '+W+' '+H);
 artwork.innerHTML=circles.map(c=>'<path fill="#000" fill-rule="evenodd" d="'+G.ringPath(c,W,H,params.clip)+'"/>').join('');
 $('summary').textContent=params.width+' × '+params.height+' in · '+circles.length+' circles';
 $('wLabel').textContent=params.width+' in';$('hLabel').textContent=params.height+' in';
 $('seedLabel').textContent='Seed '+params.seed;$('overlapOut').textContent=params.overlap+'%';$('nestOut').textContent=params.nesting===0?'Natural':params.nesting+'%';
 $('status').textContent=circles.length===params.count?circles.length+' circles generated':circles.length+' of '+params.count+' circles fit — relax constraints';
 $('status').className=circles.length===params.count?'':'warn';
 $('export').disabled=circles.length===0;
 $('exportPng').disabled=exportingPng||circles.length===0;
 fit();
}
function fit(){const stage=$('stage'),style=getComputedStyle(stage),w=stage.clientWidth-parseFloat(style.paddingLeft)-parseFloat(style.paddingRight),h=stage.clientHeight-parseFloat(style.paddingTop)-parseFloat(style.paddingBottom);if(w<=0||h<=0)return;let scale=Math.min(w/params.width,h/params.height);if(zoom)scale=Math.max(scale,96);$('artworkWrap').style.width=Math.max(1,params.width*scale)+'px';$('artworkWrap').style.height=Math.max(1,params.height*scale)+'px';}
for(const key of keys){
 $(key).addEventListener('input',()=>{if(key==='count')$('countNum').value=$('count').value;refresh(key)});
 $(key).addEventListener('change',()=>{refresh(key);write()});
}
$('countNum').addEventListener('input',()=>{if($('countNum').value!==''){$('count').value=$('countNum').value;refresh('count')}});
$('countNum').addEventListener('change',()=>{refresh('count');write()});
$('shuffle').addEventListener('click',()=>{$('seed').value=(params.seed+137)>>>0;refresh('seed')});
$('reset').addEventListener('click',()=>{params={...G.defaults};zoom=false;$('fit').querySelector('span').textContent='Fit view';write();refresh()});
$('fit').addEventListener('click',()=>{zoom=!zoom;$('fit').querySelector('span').textContent=zoom?'Actual size':'Fit view';fit()});
function download(blob, filename) {
 const url = URL.createObjectURL(blob);
 const link = document.createElement('a');
 link.href = url;
 link.download = filename;
 document.body.appendChild(link);
 link.click();
 link.remove();
 setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function exportName({width, height, seed}) {
 return 'circles-' + width + 'x' + height + 'in-seed-' + seed;
}

function pngDensityChunk(dpi) {
 const chunk = new Uint8Array(21);
 const view = new DataView(chunk.buffer);
 const pixelsPerMeter = Math.round(dpi / 0.0254);
 view.setUint32(0, 9);
 chunk.set([112, 72, 89, 115], 4); // pHYs
 view.setUint32(8, pixelsPerMeter);
 view.setUint32(12, pixelsPerMeter);
 chunk[16] = 1; // Meter
 let crc = 0xffffffff;
 for (const byte of chunk.subarray(4, 17)) {
  crc ^= byte;
  for (let bit = 0; bit < 8; bit++) {
   crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
  }
 }
 view.setUint32(17, crc ^ 0xffffffff);
 return chunk;
}

async function setPngDensity(blob, dpi) {
 const bytes = new Uint8Array(await blob.arrayBuffer());
 const view = new DataView(bytes.buffer);
 const parts = [bytes.subarray(0, 33), pngDensityChunk(dpi)];
 // The first 33 bytes are the PNG signature and IHDR chunk.
 for (let offset = 33; offset < bytes.length;) {
  const end = offset + 12 + view.getUint32(offset);
  if (view.getUint32(offset + 4) !== 0x70485973) {
   parts.push(bytes.subarray(offset, end));
  }
  offset = end;
 }
 return new Blob(parts, {type: 'image/png'});
}

$('export').addEventListener('click', () => {
 const blob = new Blob([G.svg(params, circles)], {type: 'image/svg+xml'});
 download(blob, exportName(params) + '.svg');
});

$('exportPng').addEventListener('click', async () => {
 const design = params;
 const dpi = Number($('pngDpi').value);
 const width = Math.round(design.width * dpi);
 const height = Math.round(design.height * dpi);
 const status = $('pngStatus');
 if (width * height > 16000000 || Math.max(width, height) > 8192) {
  status.textContent = 'This PNG is too large for browser export. Choose a lower DPI or reduce the canvas size.';
  return;
 }
 exportingPng = true;
 $('exportPng').disabled = true;
 status.textContent = 'Preparing PNG…';
 const canvas = document.createElement('canvas');
 try {
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext('2d', {alpha: false});
  if (!context) throw new Error('Canvas unavailable');
  context.fillStyle = '#fff';
  context.fillRect(0, 0, width, height);
  const designWidth = design.width * 10;
  const designHeight = design.height * 10;
  context.scale(width / designWidth, height / designHeight);
  context.fillStyle = '#000';
  // Fill each ring separately so its hole stays open and crossings stay filled.
  for (const circle of circles) {
   const path = G.ringPath(circle, designWidth, designHeight, design.clip);
   if (path) context.fill(new Path2D(path), 'evenodd');
  }
  const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
  if (!blob) throw new Error('PNG encoding failed');
  download(await setPngDensity(blob, dpi), exportName(design) + '-' + dpi + 'dpi.png');
  status.textContent = 'PNG exported at ' + dpi + ' DPI (' + width + ' × ' + height + ' px).';
 } catch {
  status.textContent = 'PNG export failed. Try a lower DPI.';
 } finally {
  canvas.width = canvas.height = 1;
  exportingPng = false;
  $('exportPng').disabled = circles.length === 0;
 }
});
new ResizeObserver(fit).observe($('stage'));write();refresh();
