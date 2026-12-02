"""Build a self-contained offline browser laboratory from exact Python fixtures."""
import argparse
import base64
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cultography.lab import execute, read_experiment, verify  # noqa: E402


def archive():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted((ROOT / "cultography").glob("*.py")):
            entry = zipfile.ZipInfo("cultography/" + path.name)
            entry.date_time = (1980, 1, 1, 0, 0, 0)
            entry.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(entry, path.read_bytes())
        entry = zipfile.ZipInfo("LICENSE")
        entry.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(entry, (ROOT / "LICENSE").read_bytes())
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def catalog():
    entries = []
    for path in sorted((ROOT / "experiments").rglob("*.json")):
        relative = path.relative_to(ROOT / "experiments")
        commands = ("run", "propagate") if len(relative.parts) == 1 else ({
            "discourse": "discourse", "consistency": "audit", "masks": "masks",
            "echo": "echo", "emergence": "emerge"}[relative.parts[0]],)
        model = read_experiment(path)
        for command in commands:
            result = execute(command, model)
            if not verify(result):
                raise RuntimeError("fixture replay failed: " + str(relative))
            entries.append({"id": command + ":" + relative.as_posix(),
                            "command": command, "receipt": result})
    return entries


def safe_json(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False).replace(
        "<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def build(out):
    template = (ROOT / "web/index.template.html").read_text()
    css = (ROOT / "web/style.css").read_text()
    js = (ROOT / "web/engine.js").read_text() + "\n" + (ROOT / "web/app.js").read_text()
    # Replace tokens once, never interpolate imported/user content as HTML.
    replacements = {"<!--STYLE-->": css, "<!--SCRIPT-->": js,
                    "<!--DATA-->": safe_json({"catalog": catalog(), "archive": archive(),
                                              "session": None})}
    for token, content in replacements.items():
        if template.count(token) != 1:
            raise RuntimeError("invalid template marker: " + token)
        template = template.replace(token, content, 1)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(template, encoding="utf-8")
    (out / ".nojekyll").write_text("")
    return out / "index.html"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "site")
    args = parser.parse_args()
    print(build(args.out))
