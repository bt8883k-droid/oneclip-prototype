"""OneClip prototype — 로컬 전용 웹 서버 (Python 표준 라이브러리 + SQLite).

실행:  ./serve.sh   (기본 http://127.0.0.1:5060)
화면:  /team/chungbaji  (참여자 모바일 웹앱)   /admin  (담당자 PC 관리자 웹)
"""
from __future__ import annotations

import datetime as _dt
import json
import mimetypes
import os
import re
import sqlite3
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import db
import seed
from db import (DB_PATH, EXPENSE_STATUS_LABELS, REQUIREMENT_RULES, STATUS_LABELS, build_checklist,
                connect, dday, log_activity, now_iso, refresh_expense_checklist, team_summary)

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
HOST = "127.0.0.1"
PORT = int(os.environ.get("PORT", "5060"))

DT_FMT = "%Y-%m-%d %H:%M:%S"


def parse_dt(s):
    try:
        return _dt.datetime.strptime(s[:19], DT_FMT)
    except Exception:
        return None


def ensure_db():
    if not DB_PATH.exists():
        seed.seed()


# ---------------------------------------------------------------- 관리자 대시보드 집계

def team_overview(conn, prog: dict) -> list[dict]:
    """60개 팀 목록(실제 팀은 expenses 집계, 가상 팀은 저장된 집계값)."""
    teams = conn.execute("SELECT * FROM teams ORDER BY id").fetchall()
    now = _dt.datetime.now()
    out = []
    for t in teams:
        t = dict(t)
        if not t["is_virtual"]:
            summ = team_summary(conn, t)
            b = summ["budget"]
            budget, spent = b["total"], b["spent"]
            confirmed, reviewing = b["confirmed"], b["reviewing"] + b["revision"]
            evidence = summ["evidence"]["rate"]
            status = t["status"]
            last = parse_dt(t["last_activity"] or "")
            long_inactive = bool(last and (now - last).days >= 14 and status in ("reviewing", "revision"))
            flags = {
                "over_budget": spent > budget,
                "missing_evidence": status != "unsubmitted" and evidence < 100.0,
                "long_inactive": long_inactive,
                "deadline_imminent": status == "unsubmitted" and prog["dday"] <= 30,
            }
            missing_items = summ["attention_count"]
        else:
            budget, spent = t["total_budget"], t["v_spent"]
            confirmed, reviewing = t["v_confirmed"], t["v_reviewing"]
            evidence = t["v_evidence_rate"]
            status = t["status"]
            flags = {
                "over_budget": bool(t["v_over_budget"]),
                "missing_evidence": bool(t["v_missing_evidence"]),
                "long_inactive": bool(t["v_long_inactive"]),
                "deadline_imminent": bool(t["v_deadline_imminent"]),
            }
            missing_items = 0
        rate = round(spent / budget * 100, 1) if budget else 0
        last = parse_dt(t["last_activity"] or "")
        out.append({
            "id": t["id"], "slug": t["slug"], "name": t["name"], "leader": t["leader"],
            "is_virtual": bool(t["is_virtual"]), "status": status,
            "status_label": STATUS_LABELS.get(status, status),
            "budget": budget, "spent": spent, "remaining": budget - spent,
            "confirmed": confirmed, "reviewing": reviewing,
            "rate": rate, "evidence_rate": evidence,
            "flags": flags,
            "flag_count": sum(1 for v in flags.values() if v),
            "attention_count": missing_items,
            "last_activity": t["last_activity"],
            "days_inactive": (now - last).days if last else None,
            "submitted_at": t["submitted_at"], "token": t["token"],
            "needs_resubmit": bool(t["needs_resubmit"]),
        })
    return out


def dashboard_payload(conn) -> dict:
    prog = {"name": db.PROGRAM_NAME, "deadline": db.DEADLINE, "dday": dday()}
    teams = team_overview(conn, prog)
    counts = {"total": len(teams), "done": 0, "reviewing": 0, "revision": 0, "unsubmitted": 0}
    for t in teams:
        counts[t["status"]] = counts.get(t["status"], 0) + 1
    total_budget = sum(t["budget"] for t in teams)
    total_spent = sum(t["spent"] for t in teams)
    total_confirmed = sum(t["confirmed"] for t in teams)
    total_reviewing = sum(t["reviewing"] for t in teams)
    evidence_base = [t for t in teams if t["status"] != "unsubmitted"]
    evidence_rate = round(
        sum(t["evidence_rate"] * t["budget"] for t in evidence_base) / sum(t["budget"] for t in evidence_base), 1
    ) if evidence_base else 0
    filters = {
        "over_budget": sum(1 for t in teams if t["flags"]["over_budget"]),
        "missing_evidence": sum(1 for t in teams if t["flags"]["missing_evidence"]),
        "long_inactive": sum(1 for t in teams if t["flags"]["long_inactive"]),
        "deadline_imminent": sum(1 for t in teams if t["flags"]["deadline_imminent"]),
    }
    need_attention = sum(1 for t in teams if t["flag_count"] > 0)
    return {
        "program": prog,
        "counts": counts,
        "aggregate": {
            "total_budget": total_budget,
            "total_spent": total_spent,
            "expected_remaining": total_budget - total_spent,
            "confirmed": total_confirmed,
            "reviewing": total_reviewing,
            "execution_rate": round(total_spent / total_budget * 100, 1) if total_budget else 0,
            "evidence_rate": evidence_rate,
        },
        "filters": filters,
        "need_attention": need_attention,
        "teams": teams,
        "updated_at": now_iso(),
    }


# ---------------------------------------------------------------- API 동작

def get_team_by_slug(conn, slug):
    return conn.execute("SELECT * FROM teams WHERE slug=?", (slug,)).fetchone()


def api_team_detail(conn, slug):
    t = get_team_by_slug(conn, slug)
    if not t:
        return None, (404, {"error": "team_not_found"})
    if t["is_virtual"]:
        prog = {"name": db.PROGRAM_NAME, "deadline": db.DEADLINE, "dday": dday()}
        ov = [x for x in team_overview(conn, prog) if x["slug"] == slug][0]
        return {
            "virtual": True, "program": prog,
            "team": {"id": t["id"], "slug": t["slug"], "name": t["name"], "leader": t["leader"],
                     "status": t["status"], "status_label": STATUS_LABELS.get(t["status"], t["status"]),
                     "is_virtual": True, "submitted_at": t["submitted_at"], "last_activity": t["last_activity"]},
            "budget": {"total": ov["budget"], "spent": ov["spent"], "remaining": ov["remaining"],
                       "confirmed": ov["confirmed"], "reviewing": ov["reviewing"],
                       "rate": ov["rate"], "over_budget": ov["flags"]["over_budget"]},
            "evidence": {"rate": ov["evidence_rate"]},
            "categories": [], "expenses": [], "attention": [], "attention_count": ov["attention_count"],
            "overview": ov, "activity": [],
        }, None
    summ = team_summary(conn, t)
    activity = [dict(r) for r in conn.execute(
        "SELECT * FROM activity WHERE team_id=? ORDER BY id DESC LIMIT 30", (t["id"],)).fetchall()]
    summ["activity"] = activity
    summ["virtual"] = False
    return summ, None


def api_team_summary(conn, slug):
    t = get_team_by_slug(conn, slug)
    if not t:
        return None, (404, {"error": "team_not_found"})
    summ = team_summary(conn, t)
    return {
        "budget": summ["budget"],
        "evidence": summ["evidence"],
        "attention": summ["attention"],
        "attention_count": summ["attention_count"],
        "team": summ["team"],
        "categories": [{"id": c["id"], "name": c["name"], "budget": c["budget"], "spent": c["spent"],
                        "remaining": c["remaining"], "rate": c["rate"], "confirmed": c["confirmed"],
                        "reviewing": c["reviewing"], "revision": c["revision"]} for c in summ["categories"]],
        "expenses": [{"id": e["id"], "seq": e["seq"], "status": e["status"], "status_label": e["status_label"],
                      "missing_count": e["missing_count"], "participant_updated_at": e["participant_updated_at"],
                      "revision": e["revision"], "updated_at": e["updated_at"]} for e in summ["expenses"]],
        "updated_at": now_iso(),
    }, None


def _recalc_team_status(conn, team_id):
    rows = conn.execute("SELECT status FROM expenses WHERE team_id=?", (team_id,)).fetchall()
    statuses = [r["status"] for r in rows]
    if "revision" in statuses:
        st = "revision"
    elif "reviewing" in statuses:
        st = "reviewing"
    elif statuses:
        st = "done"
    else:
        st = "unsubmitted"
    conn.execute("UPDATE teams SET status=?, last_activity=? WHERE id=?", (st, now_iso(), team_id))
    return st


def api_create_expense(conn, slug, body):
    t = get_team_by_slug(conn, slug)
    if not t or t["is_virtual"]:
        return None, (404, {"error": "team_not_found"})
    cat = conn.execute("SELECT * FROM categories WHERE id=? AND team_id=?",
                       (body.get("category_id"), t["id"])).fetchone()
    if not cat:
        return None, (400, {"error": "category_required", "message": "비목을 선택해 주세요."})
    seq = (conn.execute("SELECT MAX(seq) m FROM expenses WHERE team_id=?", (t["id"],)).fetchone()["m"] or 0) + 1
    items = body.get("items") or []
    docs = []
    for d in body.get("docs") or []:
        dtype = d.get("type")
        if not dtype:
            continue
        docs.append({
            "id": "d_" + os.urandom(3).hex(),
            "type": dtype,
            "label": d.get("label") or db.DOC_TYPE_LABELS.get(dtype, dtype),
            "filename": d.get("filename") or "업로드_파일",
            "amount": d.get("amount"),
            "preview": d.get("preview") or db.GENERIC_PREVIEW.get(dtype, "previews/generic_doc.svg"),
            "source": "upload", "added_at": now_iso(),
        })
    amount_total = int(body.get("amount_total") or 0)
    amount_reflected = int(body.get("amount_reflected") if body.get("amount_reflected") not in (None, "") else amount_total)
    payment_method = body.get("payment_method") or "카드"
    checklist = build_checklist(cat["name"], payment_method, amount_reflected, docs)
    ts = now_iso()
    cur = conn.execute(
        """INSERT INTO expenses(team_id, seq, category_id, merchant, date, payment_method, list_total, discount,
             amount_total, amount_reflected, supply, vat, status, memo, items_json, docs_json, checklist_json,
             created_at, updated_at, source)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (t["id"], seq, cat["id"], body.get("merchant") or "(가맹점 미입력)", body.get("date") or db.today_str(),
         payment_method, int(body.get("list_total") or amount_total + int(body.get("discount") or 0)),
         int(body.get("discount") or 0), amount_total, amount_reflected,
         body.get("supply"), body.get("vat"), "reviewing", body.get("memo") or "",
         json.dumps(items, ensure_ascii=False), json.dumps(docs, ensure_ascii=False),
         json.dumps(checklist, ensure_ascii=False), ts, ts, "prototype"))
    eid = cur.lastrowid
    needs = 1 if t["submitted_at"] else 0
    conn.execute("UPDATE teams SET last_activity=?, needs_resubmit=?, status=? WHERE id=?",
                 (ts, needs, "reviewing" if t["status"] == "done" else t["status"], t["id"]))
    log_activity(conn, t["id"], eid, "참여자", f"{cat['name']} 지출을 등록했습니다 ({body.get('merchant')} {amount_reflected:,}원)")
    conn.commit()
    summ = team_summary(conn, get_team_by_slug(conn, slug))
    return {"ok": True, "expense_id": eid, "summary": summ}, None


def api_update_expense(conn, eid, body):
    row = conn.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
    if not row:
        return None, (404, {"error": "expense_not_found"})
    fields = {}
    for k in ("merchant", "date", "payment_method", "memo"):
        if k in body:
            fields[k] = body[k]
    for k in ("list_total", "discount", "amount_total", "amount_reflected"):
        if k in body and body[k] is not None:
            fields[k] = int(body[k])
    if "items" in body:
        fields["items_json"] = json.dumps(body["items"], ensure_ascii=False)
    if "category_id" in body and body["category_id"]:
        fields["category_id"] = int(body["category_id"])
    if fields:
        fields["updated_at"] = now_iso()
        sets = ", ".join(f"{k}=?" for k in fields)
        conn.execute(f"UPDATE expenses SET {sets} WHERE id=?", (*fields.values(), eid))
    refresh_expense_checklist(conn, eid)
    conn.commit()
    row = conn.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
    conn.execute("UPDATE teams SET last_activity=? WHERE id=?", (now_iso(), row["team_id"]))
    conn.commit()
    return {"ok": True, "expense": db.expense_to_dict(row)}, None


def api_add_doc(conn, eid, body):
    row = conn.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
    if not row:
        return None, (404, {"error": "expense_not_found"})
    docs = db._loads(row["docs_json"], [])
    dtype = body.get("type")
    if not dtype:
        return None, (400, {"error": "type_required"})
    docs.append({
        "id": "d_" + os.urandom(3).hex(),
        "type": dtype,
        "label": body.get("label") or db.DOC_TYPE_LABELS.get(dtype, dtype),
        "filename": body.get("filename") or "업로드_파일",
        "amount": body.get("amount"),
        "preview": body.get("preview") or db.GENERIC_PREVIEW.get(dtype, "previews/generic_doc.svg"),
        "source": "upload", "added_at": now_iso(),
    })
    ts = now_iso()
    # 보완 요청된 항목이 모두 채워졌으면 검토중으로 되돌리고, 담당자에게 '참여자 수정됨' 표시
    new_status = "reviewing" if row["status"] == "revision" else row["status"]
    conn.execute("UPDATE expenses SET docs_json=?, status=?, participant_updated_at=?, updated_at=? WHERE id=?",
                 (json.dumps(docs, ensure_ascii=False), new_status, ts, ts, eid))
    refresh_expense_checklist(conn, eid)
    row2 = conn.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
    checklist = db._loads(row2["checklist_json"], [])
    if row["status"] == "revision":
        rev = db._loads(row["revision_json"], None) or {}
        req_keys = [i["key"] for i in rev.get("items", [])]
        if req_keys:
            done_keys = {c["key"] for c in checklist if c["status"] == "done"}
            if all(k in done_keys for k in req_keys):
                conn.execute("UPDATE expenses SET status='reviewing', revision_json=NULL WHERE id=?", (eid,))
    log_activity(conn, row["team_id"], eid, "참여자",
                 f"{body.get('label') or db.DOC_TYPE_LABELS.get(dtype, dtype)} 자료를 추가했습니다 ({row['merchant']})")
    _recalc_team_status(conn, row["team_id"])
    conn.execute("UPDATE teams SET needs_resubmit=? WHERE id=?",
                 (1 if conn.execute("SELECT submitted_at FROM teams WHERE id=?", (row["team_id"],)).fetchone()["submitted_at"] else 0,
                  row["team_id"]))
    conn.commit()
    row3 = conn.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
    return {"ok": True, "expense": db.expense_to_dict(row3)}, None


def api_request_revision(conn, eid, body):
    row = conn.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
    if not row:
        return None, (404, {"error": "expense_not_found"})
    items = body.get("items") or []
    message = (body.get("message") or "").strip()
    if not message and not items:
        return None, (400, {"error": "message_or_items_required"})
    rev = {"items": items, "message": message, "requested_at": now_iso(), "by": "담당자"}
    conn.execute("""UPDATE expenses SET status='revision', revision_json=?, participant_updated_at=NULL,
                    updated_at=? WHERE id=?""", (json.dumps(rev, ensure_ascii=False), now_iso(), eid))
    log_activity(conn, row["team_id"], eid, "담당자", f"보완 요청: {message or ', '.join(i['label'] for i in items)}")
    _recalc_team_status(conn, row["team_id"])
    conn.commit()
    row2 = conn.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
    return {"ok": True, "expense": db.expense_to_dict(row2)}, None


def api_confirm_expense(conn, eid, body=None):
    row = conn.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
    if not row:
        return None, (404, {"error": "expense_not_found"})
    conn.execute("""UPDATE expenses SET status='confirmed', revision_json=NULL, participant_updated_at=NULL,
                    updated_at=? WHERE id=?""", (now_iso(), eid))
    log_activity(conn, row["team_id"], eid, "담당자", f"검토 완료: {row['merchant']} ({row['amount_reflected']:,}원)")
    st = _recalc_team_status(conn, row["team_id"])
    conn.execute("UPDATE teams SET needs_resubmit=0 WHERE id=?", (row["team_id"],))
    conn.commit()
    row2 = conn.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
    return {"ok": True, "expense": db.expense_to_dict(row2), "team_status": st}, None


def api_submit(conn, slug):
    t = get_team_by_slug(conn, slug)
    if not t or t["is_virtual"]:
        return None, (404, {"error": "team_not_found"})
    ts = now_iso()
    st = _recalc_team_status(conn, t["id"])
    conn.execute("UPDATE teams SET submitted_at=?, needs_resubmit=0, status=?, last_activity=? WHERE id=?",
                 (ts, st if st != "unsubmitted" else "reviewing", ts, t["id"]))
    log_activity(conn, t["id"], None, "참여자", "자료를 최종 제출했습니다")
    conn.commit()
    return {"ok": True, "submitted_at": ts}, None


# ---------------------------------------------------------------- HTTP 핸들러

class Handler(BaseHTTPRequestHandler):
    server_version = "OneClipPrototype/0.2"

    def log_message(self, fmt, *args):
        sys.stderr.write("[oneclip] %s - %s\n" % (self.address_string(), fmt % args))

    # -- helpers
    def send_json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_file(self, path: Path):
        if not path.exists() or not path.is_file():
            self.send_error(404)
            return
        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "image/svg+xml", "application/json"):
            ctype += "; charset=utf-8"
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def read_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    # -- routing
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        if len(path) > 1:
            path = path.rstrip("/") or "/"
        if path.startswith("/api/"):
            return self.handle_api_get(path)
        if path == "/" or path == "/index.html":
            return self.send_file(PUBLIC / "index.html")
        if path.startswith("/team/") and path.count("/") == 2:
            return self.send_file(PUBLIC / "team.html")
        if path == "/admin" or path.startswith("/admin/"):
            return self.send_file(PUBLIC / "admin.html")
        if path.startswith("/static/"):
            rel = path[len("/static/"):]
            target = (PUBLIC / rel).resolve()
            if PUBLIC.resolve() in target.parents and target.is_file():
                return self.send_file(target)
            return self.send_error(404)
        return self.send_error(404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        if len(path) > 1:
            path = path.rstrip("/") or "/"
        body = self.read_body()
        conn = connect()
        try:
            if path == "/api/admin/reset":
                conn.close()
                seed.seed()
                return self.send_json({"ok": True})
            m = re.fullmatch(r"/api/team/([^/]+)/expenses", path)
            if m:
                res, err = api_create_expense(conn, m.group(1), body)
                return self.send_json(err[1], err[0]) if err else self.send_json(res)
            m = re.fullmatch(r"/api/team/([^/]+)/submit", path)
            if m:
                res, err = api_submit(conn, m.group(1))
                return self.send_json(err[1], err[0]) if err else self.send_json(res)
            m = re.fullmatch(r"/api/expenses/(\d+)/docs", path)
            if m:
                res, err = api_add_doc(conn, int(m.group(1)), body)
                return self.send_json(err[1], err[0]) if err else self.send_json(res)
            m = re.fullmatch(r"/api/expenses/(\d+)/revision", path)
            if m:
                res, err = api_request_revision(conn, int(m.group(1)), body)
                return self.send_json(err[1], err[0]) if err else self.send_json(res)
            m = re.fullmatch(r"/api/expenses/(\d+)/confirm", path)
            if m:
                res, err = api_confirm_expense(conn, int(m.group(1)), body)
                return self.send_json(err[1], err[0]) if err else self.send_json(res)
            return self.send_json({"error": "not_found"}, 404)
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def do_PATCH(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        if len(path) > 1:
            path = path.rstrip("/") or "/"
        body = self.read_body()
        conn = connect()
        try:
            m = re.fullmatch(r"/api/expenses/(\d+)", path)
            if m:
                res, err = api_update_expense(conn, int(m.group(1)), body)
                return self.send_json(err[1], err[0]) if err else self.send_json(res)
            return self.send_json({"error": "not_found"}, 404)
        finally:
            conn.close()

    def handle_api_get(self, path):
        conn = connect()
        try:
            if path == "/api/meta":
                return self.send_json({"program": {"name": db.PROGRAM_NAME, "deadline": db.DEADLINE, "dday": dday()},
                                       "today": db.today_str(), "updated_at": now_iso()})
            if path == "/api/admin/dashboard":
                return self.send_json(dashboard_payload(conn))
            m = re.fullmatch(r"/api/admin/team/([^/]+)", path)
            if m:
                data, err = api_team_detail(conn, m.group(1))
                return self.send_json(err[1], err[0]) if err else self.send_json(data)
            m = re.fullmatch(r"/api/team/([^/]+)/summary", path)
            if m:
                data, err = api_team_summary(conn, m.group(1))
                return self.send_json(err[1], err[0]) if err else self.send_json(data)
            m = re.fullmatch(r"/api/team/([^/]+)", path)
            if m:
                data, err = api_team_detail(conn, m.group(1))
                return self.send_json(err[1], err[0]) if err else self.send_json(data)
            return self.send_json({"error": "not_found"}, 404)
        finally:
            conn.close()


def main():
    ensure_db()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"OneClip prototype v0.2 — http://{HOST}:{PORT}")
    print(f"  참여자(모바일): http://{HOST}:{PORT}/team/chungbaji")
    print(f"  담당자(PC)    : http://{HOST}:{PORT}/admin")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
