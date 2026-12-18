"""OneClip prototype — SQLite helpers, schema and rules.

이 파일은 로컬 실증용(SQLite)이며, 스키마·규칙은 Supabase(Postgres) 이식 시
그대로 테이블/컬럼으로 옮길 수 있게 평면 구조로 두었습니다.
"""
from __future__ import annotations

import datetime as _dt
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "oneclip.db"

PROGRAM_NAME = "부산청년학교"
DEADLINE = "2027-01-10"  # 2026-12-18 기준 D-23

STATUS_LABELS = {
    "done": "검토 완료",
    "reviewing": "검토 대기",
    "revision": "보완 요청",
    "unsubmitted": "미제출",
}
EXPENSE_STATUS_LABELS = {
    "confirmed": "확정",
    "reviewing": "검토중",
    "revision": "보완요청",
}


def now_iso() -> str:
    return _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_str() -> str:
    return _dt.date.today().strftime("%Y-%m-%d")


def dday() -> int:
    deadline = _dt.date.fromisoformat(DEADLINE)
    return (deadline - _dt.date.today()).days


def connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS program (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  deadline TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS teams (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  program_id INTEGER NOT NULL,
  slug TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  leader TEXT,
  is_virtual INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'unsubmitted',
  total_budget INTEGER NOT NULL DEFAULT 0,
  token TEXT,
  last_activity TEXT,
  submitted_at TEXT,
  needs_resubmit INTEGER NOT NULL DEFAULT 0,
  -- 가상 팀 집계값 (실제 팀은 expenses에서 계산)
  v_spent INTEGER NOT NULL DEFAULT 0,
  v_confirmed INTEGER NOT NULL DEFAULT 0,
  v_reviewing INTEGER NOT NULL DEFAULT 0,
  v_evidence_rate REAL NOT NULL DEFAULT 0,
  v_over_budget INTEGER NOT NULL DEFAULT 0,
  v_missing_evidence INTEGER NOT NULL DEFAULT 0,
  v_long_inactive INTEGER NOT NULL DEFAULT 0,
  v_deadline_imminent INTEGER NOT NULL DEFAULT 0,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS categories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  budget INTEGER NOT NULL DEFAULT 0,
  sort INTEGER NOT NULL DEFAULT 0,
  guideline TEXT
);
CREATE TABLE IF NOT EXISTS expenses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL DEFAULT 0,
  category_id INTEGER REFERENCES categories(id),
  merchant TEXT NOT NULL,
  date TEXT NOT NULL,
  payment_method TEXT NOT NULL DEFAULT '카드',
  list_total INTEGER NOT NULL DEFAULT 0,
  discount INTEGER NOT NULL DEFAULT 0,
  amount_total INTEGER NOT NULL DEFAULT 0,
  amount_reflected INTEGER NOT NULL DEFAULT 0,
  supply INTEGER,
  vat INTEGER,
  status TEXT NOT NULL DEFAULT 'reviewing',
  memo TEXT,
  items_json TEXT NOT NULL DEFAULT '[]',
  docs_json TEXT NOT NULL DEFAULT '[]',
  checklist_json TEXT NOT NULL DEFAULT '[]',
  revision_json TEXT,
  participant_updated_at TEXT,
  created_at TEXT,
  updated_at TEXT,
  source TEXT DEFAULT 'seed'
);
CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id INTEGER NOT NULL,
  expense_id INTEGER,
  ts TEXT NOT NULL,
  actor TEXT NOT NULL,
  message TEXT NOT NULL
);
"""


# ---------------------------------------------------------------- 규칙(체크리스트)

CATEGORY_GUIDE = {
    "다과비": "행사·모임 참석자에게 제공한 다과·음료 구입비. 참석 인원 확인이 필요합니다.",
    "재료비": "프로그램 운영에 직접 사용한 재료·소모품 구입비.",
    "인쇄제작비": "홍보물·배너·인쇄물 제작비. 10만원 이상은 견적서(비교견적)가 필요합니다.",
    "강사비": "강사에게 지급한 강의료. 청구서와 이체확인증, 참석자 확인이 필요합니다.",
    "행사운영비": "행사 진행에 필요한 물품 임차·운영비.",
}

# 각 항목: key, label, types(충족 문서유형), rule(always | gte_100000 | transfer)
REQUIREMENT_RULES = {
    "다과비": [
        {"key": "receipt", "label": "카드영수증", "types": ["card_receipt", "tax_invoice"], "rule": "always",
         "why": "결제 사실과 금액을 확인하는 기본 증빙입니다."},
        {"key": "item_photo", "label": "구입물품 사진", "types": ["item_photo"], "rule": "always",
         "why": "물품이 실제로 구입되어 사용되었는지 확인합니다."},
        {"key": "attendance", "label": "참석자 출석부", "types": ["attendance"], "rule": "always",
         "why": "다과비는 참석 인원과 지출의 관련성을 확인해야 합니다."},
    ],
    "재료비": [
        {"key": "receipt", "label": "영수증·세금계산서", "types": ["card_receipt", "tax_invoice"], "rule": "always",
         "why": "결제 사실과 금액을 확인하는 기본 증빙입니다."},
        {"key": "item_photo", "label": "구입물품 사진", "types": ["item_photo"], "rule": "always",
         "why": "재료가 실제로 구입되었는지 확인합니다."},
        {"key": "statement", "label": "거래명세서", "types": ["statement", "delivery_note"], "rule": "always",
         "why": "품목과 수량이 영수증 내용과 일치하는지 확인합니다."},
    ],
    "인쇄제작비": [
        {"key": "receipt", "label": "세금계산서·영수증", "types": ["tax_invoice", "card_receipt"], "rule": "always",
         "why": "거래 사실과 공급가액을 확인하는 기본 증빙입니다."},
        {"key": "quote", "label": "견적서·비교견적서", "types": ["quote", "compare_quote"], "rule": "gte_100000",
         "why": "10만원 이상 제작비는 적정 가격 비교를 확인합니다."},
        {"key": "transfer", "label": "이체확인증", "types": ["transfer"], "rule": "transfer",
         "why": "계좌이체로 지급한 경우 실제 입금 사실을 확인합니다."},
        {"key": "result_photo", "label": "결과물 사진", "types": ["item_photo", "result_photo", "design_sheet"], "rule": "always",
         "why": "제작된 결과물이 실제로 납품되었는지 확인합니다."},
    ],
    "강사비": [
        {"key": "invoice", "label": "강사료 청구서", "types": ["invoice", "tax_invoice"], "rule": "always",
         "why": "강의 제공과 지급 요청 사실을 확인합니다."},
        {"key": "transfer", "label": "이체확인증", "types": ["transfer"], "rule": "always",
         "why": "강사에게 실제로 지급되었는지 확인합니다."},
        {"key": "attendance", "label": "참석자 출석부", "types": ["attendance"], "rule": "always",
         "why": "강의가 실제로 진행되었는지 확인합니다."},
    ],
    "행사운영비": [
        {"key": "receipt", "label": "카드영수증·세금계산서", "types": ["card_receipt", "tax_invoice"], "rule": "always",
         "why": "결제 사실과 금액을 확인하는 기본 증빙입니다."},
        {"key": "event_photo", "label": "행사 사진", "types": ["event_photo", "item_photo"], "rule": "always",
         "why": "행사 운영에 사용되었는지 확인합니다."},
    ],
}

DOC_TYPE_LABELS = {
    "card_receipt": "카드영수증",
    "tax_invoice": "세금계산서",
    "quote": "견적서",
    "compare_quote": "비교견적서",
    "transfer": "이체확인증",
    "statement": "거래명세서",
    "delivery_note": "납품서",
    "biz_license": "사업자등록증",
    "item_photo": "구입물품 사진",
    "result_photo": "결과물 사진",
    "design_sheet": "디자인 시안",
    "invoice": "강사료 청구서",
    "attendance": "참석자 출석부",
    "event_photo": "행사 사진",
}

GENERIC_PREVIEW = {
    "card_receipt": "previews/generic_receipt.svg",
    "tax_invoice": "previews/generic_taxinvoice.svg",
    "quote": "previews/generic_quote.svg",
    "compare_quote": "previews/generic_quote.svg",
    "transfer": "previews/generic_transfer.svg",
    "statement": "previews/generic_statement.svg",
    "delivery_note": "previews/generic_statement.svg",
    "biz_license": "previews/generic_doc.svg",
    "item_photo": "previews/generic_photo.svg",
    "result_photo": "previews/generic_photo.svg",
    "design_sheet": "previews/generic_photo.svg",
    "invoice": "previews/generic_quote.svg",
    "attendance": "previews/generic_attendance.svg",
    "event_photo": "previews/generic_photo.svg",
}


def build_checklist(category_name: str, payment_method: str, amount_reflected: int, docs: list[dict]):
    """비목·결제수단·금액 기준으로 필요한 증빙 목록과 충족 여부를 계산한다."""
    rules = REQUIREMENT_RULES.get(category_name, [])
    out = []
    for r in rules:
        label = r["label"]
        if r["key"] == "receipt" and category_name == "다과비" and payment_method != "카드":
            label = "세금계산서·영수증"
        required = True
        if r["rule"] == "gte_100000":
            required = amount_reflected >= 100000
        elif r["rule"] == "transfer":
            required = payment_method == "계좌이체"
        matched = [d for d in docs if d.get("type") in r["types"]]
        if not required:
            status = "na"
        elif matched:
            status = "done"
        else:
            status = "missing"
        out.append({
            "key": r["key"],
            "label": label,
            "required": required,
            "status": status,
            "why": r["why"],
            "doc_label": matched[0]["label"] if matched else None,
            "doc_id": matched[0]["id"] if matched else None,
            "doc_count": len(matched),
        })
    return out


# ---------------------------------------------------------------- 직렬화/집계

def _loads(v, default):
    if v is None or v == "":
        return default
    try:
        return json.loads(v)
    except Exception:
        return default


def expense_to_dict(row: sqlite3.Row, category_names: dict[int, str] | None = None) -> dict:
    d = dict(row)
    d["items"] = _loads(d.pop("items_json", "[]"), [])
    d["docs"] = _loads(d.pop("docs_json", "[]"), [])
    d["checklist"] = _loads(d.pop("checklist_json", "[]"), [])
    d["revision"] = _loads(d.pop("revision_json", None), None)
    if category_names and d.get("category_id") in category_names:
        d["category_name"] = category_names[d["category_id"]]
    d["status_label"] = EXPENSE_STATUS_LABELS.get(d["status"], d["status"])
    d["missing_count"] = sum(1 for c in d["checklist"] if c["status"] == "missing")
    return d


def refresh_expense_checklist(conn: sqlite3.Connection, expense_id: int) -> None:
    row = conn.execute("SELECT * FROM expenses WHERE id=?", (expense_id,)).fetchone()
    if not row:
        return
    cat = conn.execute("SELECT name FROM categories WHERE id=?", (row["category_id"],)).fetchone()
    cat_name = cat["name"] if cat else ""
    docs = _loads(row["docs_json"], [])
    checklist = build_checklist(cat_name, row["payment_method"], row["amount_reflected"], docs)
    conn.execute("UPDATE expenses SET checklist_json=?, updated_at=? WHERE id=?",
                 (json.dumps(checklist, ensure_ascii=False), now_iso(), expense_id))


def team_summary(conn: sqlite3.Connection, team_row: sqlite3.Row) -> dict:
    """실제 팀(청바지팀)의 예산·잔액·증빙 상태를 expenses에서 계산한다."""
    team = dict(team_row)
    cats = [dict(c) for c in conn.execute(
        "SELECT * FROM categories WHERE team_id=? ORDER BY sort", (team["id"],)).fetchall()]
    cat_names = {c["id"]: c["name"] for c in cats}
    exp_rows = conn.execute(
        "SELECT * FROM expenses WHERE team_id=? ORDER BY date, id", (team["id"],)).fetchall()
    expenses = [expense_to_dict(r, cat_names) for r in exp_rows]

    by_cat = {c["id"]: {"budget": c["budget"], "spent": 0, "confirmed": 0, "reviewing": 0, "revision": 0}
              for c in cats}
    spent = confirmed = reviewing = revision = 0
    total_required = done_required = 0
    for e in expenses:
        amount = e["amount_reflected"]
        spent += amount
        if e["status"] == "confirmed":
            confirmed += amount
        elif e["status"] == "revision":
            revision += amount
        else:
            reviewing += amount
        c = by_cat.get(e["category_id"])
        if c:
            c["spent"] += amount
            c[e["status"]] = c.get(e["status"], 0) + amount
        for chk in e["checklist"]:
            if chk["required"]:
                total_required += 1
                if chk["status"] == "done":
                    done_required += 1
    for c in cats:
        b = by_cat[c["id"]]
        c["spent"] = b["spent"]
        c["confirmed"] = b["confirmed"]
        c["reviewing"] = b["reviewing"]
        c["revision"] = b["revision"]
        c["remaining"] = c["budget"] - b["spent"]
        c["rate"] = round(b["spent"] / c["budget"] * 100, 1) if c["budget"] else 0
        c["guideline"] = c.get("guideline") or CATEGORY_GUIDE.get(c["name"], "")
        c["required_docs"] = [r["label"] for r in REQUIREMENT_RULES.get(c["name"], [])]

    total_budget = sum(c["budget"] for c in cats)
    remaining = total_budget - spent
    evidence_rate = round(done_required / total_required * 100, 1) if total_required else 100.0
    attention = []
    for e in expenses:
        for chk in e["checklist"]:
            if chk["status"] == "missing":
                attention.append({"type": "missing_doc", "expense_id": e["id"], "seq": e["seq"],
                                  "merchant": e["merchant"], "category_name": e["category_name"],
                                  "label": chk["label"], "key": chk["key"],
                                  "message": f"{chk['label']}가 아직 없습니다."})
        if e["status"] == "revision" and e["revision"]:
            attention.append({"type": "revision", "expense_id": e["id"], "seq": e["seq"],
                              "merchant": e["merchant"], "category_name": e["category_name"],
                              "label": "보완 요청", "message": e["revision"].get("message", ""),
                              "items": e["revision"].get("items", [])})

    return {
        "team": {
            "id": team["id"], "slug": team["slug"], "name": team["name"], "leader": team["leader"],
            "status": team["status"], "status_label": STATUS_LABELS.get(team["status"], team["status"]),
            "token": team["token"], "submitted_at": team["submitted_at"],
            "needs_resubmit": bool(team["needs_resubmit"]), "last_activity": team["last_activity"],
            "is_virtual": bool(team["is_virtual"]),
        },
        "program": {"name": PROGRAM_NAME, "deadline": DEADLINE, "dday": dday()},
        "budget": {
            "total": total_budget, "spent": spent, "remaining": remaining,
            "confirmed": confirmed, "reviewing": reviewing, "revision": revision,
            "rate": round(spent / total_budget * 100, 1) if total_budget else 0,
            "over_budget": spent > total_budget,
        },
        "evidence": {"rate": evidence_rate, "done": done_required, "required": total_required},
        "categories": cats,
        "expenses": expenses,
        "attention": attention,
        "attention_count": len(attention),
    }


def log_activity(conn: sqlite3.Connection, team_id: int, expense_id, actor: str, message: str) -> None:
    conn.execute("INSERT INTO activity(team_id, expense_id, ts, actor, message) VALUES (?,?,?,?,?)",
                 (team_id, expense_id, now_iso(), actor, message))
