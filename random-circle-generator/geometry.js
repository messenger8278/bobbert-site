(function(root){
const defaults={width:24,height:14,count:81,minD:.4,maxD:6.8,minT:.025,maxT:.575,overlap:100,nesting:0,clip:true,seed:1549};
function rng(seed){let s=seed>>>0;return ()=>{s=(Math.imul(1664525,s)+1013904223)>>>0;return s/4294967296}}
function generate(p){
 const random=rng(p.seed),extra=rng(p.seed^0x9e3779b9),circles=[];
 const W=p.width*10,H=p.height*10;
 // The legacy formula operates in tenths of an inch. Preserve its random call order.
 const minR=p.minD*5,maxR=p.maxD*5,minW=p.minT*10,spanW=(p.maxT-p.minT)*10;
 for(let i=0;i<p.count;i++){
  let placed=false;
  for(let attempt=0;attempt<180;attempt++){
   let x=random()*W,y=random()*H,r=minR+Math.pow(random(),1.8)*(maxR-minR),w=minW+Math.pow(random(),2)*spanW;
   if(!p.clip && 2*(r+w/2)>Math.min(W,H))continue;
   const outer=r+w/2;
   if(p.nesting>0&&circles.length&&extra()<p.nesting/100){
    const parents=circles.filter(c=>c.r-c.w/2>outer);
    if(parents.length){
     const parent=parents[Math.floor(extra()*parents.length)],space=parent.r-parent.w/2-outer;
     const angle=extra()*2*Math.PI,offset=Math.sqrt(extra())*space;
     x=parent.x+Math.cos(angle)*offset;y=parent.y+Math.sin(angle)*offset;
    }
   }
   if(!p.clip){x=Math.min(W-outer,Math.max(outer,x));y=Math.min(H-outer,Math.max(outer,y))}
   if(p.overlap<100){
    const intersects=circles.some(c=>{
     const d=Math.hypot(x-c.x,y-c.y);
     return d<outer+c.r+c.w/2 && d+outer>Math.max(0,c.r-c.w/2) && d+c.r+c.w/2>Math.max(0,r-w/2);
    });
    if(intersects&&extra()>=p.overlap/100)continue;
   }
   circles.push({x,y,r,w});placed=true;break;
  }
  if(!placed)break;
 }
 return circles;
}
const f=x=>Number(x.toFixed(7));
const pt=p=>f(p.x)+' '+f(p.y);
function circlePath(x,y,r){if(r<=0)return '';return 'M '+f(x+r)+' '+f(y)+' A '+f(r)+' '+f(r)+' 0 1 1 '+f(x-r)+' '+f(y)+' A '+f(r)+' '+f(r)+' 0 1 1 '+f(x+r)+' '+f(y)+' Z'}
function diskPath(x,y,r,W,H){
 if(r<=0)return '';
 const eps=1e-7;
 if(x-r>=-eps&&x+r<=W+eps&&y-r>=-eps&&y+r<=H+eps)return circlePath(x,y,r);
 const inside=(a,b)=>a>=-eps&&a<=W+eps&&b>=-eps&&b<=H+eps;
 const pts=[];
 function add(a,b,onCircle){if(!inside(a,b))return;const point={x:Math.max(0,Math.min(W,a)),y:Math.max(0,Math.min(H,b)),onCircle};const old=pts.find(p=>Math.hypot(p.x-point.x,p.y-point.y)<eps);if(old)old.onCircle ||= onCircle;else pts.push(point)}
 for(const a of [0,W]){const q=r*r-(a-x)**2;if(q>=-eps){const d=Math.sqrt(Math.max(0,q));add(a,y+d,true);add(a,y-d,true)}}
 for(const b of [0,H]){const q=r*r-(b-y)**2;if(q>=-eps){const d=Math.sqrt(Math.max(0,q));add(x+d,b,true);add(x-d,b,true)}}
 for(const [a,b] of [[0,0],[W,0],[W,H],[0,H]]){const d=Math.hypot(a-x,b-y);if(d<=r+eps)add(a,b,Math.abs(d-r)<eps)}
 if(pts.length<2)return '';
 const cx=pts.reduce((s,p)=>s+p.x,0)/pts.length,cy=pts.reduce((s,p)=>s+p.y,0)/pts.length;
 pts.sort((a,b)=>Math.atan2(a.y-cy,a.x-cx)-Math.atan2(b.y-cy,b.x-cx));
 let path='M '+pt(pts[0]);
 for(let i=0;i<pts.length;i++){
  const a=pts[i],b=pts[(i+1)%pts.length];
  if(a.onCircle&&b.onCircle){
   const start=Math.atan2(a.y-y,a.x-x),end=Math.atan2(b.y-y,b.x-x),delta=(end-start+Math.PI*2)%(Math.PI*2),mid=start+delta/2;
   if(delta>eps&&inside(x+r*Math.cos(mid),y+r*Math.sin(mid))){path+=' A '+f(r)+' '+f(r)+' 0 '+(delta>Math.PI?1:0)+' 1 '+pt(b);continue}
  }
  path+=' L '+pt(b);
 }
 return path+' Z';
}
function ringPath(c,W,H,clip){const disk=clip?(radius)=>diskPath(c.x,c.y,radius,W,H):(radius)=>circlePath(c.x,c.y,radius);const outside=disk(c.r+c.w/2),inside=disk(c.r-c.w/2);return outside+(inside?' '+inside:'')}
function svg(p,circles){const W=p.width*10,H=p.height*10;return '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="'+p.width+'in" height="'+p.height+'in" viewBox="0 0 '+W+' '+H+'">\n<title>Random Circle Generator — seed '+p.seed+'</title>\n<g fill="#000000" fill-rule="evenodd" stroke="none">\n'+circles.map(c=>ringPath(c,W,H,p.clip)).filter(Boolean).map(d=>'<path d="'+d+'"/>').join('\n')+'\n</g>\n</svg>\n'}
const api={defaults,rng,generate,diskPath,ringPath,svg};if(typeof module!=='undefined')module.exports=api;else root.CircleGeometry=api;
})(typeof window!=='undefined'?window:globalThis);
