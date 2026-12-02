"""Exact-head acceptance: complete reproducibility, tamper rejection and bounds."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from research_archive import ROOT, read_zip, write_zip, check, expected_entries


def run(head, output):
    cmd=[sys.executable,str(ROOT/"scripts/research_archive.py"),"build",
         "--expected-head",head,"--archive",str(output)]
    result=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,check=True)
    return json.loads(result.stdout)


def reject(fn, label):
    try:
        fn()
    except (ValueError, zipfile.BadZipFile):
        return
    raise AssertionError("accepted "+label)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--expected-head",required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    first=args.out/"CULTography-v1.0.0.zip"
    result=run(args.expected_head,first)
    with tempfile.TemporaryDirectory() as temp:
        temp=Path(temp)
        second=temp/"second.zip"
        run(args.expected_head,second)
        assert first.read_bytes()==second.read_bytes(),"non-reproducible bundle"
        manifest=check(first,args.expected_head)
        assert manifest["receipt_count"]==49
        entries=read_zip(first)
        index=json.loads(entries["experiment-index.json"])
        assert len(index)==49 and len({r["id"] for r in index})==49
        assert {r["command"] for r in index}=={"run","propagate","discourse","audit","masks","echo","emerge"}
        assert len({r["fixture"] for r in index})==44
        # Alter a receipt and rehash every manifest record: content reconstruction
        # must still reject the archive even if its own checksum inventory agrees.
        modified=dict(entries)
        victim=index[0]["receipt"]
        receipt=json.loads(modified[victim])
        receipt["payload"]["result"]={}
        from cultography.receipt import canonical, digest
        receipt["sha256"]=digest(receipt["payload"])
        modified[victim]=canonical(receipt)+b"\n"
        forged=json.loads(modified["MANIFEST.json"])
        for item in forged["files"]:
            if item["path"]==victim:
                item.update(bytes=len(modified[victim]),sha256=hashlib.sha256(modified[victim]).hexdigest())
        modified["MANIFEST.json"]=canonical(forged)+b"\n"
        tampered=temp/"tampered.zip"
        write_zip(tampered,modified)
        reject(lambda:check(tampered,args.expected_head),"rehashed tampering")
        omitted=temp/"omitted.zip"
        write_zip(omitted,{k:v for k,v in entries.items() if k!=victim})
        reject(lambda:check(omitted,args.expected_head),"missing member")
        unsafe=temp/"unsafe.zip"
        with zipfile.ZipFile(unsafe,"w") as z:
            z.writestr("../escape",b"x")
        reject(lambda:read_zip(unsafe),"unsafe path")
        duplicate=temp/"duplicate.zip"
        # Construct duplicate ordinary members; inventory validation must fail.
        with zipfile.ZipFile(duplicate,"w") as z:
            import stat
            for _ in range(2):
                info=zipfile.ZipInfo("same")
                info.create_system=3
                info.external_attr=(stat.S_IFREG|0o644)<<16
                z.writestr(info,b"x")
        reject(lambda:read_zip(duplicate),"duplicate member")
        wrong="0"*40 if args.expected_head!="0"*40 else "1"*40
        reject(lambda:expected_entries(wrong),"wrong HEAD")
    print("Archive acceptance PASS: 44 inputs, 49 receipts, seven engines, byte-identical ZIPs, exact replay and tamper rejection")
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
