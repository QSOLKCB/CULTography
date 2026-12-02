/* Independent BigInt rational implementation of CULT-007 for browser preview.
 * Python remains authoritative. No floating-point arithmetic in state updates.
 */
"use strict";
(() => {
  const limit = 16384;
  const zero = [0n,1n], one = [1n,1n];
  class ArithmeticLimit extends Error {}
  const assert = (ok,msg) => { if (!ok) throw new Error(msg); };
  const abs = x => x < 0n ? -x : x;
  function gcd(a,b) { a=abs(a); b=abs(b); while(b) [a,b]=[b,a%b]; return a; }
  function q(n,d=1n) {
    assert(d!==0n,"zero denominator");
    if(d<0n) {n=-n;d=-d;}
    const g=gcd(n,d); n/=g; d/=g;
    if(abs(n).toString(2).length>limit || d.toString(2).length>limit) throw new ArithmeticLimit();
    return [n,d];
  }
  const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
  const sub=(a,b)=>q(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
  const mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]);
  const div=(a,b)=>q(a[0]*b[1],a[1]*b[0]);
  const sq=a=>mul(a,a), cmp=(a,b)=>a[0]*b[1]-b[0]*a[1];
  const fmt=a=>a[1]===1n?String(a[0]):String(a[0])+"/"+String(a[1]);
  const sum=xs=>xs.reduce(add,zero), mean=xs=>div(sum(xs),q(BigInt(xs.length)));
  const distance=(a,b)=>{const x=sub(a,b);return [abs(x[0]),x[1]];};
  const own=(o,k)=>Object.hasOwn(o,k);
  const obj=o=>o!==null&&typeof o==="object"&&!Array.isArray(o);
  const entries=o=>Object.entries(o);
  const record=xs=>Object.fromEntries(xs);
  const name=v=>typeof v==="string"&&[...v].length>=1&&[...v].length<=128;
  // Python sorts Unicode code points, not UTF-16 code units.
  function order(a,b) {
    const x=Array.from(a,c=>c.codePointAt(0)),y=Array.from(b,c=>c.codePointAt(0));
    for(let i=0;i<Math.min(x.length,y.length);i++) if(x[i]!==y[i]) return x[i]-y[i];
    return x.length-y.length;
  }
  function keys(o,required,optional=[]) {
    assert(obj(o)&&required.every(k=>own(o,k))&&Object.keys(o).every(k=>required.includes(k)||optional.includes(k)),"missing or unknown fields");
  }
  function number(x) {
    if(typeof x==="number") {
      assert(Number.isSafeInteger(x)&&Math.abs(x)<1e16,"integer out of browser range; use a rational string");
      return q(BigInt(x));
    }
    assert(typeof x==="string"&&/^-?[0-9]{1,16}(?:\/[0-9]{1,16})?$/.test(x),"invalid rational coefficient");
    const [n,d="1"]=x.split("/");
    return q(BigInt(n),BigInt(d));
  }
  function bounded(raw,lo,hi,label) {
    const x=number(raw); assert(cmp(x,q(BigInt(lo)))>=0n&&cmp(x,q(BigInt(hi)))<=0n,label+" out of range");return x;
  }
  const pairs=names=>names.flatMap((u,i)=>names.slice(i+1).map(v=>[u,v]));
  const edgeKey=e=>JSON.stringify(e);
  function edges(raw,names) {
    assert(Array.isArray(raw)&&raw.length<=names.length*(names.length-1)/2,"invalid edge list");
    const result=new Set();
    for(const e of raw) {
      assert(Array.isArray(e)&&e.length===2&&e.every(v=>name(v)&&names.includes(v))&&e[0]!==e[1],"invalid undirected edge");
      const k=edgeKey([...e].sort(order));assert(!result.has(k),"duplicate undirected edge");result.add(k);
    }
    return result;
  }
  function parse(m) {
    keys(m,["kind","agents","edges","steps","private_rate","anchor_rate","social_rate","join","leave","basis"],["allowed_edges","rewire"]);
    assert(m.kind==="population"&&obj(m.agents),"expected population");
    const names=Object.keys(m.agents).sort(order);
    assert(names.length>=1&&names.length<=16&&names.every(name),"invalid population");
    const x=Object.create(null),y=Object.create(null),pinned=new Set();
    for(const v of names) {
      const ag=m.agents[v];keys(ag,["private","public"],["pinned"]);
      x[v]=bounded(ag.private,-1,1,"private");y[v]=bounded(ag.public,-1,1,"public");
      if(own(ag,"pinned")) {assert(typeof ag.pinned==="boolean","pinned must be boolean");if(ag.pinned)pinned.add(v);}
    }
    const all=pairs(names), links=edges(m.edges,names), allowed=own(m,"allowed_edges")?edges(m.allowed_edges,names):new Set(all.map(edgeKey));
    assert([...links].every(k=>allowed.has(k)),"initial edges must be allowed");
    const a=bounded(m.private_rate,0,1,"private_rate"),b=bounded(m.anchor_rate,0,1,"anchor_rate"),c=bounded(m.social_rate,0,1,"social_rate");
    assert(cmp(add(b,c),one)<=0n,"anchor_rate + social_rate must be <= 1");
    const join=bounded(m.join,0,2,"join"),leave=bounded(m.leave,0,2,"leave");
    assert(cmp(join,leave)<=0n,"join must be <= leave");
    assert(["private","public"].includes(m.basis),"invalid basis");
    const rewire=own(m,"rewire")?m.rewire:true;
    assert(typeof rewire==="boolean"&&Number.isInteger(m.steps)&&m.steps>=0&&m.steps<=24,"invalid rewire or steps");
    return {names,x,y,pinned,links,allowed,all,a,b,c,join,leave,rewire,basis:m.basis,steps:m.steps};
  }
  function neighbors(names,links,all) {
    const ns=record(names.map(v=>[v,[]]));
    for(const [u,v] of all) if(links.has(edgeKey([u,v]))) {ns[u].push(v);ns[v].push(u);}
    return ns;
  }
  function components(names,links,all) {
    const ns=neighbors(names,links,all),seen=new Set(),out=[];
    for(const v of names) {
      if(seen.has(v))continue;
      const pending=[v],members=[];seen.add(v);
      while(pending.length) {
        const u=pending.pop();members.push(u);
        for(const w of ns[u])if(!seen.has(w)){seen.add(w);pending.push(w);}
      }
      out.push(members.sort(order));
    }
    return out;
  }
  function variance(values,names,comps) {
    const center=mean(names.map(v=>values[v]));let within=zero,between=zero;
    for(const group of comps) {
      const local=mean(group.map(v=>values[v]));
      within=add(within,sum(group.map(v=>sq(sub(values[v],local)))));
      between=add(between,mul(q(BigInt(group.length)),sq(sub(local,center))));
    }
    within=div(within,q(BigInt(names.length)));between=div(between,q(BigInt(names.length)));
    const total=mean(names.map(v=>sq(sub(values[v],center))));
    assert(cmp(add(within,between),total)===0n,"variance decomposition mismatch");
    return {mean:fmt(center),total:fmt(total),within:fmt(within),between:fmt(between)};
  }
  const disagreement=(values,ps)=>ps.length?fmt(mean(ps.map(([u,v])=>sq(sub(values[u],values[v]))))):null;
  const intersects=(a,b)=>a.some(v=>b.includes(v));
  function snapshot(tick,x,y,links,oldLinks,oldComps,p) {
    const {names,all}=p,comps=components(names,links,all),active=all.filter(e=>links.has(edgeKey(e)));
    const splits=[],merges=[];
    for(const old of oldComps) {const after=comps.filter(c=>intersects(old,c));if(after.length>1)splits.push({before:old,after});}
    for(const next of comps) {const before=oldComps.filter(c=>intersects(c,next));if(before.length>1)merges.push({before,after:next});}
    return {tick,private:record(names.map(v=>[v,fmt(x[v])])),public:record(names.map(v=>[v,fmt(y[v])])),
      edges:active,added_edges:active.filter(e=>!oldLinks.has(edgeKey(e))),
      removed_edges:all.filter(e=>oldLinks.has(edgeKey(e))&&!links.has(edgeKey(e))),
      components:comps,component_count:comps.length,largest_component:Math.max(...comps.map(c=>c.length)),
      splits,merges,private_variance:variance(x,names,comps),public_variance:variance(y,names,comps),
      private_pair_disagreement:disagreement(x,all),public_pair_disagreement:disagreement(y,all),
      private_edge_disagreement:disagreement(x,active),public_edge_disagreement:disagreement(y,active),
      expression_gap:fmt(mean(names.map(v=>sq(sub(x[v],y[v])))))};
  }
  function population(m) {
    const p=parse(m);let {x,y,links}=p;
    const {names,all,a,b,c,pinned,allowed,join,leave,basis,rewire,steps}=p;
    const state=(xx,yy,ll)=>JSON.stringify([names.map(v=>fmt(xx[v])),names.map(v=>fmt(yy[v])),all.filter(e=>ll.has(edgeKey(e)))]);
    let history;
    try {history=[snapshot(0,x,y,links,links,components(names,links,all),p)];}
    catch(e){if(e instanceof ArithmeticLimit)throw new Error("initial population arithmetic limit exceeded");throw e;}
    const seen=new Map([[state(x,y,links),0]]);
    let status="step_limit",period=null,failed_tick=null;
    for(let tick=1;tick<=steps;tick++) {
      let nx,ny,nl,snap;
      try {
        const ns=neighbors(names,links,all);
        const avg=record(names.map(v=>[v,ns[v].length?mean(ns[v].map(w=>y[w])):y[v]]));
        nx=record(names.map(v=>[v,pinned.has(v)||!ns[v].length?x[v]:add(mul(sub(one,a),x[v]),mul(a,avg[v]))]));
        ny=record(names.map(v=>[v,add(add(mul(sub(sub(one,b),c),y[v]),mul(b,nx[v])),mul(c,avg[v]))]));
        const observed=basis==="private"?nx:ny;
        nl=rewire?new Set(all.filter(e=>{
          const k=edgeKey(e);return allowed.has(k)&&cmp(distance(observed[e[0]],observed[e[1]]),links.has(k)?leave:join)<=0n;
        }).map(edgeKey)):links;
        snap=snapshot(tick,nx,ny,nl,links,components(names,links,all),p);
      } catch(e) {if(!(e instanceof ArithmeticLimit))throw e;status="arithmetic_limit";failed_tick=tick;break;}
      const current=state(nx,ny,nl),previous=state(x,y,links);
      x=nx;y=ny;links=nl;history.push(snap);
      if(current===previous){status="fixed_point";break;}
      if(seen.has(current)){status="periodic";period=tick-seen.get(current);break;}
      seen.set(current,tick);
    }
    return {kind:"population",status,period,steps_completed:history.length-1,failed_tick,history};
  }
  function evolve(m) {
    if(m&&m.kind==="population")return population(m);
    keys(m,["kind","base","variants"]);assert(m.kind==="sweep","expected population or sweep");parse(m.base);
    assert(Array.isArray(m.variants)&&m.variants.length>=1&&m.variants.length<=8,"expected 1..8 variants");
    const allowed=["private_rate","anchor_rate","social_rate","join","leave","basis","rewire"],ids=new Set();
    const variants=m.variants.map(v=>{
      keys(v,["id","overrides"]);assert(name(v.id)&&!ids.has(v.id),"invalid variant id");ids.add(v.id);
      keys(v.overrides,[],allowed);const candidate={...m.base,...v.overrides};parse(candidate);return [v.id,candidate];
    });
    return {kind:"sweep",runs:variants.map(([id,candidate])=>({id,result:population(candidate)}))};
  }
  // Strict JSON reader: duplicate keys and lossy/non-integer number tokens rejected.
  function parseJSON(text) {
    let i=0;
    const ws=()=>{while(i<text.length&&/[ \t\r\n]/.test(text[i]))i++;};
    function str() {
      const start=i++;while(i<text.length) {
        const c=text[i++];if(c==="\\"){i++;continue;}if(c==='"')return JSON.parse(text.slice(start,i));
      }throw new Error("unterminated string");
    }
    function value(depth) {
      assert(depth<=128,"JSON nesting limit");ws();const c=text[i];
      if(c==='"')return str();
      if(c==="{"||c==="[") {
        i++;ws();const object=c==="{",out=object?Object.create(null):[],end=object?"}":"]";
        if(text[i]===end){i++;return out;}
        while(true) {
          ws();if(object) {assert(text[i]==='"',"expected key");const k=str();assert(!own(out,k),"duplicate JSON key: "+k);ws();assert(text[i++]===":","expected colon");out[k]=value(depth+1);}
          else out.push(value(depth+1));
          ws();const next=text[i++];if(next===end)return out;assert(next===",","expected comma");
        }
      }
      const token=text.slice(i).match(/^(?:true|false|null|-?(?:0|[1-9][0-9]*))/);
      assert(token,"invalid JSON value");i+=token[0].length;
      const parsed=JSON.parse(token[0]);
      assert(typeof parsed!=="number"||Number.isSafeInteger(parsed),"unsafe integer; use a rational string");
      return parsed;
    }
    const result=value(0);ws();assert(i===text.length,"unexpected JSON token (floats are not supported)");return result;
  }
  // Match Python canonical JSON for the browser's supported safe-integer domain.
  // Escape DEL and non-ASCII code units (including surrogate pairs), as Python
  // ensure_ascii=True does. Sort keys by Unicode code point, including integer-like keys.
  function canonicalJSON(value) {
    const quote=s=>JSON.stringify(s).replace(/[\x7f-\uffff]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"));
    function encode(x) {
      if(x===null||typeof x==="boolean")return JSON.stringify(x);
      if(typeof x==="string")return quote(x);
      if(typeof x==="number") {
        assert(Number.isSafeInteger(x),"unsafe integer; use a rational string");
        return JSON.stringify(x);
      }
      if(Array.isArray(x))return "["+x.map(encode).join(",")+"]";
      assert(obj(x),"expected JSON value");
      return "{"+Object.keys(x).sort(order).map(k=>quote(k)+":"+encode(x[k])).join(",")+"}";
    }
    return encode(value);
  }
  globalThis.CultEngine={evolve,parseJSON,order,canonicalJSON};
})();
