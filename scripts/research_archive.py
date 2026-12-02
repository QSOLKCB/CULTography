"""CULT-010: deterministic, exact-head research archive; no publishing actions."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import zipfile

from build_lab import ROOT, build, catalog
from cultography import __version__
from cultography.receipt import canonical, verify

SCHEMA = "cultography.research-archive.v1"
MAX_ARCHIVE = 64 * 1024 * 1024
MAX_MEMBERS = 1024
VERSION = "1.0.0"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(expected):
    if not re.fullmatch(r"[0-9a-f]{40}", expected):
        raise ValueError("expected-head must be a full lowercase Git SHA")
    head = git("rev-parse", "HEAD").decode().strip()
    if head != expected or git("status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("exact expected HEAD and clean checkout required")
    if __version__ != VERSION:
        raise ValueError("wrong package version")
    return {"head": head, "tree": git("rev-parse", "HEAD^{tree}").decode().strip()}


def source_files(head):
    """Use tracked Git blob bytes, not a recursive copy of the working directory."""
    files = {}
    for row in git("ls-tree", "-r", "-z", head).split(b"\0"):
        if not row:
            continue
        meta, raw_name = row.split(b"\t", 1)
        mode, kind, oid = meta.decode().split()
        name = raw_name.decode("utf-8")
        if kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError("unsupported tracked entry: " + name)
        if not safe_name(name):
            raise ValueError("unsafe tracked name: " + name)
        data = git("cat-file", "blob", oid)
        path = ROOT / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != data:
            raise ValueError("working source differs from Git blob: " + name)
        files[name] = data
    # Ignored/untracked Python or experiment files must not enter the lab build.
    for directory, glob in (("cultography", "*.py"), ("experiments", "**/*.json")):
        actual = {p.relative_to(ROOT).as_posix() for p in (ROOT/directory).glob(glob)}
        tracked = {p for p in files if p.startswith(directory+"/") and
                   (p.endswith(".py") if directory=="cultography" else p.endswith(".json"))}
        if actual != tracked:
            raise ValueError("untracked or missing build inputs: " + directory)
    return files


def safe_name(name):
    p = PurePosixPath(name)
    return (bool(name) and not p.is_absolute() and "\\" not in name
            and ":" not in name and not any(ord(c)<32 or ord(c)==127 for c in name)
            and all(part not in ("", ".", "..") for part in name.split("/"))
            and p.as_posix() == name)


def expected_entries(expected):
    source = identity(expected)
    tracked = source_files(source["head"])
    entries = {"source/"+name: data for name,data in tracked.items()}
    index = []
    for entry in catalog():
        command = entry["command"]
        fixture = entry["id"].split(":", 1)[1]
        path = "receipts/"+command+"/"+fixture.removesuffix(".json")+".receipt.json"
        if not safe_name(path) or path in entries or "experiments/"+fixture not in tracked:
            raise ValueError("invalid or duplicate catalogue entry")
        receipt = entry["receipt"]
        if not verify(receipt):
            raise ValueError("receipt failed replay: "+path)
        data = canonical(receipt)+b"\n"
        entries[path] = data
        index.append({"id": entry["id"], "command": command,
                      "fixture": "source/experiments/"+fixture, "receipt": path,
                      "schema": receipt["payload"]["schema"],
                      "engine": receipt["payload"]["engine"],
                      "payload_sha256": receipt["sha256"],
                      "file_sha256": sha(data)})
    with tempfile.TemporaryDirectory() as temp:
        entries["laboratory/index.html"] = build(Path(temp)).read_bytes()
    entries["experiment-index.json"] = canonical(index)+b"\n"
    manifest = {
        "schema": SCHEMA, "version": VERSION, "source": source,
        "receipt_count": len(index),
        "verification": {"fixture_replay": "passed",
                         "independent_review": "not_attested",
                         "publication": "not_authorized_by_archive"},
        "files": [{"path": name, "bytes": len(data), "sha256": sha(data)}
                  for name,data in sorted(entries.items())],
    }
    entries["MANIFEST.json"] = canonical(manifest)+b"\n"
    identity(expected)
    return entries


def write_zip(path, entries):
    if len(entries)>MAX_MEMBERS or sum(map(len,entries.values()))>MAX_ARCHIVE:
        raise ValueError("archive resource limit exceeded")
    # Store uncompressed to remove outer ZIP compressor/version dependence.
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as z:
        for name,data in sorted(entries.items()):
            if not safe_name(name):
                raise ValueError("unsafe archive name")
            item = zipfile.ZipInfo(name, date_time=(1980,1,1,0,0,0))
            item.create_system = 3
            item.external_attr = (stat.S_IFREG | 0o644) << 16
            item.compress_type = zipfile.ZIP_STORED
            z.writestr(item,data)
    if path.stat().st_size>MAX_ARCHIVE:
        raise ValueError("archive byte limit exceeded")


def read_zip(path):
    """Treat a candidate archive as data only; never extract or execute it."""
    if path.stat().st_size>MAX_ARCHIVE:
        raise ValueError("archive byte limit exceeded")
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>MAX_MEMBERS or sum(i.file_size for i in infos)>MAX_ARCHIVE:
            raise ValueError("archive resource limit exceeded")
        entries={}
        for i in infos:
            if (not safe_name(i.filename) or i.orig_filename!=i.filename
                    or i.filename in entries or i.is_dir()
                    or i.compress_type!=zipfile.ZIP_STORED
                    or stat.S_IFMT(i.external_attr >> 16)!=stat.S_IFREG):
                raise ValueError("unexpected ZIP member: "+i.filename)
            entries[i.filename]=z.read(i)
        return entries


def check(path, expected):
    """Reconstruct trusted expected content, not merely trust a self-rehashed manifest."""
    actual = read_zip(path)
    reference = expected_entries(expected)
    if actual.keys()!=reference.keys():
        raise ValueError("archive member inventory mismatch")
    for name,data in reference.items():
        if actual[name]!=data:
            raise ValueError("archive content mismatch: "+name)
    return json.loads(actual["MANIFEST.json"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build","verify"))
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--archive", type=Path, required=True)
    args=parser.parse_args()
    path=args.archive.resolve()
    try:
        identity(args.expected_head)
        if args.command=="build":
            # Never overwrite an existing bundle or checksum.
            sidecar=path.with_suffix(path.suffix+".sha256")
            if path.exists() or sidecar.exists():
                raise ValueError("output archive or checksum already exists")
            entries=expected_entries(args.expected_head)
            path.parent.mkdir(parents=True, exist_ok=True)
            # Stage locally and publish only after a complete build.
            with tempfile.TemporaryDirectory(dir=path.parent) as temp:
                tmp=Path(temp)/"archive.zip"
                write_zip(tmp,entries)
                if read_zip(tmp)!=entries:
                    raise ValueError("archive round-trip mismatch")
                digest=sha(tmp.read_bytes())
                identity(args.expected_head)
                tmp.replace(path)
            sidecar.write_text(digest+"  "+path.name+"\n", encoding="ascii")
            manifest=json.loads(entries["MANIFEST.json"])
        else:
            manifest=check(path,args.expected_head)
            digest=sha(path.read_bytes())
        print(json.dumps({"status":"passed","head":manifest["source"]["head"],
                          "receipt_count":manifest["receipt_count"],
                          "archive_sha256":digest,"bytes":path.stat().st_size},sort_keys=True))
        return 0
    except (ValueError, OSError, RuntimeError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        print("archive error: "+str(exc),file=sys.stderr)
        return 1


if __name__=="__main__":
    sys.exit(main())
