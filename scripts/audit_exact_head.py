"""Produce an exact-head execution report; never grant independent approval."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--out", type=Path, default=ROOT/"audit-reports")
    parser.add_argument("--browser", action="store_true")
    args=parser.parse_args()
    head=git("rev-parse","HEAD")
    if head != args.expected_head or git("status","--porcelain","--untracked-files=normal"):
        parser.error("exact expected HEAD and clean checkout required")
    args.out.mkdir(parents=True,exist_ok=True)
    report={"schema":"cultography.audit.v1","head":head,"tree":git("rev-parse","HEAD^{tree}"),
            "python":sys.version,"platform":platform.platform(),"checks":[],
            "independent_review":"outstanding","status":"incomplete"}
    commands=[
        ("unit",[sys.executable,"-m","unittest","discover","-s","tests","-v"],"0"),
        ("hashseed-1",[sys.executable,"scripts/build_lab.py","--out",str(args.out/"seed1")],"1"),
        ("hashseed-2",[sys.executable,"scripts/build_lab.py","--out",str(args.out/"seed2")],"2"),
    ]
    if args.browser:
        commands.extend([
            ("browser-differential",["node","scripts/test_browser.js",str(args.out/"seed1/index.html")],"1"),
            ("browser-smoke",[sys.executable,"scripts/smoke_browser.py"],"1"),
        ])
    try:
        for name,cmd,seed in commands:
            if name=="browser-smoke":
                # Smoke uses the conventional site/index.html path.
                (ROOT/"site").mkdir(exist_ok=True)
                (ROOT/"site/index.html").write_bytes((args.out/"seed1/index.html").read_bytes())
            env={**os.environ,"PYTHONHASHSEED":seed,"PYTHON":sys.executable}
            try:
                run=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True,timeout=180)
                code, log=run.returncode,run.stdout+b"\n"+run.stderr
            except subprocess.TimeoutExpired as exc:
                code,log=124,(exc.stdout or b"")+b"\n"+(exc.stderr or b"")+b"\ntimeout\n"
            except OSError as exc:
                code,log=127,str(exc).encode()
            (args.out/(name+".log")).write_bytes(log)
            report["checks"].append({"id":name,"argv":cmd,"hash_seed":seed,"exit":code,"log_sha256":sha(log)})
            if code:
                report["status"]="failed"
                break
        else:
            a=(args.out/"seed1/index.html").read_bytes()
            b=(args.out/"seed2/index.html").read_bytes()
            same=a==b
            report["checks"].append({"id":"reproducible-html","equal":same,"sha256":[sha(a),sha(b)]})
            report["status"]="passed" if same else "failed"
        if git("rev-parse","HEAD")!=head or git("status","--porcelain","--untracked-files=normal"):
            report["status"]="failed"
            report["checkout_changed"]=True
    finally:
        (args.out/"report.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
        print(json.dumps(report,sort_keys=True,indent=2))
    return 0 if report["status"]=="passed" else 1


if __name__=="__main__":
    sys.exit(main())
