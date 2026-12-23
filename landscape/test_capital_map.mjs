import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
test('period updates coverage, map, ordering, table and selected locality; metric and keyboard work',()=>{
  const make=(fips)=>{
    const classes=new Set(['formation-area']);
    const attrs={},listeners={},title={textContent:''};
    return {dataset:{fips},attrs,listeners,classes,title,querySelector:()=>title,
      classList:{remove:k=>classes.delete(k),add:k=>classes.add(k)},
      setAttribute:(k,v)=>attrs[k]=v,addEventListener:(k,v)=>listeners[k]=v};
  };
  const a=make('a'),b=make('b');
  const control=value=>({value,listeners:{},addEventListener(k,v){this.listeners[k]=v}});
  const menu=control('dollar'),period=control('1yr');
  const info={textContent:''},coverage={textContent:''};
  const makeRow=fips=>({dataset:{fips},cells:Array.from({length:6},()=>({textContent:''}))});
  const rowA=makeRow('a'),rowB=makeRow('b');
  const table={rows:[rowA,rowB],append(r){this.rows=this.rows.filter(x=>x!==r);this.rows.push(r)}};
  const snapshot=(coverage,rows)=>({coverage,rows});
  const r=(fips,info,dollarLevel,countLevel,cells)=>({fips,info,dollarLevel,countLevel,cells});
  const data={textContent:JSON.stringify({
    '1yr':snapshot('2025 Q4–2026 Q3',[r('b','B: 16 notices',1,4,[20,16,4,3,'$500']),r('a','A: 9 notices',4,2,[10,9,1,4,'$900'])]),
    '3m':snapshot('2026 Q3',[r('a','A: 2 notices',4,4,[2,2,0,1,'$200']),r('b','B: 0 notices',0,0,[0,0,0,0,'—'])])
  })};
  const ids={'capital-map-metric':menu,'capital-map-period':period,'capital-map-info':info,'capital-map-coverage':coverage,'capital-locality-table':table,'capital-locality-data':data};
  const document={getElementById:k=>ids[k],querySelectorAll:()=>[a,b]};
  vm.runInNewContext(readFileSync(new URL('../public/landscape-reports/capital-map.js',import.meta.url),'utf8'),{document});
  assert.equal(coverage.textContent,'Coverage: 2025 Q4–2026 Q3.');
  assert.ok(a.classes.has('level-4')); assert.ok(b.classes.has('level-1'));
  assert.equal(table.rows[0],rowB); assert.equal(rowB.cells[5].textContent,'$500');
  menu.value='count'; menu.listeners.change();
  assert.ok(a.classes.has('level-2')); assert.ok(!a.classes.has('level-4')); assert.ok(b.classes.has('level-4'));
  b.listeners.keydown({key:'Enter',preventDefault(){}});
  assert.equal(info.textContent,'B: 16 notices'); assert.equal(b.attrs['aria-pressed'],'true'); assert.equal(a.attrs['aria-pressed'],'false');
  period.value='3m'; period.listeners.change();
  assert.equal(coverage.textContent,'Coverage: 2026 Q3.');
  assert.equal(info.textContent,'B: 0 notices'); assert.equal(b.title.textContent,'B: 0 notices');
  assert.equal(b.attrs['aria-label'],'B: 0 notices'); assert.equal(b.attrs['aria-pressed'],'true');
  assert.ok(a.classes.has('level-4')); assert.ok(b.classes.has('level-0'));
  assert.equal(table.rows[0],rowA); assert.equal(rowA.cells[2].textContent,'2'); assert.equal(rowB.cells[5].textContent,'—');
});
