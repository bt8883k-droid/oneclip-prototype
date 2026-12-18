"""OneClip Prototype v0.2 — Playwright E2E 검증 + 스크린샷.

검증 항목
  1) 참여자 모바일(390×844): 홈(잔액·비목·집행률·D-23·확인할 자료), 지출내역, 지출 상세(16품목·체크리스트)
  2) 증빙자료 등록 모달: 3가지 방식 + '잘 모르겠어요' + 인식 결과 수정 + 잔액 미리보기(정상/예산 초과)
  3) 담당자 PC(1280×800): 60팀 대시보드(38/10/7/5, 집행률 vs 증빙 준비율, 필터), 검토 화면(원본 프리뷰/체크리스트)
  4) 상태 동기화: 담당자 [보완 요청] → 참여자 화면 즉시 반영 → 참여자 자료 추가 → 담당자 '참여자 수정됨' → [검토 완료] → 참여자 '확정'
  5) 등록 → 잔액·집행률 재계산 및 양쪽 화면 반영

실행: python3 tests/e2e.py   (서버가 없으면 자동으로 띄우고, 끝나면 종료)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
_LIBS = "/workspace/.pw-libs/usr/lib/x86_64-linux-gnu:/workspace/.pw-libs/lib/x86_64-linux-gnu"
if Path(_LIBS.split(":")[0]).exists():
    os.environ["LD_LIBRARY_PATH"] = _LIBS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")

PORT = int(os.environ.get("ONECLIP_PORT", "5060"))
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)

from playwright.sync_api import sync_playwright  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append({"name": name, "ok": bool(cond), "detail": str(detail)})
    print(("  PASS  " if cond else "  FAIL  ") + name + (f"  [{detail}]" if detail else ""))
    return bool(cond)


def http_json(path, method="GET"):
    req = urllib.request.Request(BASE + path, method=method, data=b"{}" if method == "POST" else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode("utf-8"))


def port_up():
    try:
        http_json("/api/meta")
        return True
    except Exception:
        return False


def shot(page, name, full=False):
    path = SHOTS / name
    page.screenshot(path=str(path), full_page=full)
    print(f"  shot -> {path.relative_to(ROOT)}")
    return str(path)


def shot_mobile_full(page, name):
    """모바일 전체 페이지 캡처 — 고정 하단 탭바를 문서 하단으로 내려서 캡처한다."""
    page.add_style_tag(content=".tabbar{position:static !important;transform:none !important;max-width:none !important;}")
    page.wait_for_timeout(120)
    path = SHOTS / name
    page.screenshot(path=str(path), full_page=True)
    page.evaluate("() => { const ss=[...document.querySelectorAll('style')]; const s=ss.find(x=>x.textContent.includes('position:static !important;transform:none')); if (s) s.remove(); }")
    print(f"  shot -> {path.relative_to(ROOT)}")
    return str(path)


def wait_text(page, selector, text, timeout=8000):
    page.wait_for_function(
        "([sel, txt]) => { const el = document.querySelector(sel); return el && el.textContent.includes(txt); }",
        arg=[selector, text], timeout=timeout)


def main():
    server = None
    if not port_up():
        env = dict(os.environ, PORT=str(PORT))
        server = subprocess.Popen([sys.executable, "server.py"], cwd=str(ROOT), env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            if port_up():
                break
            time.sleep(0.1)
    assert port_up(), "OneClip 서버에 연결할 수 없습니다"
    http_json("/api/admin/reset", "POST")  # 항상 초기 시드 상태에서 시작

    with sync_playwright() as p:
        browser = p.chromium.launch(args=[f"--explicitly-allowed-ports={PORT}"])
        errors = []

        # ============================================================ 참여자 모바일 390×844
        print("\n[1] 참여자 모바일 웹앱 (390×844)")
        mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, locale="ko-KR")
        mp = mob.new_page()
        mp.on("pageerror", lambda e: errors.append("team:" + str(e)))
        mp.on("console", lambda m: errors.append("team-console:" + m.text) if m.type == "error" else None)
        mp.goto(f"{BASE}/team/chungbaji")
        mp.wait_for_selector("[data-testid=remaining]")

        check("홈: 남은 사업비 1,349,820원", "1,349,820" in mp.inner_text("[data-testid=remaining]"), mp.inner_text("[data-testid=remaining]"))
        check("홈: 전체 예산 3,000,000원", mp.inner_text("[data-testid=total-budget]") == "3,000,000원", mp.inner_text("[data-testid=total-budget]"))
        check("홈: 등록 지출 1,650,180원", mp.inner_text("[data-testid=spent]") == "1,650,180원", mp.inner_text("[data-testid=spent]"))
        check("홈: 집행률 55%", mp.inner_text("[data-testid=rate]") == "55%", mp.inner_text("[data-testid=rate]"))
        check("홈: 확정/검토중 구분 표시", "776,000" in mp.inner_text("[data-testid=chip-confirmed]") and "874,180" in mp.inner_text("[data-testid=chip-reviewing]"))
        cats = {"다과비": "125,820", "재료비": "450,000", "인쇄제작비": "90,000", "강사비": "400,000", "행사운영비": "284,000"}
        for k, v in cats.items():
            got = mp.inner_text(f"[data-testid='cat-rem-{k}']")
            check(f"홈: {k} 잔액 {v}원", v in got, got)
        check("홈: 확인할 자료 2건", "2건" in mp.inner_text("[data-testid=attention-card]"))
        check("홈: 정산 마감 D-23", mp.inner_text("[data-testid=dday]") == "D-23", mp.inner_text("[data-testid=dday]"))
        check("홈: 하단 3탭(홈/지출내역/제출)", all(mp.is_visible(f"[data-testid=tab-{t}]") for t in ("home", "expenses", "submit")))
        shot_mobile_full(mp, "01_participant_home.png")

        # 비목 상세 시트
        mp.click("[data-testid='cat-다과비']")
        mp.wait_for_selector("[data-testid=cat-sheet-remaining]")
        check("비목 상세: 다과비 예산·사용기준·필요증빙 표시",
              "예산" in mp.inner_text("#sheet") and "사용 기준" in mp.inner_text("#sheet") and "필요한 증빙자료" in mp.inner_text("#sheet"))
        mp.click(".sheet-head [data-action=close-sheet]")

        # 지출내역 탭
        mp.click("[data-testid=tab-expenses]")
        mp.wait_for_selector("[data-testid=expense-card-1]")
        cards = mp.locator("[data-testid^=expense-card-]").count()
        check("지출내역: 8건 목록", cards == 8, cards)
        t3 = mp.inner_text("[data-testid=expense-card-5]")
        check("지출내역: TEST 03 결제 880,000 / 반영 800,000 구분", "800,000원" in t3 and "결제 880,000원" in t3, t3.replace("\n", " "))
        shot_mobile_full(mp, "02_participant_expenses.png")

        # TEST 01 상세
        mp.click("[data-testid=expense-card-1]")
        mp.wait_for_selector("[data-testid=exp-status]")
        check("상세: 상태 검토중", "검토중" in mp.inner_text("[data-testid=exp-status]"))
        check("상세: 반영금액 74,180원", "74,180" in mp.inner_text("[data-testid=exp-reflected]"))
        rows = mp.locator("[data-testid=items-table] tbody tr").count()
        check("상세: 산출내역 16개 품목", rows == 16, rows)
        check("상세: 1+1·할인 표기", "1+1" in mp.inner_text("[data-testid=items-table]"))
        check("상세: 출석부 누락 표시 + 추가하기 버튼", mp.is_visible("[data-testid=add-doc-attendance]"))
        shot(mp, "03_participant_expense_detail.png")
        mp.evaluate("document.querySelector('#sheet').scrollTop = 860")
        mp.wait_for_timeout(150)
        mp.click("[data-action=toggle-why]")
        mp.wait_for_selector(".why-box")
        mp.evaluate("document.querySelector('.why-box').scrollIntoView({block:'center'})")
        mp.wait_for_timeout(150)
        why_text = mp.inner_text(".why-box")
        check("상세: '왜 필요한가요?' 설명 표시", mp.locator(".why-box").is_visible() and "기본 증빙" in why_text, why_text)
        shot(mp, "04_participant_expense_checklist.png")
        mp.evaluate("document.querySelector('#sheet').scrollTop = 0")
        mp.click(".sheet-head [data-action=close-sheet]")

        # ============================================================ 증빙자료 등록 모달
        print("\n[2] 증빙자료 등록 모달")
        mp.click("[data-testid=tab-home]")
        mp.wait_for_selector("[data-testid=btn-register]")
        mp.click("[data-testid=btn-register]")
        mp.wait_for_selector("[data-testid=reg-camera]")
        body = mp.inner_text("#sheet")
        check("등록: 카메라/갤러리/파일 3가지 방식", all(x in body for x in ("카메라로 촬영", "갤러리에서 선택", "파일 선택", "JPG · PNG · PDF")))
        check("등록: '잘 모르겠어요. 자료부터 등록할게요.' 선택지", "잘 모르겠어요. 자료부터 등록할게요." in body)
        shot(mp, "05_participant_register_methods.png")

        mp.click("[data-testid=reg-sample]")
        mp.wait_for_selector("[data-testid=reg-total]", timeout=5000)
        check("인식: 가맹점 롯데마트 광복점", mp.input_value("[data-testid=reg-merchant]") == "롯데마트 광복점")
        check("인식: 최종 결제금액 74,180원", mp.input_value("[data-testid=reg-total]") == "74180", mp.input_value("[data-testid=reg-total]"))
        check("인식: 산출내역 16개 품목", mp.locator("[data-testid=reg-items] .ritem").count() == 16, mp.locator("[data-testid=reg-items] .ritem").count())
        check("인식: 비목 자동 선택(다과비)", mp.input_value("[data-testid=reg-category]") != "")
        check("미리보기: 등록 후 잔액 51,640원", "51,640" in mp.inner_text("[data-testid=reg-after]"), mp.inner_text("[data-testid=reg-after]"))
        check("미리보기: 예산 범위 내 안내", "예산 범위 내" in mp.inner_text("[data-testid=reg-preview-msg]"))
        shot(mp, "06_participant_register_review.png")
        mp.evaluate("document.querySelector('[data-testid=reg-items] .ritem:nth-child(12)').scrollIntoView({block:'center'})")
        mp.wait_for_timeout(150)
        shot(mp, "06b_participant_register_items.png")
        mp.evaluate("document.querySelector('[data-testid=reg-items]').scrollIntoView({block:'start'})")
        mp.wait_for_timeout(120)

        # 인식 결과 수정: 첫 품목 할인 1,000 → 0
        mp.fill("[data-reg-item='0'][data-field='discount']", "0")
        mp.wait_for_timeout(150)
        check("수정: 할인 바꾸면 결제금액 재계산(75,180)", mp.input_value("[data-testid=reg-total]") == "75180", mp.input_value("[data-testid=reg-total]"))
        mp.fill("[data-reg-item='0'][data-field='discount']", "1000")
        mp.wait_for_timeout(150)
        check("수정: 원복 시 74,180", mp.input_value("[data-testid=reg-total]") == "74180")

        # 예산 초과 경고 (반영금액 200,000)
        mp.fill("[data-testid=reg-reflected]", "200000")
        mp.wait_for_timeout(150)
        check("미리보기: 예산 초과 경고", "초과" in mp.inner_text("[data-testid=reg-preview-msg]"), mp.inner_text("[data-testid=reg-preview-msg]")[:60])
        check("미리보기: 초과 잔액 음수 표시", "-" in mp.inner_text("[data-testid=reg-after]"), mp.inner_text("[data-testid=reg-after]"))
        mp.evaluate("document.querySelector('#reg-preview').scrollIntoView({block:'center'})")
        mp.wait_for_timeout(180)
        shot(mp, "07_participant_register_preview_overbudget.png")
        mp.fill("[data-testid=reg-reflected]", "74180")
        mp.wait_for_timeout(150)

        # '잘 모르겠어요' 흐름
        mp.click("[data-testid=reg-back]")
        mp.wait_for_selector("[data-testid=reg-unknown]")
        mp.click("[data-testid=reg-unknown]")
        mp.wait_for_selector("[data-testid=reg-sample-auto]")
        mp.click("[data-testid=reg-sample-auto]")
        mp.wait_for_selector("[data-testid=reg-suggestion]", timeout=5000)
        check("'잘 모르겠어요': 비목 미선택 + 추천 표시", mp.input_value("[data-testid=reg-category]") == "" and "다과비" in mp.inner_text("[data-testid=reg-suggestion]"))
        shot(mp, "08_participant_register_suggestion.png")
        mp.click("[data-testid=reg-apply-suggestion]")
        mp.wait_for_timeout(100)
        check("'잘 모르겠어요': 추천 비목 적용 후 잔액 미리보기", mp.input_value("[data-testid=reg-category]") != "" and "51,640" in mp.inner_text("[data-testid=reg-after]"))
        mp.click("#sheet .sheet-head [data-action=close-sheet]")

        # ============================================================ 담당자 PC 1280×800
        print("\n[3] 담당자 PC 관리자 웹 (1280×800)")
        kid = mp.inner_text("[data-testid=remaining]")
        pc = browser.new_context(viewport={"width": 1280, "height": 800}, locale="ko-KR")
        ap = pc.new_page()
        ap.on("pageerror", lambda e: errors.append("admin:" + str(e)))
        ap.on("console", lambda m: errors.append("admin-console:" + m.text) if m.type == "error" else None)
        ap.goto(f"{BASE}/admin")
        try:
            ap.wait_for_selector("[data-testid=kpi-total]", timeout=10000)
        except Exception:
            print("DEBUG admin body:", ap.inner_text("body")[:400])
            print("DEBUG errors:", errors)
            print("DEBUG html:", ap.content()[:800])
            raise
        counts = {s: ap.inner_text(f"[data-testid=kpi-{s}]").replace("\n", " ") for s in ("total", "done", "reviewing", "revision", "unsubmitted")}
        check("대시보드: 전체 60개", "60" in counts["total"], counts["total"])
        check("대시보드: 검토완료 38개", "38" in counts["done"], counts["done"])
        check("대시보드: 검토대기 10개", "10" in counts["reviewing"], counts["reviewing"])
        check("대시보드: 보완요청 7개", "7" in counts["revision"], counts["revision"])
        check("대시보드: 미제출 5개", "5" in counts["unsubmitted"], counts["unsubmitted"])
        agg = ap.inner_text(".agg-row").replace("\n", " ")
        check("대시보드: 전체 지원금/등록 지출/예상 잔액", "184,000,000원" in agg and "126,220,180원" in agg and "57,779,820원" in agg, agg[:120])
        check("대시보드: 집행률 68.6% / 증빙 준비율 95.5% 분리 표시", "68.6%" in agg and "95.5%" in agg)
        check("대시보드: 60개 팀 행 렌더", ap.locator("#team-tbody tr").count() == 60, ap.locator("#team-tbody tr").count())
        check("대시보드: 실제 연결 청바지팀 최상단 고정", "청바지팀" in ap.inner_text("#team-tbody tr:first-child") and "실제 연결" in ap.inner_text("#team-tbody tr:first-child"))
        shot(ap, "09_admin_dashboard.png", full=True)

        # 필터
        ap.click("[data-action=filter][data-filter=over_budget]")
        check("필터: 예산 초과 3팀", ap.locator("#team-tbody tr").count() == 3, ap.locator("#team-tbody tr").count())
        ap.click("[data-action=filter][data-filter=missing_evidence]")
        n_missing = ap.locator("#team-tbody tr").count()
        check("필터: 증빙 누락 13팀", n_missing == 13, n_missing)
        ap.click("[data-action=filter][data-filter=long_inactive]")
        check("필터: 장기간 미등록 4팀", ap.locator("#team-tbody tr").count() == 4, ap.locator("#team-tbody tr").count())
        ap.click("[data-action=filter][data-filter=deadline_imminent]")
        check("필터: 마감 임박 미제출 5팀", ap.locator("#team-tbody tr").count() == 5, ap.locator("#team-tbody tr").count())
        ap.click("[data-action=filter][data-filter=attention]")
        check("필터: 확인 필요 19팀", ap.locator("#team-tbody tr").count() == 19, ap.locator("#team-tbody tr").count())
        shot(ap, "10_admin_dashboard_attention_filter.png")
        ap.click("[data-action=filter][data-filter=all]")
        ap.fill("#search", "청바지")
        check("검색: '청바지' 1팀", ap.locator("#team-tbody tr").count() == 1)
        ap.fill("#search", "")
        ap.wait_for_timeout(100)

        # 검토 화면
        print("\n[4] 담당자 검토 화면 + 참여자 상태 동기화")
        ap.click("[data-testid=review-btn-chungbaji]")
        ap.wait_for_selector("[data-testid=review-team-status]")
        check("검토: 지출 탭 8건", ap.locator(".exp-tab").count() == 8, ap.locator(".exp-tab").count())
        check("검토: 요약에 집행률 55% vs 증빙 준비율 91.7% 구분", "55%" in ap.inner_text(".review-summary") and "91.7%" in ap.inner_text(".review-summary"))
        ap.click("[data-testid=exp-tab-1]")
        ap.wait_for_selector("[data-testid=preview-img]")
        src = ap.get_attribute("[data-testid=preview-img]", "src")
        check("검토(TEST 01): 좌측 원본 영수증 프리뷰", "test01_receipt.svg" in src, src)
        right = ap.inner_text(".right-col")
        check("검토(TEST 01): 지출정보·산출내역 16품목·증빙 체크리스트", "롯데마트 광복점" in right and ap.locator("[data-testid=review-items] tbody tr").count() == 17 and "참석자 출석부" in right)
        check("검토(TEST 01): 누락 1건 표시", "1건 누락" in right)
        shot(ap, "11_admin_review_test01.png")

        # TEST 02 다중 증빙 / TEST 03 부가세 분리
        ap.click("[data-testid=exp-tab-4]")
        ap.wait_for_timeout(150)
        check("검토(TEST 02): 증빙 7건 연결(하나의 지출)", ap.locator(".doc-chip").count() == 7, ap.locator(".doc-chip").count())
        ap.click(".doc-chip:has-text('비교견적서')")
        ap.wait_for_timeout(120)
        check("검토(TEST 02): 비교견적서 121,000 프리뷰 전환", "test02_quote.svg" in ap.get_attribute("[data-testid=preview-img]", "src"))
        shot(ap, "12_admin_review_test02_multievidence.png")
        ap.click("[data-testid=exp-tab-5]")
        ap.wait_for_timeout(150)
        check("검토(TEST 03): 이체 880,000 / 반영 800,000 구분", ap.inner_text("[data-testid=review-reflected]") == "800,000원" and "880,000원" in ap.inner_text(".right-col"))

        # 보완 요청 (TEST 01)
        ap.click("[data-testid=exp-tab-1]")
        ap.wait_for_timeout(120)
        ap.click("[data-testid=btn-request-revision]")
        ap.wait_for_selector("[data-testid=rev-form]")
        check("보완 요청 폼: 누락 항목 체크박스 자동 선택", ap.locator("[data-rev-item=attendance]").is_checked())
        ap.fill("[data-testid=rev-msg]", "참석자 출석부를 첨부해 주세요.")
        shot(ap, "13_admin_revision_form.png")
        ap.click("[data-testid=rev-send]")
        ap.wait_for_selector("[data-testid=revision-sent-banner]", timeout=6000)
        wait_text(ap, "[data-testid=review-team-status]", "보완 요청")
        check("보완 요청: 담당자 화면 상태 '보완 요청'", "보완 요청" in ap.inner_text("[data-testid=review-team-status]"))
        ap.evaluate("window.scrollTo(0, 0)")
        ap.wait_for_timeout(200)
        shot(ap, "14_admin_revision_sent.png")

        # 참여자 화면 즉시 반영 (폴링 3초)
        mp.wait_for_selector("[data-testid=attention-1-revision]", timeout=9000)
        check("동기화: 참여자 홈에 보완 요청 반영", "보완" in mp.inner_text("[data-testid=attention-1-revision]"))
        shot_mobile_full(mp, "15_participant_revision_home.png")
        mp.click("[data-testid=attention-1-revision]")
        mp.wait_for_selector("[data-testid=revision-banner]")
        wait_text(mp, "[data-testid=exp-status]", "보완요청")
        check("동기화: 참여자 지출 상세에 보완 요청 내용 표시", "참석자 출석부를 첨부해 주세요." in mp.inner_text("[data-testid=revision-banner]"))
        shot(mp, "16_participant_revision_requested.png")

        # 참여자가 출석부 추가 (샘플 파일 첨부)
        mp.evaluate("document.querySelector('#sheet').scrollTop = document.querySelector('[data-testid=add-doc-sample-attendance]').offsetTop - 300")
        mp.wait_for_timeout(120)
        mp.click("[data-testid=add-doc-sample-attendance]")
        mp.wait_for_function("() => { const el = document.querySelector('[data-testid=exp-status]'); return el && el.textContent.includes('검토중'); }", timeout=8000)
        wait_text(mp, ".sheet-body", "참석자 출석부")
        check("동기화: 자료 추가 후 상태 검토중 복귀·보완 배너 사라짐", mp.locator("[data-testid=revision-banner]").count() == 0)
        mp.evaluate("() => { const rows=[...document.querySelectorAll('.check-row')]; const r=rows.find(x=>x.textContent.includes('참석자 출석부')); if (r) r.scrollIntoView({block:'center'}); }")
        mp.wait_for_timeout(150)
        shot(mp, "17_participant_doc_added.png")

        # 담당자 화면: 참여자 수정됨 → 검토 완료
        ap.wait_for_selector("[data-testid=participant-updated-banner]", timeout=9000)
        check("동기화: 담당자 화면 '참여자 수정됨' 표시", "변경된 자료만" in ap.inner_text("[data-testid=participant-updated-banner]"))
        shot(ap, "18_admin_participant_updated.png")
        ap.click("[data-testid=btn-confirm]")
        ap.wait_for_function("() => { const b = document.querySelector('[data-testid=btn-confirm]'); return b && b.disabled; }", timeout=6000)
        ap.wait_for_timeout(300)
        check("검토 완료: 담당자 화면 확정 표시", "검토 완료(확정)" in ap.inner_text(".right-col"))
        shot(ap, "19_admin_confirmed.png")

        # 참여자 화면 확정 반영
        mp.wait_for_function("() => { const el = document.querySelector('[data-testid=exp-status]'); return el && el.textContent.includes('확정'); }", timeout=9000)
        check("동기화: 참여자 상세 '확정' 표시", "확정" in mp.inner_text("[data-testid=exp-status]"))
        shot(mp, "20_participant_confirmed.png")
        mp.click(".sheet-head [data-action=close-sheet]")
        check("확정 후 잔액 유지(1,349,820원)", "1,349,820" in mp.inner_text("[data-testid=remaining]"))

        # ============================================================ 지출 등록 → 잔액 재계산
        print("\n[5] 지출 등록 → 잔액·집행률 재계산 + 관리자 반영")
        mp.click("[data-testid=btn-register]")
        mp.click("[data-testid=reg-sample]")
        mp.wait_for_selector("[data-testid=reg-submit]", timeout=5000)
        mp.click("[data-testid=reg-submit]")
        mp.wait_for_function("() => { const el = document.querySelector('[data-testid=remaining]'); return el && el.textContent.includes('1,275,640'); }", timeout=8000)
        check("등록 후: 남은 사업비 1,275,640원", "1,275,640" in mp.inner_text("[data-testid=remaining]"))
        check("등록 후: 등록 지출 1,724,360원", "1,724,360" in mp.inner_text("[data-testid=spent]"))
        check("등록 후: 다과비 잔액 51,640원", "51,640" in mp.inner_text("[data-testid='cat-rem-다과비']"))
        check("등록 후: 확인할 자료 3건(신규 1건 추가)", "3건" in mp.inner_text("[data-testid=attention-card]"))
        shot_mobile_full(mp, "21_participant_after_register_home.png")

        ap.click("[data-testid=btn-back]")
        ap.wait_for_selector("[data-testid=kpi-total]")
        ap.wait_for_function("() => { const r = document.querySelector('[data-testid=team-row-chungbaji]'); return r && r.textContent.includes('변경분 제출됨'); }", timeout=9000)
        row = ap.inner_text("[data-testid=team-row-chungbaji]").replace("\n", " ")
        check("동기화: 담당자 대시보드에 신규 등록 반영", "1,724,360" in row and "57.5%" in row, row[:160])
        shot(ap, "22_admin_dashboard_after_register.png")

        check("콘솔/페이지 오류 없음", len(errors) == 0, "; ".join(errors[:3]))
        browser.close()

    # 데모 DB를 초기 상태로 되돌린다
    http_json("/api/admin/reset", "POST")
    if server:
        server.terminate()

    passed = sum(1 for r in RESULTS if r["ok"])
    failed = [r for r in RESULTS if not r["ok"]]
    out = {"total": len(RESULTS), "passed": passed, "failed": len(failed), "results": RESULTS}
    (ROOT / "tests" / "e2e-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== E2E 결과: {passed}/{len(RESULTS)} 통과, {len(failed)} 실패 ===")
    if failed:
        for f in failed:
            print("  FAILED:", f["name"], "|", f["detail"])
        sys.exit(1)


if __name__ == "__main__":
    main()
