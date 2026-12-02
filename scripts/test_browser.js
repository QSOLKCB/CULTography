/* Development-only Node harness, zero npm dependencies. */
"use strict";
const fs=require("node:fs");
const assert=require("node:assert/strict");
const vm=require("node:vm");
const {spawnSync}=require("node:child_process");
const html=fs.readFileSync(process.argv[2]||"site/index.html","utf8");
const data=JSON.parse(html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
vm.runInThisContext(fs.readFileSync("web/engine.js","utf8"));
const {evolve,parseJSON}=globalThis.CultEngine;
const norm=x=>JSON.parse(JSON.stringify(x));
const population=data.catalog.filter(e=>e.command==="emerge");
assert.equal(population.length,9);
for(const e of population) assert.deepEqual(norm(evolve(e.receipt.payload.experiment)),e.receipt.payload.result,e.id);
// Deterministic generated cases independent of catalog.
let seed=123456789;
function rnd(n){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed%n;}
const cases=[];
for(let i=0;i<32;i++){
  const n=2+rnd(5),names=Array.from({length:n},(_,j)=>"N"+j);
  const agent=()=>({private:["-1","-1/2","0","1/2","1"][rnd(5)],public:["-1","0","1"][rnd(3)],pinned:rnd(3)===0});
  const agents=Object.fromEntries(names.map(v=>[v,agent()]));
  const edges=names.flatMap((u,j)=>names.slice(j+1).filter(()=>rnd(3)===0).map(v=>[u,v]));
  cases.push({kind:"population",agents,edges,steps:6,private_rate:["0","1/3","1"][rnd(3)],anchor_rate:"1/3",social_rate:"1/3",join:"1/2",leave:"1",basis:i%2?"private":"public",rewire:i%3!==0});
}
const python=spawnSync(process.env.PYTHON||"python",["-c","import json,sys; from cultography.emergence import evolve; print(json.dumps([evolve(m) for m in json.load(sys.stdin)]))"],{input:JSON.stringify(cases),encoding:"utf8",maxBuffer:16*1024*1024});
assert.equal(python.status,0,python.stderr);
assert.deepEqual(cases.map(m=>norm(evolve(m))),JSON.parse(python.stdout));
for(const text of ['{"a":1,"a":2}','{"a":9007199254740992}','{"a":1.0}','{"a":1e2}','{"a":NaN}','[1,]'])assert.throws(()=>parseJSON(text));
const proto=parseJSON('{"__proto__":{"polluted":true},"constructor":1}');
assert.equal(Object.getPrototypeOf(proto),null);assert.equal({}.polluted,undefined);
assert.equal(proto.__proto__.polluted,true);
assert.throws(()=>evolve({...population[0].receipt.payload.experiment,steps:true}));
console.log("Browser differential PASS: 9 fixtures + 32 generated populations; strict JSON guards PASS");

// Reproduce the reported 16-variable full marginal using the real Python executor.
// Check exact downloaded encoding (including trailing newline) and replay input.
const {canonicalJSON}=globalThis.CultEngine;
const limit=16*1024*1024;
const py=process.env.PYTHON||"python";
const generate=spawnSync(py,["-c",[
  "from cultography.lab import execute",
  "from cultography.receipt import canonical",
  "import sys",
  "names=['V'+str(i) for i in range(16)]",
  "model={'variables':{v:['0','1'] for v in names},'factors':[],'query':names}",
  "sys.stdout.buffer.write(canonical(execute('run',model))+b'\\n')"
].join("\n")],{encoding:"utf8",maxBuffer:limit});
assert.equal(generate.status,0,generate.stderr);
const large=parseJSON(generate.stdout);
assert.equal(large.payload.result.marginal.length,65536);
assert.ok(Buffer.byteLength(JSON.stringify(large,null,2)+"\n")>limit);
const exported=canonicalJSON(large)+"\n";
assert.ok(Buffer.byteLength(exported)<=limit);
assert.equal(exported,generate.stdout);
const replay=spawnSync(py,["-c","import sys,json; from cultography.lab import verify; assert verify(json.load(sys.stdin))"],{input:exported,encoding:"utf8",maxBuffer:limit});
assert.equal(replay.status,0,replay.stderr);
// Include Unicode code-point ordering, DEL, astral characters and escaped controls.
const unusual=parseJSON('{"10":"\\u007f","2":"\\u00e9","\\ud800":"\\u0000","\\ue000":"\\n","\\ud83d\\ude00":"\\\\\\"","a":-1}');
const reference=spawnSync(py,["-c","import json,sys; from cultography.receipt import canonical; sys.stdout.buffer.write(canonical(json.load(sys.stdin)))"],{input:JSON.stringify(unusual),encoding:"utf8"});
assert.equal(reference.status,0,reference.stderr);
assert.equal(canonicalJSON(unusual),reference.stdout);
console.log("Receipt export PASS: "+Buffer.byteLength(exported)+" bytes, byte-identical to Python, 65,536 assignments, full replay and Unicode canonicalization");
