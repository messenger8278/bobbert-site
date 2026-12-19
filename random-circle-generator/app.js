'use strict';
const G=CircleGeometry,$=id=>document.getElementById(id),keys=Object.keys(G.defaults);
let params={...G.defaults},circles=[],zoom=false;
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
 $('export').disabled=circles.length===0;fit();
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
$('export').addEventListener('click',()=>{const blob=new Blob([G.svg(params,circles)],{type:'image/svg+xml'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='circles-'+params.width+'x'+params.height+'in-seed-'+params.seed+'.svg';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)});
new ResizeObserver(fit).observe($('stage'));write();refresh();
