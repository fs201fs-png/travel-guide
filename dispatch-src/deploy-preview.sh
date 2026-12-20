#!/usr/bin/env bash
# 배차표 미리보기(정적 app.html)를 travel-guide 저장소의 gh-pages 브랜치 /dispatch/ 에만 안전하게 올린다.
# 기존 파일(index.html, saju-lotto/, weather/, data/, icons/ 등)은 건드리지 않는다.
# 사용: ./deploy-preview.sh        (기본 저장소: https://github.com/fs201fs-png/travel-guide.git)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="${1:-https://github.com/fs201fs-png/travel-guide.git}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

git clone --depth 1 --branch gh-pages "$REPO" "$TMP/gh-pages"
cd "$TMP/gh-pages"
mkdir -p dispatch
cp "$HERE/app.html" dispatch/index.html
cp "$HERE/icon-192.png" "$HERE/icon-512.png" "$HERE/icon-512-maskable.png" dispatch/
python3 - "$HERE/manifest.webmanifest" dispatch/manifest.webmanifest <<'PY'
import json, sys
m = json.load(open(sys.argv[1], encoding='utf-8'))
m['start_url'] = './'
m['scope'] = './'
m['description'] = 'B조 연차달력 연동 배차표 미리보기 (자리 1·2·3번 · 장비 호기 · 야드카 탭 UI)'
m['icons'] = [
    {"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
    {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
    {"src": "icon-512-maskable.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
]
json.dump(m, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
PY

git add dispatch
if git diff --cached --quiet; then
  echo "변경 없음 — 배포할 내용이 없습니다."
  exit 0
fi
git -c user.name="fs201fs-png" -c user.email="fs201fs-png@users.noreply.github.com" \
    commit -m "dispatch: 배차표 미리보기 갱신 (자리 1·2·3번 · 장비 호기 탭 · 야드카 08/12/13시 탭)"
git push origin gh-pages
echo "배포됨: https://fs201fs-png.github.io/travel-guide/dispatch/"
