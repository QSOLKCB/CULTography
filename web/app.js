/* Browser workbench. Imported data is rendered as text, never executable markup. */
(() => {
  const $=id=>document.getElementById(id);
  const {evolve,parseJSON,order,canonicalJSON}=globalThis.CultEngine;
  const shell=document.documentElement.cloneNode(true);
  const data=parseJSON($("data").textContent);
  const catalog=data.catalog;
  const schemaCommands={"cultography.receipt.v1":"run","cultography.propagation.v1":"propagate","cultography.discourse.v1":"discourse","cultography.consistency.v1":"audit","cultography.masks.v1":"masks","cultography.echo.v1":"echo","cultography.emergence.v1":"emerge"};
  const clone=x=>parseJSON(JSON.stringify(x));
  const own=(o,k)=>Object.hasOwn(o,k);
  const maxBytes=16*1024*1024;
  let model=null,command="emerge",preset=null,result=null,receipt=null,trust="No result",local=false,pending=false,busy=false,revision=0,chosenNode=null;
  const safeJSON=x=>JSON.stringify(x).replace(/[<>&\u2028\u2029]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"));
  const ascii=x=>x.replace(/[^\x00-\x7f]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"));
  function stable(x) {
    if(Array.isArray(x))return "["+x.map(stable).join(",")+"]";
    if(x!==null&&typeof x==="object")return "{"+Object.keys(x).sort(order).map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";
    return JSON.stringify(x);
  }
  function node(tag,text,cls) {const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
  function button(text,fn) {const b=node("button",text);b.type="button";b.addEventListener("click",()=>guard(fn));return b;}
  const notice=msg=>$("notice").textContent=msg;
  function guard(fn) {try {const p=fn();if(p&&typeof p.catch==="function")p.catch(e=>notice("Error: "+e.message));}catch(e){notice("Error: "+e.message);}}
  function checkedSize(s) {if(new TextEncoder().encode(s).length>maxBytes)throw new Error("16 MiB limit exceeded");return s;}
  function invalidate() {revision++;result=receipt=null;trust="No result";chosenNode=null;renderResult();}
  function updateRaw() {$("raw").value=JSON.stringify(model,null,2);pending=false;}
  function edit(fn,rebuild=true) {
    if(pending)throw new Error("Apply the pending JSON edits first");
    fn();invalidate();updateRaw();if(rebuild)renderForm();renderGraph();notice("Experiment changed. Run or export the updated input.");
  }
  function readScalar(s,current) {
    if(typeof current==="string")return s;
    if(typeof current==="number"&&/^-?[0-9]+\/[0-9]+$/.test(s))return s;
    return parseJSON(s);
  }
  function renderForm() {
    const root=$("form");root.replaceChildren();
    if(!model)return;
    let count=0,limited=false;
    function field(parent,key,value,depth) {
      if(++count>1200||depth>20){limited=true;return null;}
      const group=value!==null&&typeof value==="object";
      const remove=()=>edit(()=>{if(Array.isArray(parent))parent.splice(Number(key),1);else delete parent[key];});
      if(group) {
        const section=node("details",undefined,"group");section.open=depth<2;
        section.append(node("summary",String(key)+" · "+(Array.isArray(value)?value.length+" entries":"object")));
        for(const k of Object.keys(value)) {const child=field(value,k,value[k],depth+1);if(child)section.append(child);if(limited)break;}
        const actions=node("div",undefined,"exports");
        actions.append(button(Array.isArray(value)?"Add entry":"Add field",()=>edit(()=>{
          const raw=prompt("JSON value (e.g. 1, \"1/2\", [], {})","null");if(raw===null)return;
          const parsed=parseJSON(raw);
          if(Array.isArray(value))value.push(parsed);
          else {const k=prompt("Field name");if(k===null)return;if(own(value,k))throw new Error("Field already exists");Object.defineProperty(value,k,{value:parsed,writable:true,enumerable:true,configurable:true});}
        })),button("Remove",remove));
        section.append(actions);return section;
      }
      const row=node("div",undefined,"field"),label=node("label",String(key)),input=node("input");
      input.setAttribute("aria-label",String(key));
      if(typeof value==="boolean"){input.type="checkbox";input.checked=value;}
      else {input.type="text";input.value=typeof value==="string"?value:JSON.stringify(value);}
      input.addEventListener("change",()=>guard(()=>edit(()=>{
        parent[key]=typeof value==="boolean"?input.checked:readScalar(input.value,value);
      },false)));
      label.append(input);row.style.gridTemplateColumns="minmax(0,1fr) auto";row.append(label,button("Remove",remove));return row;
    }
    for(const key of Object.keys(model)){const child=field(model,key,model[key],0);if(child)root.append(child);if(limited)break;}
    root.append(button("Add top-level field",()=>edit(()=>{
      const key=prompt("Field name");if(key===null)return;if(own(model,key))throw new Error("Field already exists");
      const raw=prompt("JSON value","null");if(raw===null)return;Object.defineProperty(model,key,{value:parseJSON(raw),writable:true,enumerable:true,configurable:true});
    })));
    if(limited)root.append(node("p","Large input: use the advanced JSON editor for remaining fields.","muted"));
    if(command==="emerge"&&model.kind==="population")root.prepend(node("p","Graph editor: select two agent nodes to toggle a relationship. Add/remove agents in the fields below; remove their incident edges as needed.","muted"));
  }
  function loadPreset(id) {
    const entry=catalog.find(e=>e.id===id);if(!entry)throw new Error("Unknown preset");
    revision++;command=entry.command;preset=id;model=clone(entry.receipt.payload.experiment);
    $("rounds").value=entry.receipt.payload.max_rounds??16;
    receipt=clone(entry.receipt);result=receipt.payload.result;trust="Build-time Python replay";chosenNode=null;
    syncControls();updateRaw();renderForm();configureResult();notice("Reference experiment loaded. Edit any field to construct a new experiment.");
  }
  function syncControls() {
    $("engine").value=command;$("round-label").hidden=command!=="propagate";
    const s=$("preset");s.replaceChildren(new Option("Custom experiment",""));
    for(const e of catalog.filter(e=>e.command===command))s.append(new Option(e.id.split(":")[1],e.id));
    s.value=preset||"";
  }
  function applyRaw() {
    const x=parseJSON(checkedSize($("raw").value));
    if(!x||typeof x!=="object"||Array.isArray(x))throw new Error("Expected a JSON experiment object");
    model=x;invalidate();updateRaw();renderForm();renderGraph();
    notice("JSON applied; run to evaluate the new experiment.");
  }
  function ensureApplied(){if(pending)applyRaw();}
  function rounds(){const n=Number($("rounds").value);if(command==="propagate"&&(!Number.isInteger(n)||n<1||n>64))throw new Error("BP rounds must be 1–64");return command==="propagate"?n:16;}
  function activeResult() {
    if(result&&result.kind==="sweep")return result.runs[Number($("variant").value)||0]?.result??null;
    return result;
  }
  function selectedSnapshot() {const r=activeResult();return Array.isArray(r?.history)?r.history[Number($("tick").value)||0]:null;}
  function configureResult() {
    $("variant").replaceChildren();
    if(result?.kind==="sweep")for(const [i,r] of result.runs.entries())$("variant").append(new Option(r.id,String(i)));
    $("variant").value="0";configureTicks();
  }
  function configureTicks() {
    const r=activeResult(),last=Math.max(0,(r?.history?.length??1)-1);
    $("tick").max=String(last);$("tick").value=String(last);renderResult();
  }
  function graphData() {
    const r=activeResult(),s=selectedSnapshot(),m=model?.kind==="sweep"?model.base:model;
    if(!m||typeof m!=="object")return null;
    if(command==="emerge"&&m.agents&&typeof m.agents==="object") {
      const names=Object.keys(m.agents).sort(order);
      return {names,edges:s?.edges??m.edges??[],values:s?.public??Object.fromEntries(names.map(v=>[v,m.agents[v]?.public])),private:s?.private??Object.fromEntries(names.map(v=>[v,m.agents[v]?.private])),editable:!result&&model.kind==="population"};
    }
    if(command==="echo"&&m.kind==="evidence"&&m.nodes) {
      return {names:Object.keys(m.nodes).sort(order),edges:m.links??[],values:s?Object.fromEntries(Object.entries(s.nodes).map(([v,o])=>[v,o.naive_posterior])):m.nodes,directed:true};
    }
    if(m.vertices&&typeof m.vertices==="object") {
      return {names:Object.keys(m.vertices).sort(order),edges:Array.isArray(m.edges)?m.edges.filter(e=>e&&typeof e==="object").map(e=>[e.tail,e.head]):[],values:s?.opinions??m.vertices};
    }
    if(m.variables&&typeof m.variables==="object") {
      const names=Object.keys(m.variables).sort(order),contexts=m.factors??m.contexts??[];
      const labels=Object.fromEntries(names.map(v=>["v:"+v,v])),edges=[];
      if(Array.isArray(contexts))contexts.forEach((f,i)=>{const id="f:"+i;labels[id]=String(f?.id??("f"+i));if(Array.isArray(f?.scope))for(const v of f.scope)edges.push(["v:"+v,id]);});
      return {names:Object.keys(labels),edges,labels,factors:true};
    }
    return null;
  }
  function svg(tag,attrs={}) {const e=document.createElementNS("http://www.w3.org/2000/svg",tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));return e;}
  function toggleEdge(v) {
    if(result||pending||model.kind!=="population")return;
    if(chosenNode===null){chosenNode=v;renderGraph();notice("Select another node to toggle its relationship.");return;}
    const u=chosenNode;chosenNode=null;if(u===v){renderGraph();return;}
    edit(()=>{
      if(!Array.isArray(model.edges))throw new Error("Invalid edge list");
      const e=[u,v].sort(order),key=stable(e);
      const index=model.edges.findIndex(x=>Array.isArray(x)&&stable([...x].sort(order))===key);
      if(index>=0)model.edges.splice(index,1);
      else {if(Array.isArray(model.allowed_edges)&&!model.allowed_edges.some(x=>Array.isArray(x)&&stable([...x].sort(order))===key))throw new Error("Edge is outside permitted topology");model.edges.push(e);}
    });
  }
  function renderGraph() {
    const target=$("network");target.replaceChildren();const g=graphData();
    if(!g||!g.names.length||g.names.length>64){target.append(node("p","Graph preview unavailable for this input.","muted"));return;}
    const drawing=svg("svg",{viewBox:"0 0 640 380",role:"img","aria-label":"Network preview; exact values are in the result and editor"});
    const points=new Map(g.names.map((v,i)=>[v,[320+145*Math.cos(2*Math.PI*i/g.names.length-Math.PI/2),190+145*Math.sin(2*Math.PI*i/g.names.length-Math.PI/2)]]));
    for(const e of Array.isArray(g.edges)?g.edges:[]) {
      if(!Array.isArray(e)||e.length!==2||!points.has(e[0])||!points.has(e[1]))continue;
      const [x1,y1]=points.get(e[0]),[x2,y2]=points.get(e[1]);drawing.append(svg("line",{x1,y1,x2,y2}));
      if(g.directed){const angle=Math.atan2(y2-y1,x2-x1),x=x2-23*Math.cos(angle),y=y2-23*Math.sin(angle);drawing.append(svg("path",{d:"M"+x+" "+y+" l"+(-9*Math.cos(angle-.5))+" "+(-9*Math.sin(angle-.5))+" M"+x+" "+y+" l"+(-9*Math.cos(angle+.5))+" "+(-9*Math.sin(angle+.5)),stroke:"#a8b8c9",fill:"none"}));}
    }
    for(const v of g.names) {
      const [x,y]=points.get(v),value=g.values?.[v],privateValue=g.private?.[v],factor=g.factors&&v.startsWith("f:");
      const label=String(g.labels?.[v]??v),title=svg("title");title.textContent=label+(value!==undefined?" | public/value: "+JSON.stringify(value):"")+(privateValue!==undefined?" | private: "+JSON.stringify(privateValue):"");
      const item=svg("g");item.append(title);
      const color=typeof value==="string"||typeof value==="number"?(String(value).startsWith("-")?"#bc785d":String(value)==="0"?"#586a7f":"#249b88"):"#586a7f";
      item.append(factor?svg("rect",{x:x-15,y:y-15,width:30,height:30,rx:3,fill:"#586a7f"}):svg("circle",{cx:x,cy:y,r:19,fill:color,class:chosenNode===v?"selected":""}));
      const t=svg("text",{x,y:y+4,"text-anchor":"middle"});t.textContent=label.length>7?label.slice(0,6)+"…":label;item.append(t);
      if(g.editable){item.setAttribute("role","button");item.setAttribute("tabindex","0");item.setAttribute("aria-label","Select agent "+label);item.style.cursor="pointer";item.addEventListener("click",()=>guard(()=>toggleEdge(v)));item.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();guard(()=>toggleEdge(v));}});}
      drawing.append(item);
    }
    target.append(drawing);
    if(g.private)target.append(node("p","Node colour represents public expression sign; hover for private and public values.","muted"));
    if(g.editable)target.append(node("p","Select two agents to toggle an undirected edge.","muted"));
  }
  function metric(target,label,value) {
    const card=node("div",undefined,"metric");card.append(node("span",label,"muted"),node("b",value===null?"undefined":String(value)));target.append(card);
  }
  function rowsTable(target,rows) {
    if(!rows.length)return;
    const table=node("table"),body=node("tbody");
    for(const [label,value] of rows){const tr=node("tr");tr.append(node("th",label),node("td",typeof value==="object"?JSON.stringify(value):String(value)));body.append(tr);}
    table.append(body);target.append(table);
  }
  function renderResult() {
    $("edit-graph").hidden=command!=="emerge"||model?.kind!=="population";$("trust").textContent=trust;$("receipt").disabled=!receipt;$("verify").disabled=!receipt||!local||busy;
    const r=activeResult(),s=selectedSnapshot(),target=$("metrics");target.replaceChildren();
    $("result-controls").hidden=!r?.history;$("variant-label").hidden=result?.kind!=="sweep";
    $("tick-label").textContent=s?.tick??$("tick").value;
    $("result").textContent=result?JSON.stringify(receipt??result,null,2):"No result for current input.";
    if(r) {
      const grid=node("div",undefined,"metrics");
      for(const key of ["status","agreement","rounds","period","steps_completed","cycle_rank","global_section_dimension","local_compatible","partition","evidence_probability","reason"])if(own(r,key)&&r[key]!==null)metric(grid,key.replaceAll("_"," "),r[key]);
      if(s)for(const key of ["energy","objective","private_drift_squared","map_drift_squared","map_norm_squared","component_count","largest_component","expression_gap","private_edge_disagreement","public_edge_disagreement"])if(own(s,key))metric(grid,key.replaceAll("_"," "),s[key]);
      target.append(grid);
      if(s?.private_variance)rowsTable(target,[["Private variance",s.private_variance],["Public variance",s.public_variance],["Components",s.components],["Added edges",s.added_edges],["Removed edges",s.removed_edges],["Splits",s.splits],["Merges",s.merges]]);
      if(s?.nodes&&typeof s.nodes==="object")rowsTable(target,Object.entries(s.nodes).map(([v,o])=>[v,"naive "+o.naive_posterior+" / dedup "+o.deduplicated_posterior+" · copies "+JSON.stringify(o.counts)]));
      if(s?.opinions)rowsTable(target,Object.entries(s.opinions).map(([v,o])=>[v,o]));
      if(r.marginal)rowsTable(target,r.marginal.map(o=>[o.states.join(", "),o.probability]));
      if(r.propagation?.beliefs)rowsTable(target,Object.entries(r.propagation.beliefs).map(([v,o])=>[v,o]));
      if(r.components&&!s)rowsTable(target,r.components.map(c=>[c.root,"fixed dimension "+c.common_fixed_dimension+"; "+c.cycles.length+" cycles"]));
      if(r.witnesses)rowsTable(target,r.witnesses.map((w,i)=>["Witness "+(i+1),w]));
    } else target.append(node("p","Run an experiment to inspect its results.","muted"));
    renderGraph();
  }
  async function request(path,value) {
    const response=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:checkedSize(JSON.stringify(value)),credentials:"same-origin"});
    const parsed=parseJSON(await response.text());if(!response.ok)throw new Error(parsed.error??"Python request failed");return parsed;
  }
  async function runExperiment() {
    ensureApplied();if(busy)return;const max_rounds=rounds(),version=revision;
    const cached=catalog.find(e=>e.command===command&&stable(e.receipt.payload.experiment)===stable(model)&&(command!=="propagate"||e.receipt.payload.max_rounds===max_rounds));
    if(local) {
      busy=true;$("run").disabled=true;
      try {
        const next=await request("/api/run",{command,model,max_rounds});
        if(version!==revision)return;
        receipt=next;result=next.payload.result;trust="Local Python receipt";notice("Executed by the authoritative Python engine.");
      } finally {busy=false;$("run").disabled=false;}
    } else if(command==="emerge") {
      result=evolve(model);receipt=null;trust="Independent browser preview";notice("Exact BigInt preview; export Python for authoritative receipt/replay.");
    } else if(cached) {
      receipt=clone(cached.receipt);result=receipt.payload.result;trust="Build-time Python replay";notice("Loaded matching build-time Python result, not a new execution.");
    } else {
      notice("Custom "+command+" execution needs local Python. Export .py or launch the loopback server.");return;
    }
    configureResult();
  }
  function download(name,text,type) {
    const blob=new Blob([text],{type}),url=URL.createObjectURL(blob),a=node("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  function pythonSource() {
    ensureApplied();
    const json=ascii(JSON.stringify(model,null,2)),lines=json.split("\n").map(s=>"    "+JSON.stringify(s+"\n")).join("\n");
    return "#!/usr/bin/env python3\n# CULTography v0.9.0 export — Apache-2.0 (license included in embedded archive).\n# Edit MODEL_JSON or COMMAND, then run with Python 3.11+. No installation needed.\nimport base64\nimport json\nimport sys\nimport tempfile\nfrom pathlib import Path\n\nCOMMAND = "+JSON.stringify(command)+"\nMAX_ROUNDS = "+rounds()+"\nMODEL_JSON = (\n"+lines+"\n)\nARCHIVE = "+JSON.stringify(data.archive)+"\n\ndef main():\n    with tempfile.TemporaryDirectory() as tmp:\n        bundle = Path(tmp) / 'cultography.zip'\n        bundle.write_bytes(base64.b64decode(ARCHIVE, validate=True))\n        sys.path.insert(0, str(bundle))\n        from cultography.lab import execute, verify\n        from cultography.receipt import canonical\n        model = json.loads(MODEL_JSON)\n        receipt = execute(COMMAND, model, MAX_ROUNDS)\n        if not verify(receipt):\n            raise RuntimeError('receipt verification failed')\n        sys.stdout.buffer.write(canonical(receipt) + b'\\n')\n\nif __name__ == '__main__':\n    main()\n";
  }
  function htmlSource() {
    ensureApplied();const copy=shell.cloneNode(true);
    copy.querySelector("#data").textContent=safeJSON({catalog,archive:data.archive,session:{command,model,max_rounds:rounds(),receipt,result:receipt?null:result}});
    return "<!doctype html>\n"+copy.outerHTML;
  }
  function importValue(value) {
    if(value&&value.payload&&typeof value.sha256==="string") {
      const p=value.payload,cmd=own(schemaCommands,p.schema)?schemaCommands[p.schema]:null;if(!cmd||!p.experiment||!p.result)throw new Error("Unknown or incomplete receipt");
      revision++;command=cmd;model=clone(p.experiment);receipt=clone(value);result=receipt.payload.result;trust="Imported · unverified";
      $("rounds").value=p.max_rounds??16;preset=null;
    } else {
      if(!value||typeof value!=="object"||Array.isArray(value))throw new Error("Expected experiment object");
      revision++;model=value;preset=null;result=receipt=null;trust="No result";
    }
    chosenNode=null;syncControls();updateRaw();renderForm();configureResult();notice("Imported data. A receipt is not verified until replayed in Python.");
  }
  function bind(id,fn){$(id).addEventListener("click",()=>guard(fn));}
  $("engine").addEventListener("change",()=>guard(()=>loadPreset(catalog.find(e=>e.command===$("engine").value).id)));
  $("preset").addEventListener("change",()=>guard(()=>{if($("preset").value)loadPreset($("preset").value);}));
  $("rounds").addEventListener("change",()=>{invalidate();notice("BP rounds changed.");});
  $("raw").addEventListener("input",()=>{pending=true;invalidate();notice("Pending JSON edits. Apply JSON or run/export.");});
  $("variant").addEventListener("change",configureTicks);$("tick").addEventListener("input",renderResult);
  bind("edit-graph",()=>{ensureApplied();invalidate();renderGraph();notice("Topology editing enabled. Select two agents to toggle a relationship.");});
  bind("reset",()=>loadPreset(preset??catalog.find(e=>e.command===command).id));bind("apply",applyRaw);bind("run",runExperiment);
  bind("import",()=>$("file").click());
  $("file").addEventListener("change",()=>guard(async()=>{
    const file=$("file").files[0];if(!file)return;
    // An import read is asynchronous. A later edit, preset or import supersedes it.
    const version=++revision;
    $("file").value="";
    if(file.size>maxBytes)throw new Error("16 MiB limit exceeded");
    const contents=await file.text();
    if(version!==revision)return;
    importValue(parseJSON(contents));
  }));
  bind("json",()=>{ensureApplied();download("experiment.json",JSON.stringify(model,null,2)+"\n","application/json");});
  bind("python",()=>download("experiment.py",pythonSource(),"text/x-python"));
  bind("html",()=>download("experiment.html",htmlSource(),"text/html"));
  bind("receipt",()=>{if(receipt)download("receipt.json",checkedSize(canonicalJSON(receipt)+"\n"),"application/json");});
  bind("verify",async()=>{if(!local||!receipt)return;const version=revision,current=receipt;const answer=await request("/api/verify",current);if(version!==revision||current!==receipt)return;trust=answer.verified?"Python replay verified":"Python replay failed";renderResult();notice(trust);});
  if(data.session) {
    const s=data.session;command=s.command;model=clone(s.model);preset=null;$("rounds").value=s.max_rounds;
    receipt=s.receipt??null;result=receipt?.payload?.result??s.result??null;trust=receipt?"Exported · unverified":result?"Exported browser preview":"No result";
    syncControls();updateRaw();renderForm();configureResult();
  } else loadPreset(catalog.find(e=>e.id==="emerge:emergence/fragmentation.json").id);
  if(location.protocol==="http:"&&location.hostname==="127.0.0.1")fetch("/api/status",{credentials:"same-origin"}).then(r=>r.ok?r.json():null).then(s=>{if(s?.local_python===true){local=true;$("mode").textContent="Local Python · all engines";renderResult();}}).catch(()=>{});
  // Stable read-only test surface for export and exact browser differential checks.
  globalThis.CultLab=Object.freeze({pythonSource,htmlSource,importValue,runExperiment});
})();
