import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
test('heat map switches metrics and announces selected locality via keyboard',()=>{
  const make=(info,dollar,count)=>{
    const classes=new Set(['formation-area','level-'+dollar]);
    const attrs={},listeners={};
    return {dataset:{info,dollarLevel:dollar,countLevel:count},attrs,listeners,classes,
      classList:{remove:k=>classes.delete(k),add:k=>classes.add(k)},
      setAttribute:(k,v)=>attrs[k]=v,addEventListener:(k,v)=>listeners[k]=v};
  };
  const a=make('Roanoke City: 9 notices','4','2');
  const b=make('Montgomery County: 16 notices','1','4');
  const menu={value:'dollar',listeners:{},addEventListener(k,v){this.listeners[k]=v}};
  const info={textContent:''};
  const document={getElementById:k=>k==='capital-map-metric'?menu:info,querySelectorAll:()=>[a,b]};
  vm.runInNewContext(readFileSync(new URL('../public/landscape-reports/capital-map.js',import.meta.url),'utf8'),{document});
  menu.value='count'; menu.listeners.change();
  assert.ok(a.classes.has('level-2')); assert.ok(!a.classes.has('level-4')); assert.ok(b.classes.has('level-4'));
  b.listeners.keydown({key:'Enter',preventDefault(){}});
  assert.equal(info.textContent,b.dataset.info); assert.equal(b.attrs['aria-pressed'],'true'); assert.equal(a.attrs['aria-pressed'],'false');
});
