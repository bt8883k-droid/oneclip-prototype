#!/usr/bin/env python3
"""OneClip Prototype v0.2 — GitHub Pages 정적 빌드 스크립트.

`dist-pages/` 에 GitHub Pages(서브패스 /oneclip-prototype/)에서 바로 동작하는 정적 사이트를 만든다.
- public/css, public/js, public/previews → dist-pages/static/... (상대 경로)
- 시드 데이터(JSON) → dist-pages/static/data/seed-data.json, dist-pages/static/js/seed-data.js
  (브라우저 내장 저장소(localStorage) 모드의 초기 데이터. server.py + SQLite 시드와 동일)
- 루트 index.html(바로가기), team/chungbaji/index.html, admin/index.html 진입점 생성
- 기존 로컬 서버(./serve.sh, server.py + SQLite)는 이 스크립트와 무관하게 그대로 동작한다.

사용법:  python3 build_pages.py [--out dist-pages]
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"

sys.path.insert(0, str(ROOT))
import db as onclip_db  # noqa: E402
import seed as onclip_seed  # noqa: E402


def dump_seed() -> dict:
    """임시 SQLite에 seed.seed()를 실행해 API와 동일한 형태의 시드 JSON을 만든다."""
    old_dir, old_path = onclip_db.DATA_DIR, onclip_db.DB_PATH
    with tempfile.TemporaryDirectory(prefix="oneclip-seed-") as tmp:
        tmp_dir = Path(tmp)
        onclip_db.DATA_DIR = tmp_dir
        onclip_db.DB_PATH = tmp_dir / "seed.db"
        try:
            conn = onclip_seed.seed()
            conn.row_factory = sqlite3.Row
            try:
                program = dict(conn.execute("SELECT * FROM program ORDER BY id LIMIT 1").fetchone())
                teams = [dict(r) for r in conn.execute("SELECT * FROM teams ORDER BY id").fetchall()]
                categories = [dict(r) for r in conn.execute("SELECT * FROM categories ORDER BY id").fetchall()]
                activity = [dict(r) for r in conn.execute("SELECT * FROM activity ORDER BY id").fetchall()]
                expenses = []
                for r in conn.execute("SELECT * FROM expenses ORDER BY id").fetchall():
                    e = dict(r)
                    items = json.loads(e.pop("items_json") or "[]")
                    docs = json.loads(e.pop("docs_json") or "[]")
                    checklist = json.loads(e.pop("checklist_json") or "[]")
                    revision = json.loads(e.pop("revision_json")) if e.get("revision_json") else None
                    e["items"], e["docs"], e["checklist"], e["revision"] = items, docs, checklist, revision
                    expenses.append(e)
            finally:
                conn.close()
        finally:
            onclip_db.DATA_DIR, onclip_db.DB_PATH = old_dir, old_path

    return {
        "generated_at": _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "program": {"name": program.get("name") or onclip_db.PROGRAM_NAME,
                    "deadline": program.get("deadline") or onclip_db.DEADLINE},
        "teams": teams,
        "categories": categories,
        "expenses": expenses,
        "activity": activity,
    }


def copy_static(out: Path) -> None:
    static = out / "static"
    if static.exists():
        shutil.rmtree(static)
    for sub in ("css", "js", "previews"):
        src = PUBLIC / sub
        if not src.exists():
            continue
        dst = static / sub
        dst.mkdir(parents=True, exist_ok=True)
        for f in sorted(src.iterdir()):
            if f.is_file():
                shutil.copy2(f, dst / f.name)


def write_seed(out: Path, seed_data: dict) -> None:
    data_dir = out / "static" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(seed_data, ensure_ascii=False, separators=(",", ":"))
    (data_dir / "seed-data.json").write_text(payload, encoding="utf-8")
    (out / "static" / "js" / "seed-data.js").write_text(
        "/* OneClip 정적 모드 시드 데이터 (build_pages.py 생성, server.py seed 와 동일) */\n"
        "window.ONECLIP_SEED = " + payload + ";\n",
        encoding="utf-8",
    )


LANDING = """<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>OneClip Prototype v0.2</title>
  <meta name="description" content="참여자는 자료를 올리고, 원클립은 정리하고, 담당자는 확인합니다. (청바지팀·60개 팀 대시보드)">
  <meta property="og:type" content="website">
  <meta property="og:title" content="OneClip · 지원사업 정산 웹앱 (Prototype v0.2)">
  <meta property="og:description" content="참여자는 자료를 올리고, 원클립은 정리하고, 담당자는 확인합니다. (청바지팀·60개 팀 대시보드)">
  <style>
    body { font-family: 'Noto Sans CJK KR', 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif;
           background: #f3f5f9; color: #0f172a; margin: 0; display: flex; align-items: center; justify-content: center; min-height: 100vh; }
    .box { background: #fff; border-radius: 24px; padding: 36px 40px; box-shadow: 0 8px 30px rgba(15,23,42,.08); max-width: 520px; width: 90%; }
    h1 { margin: 0 0 6px; font-size: 26px; letter-spacing: -.02em; }
    p { color: #64748b; font-size: 14px; margin: 0 0 22px; line-height: 1.55; }
    a { display: block; text-decoration: none; border-radius: 16px; padding: 16px 18px; margin-bottom: 10px; font-weight: 700; }
    a.primary { background: #2563eb; color: #fff; }
    a.secondary { background: #eff6ff; color: #1d4ed8; }
    small { color: #94a3b8; display: block; font-weight: 500; margin-top: 2px; }
    a.primary small { color: #bfdbfe; }
    .foot { font-size: 12px; color: #94a3b8; margin-top: 18px; line-height: 1.6; }
    .note { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 10px 12px; font-size: 12px; color: #475569; margin-top: 16px; line-height: 1.6; }
  </style>
</head>
<body>
  <div class="box">
    <h1>📎 OneClip <span style="font-size:14px;color:#2563eb">Prototype v0.2</span></h1>
    <p>부산청년학교 · SD1 핵심 기능 실증 프로토타입<br>GitHub Pages 정적 배포 — 바로 클릭해서 테스트할 수 있습니다.</p>
    <a class="primary" href="team/chungbaji/">참여자 모바일 웹앱 — 청바지팀<small>team/chungbaji/ · 모바일 390×844 기준</small></a>
    <a class="secondary" href="admin/">담당자 PC 관리자 웹<small>admin/ · 60개 팀 대시보드 · 검토 화면</small></a>
    <div class="note">📦 이 화면은 서버 없이 <b>브라우저 내장 저장소(localStorage) + 시드 데이터</b>로 동작합니다.
      같은 브라우저의 참여자 탭과 담당자 탭을 함께 열어 두면 3초 폴링으로 서로 반영됩니다.
      (다른 기기·다른 브라우저끼리는 저장소가 분리되어 실시간 동기화되지 않습니다 — 2차 Supabase 연결 시 지원)</div>
    <div class="foot">데이터 초기화: 담당자 화면 좌측 하단 “데모 데이터 초기화” · 로컬 SQLite 버전: ./serve.sh → http://127.0.0.1:5060</div>
  </div>
</body>
</html>
"""


def build_team_html(out: Path) -> None:
    src = (PUBLIC / "team.html").read_text(encoding="utf-8")
    html = src
    html = html.replace('href="/static/css/team.css"', 'href="../../static/css/team.css"')
    html = html.replace(
        '  <script src="/static/js/backend.js"></script>',
        '  <script>window.ONECLIP_CONFIG = { mode: \'static\', base: \'../../\' };</script>\n'
        '  <script src="../../static/js/seed-data.js"></script>\n'
        '  <script src="../../static/js/backend.js"></script>',
    )
    html = html.replace('  <script src="/static/js/team.js"></script>', '  <script src="../../static/js/team.js"></script>')
    target = out / "team" / "chungbaji" / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")


def build_admin_html(out: Path) -> None:
    src = (PUBLIC / "admin.html").read_text(encoding="utf-8")
    html = src
    html = html.replace('href="/static/css/admin.css"', 'href="../static/css/admin.css"')
    html = html.replace('href="/team/chungbaji"', 'href="../team/chungbaji/"')
    html = html.replace(
        '  <script src="/static/js/backend.js"></script>',
        '  <script>window.ONECLIP_CONFIG = { mode: \'static\', base: \'../\' };</script>\n'
        '  <script src="../static/js/seed-data.js"></script>\n'
        '  <script src="../static/js/backend.js"></script>',
    )
    html = html.replace('  <script src="/static/js/admin.js"></script>', '  <script src="../static/js/admin.js"></script>')
    target = out / "admin" / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")


def build(out: Path) -> dict:
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    seed_data = dump_seed()
    copy_static(out)
    write_seed(out, seed_data)
    (out / "index.html").write_text(LANDING, encoding="utf-8")
    build_team_html(out)
    build_admin_html(out)
    (out / ".nojekyll").write_text("", encoding="utf-8")

    # 빌드 후 절대 경로(/static, /team, /admin)가 남아 있지 않은지 확인
    leftovers = []
    for f in out.rglob("*.html"):
        text = f.read_text(encoding="utf-8")
        for needle in ('="/static/', '="/team/', '="/admin'):
            if needle in text:
                leftovers.append(f"{f.relative_to(out)}: {needle}")
    files = sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())
    return {
        "out": str(out),
        "files": len(files),
        "seed": {
            "teams": len(seed_data["teams"]),
            "categories": len(seed_data["categories"]),
            "expenses": len(seed_data["expenses"]),
            "activity": len(seed_data["activity"]),
        },
        "leftovers": leftovers,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="OneClip GitHub Pages 정적 빌드")
    ap.add_argument("--out", default="dist-pages", help="출력 폴더 (기본: dist-pages)")
    args = ap.parse_args()
    out = (ROOT / args.out).resolve()
    info = build(out)
    print(f"[build_pages] output: {info['out']} ({info['files']} files)")
    print(f"[build_pages] seed: {info['seed']}")
    if info["leftovers"]:
        print("[build_pages] WARNING absolute paths in built HTML:", info["leftovers"])
        sys.exit(1)
    print("[build_pages] OK — 절대 경로 없는 정적 빌드 완료")


if __name__ == "__main__":
    main()
