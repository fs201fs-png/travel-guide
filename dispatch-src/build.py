#!/usr/bin/env python3
"""app.html + manifest + sw.js + 아이콘을 worker.js 한 파일로 묶는다.

소스 파일은 이 스크립트와 같은 폴더에 있거나(플랫 구조), src/ 폴더 안에 있을 수 있다.
빌드 결과는 같은 폴더의 worker.js 로 저장한다.
"""
import base64
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
SRC = ROOT / "src"
if not (SRC / "worker.template.js").exists():
    SRC = ROOT

tpl = (SRC / "worker.template.js").read_text(encoding="utf-8")
html = (ROOT / "app.html").read_text(encoding="utf-8")
manifest = (SRC / "manifest.webmanifest").read_text(encoding="utf-8")
sw = (SRC / "sw.js").read_text(encoding="utf-8")

icons = {}
for name in ("icon-192.png", "icon-512.png", "icon-512-maskable.png"):
    icons["/" + name] = base64.b64encode((SRC / name).read_bytes()).decode()

out = tpl
out = out.replace("__HTML__", json.dumps(html, ensure_ascii=False))
out = out.replace("__MANIFEST__", json.dumps(manifest, ensure_ascii=False))
out = out.replace("__SW__", json.dumps(sw, ensure_ascii=False))
out = out.replace("__ICONS__", json.dumps(icons, ensure_ascii=False))

target = ROOT / "worker.js"
target.write_text(out, encoding="utf-8")
print("built", target, len(out), "bytes")
