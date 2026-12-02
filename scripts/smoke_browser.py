"""Exercise the real offline HTML in Chromium and run its generated Python export."""
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CHROME = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
if not CHROME:
    raise SystemExit("Chromium/Chrome is required for browser smoke")
SOURCE = (ROOT / "site/index.html").read_text()
HARNESS = r"""
<script>
(async () => {
  const $=id=>document.getElementById(id);
  const assert=(x,m)=>{if(!x)throw new Error(m);};
  const put=(id,value)=>{const e=document.createElement('pre');e.id=id;e.textContent=value;document.body.append(e);};
  const encode=s=>{const bytes=new TextEncoder().encode(s);let out='';for(let i=0;i<bytes.length;i+=8192)out+=String.fromCharCode(...bytes.slice(i,i+8192));return btoa(out);};
  try {
    assert($('trust').textContent==='Build-time Python replay','initial receipt');
    // Exercise the actual receipt download handler and file input, not just its serializer.
    let downloaded;
    const originalURL=URL.createObjectURL,originalClick=HTMLAnchorElement.prototype.click;
    try {
      URL.createObjectURL=blob=>{downloaded=blob;return originalURL.call(URL,blob);};
      HTMLAnchorElement.prototype.click=function(){};
      $('receipt').click();
    } finally {
      URL.createObjectURL=originalURL;HTMLAnchorElement.prototype.click=originalClick;
    }
    assert(downloaded instanceof Blob,'receipt download');
    const text=await downloaded.text();
    assert(text===CultEngine.canonicalJSON(JSON.parse(text))+'\n','canonical download');
    const transfer=new DataTransfer();
    transfer.items.add(new File([downloaded],'receipt.json',{type:'application/json'}));
    $('file').files=transfer.files;
    $('file').dispatchEvent(new Event('change'));
    for(let i=0;i<50&&$('trust').textContent!=='Imported · unverified';i++)await new Promise(resolve=>setTimeout(resolve,10));
    assert($('trust').textContent==='Imported · unverified','receipt file reimport');
    put('receipt-export',encode(text));
    // Import deliberately clears the selected reference. Reset now selects the
    // first emergence preset (allowed-links), not the original fragmentation
    // fixture. Select the intended four-agent reference explicitly.
    assert($('preset').value==='','import clears reference selection');
    $('reset').click();
    assert($('trust').textContent==='Build-time Python replay','reset restores reference receipt');
    $('preset').value='emerge:emergence/fragmentation.json';
    $('preset').dispatchEvent(new Event('change'));
    assert($('preset').value==='emerge:emergence/fragmentation.json','fragmentation selected');
    const baseline=JSON.parse($('raw').value);
    assert(Object.keys(baseline.agents).length===4&&baseline.edges.length===3,'fragmentation baseline');
    $('edit-graph').click();
    assert($('trust').textContent==='No result','edit invalidates');
    const nodes=[...$('network').querySelectorAll('[role=button]')];
    assert(nodes.length===4,'editable nodes');
    nodes[0].dispatchEvent(new MouseEvent('click',{bubbles:true}));
    $('network').querySelectorAll('[role=button]')[1].dispatchEvent(new MouseEvent('click',{bubbles:true}));
    assert(JSON.parse($('raw').value).edges.length===2,'graph edge toggle');
    await CultLab.runExperiment();
    assert($('trust').textContent==='Independent browser preview','native preview');
    $('tick').value='0';$('tick').dispatchEvent(new Event('input'));
    assert($('tick-label').textContent==='0','timeline');
    const py=CultLab.pythonSource(),html=CultLab.htmlSource();
    assert(py.includes('COMMAND = "emerge"'),'python export');
    put('python-export',encode(py));put('html-export',encode(html));
    // A script-like string in a synthetic agent name must not become markup.
    const m=JSON.parse($('raw').value);m.agents['</scr'+'ipt><img src=x onerror=alert(1)>']={private:0,public:0};
    CultLab.importValue(m);const safe=CultLab.htmlSource();
    assert(!safe.includes('</scr'+'ipt><img src=x onerror=alert(1)>'),'HTML escaping');
    $('raw').value='{"a":1,"a":2}';$('raw').dispatchEvent(new Event('input'));$('apply').click();
    assert($('notice').textContent.includes('duplicate JSON key'),'strict parser');
    // Delayed import must not overwrite a later reference selection.
    let release,started=false;
    const priorText=File.prototype.text;
    try {
      File.prototype.text=function(){started=true;return new Promise(resolve=>{release=resolve;});};
      const delayed=new DataTransfer();
      delayed.items.add(new File(['{}'],'delayed.json',{type:'application/json'}));
      $('file').files=delayed.files;
      $('file').dispatchEvent(new Event('change'));
      assert(started,'delayed import started');
      $('preset').value='emerge:emergence/fragmentation.json';
      $('preset').dispatchEvent(new Event('change'));
      release('{}');
      await new Promise(resolve=>setTimeout(resolve,20));
      assert($('preset').value==='emerge:emergence/fragmentation.json','stale import cannot replace preset');
      assert(Object.keys(JSON.parse($('raw').value).agents).length===4,'later model retained');
      assert($('trust').textContent==='Build-time Python replay','later receipt retained');
    } finally {File.prototype.text=priorText;}
    put('smoke-result','PASS');
  } catch(e){put('smoke-result','FAIL: '+e.stack);}
})();
</script>
"""
def chrome(path):
    proc = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu",
                           "--disable-dev-shm-usage", "--no-first-run",
                           "--virtual-time-budget=6000", "--dump-dom", path.as_uri()],
                          capture_output=True, text=True, timeout=60)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-4000:])
    return proc.stdout


def extract(dom, id):
    match = re.search(r'<pre id="' + id + r'">([^<]*)</pre>', dom)
    if not match:
        raise AssertionError("missing " + id)
    return match.group(1)


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    page = tmp / "test.html"
    page.write_text(SOURCE.replace("</body>", HARNESS + "</body>"), encoding="utf-8")
    dom = chrome(page)
    assert extract(dom, "smoke-result") == "PASS", extract(dom, "smoke-result")
    exported = tmp / "experiment.py"
    exported.write_bytes(base64.b64decode(extract(dom, "python-export"), validate=True))
    execution = subprocess.run([sys.executable, str(exported)], cwd=tmp, capture_output=True, check=True)
    receipt = json.loads(execution.stdout)
    sys.path.insert(0, str(ROOT))
    from cultography.lab import verify
    assert verify(receipt)
    downloaded = base64.b64decode(extract(dom, "receipt-export"), validate=True)
    from cultography.receipt import canonical
    imported = json.loads(downloaded)
    assert downloaded == canonical(imported) + b"\n"
    assert verify(imported)
    assert len(receipt["payload"]["experiment"]["edges"]) == 2
    html = tmp / "experiment.html"
    html.write_bytes(base64.b64decode(extract(dom, "html-export"), validate=True))
    reopened = chrome(html)
    assert "Exported browser preview" in reopened
    assert 'id="tick-label"' in reopened
    print("Chromium smoke PASS: edit, graph, timeline, strict import, canonical receipt download/reimport, HTML export/reopen, standalone Python replay")
