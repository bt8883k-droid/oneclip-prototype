"""OneClip prototype — 초기 데이터(시드). `python3 seed.py` 로 DB를 다시 만든다."""
from __future__ import annotations

import datetime as _dt
import json
import random
import sqlite3
import sys

import db
from db import (CATEGORY_GUIDE, PROGRAM_NAME, DEADLINE, build_checklist, connect,
                log_activity, now_iso, refresh_expense_checklist)

# ---------------------------------------------------------------- TEST 01 품목 16개
TEST01_ITEMS = [
    {"name": "생수 500ml(6입)", "unit": 3480, "qty": 2, "amount": 6960, "discount": 1000, "note": "행사 할인"},
    {"name": "과자 모둠", "unit": 4980, "qty": 2, "amount": 9960, "discount": 1520, "note": "행사 할인"},
    {"name": "컵라면(5입)", "unit": 4480, "qty": 1, "amount": 4480, "discount": 1000, "note": "행사 할인"},
    {"name": "사각김밥", "unit": 1200, "qty": 10, "amount": 12000, "discount": 0, "note": ""},
    {"name": "바나나 1.5kg", "unit": 3980, "qty": 1, "amount": 3980, "discount": 0, "note": ""},
    {"name": "귤(봉)", "unit": 5980, "qty": 1, "amount": 5980, "discount": 0, "note": ""},
    {"name": "요구르트 8입", "unit": 4800, "qty": 1, "amount": 4800, "discount": 1200, "note": "행사 할인"},
    {"name": "종이컵 200개", "unit": 2480, "qty": 1, "amount": 2480, "discount": 0, "note": ""},
    {"name": "접시 100개", "unit": 1980, "qty": 1, "amount": 1980, "discount": 0, "note": ""},
    {"name": "냅킨 400매", "unit": 2180, "qty": 1, "amount": 2180, "discount": 0, "note": ""},
    {"name": "커피믹스 50개입", "unit": 7500, "qty": 1, "amount": 7500, "discount": 0, "note": ""},
    {"name": "초코파이 12입", "unit": 5980, "qty": 2, "amount": 11960, "discount": 5980, "note": "1+1 (1개 무료)"},
    {"name": "감자칩", "unit": 3980, "qty": 2, "amount": 7960, "discount": 3980, "note": "1+1 (1개 무료)"},
    {"name": "쌀과자", "unit": 2980, "qty": 1, "amount": 2980, "discount": 800, "note": "행사 할인"},
    {"name": "사이다 1.5L", "unit": 2480, "qty": 2, "amount": 4960, "discount": 2480, "note": "1+1 (1개 무료)"},
    {"name": "도시락김", "unit": 1980, "qty": 1, "amount": 1980, "discount": 0, "note": ""},
]
for _it in TEST01_ITEMS:
    _it["pay"] = _it["amount"] - _it["discount"]


def doc(type_, label, filename, amount=None, preview=None, source="seed", added_at=None):
    return {
        "id": "d_" + str(random.randint(100000, 999999)),
        "type": type_, "label": label, "filename": filename, "amount": amount,
        "preview": preview or db.GENERIC_PREVIEW.get(type_, "previews/generic_doc.svg"),
        "source": source, "added_at": added_at or now_iso(),
    }


def clean(db_path=None):
    if db_path:
        conn = sqlite3.connect(db_path)
    else:
        conn = connect()
    conn.executescript("""
        DROP TABLE IF EXISTS activity;
        DROP TABLE IF EXISTS expenses;
        DROP TABLE IF EXISTS categories;
        DROP TABLE IF EXISTS teams;
        DROP TABLE IF EXISTS program;
    """)
    conn.executescript(db.SCHEMA)
    return conn


def seed():
    random.seed(20261218)
    conn = clean()
    conn.execute("INSERT INTO program(id, name, deadline) VALUES (1,?,?)", (PROGRAM_NAME, DEADLINE))
    today = _dt.date.today()

    def days_ago(n):
        return (today - _dt.timedelta(days=n)).strftime("%Y-%m-%d %H:%M:%S")

    # ------------------------------------------------------------ 실제 연결 팀: 청바지팀
    submitted_at = days_ago(1)
    cur = conn.execute(
        """INSERT INTO teams(program_id, slug, name, leader, is_virtual, status, total_budget, token,
                              last_activity, submitted_at, needs_resubmit, created_at)
           VALUES (1,'chungbaji','청바지팀','박청바지',0,'reviewing',3000000,'chungbaji',?,?,0,?)""",
        (days_ago(0), submitted_at, days_ago(30)))
    team_id = cur.lastrowid

    categories = [
        ("다과비", 300000, 1, CATEGORY_GUIDE["다과비"]),
        ("재료비", 700000, 2, CATEGORY_GUIDE["재료비"]),
        ("인쇄제작비", 1000000, 3, CATEGORY_GUIDE["인쇄제작비"]),
        ("강사비", 600000, 4, CATEGORY_GUIDE["강사비"]),
        ("행사운영비", 400000, 5, CATEGORY_GUIDE["행사운영비"]),
    ]
    cat_ids = {}
    for name, budget, sort, guide in categories:
        cur = conn.execute(
            "INSERT INTO categories(team_id, name, budget, sort, guideline) VALUES (?,?,?,?,?)",
            (team_id, name, budget, sort, guide))
        cat_ids[name] = cur.lastrowid

    def add_expense(seq, cat, merchant, date, method, list_total, discount, total, reflected,
                    status, items, docs, memo="", supply=None, vat=None, source="seed"):
        checklist = build_checklist(cat, method, reflected, docs)
        cur = conn.execute(
            """INSERT INTO expenses(team_id, seq, category_id, merchant, date, payment_method,
                 list_total, discount, amount_total, amount_reflected, supply, vat, status, memo,
                 items_json, docs_json, checklist_json, created_at, updated_at, source)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (team_id, seq, cat_ids[cat], merchant, date, method, list_total, discount, total,
             reflected, supply, vat, status, memo,
             json.dumps(items, ensure_ascii=False), json.dumps(docs, ensure_ascii=False),
             json.dumps(checklist, ensure_ascii=False), date + " 10:00:00", date + " 10:00:00", source))
        return cur.lastrowid

    # 001 TEST 01 — 다과비 (검토중, 출석부 누락)
    add_expense(
        1, "다과비", "롯데마트 광복점", "2026-12-15", "카드", 92140, 17960, 74180, 74180, "reviewing",
        TEST01_ITEMS,
        [doc("card_receipt", "카드영수증", "TEST01_롯데마트_영수증.jpg", 74180, "previews/test01_receipt.svg"),
         doc("item_photo", "구입물품 사진", "TEST01_다과_물품사진.jpg", None, "previews/generic_photo.svg")],
        memo="2026년 12월 정기모임 다과 (참석 12명)")

    # 002 다과비 (확정)
    add_expense(
        2, "다과비", "카페 온도", "2026-11-20", "카드", 100000, 0, 100000, 100000, "confirmed",
        [{"name": "음료·다과 세트", "unit": 10000, "qty": 10, "amount": 100000, "discount": 0, "pay": 100000, "note": ""}],
        [doc("card_receipt", "카드영수증", "카페온도_영수증.jpg", 100000),
         doc("item_photo", "구입물품 사진", "카페온도_사진.jpg", None, "previews/generic_photo.svg"),
         doc("attendance", "참석자 출석부", "11월_모임_출석부.pdf", None, "previews/generic_attendance.svg")],
        memo="11월 정기모임 음료")

    # 003 재료비 (확정)
    add_expense(
        3, "재료비", "부산공예재료", "2026-11-27", "카드", 250000, 0, 250000, 250000, "confirmed",
        [{"name": "체험용 원단", "unit": 12500, "qty": 10, "amount": 125000, "discount": 0, "pay": 125000, "note": ""},
         {"name": "DIY 키트", "unit": 12500, "qty": 10, "amount": 125000, "discount": 0, "pay": 125000, "note": ""}],
        [doc("card_receipt", "카드영수증", "부산공예재료_영수증.jpg", 250000),
         doc("item_photo", "구입물품 사진", "재료_사진.jpg", None, "previews/generic_photo.svg"),
         doc("statement", "거래명세서", "부산공예재료_거래명세서.pdf", 250000, "previews/generic_statement.svg")],
        memo="업사이클 체험 재료")

    # 004 TEST 02 — X배너 제작 (확정, 다중 증빙 7건 = 1건의 지출)
    add_expense(
        4, "인쇄제작비", "한빛기획", "2026-12-02", "계좌이체", 100000, 0, 100000, 100000, "confirmed",
        [{"name": "X배너 제작 (800×1800)", "unit": 100000, "qty": 1, "amount": 100000, "discount": 0, "pay": 100000, "note": "비교견적 121,000원"}],
        [doc("transfer", "이체확인증", "TEST02_이체확인증.pdf", 100000, "previews/test02_transfer.svg"),
         doc("tax_invoice", "세금계산서", "TEST02_세금계산서.pdf", 100000, "previews/test02_taxinvoice.svg"),
         doc("quote", "견적서", "TEST02_견적서_한빛기획.pdf", 100000, "previews/test02_quote.svg"),
         doc("compare_quote", "비교견적서", "TEST02_비교견적서_121000.pdf", 121000, "previews/test02_quote.svg"),
         doc("delivery_note", "납품서", "TEST02_납품서.pdf", 100000, "previews/generic_statement.svg"),
         doc("biz_license", "사업자등록증", "한빛기획_사업자등록증.pdf", None, "previews/generic_doc.svg"),
         doc("item_photo", "물품사진", "TEST02_X배너_설치사진.jpg", None, "previews/generic_photo.svg")],
        memo="행사장 X배너 1개 제작 · 증빙 7건이 하나의 지출")

    # 005 TEST 03 — 홍보 디자인 (검토중, 결제 880,000 / 반영 800,000, 결과물 사진 누락)
    add_expense(
        5, "인쇄제작비", "스튜디오 디자인랩", "2026-12-10", "계좌이체", 880000, 0, 880000, 800000, "reviewing",
        [{"name": "홍보 디자인 개발비 (공급가액)", "unit": 800000, "qty": 1, "amount": 800000, "discount": 0, "pay": 800000, "note": ""},
         {"name": "부가세 (10%) — 사업비 반영 제외", "unit": 80000, "qty": 1, "amount": 80000, "discount": 0, "pay": 80000, "note": "부가세 제외"}],
        [doc("tax_invoice", "세금계산서", "TEST03_세금계산서.pdf", 880000, "previews/test03_taxinvoice.svg"),
         doc("quote", "견적서", "TEST03_견적서.pdf", 880000, "previews/test03_quote.svg"),
         doc("transfer", "이체확인증", "TEST03_이체확인증_880000.pdf", 880000, "previews/test03_transfer.svg"),
         doc("biz_license", "사업자등록증", "디자인랩_사업자등록증.pdf", None, "previews/generic_doc.svg")],
        memo="홍보물 디자인 외주 · 실제 이체 880,000원, 부가세 80,000원 제외하고 800,000원 반영",
        supply=800000, vat=80000)

    # 006 인쇄제작비 소액 (확정)
    add_expense(
        6, "인쇄제작비", "부산복사센터", "2026-12-05", "카드", 10000, 0, 10000, 10000, "confirmed",
        [{"name": "리플릿 출력·제본", "unit": 1000, "qty": 10, "amount": 10000, "discount": 0, "pay": 10000, "note": ""}],
        [doc("card_receipt", "카드영수증", "부산복사센터_영수증.jpg", 10000),
         doc("item_photo", "결과물 사진", "리플릿_사진.jpg", None, "previews/generic_photo.svg")],
        memo="리플릿 10부 출력")

    # 007 강사비 (확정)
    add_expense(
        7, "강사비", "김민준 강사", "2026-12-08", "계좌이체", 200000, 0, 200000, 200000, "confirmed",
        [{"name": "업사이클 특강 강의료 (2시간)", "unit": 100000, "qty": 2, "amount": 200000, "discount": 0, "pay": 200000, "note": ""}],
        [doc("invoice", "강사료 청구서", "김민준_강사료청구서.pdf", 200000),
         doc("transfer", "이체확인증", "김민준_이체확인증.pdf", 200000, "previews/generic_transfer.svg"),
         doc("attendance", "참석자 출석부", "특강_출석부.pdf", None, "previews/generic_attendance.svg")],
        memo="12월 업사이클 특강")

    # 008 행사운영비 (확정)
    add_expense(
        8, "행사운영비", "파티온 대여", "2026-11-30", "카드", 116000, 0, 116000, 116000, "confirmed",
        [{"name": "행사 테이블·의자 임차", "unit": 58000, "qty": 2, "amount": 116000, "discount": 0, "pay": 116000, "note": ""}],
        [doc("card_receipt", "카드영수증", "파티온_영수증.jpg", 116000),
         doc("event_photo", "행사 사진", "행사장_사진.jpg", None, "previews/generic_photo.svg")],
        memo="송년 행사 물품 임차")

    log_activity(conn, team_id, 1, "참여자", "다과비 지출을 등록했습니다 (롯데마트 광복점 74,180원)")
    log_activity(conn, team_id, 5, "참여자", "홍보 디자인 지출을 등록했습니다 (반영 800,000원)")
    log_activity(conn, team_id, None, "참여자", "8건 자료를 최종 제출했습니다")

    # ------------------------------------------------------------ 가상 59개 팀
    districts = ["중구", "서구", "동구", "영도", "부산진", "동래", "남구", "북구", "해운대", "사하",
                 "금정", "강서", "연제", "수영", "사상", "기장"]
    themes = ["커피", "도자기", "업사이클", "웹툰", "원예", "음악", "사진", "공예", "요리", "스포츠",
              "반려동물", "마을신문", "영상", "패션", "교육", "디자인"]
    surnames = ["김", "이", "박", "최", "정", "강", "조", "윤", "장", "임", "한", "오", "서", "신", "권", "황"]
    given = ["서준", "지우", "하은", "도윤", "시우", "예린", "수아", "지호", "유진", "민서",
             "현우", "채원", "지민", "은채", "준혁", "소율"]

    virtual_names = []
    used = set()
    i = 0
    while len(virtual_names) < 59:
        d = districts[i % len(districts)]
        t = themes[(i * 3 + i // len(districts)) % len(themes)]
        name = f"{d} {t}팀"
        i += 1
        if name in used or name == "청바지팀":
            continue
        used.add(name)
        virtual_names.append(name)

    # 38 검토완료 / 9 검토대기 / 7 보완요청 / 5 미제출
    statuses = ["done"] * 38 + ["reviewing"] * 9 + ["revision"] * 7 + ["unsubmitted"] * 5
    over_budget_idx = {38, 47, 50}
    evidence_by_idx = {
        38: 80.0, 39: 100.0, 40: 100.0, 41: 75.0, 42: 92.0, 43: 100.0, 44: 88.0, 45: 100.0, 46: 94.0,
        47: 60.0, 48: 73.0, 49: 55.0, 50: 90.0, 51: 67.0, 52: 85.0, 53: 78.0,
    }
    for idx, name in enumerate(virtual_names):
        status = statuses[idx]
        budget = random.choice([1500000, 2000000, 2500000, 3000000, 3500000, 4000000, 4500000, 5000000])
        token = f"t{idx + 1:02d}{random.randint(1000, 9999)}"
        leader = surnames[idx % len(surnames)] + given[idx % len(given)]
        if status == "unsubmitted":
            spent = 0
            confirmed = 0
            reviewing = 0
            evidence = 0.0
            last = days_ago(random.randint(20, 40))
            over = 0
            missing = 0
            long_inactive = 0
            imminent = 1
        else:
            if idx in over_budget_idx:
                spent = int(budget * random.uniform(1.03, 1.09) / 10000) * 10000
            else:
                low, high = (0.55, 0.96) if status == "done" else (0.35, 0.88)
                spent = int(budget * random.uniform(low, high) / 10000) * 10000
            if status == "done":
                confirmed = spent
                reviewing = 0
                evidence = 100.0
            elif status == "reviewing":
                confirmed = int(spent * random.uniform(0.4, 0.8) / 10000) * 10000
                reviewing = spent - confirmed
                evidence = evidence_by_idx.get(idx, 100.0)
            else:  # revision
                confirmed = int(spent * random.uniform(0.3, 0.7) / 10000) * 10000
                reviewing = spent - confirmed
                evidence = evidence_by_idx.get(idx, 70.0)
            over = 1 if spent > budget else 0
            missing = 1 if (evidence < 100.0) else 0
            long_inactive = 1 if idx in {44, 45, 46, 52} else 0
            last = days_ago(random.randint(16, 25) if long_inactive else random.randint(0, 4))
            imminent = 0
        conn.execute(
            """INSERT INTO teams(program_id, slug, name, leader, is_virtual, status, total_budget, token,
                 last_activity, submitted_at, v_spent, v_confirmed, v_reviewing, v_evidence_rate,
                 v_over_budget, v_missing_evidence, v_long_inactive, v_deadline_imminent, created_at)
               VALUES (1,?,?,?,1,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (f"v{idx + 1:02d}", name, leader, status, budget, token, last,
             None if status == "unsubmitted" else last,
             spent, confirmed, reviewing, evidence, over, missing, long_inactive, imminent,
             days_ago(45)))

    conn.commit()
    return conn


if __name__ == "__main__":
    c = seed()
    t = c.execute("SELECT COUNT(*) n FROM teams").fetchone()["n"]
    totals = c.execute("SELECT status, COUNT(*) n FROM teams GROUP BY status").fetchall()
    print(f"seeded teams={t}", {r['status']: r['n'] for r in totals})
    exp = c.execute("SELECT COUNT(*) n FROM expenses").fetchone()["n"]
    print("expenses:", exp)
    c.close()
