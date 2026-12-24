import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
test('IP opportunity controls combine text and exact filters',()=>{
 const controls=Object.fromEntries(['ip-search','ip-kind','ip-service','ip-count'].map(k=>[k,{value:'',listeners:{},addEventListener(e,f){this.listeners[e]=f}}]));
 const cards=[{textContent:'Blacksburg materials',dataset:{kind:'Federal award evidence',services:'IP strategy|Government contracting'}},{textContent:'Roanoke cancer',dataset:{kind:'Research commercialization',services:'IP strategy|Technology licensing'}}];
 vm.runInNewContext(readFileSync(new URL('../public/landscape-reports/ip.js',import.meta.url),'utf8'),{document:{getElementById:i=>controls[i],querySelectorAll:()=>cards}});
 controls['ip-search'].value='roanoke cancer';controls['ip-search'].listeners.input();assert.equal(cards[0].hidden,true);assert.equal(cards[1].hidden,false);
 controls['ip-kind'].value='Federal award evidence';controls['ip-kind'].listeners.change();assert.equal(cards[1].hidden,true);
 controls['ip-search'].value='';controls['ip-kind'].value='';controls['ip-service'].value='Government contracting';controls['ip-service'].listeners.change();assert.equal(cards[0].hidden,false);assert.equal(cards[1].hidden,true);
 assert.equal(controls['ip-count'].textContent,'1 of 2 project signals');
});

test('patent filters distinguish local inventors and assignees',()=>{
 const controls=Object.fromEntries(['ip-patent-search','ip-patent-geo','ip-patent-kind','ip-patent-count'].map(k=>[k,{value:'',listeners:{},addEventListener(e,f){this.listeners[e]=f}}]));
 const rows=[{textContent:'Roanoke outside owner',dataset:{geo:'Regional inventor',kind:'Granted patent'}},{textContent:'Roanoke local owner',dataset:{geo:'Regional assignee and inventor',kind:'Granted patent'}}];
 vm.runInNewContext(readFileSync(new URL('../public/landscape-reports/ip.js',import.meta.url),'utf8'),{document:{getElementById:i=>controls[i],querySelectorAll:()=>rows}});
 controls['ip-patent-geo'].value='Regional inventor';controls['ip-patent-geo'].listeners.change();
 assert.equal(rows[0].hidden,false);assert.equal(rows[1].hidden,true);
 controls['ip-patent-kind'].value='Published application';controls['ip-patent-kind'].listeners.change();
 assert.equal(rows[0].hidden,true);assert.equal(controls['ip-patent-count'].textContent,'0 of 2 patent records');
});
