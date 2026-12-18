"""OneClip Prototype v0.2 — GitHub Pages(정적 배포) 라이브 검증 스크립트.

`PAGES_BASE` (기본: https://bt8883k-droid.github.io/oneclip-prototype) 를 실제 Chromium(Playwright)으로 열어
  1) 루트(/) · 참여자(team/chungbaji/) · 담당자(admin/) 렌더링 + 콘솔 에러·404 없음
  2) 초기 시드 수치(참여자 홈 / 담당자 60개 팀 대시보드) + 원본 증빙 SVG 프리뷰 로드
  3) 브라우저 내장 저장소(localStorage) 동기화: 담당자 보완 요청 → 참여자 반영 → 자료 추가 →
     '참여자 수정됨' → 검토 완료 → 확정 / 지출 등록 → 잔액·집행률 재계산 / 데모 초기화
  4) 라이브 스크린샷 촬영

실행: PAGES_BASE=https://bt8883k-droid.github.io/oneclip-prototype python3 tests/e2e_pages.py
      (로컬 정적 검증: PAGES_BASE=http://127.0.0.1:5090/oneclip-prototype)
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")
_LIBS = "/workspace/.pw-libs/usr/lib/x86_64-linux-gnu:/workspace/.pw-libs/lib/x86_64-linux-gnu"
if Path(_LIBS.split(":")[0]).exists():
    os.environ["LD_LIBRARY_PATH"] = _LIBS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")

from playwright.sync_api import sync_playwright  # noqa: E402

BASE = os.environ.get("PAGES_BASE", "https://bt8883k-droid.github.io/oneclip-prototype").rstrip("/") + "/"
URL_MAIN = BASE
URL_TEAM = BASE + "team/chungbaji/"
URL_ADMIN = BASE + "admin/"
SHOT_DIR = Path(os.environ.get("PAGES_SHOTS", "/workspace/work/oneclip-live"))
SHOT_DIR.mkdir(parents=True, exist_ok=True)

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append({"name": name, "ok": bool(cond), "detail": str(detail)})
    print(("  PASS  " if cond else "  FAIL  ") + name + (f"  [{detail}]" if detail else ""))
    return bool(cond)


def http_status(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 OneClipVerify"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status
    except Exception as e:
        return getattr(e, "code", str(e))


def wait_text(page, selector, text, timeout=9000):
    page.wait_for_function(
        "([sel, txt]) => { const el = document.querySelector(sel); return el && el.textContent.includes(txt); }",
        arg=[selector, text], timeout=timeout)


def shot(page, name, full=False):
    path = SHOT_DIR / name
    page.screenshot(path=str(path), full_page=full)
    print(f"  shot -> {path}")
    return str(path)


def shot_mobile_full(page, name):
    page.add_style_tag(content=".tabbar{position:static !important;transform:none !important;max-width:none !important;}")
    page.wait_for_timeout(120)
    path = SHOT_DIR / name
    page.screenshot(path=str(path), full_page=True)
    page.evaluate("() => { const ss=[...document.querySelectorAll('style')]; const s=ss.find(x=>x.textContent.includes('position:static !important;transform:none')); if (s) s.remove(); }")
    print(f"  shot -> {path}")
    return str(path)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="ko-KR")
        errors = []
        bad_responses = []

        def attach(page, tag):
            page.on("pageerror", lambda e: errors.append(f"{tag}:pageerror:{e}"))
            page.on("console", lambda m: errors.append(f"{tag}:console:{m.text}") if m.type == "error" else None)

            def on_resp(resp):
                try:
                    u = resp.url
                    if "favicon.ico" in u:
                        return
                    if resp.status >= 400:
                        bad_responses.append(f"{tag}:{resp.status}:{u}")
                except Exception:
                    pass
            page.on("response", on_resp)

        # ============================================================ 1) 루트(/) + HTTP 200
        print("\n[1] 루트(/) · 3개 진입 URL HTTP 확인")
        for label, u in (("메인", URL_MAIN), ("참여자", URL_TEAM), ("담당자", URL_ADMIN)):
            st = http_status(u)
            check(f"HTTP 200: {label} ({u})", st == 200, st)

        root = ctx.new_page()
        attach(root, "root")
        root.goto(URL_MAIN, wait_until="networkidle")
        check("루트: OneClip 타이틀", "OneClip" in root.title(), root.title())
        body = root.inner_text("body")
        check("루트: 참여자·담당자 바로가기 표시", "참여자 모바일" in body and "담당자 PC" in body)
        links = root.eval_on_selector_all("a", "els => els.map(e => e.getAttribute('href'))")
        check("루트: 상대 경로 바로가기 2개", "team/chungbaji/" in links and "admin/" in links, links)
        shot(root, "live_00_landing.png")
        root.close()

        # ============================================================ 2) 참여자 모바일
        # 같은 브라우저 컨텍스트(같은 localStorage)의 두 탭으로 참여자·담당자를 연다 — 실제 탭 전환 동기화 검증
        print("\n[2] 참여자 모바일 (team/chungbaji/)")
        mp = ctx.new_page()
        mp.set_viewport_size({"width": 390, "height": 844})
        attach(mp, "team")
        mp.goto(URL_TEAM, wait_until="networkidle")
        mp.wait_for_selector("[data-testid=remaining]", timeout=15000)
        check("홈: 남은 사업비 1,349,820원", "1,349,820" in mp.inner_text("[data-testid=remaining]"), mp.inner_text("[data-testid=remaining]"))
        check("홈: 전체 예산 3,000,000원", mp.inner_text("[data-testid=total-budget]") == "3,000,000원")
        check("홈: 등록 지출 1,650,180원", mp.inner_text("[data-testid=spent]") == "1,650,180원")
        check("홈: 집행률 55%", mp.inner_text("[data-testid=rate]") == "55%")
        check("홈: 확정 776,000 / 검토중 874,180", "776,000" in mp.inner_text("[data-testid=chip-confirmed]") and "874,180" in mp.inner_text("[data-testid=chip-reviewing]"))
        cats = {"다과비": "125,820", "재료비": "450,000", "인쇄제작비": "90,000", "강사비": "400,000", "행사운영비": "284,000"}
        ok_cats = all(v in mp.inner_text(f"[data-testid='cat-rem-{k}']") for k, v in cats.items())
        check("홈: 비목별 잔액 5개", ok_cats)
        check("홈: 확인할 자료 2건", "2건" in mp.inner_text("[data-testid=attention-card]"))
        check("홈: 정산 마감 D-23", mp.inner_text("[data-testid=dday]") == "D-23", mp.inner_text("[data-testid=dday]"))
        check("정적 모드: 브라우저 내장 저장소 사용", mp.evaluate("() => window.OneClipStatic && window.OneClipStatic.isStatic() && window.OneClipStatic.shouldUse()"))
        shot_mobile_full(mp, "live_01_participant_home.png")

        # 지출 상세 + 증빙 프리뷰(상대 경로 SVG 로드)
        mp.click("[data-testid=tab-expenses]")
        mp.wait_for_selector("[data-testid=expense-card-1]")
        check("지출내역: 8건", mp.locator("[data-testid^=expense-card-]").count() == 8)
        mp.click("[data-testid=expense-card-1]")
        mp.wait_for_selector("[data-testid=exp-status]")
        check("상세: 16품목·출석부 누락", mp.locator("[data-testid=items-table] tbody tr").count() == 16 and mp.is_visible("[data-testid=add-doc-attendance]"))
        mp.click("[data-action=toggle-doc]")
        mp.wait_for_selector(".preview-frame img")
        mp.wait_for_function("() => { const i = document.querySelector('.preview-frame img'); return i && i.complete && i.naturalWidth > 0; }", timeout=8000)
        src = mp.get_attribute(".preview-frame img", "src")
        check("상세: 증빙 SVG 프리뷰 로드(상대 경로)", "static/previews/test01_receipt.svg" in src and not src.startswith("/"), src)
        shot(mp, "live_02_participant_expense_detail.png")
        mp.click(".sheet-head [data-action=close-sheet]")
        mp.click("[data-testid=tab-home]")
        mp.wait_for_selector("[data-testid=btn-register]")

        # ============================================================ 3) 담당자 PC
        print("\n[3] 담당자 PC (admin/)")
        ap = ctx.new_page()
        ap.set_viewport_size({"width": 1280, "height": 800})
        attach(ap, "admin")
        ap.goto(URL_ADMIN, wait_until="networkidle")
        ap.wait_for_selector("[data-testid=kpi-total]", timeout=15000)
        counts = {s: ap.inner_text(f"[data-testid=kpi-{s}]").replace("\n", " ") for s in ("total", "done", "reviewing", "revision", "unsubmitted")}
        check("대시보드: 전체 60개", "60" in counts["total"], counts["total"])
        check("대시보드: 검토완료 38 / 검토대기 10 / 보완요청 7 / 미제출 5",
              all(x in counts[k] for k, x in (("done", "38"), ("reviewing", "10"), ("revision", "7"), ("unsubmitted", "5"))),
              counts)
        agg = ap.inner_text(".agg-row").replace("\n", " ")
        check("대시보드: 지원금 184,000,000 · 지출 126,220,180 · 잔액 57,779,820",
              "184,000,000원" in agg and "126,220,180원" in agg and "57,779,820원" in agg, agg[:120])
        check("대시보드: 집행률 68.6% vs 증빙 준비율 95.5%", "68.6%" in agg and "95.5%" in agg)
        check("대시보드: 60개 팀 행 렌더", ap.locator("#team-tbody tr").count() == 60, ap.locator("#team-tbody tr").count())
        check("대시보드: 실제 연결 청바지팀 최상단", "청바지팀" in ap.inner_text("#team-tbody tr:first-child") and "실제 연결" in ap.inner_text("#team-tbody tr:first-child"))
        shot(ap, "live_03_admin_dashboard.png", full=True)

        # 필터
        ap.click("[data-action=filter][data-filter=over_budget]")
        check("필터: 예산 초과 3팀", ap.locator("#team-tbody tr").count() == 3)
        ap.click("[data-action=filter][data-filter=attention]")
        check("필터: 확인 필요 19팀", ap.locator("#team-tbody tr").count() == 19)
        ap.click("[data-action=filter][data-filter=all]")
        ap.fill("#search", "청바지")
        check("검색: '청바지' 1팀", ap.locator("#team-tbody tr").count() == 1)
        ap.fill("#search", "")
        ap.wait_for_timeout(100)

        # 검토 화면 + 프리뷰
        ap.click("[data-testid=review-btn-chungbaji]")
        ap.wait_for_selector("[data-testid=review-team-status]")
        check("검토: 지출 탭 8건", ap.locator(".exp-tab").count() == 8)
        check("검토: 집행률 55% vs 증빙 준비율 91.7%", "55%" in ap.inner_text(".review-summary") and "91.7%" in ap.inner_text(".review-summary"))
        ap.click("[data-testid=exp-tab-1]")
        ap.wait_for_selector("[data-testid=preview-img]")
        ap.wait_for_function("() => { const i = document.querySelector('[data-testid=preview-img]'); return i && i.complete && i.naturalWidth > 0; }", timeout=8000)
        psrc = ap.get_attribute("[data-testid=preview-img]", "src")
        check("검토(TEST 01): 원본 영수증 SVG 프리뷰 로드", "static/previews/test01_receipt.svg" in psrc and not psrc.startswith("/"), psrc)
        right = ap.inner_text(".right-col")
        check("검토(TEST 01): 산출내역 16품목 + 출석부 누락 1건", ap.locator("[data-testid=review-items] tbody tr").count() == 17 and "1건 누락" in right)
        ap.click("[data-testid=exp-tab-4]")
        ap.wait_for_timeout(150)
        check("검토(TEST 02): 증빙 7건 연결", ap.locator(".doc-chip").count() == 7)
        ap.click(".doc-chip:has-text('비교견적서')")
        ap.wait_for_timeout(150)
        check("검토(TEST 02): 비교견적서 프리뷰 전환", "test02_quote.svg" in ap.get_attribute("[data-testid=preview-img]", "src"))
        ap.click("[data-testid=exp-tab-5]")
        ap.wait_for_timeout(150)
        check("검토(TEST 03): 이체 880,000 / 반영 800,000", ap.inner_text("[data-testid=review-reflected]") == "800,000원" and "880,000원" in ap.inner_text(".right-col"))
        ap.click("[data-testid=exp-tab-1]")
        ap.wait_for_timeout(150)
        shot(ap, "live_04_admin_review_test01.png")

        # ============================================================ 4) 내장 저장소 동기화 (같은 브라우저 탭 전환)
        print("\n[4] 브라우저 내장 저장소 동기화 (보완 요청 → 반영 → 자료 추가 → 검토 완료 → 확정)")
        ap.click("[data-testid=btn-request-revision]")
        ap.wait_for_selector("[data-testid=rev-form]")
        check("보완 요청 폼: 누락 항목 체크박스 자동 선택", ap.locator("[data-rev-item=attendance]").is_checked())
        ap.fill("[data-testid=rev-msg]", "참석자 출석부를 첨부해 주세요.")
        ap.click("[data-testid=rev-send]")
        ap.wait_for_selector("[data-testid=revision-sent-banner]", timeout=6000)
        wait_text(ap, "[data-testid=review-team-status]", "보완 요청")
        check("담당자: 보완 요청 상태 반영", "보완 요청" in ap.inner_text("[data-testid=review-team-status]"))

        mp.wait_for_selector("[data-testid=attention-1-revision]", timeout=9000)
        check("참여자: 보완 요청 홈 반영(3초 폴링)", "보완" in mp.inner_text("[data-testid=attention-1-revision]"))
        mp.click("[data-testid=attention-1-revision]")
        mp.wait_for_selector("[data-testid=revision-banner]")
        wait_text(mp, "[data-testid=exp-status]", "보완요청")
        check("참여자: 보완 요청 내용 표시", "참석자 출석부를 첨부해 주세요." in mp.inner_text("[data-testid=revision-banner]"))
        shot(mp, "live_05_participant_revision_requested.png")

        mp.evaluate("document.querySelector('#sheet').scrollTop = document.querySelector('[data-testid=add-doc-sample-attendance]').offsetTop - 300")
        mp.wait_for_timeout(120)
        mp.click("[data-testid=add-doc-sample-attendance]")
        mp.wait_for_function("() => { const el = document.querySelector('[data-testid=exp-status]'); return el && el.textContent.includes('검토중'); }", timeout=8000)
        check("참여자: 출석부 추가 후 검토중 복귀", mp.locator("[data-testid=revision-banner]").count() == 0)

        ap.wait_for_selector("[data-testid=participant-updated-banner]", timeout=9000)
        check("담당자: '참여자 수정됨' 배너 표시", "변경된 자료만" in ap.inner_text("[data-testid=participant-updated-banner]"))
        shot(ap, "live_06_admin_participant_updated.png")
        ap.click("[data-testid=btn-confirm]")
        ap.wait_for_function("() => { const b = document.querySelector('[data-testid=btn-confirm]'); return b && b.disabled; }", timeout=6000)
        ap.wait_for_timeout(300)
        check("담당자: 검토 완료(확정) 처리", "검토 완료(확정)" in ap.inner_text(".right-col"))

        mp.wait_for_function("() => { const el = document.querySelector('[data-testid=exp-status]'); return el && el.textContent.includes('확정'); }", timeout=9000)
        check("참여자: 확정 반영", "확정" in mp.inner_text("[data-testid=exp-status]"))
        shot(mp, "live_07_participant_confirmed.png")
        mp.click(".sheet-head [data-action=close-sheet]")
        check("확정 후 잔액 유지(1,349,820원)", "1,349,820" in mp.inner_text("[data-testid=remaining]"))

        # ============================================================ 5) 지출 등록 → 잔액 재계산
        print("\n[5] 지출 등록(인식 결과·예산 초과 경고) → 잔액·집행률 재계산")
        mp.click("[data-testid=btn-register]")
        mp.click("[data-testid=reg-sample]")
        mp.wait_for_selector("[data-testid=reg-submit]", timeout=6000)
        check("등록: 인식 결과 74,180원 · 16품목 · 다과비 자동 선택",
              mp.input_value("[data-testid=reg-total]") == "74180" and mp.locator("[data-testid=reg-items] .ritem").count() == 16 and mp.input_value("[data-testid=reg-category]") != "")
        check("등록: 미리보기 등록 후 잔액 51,640원", "51,640" in mp.inner_text("[data-testid=reg-after]"))
        mp.fill("[data-testid=reg-reflected]", "200000")
        mp.wait_for_timeout(150)
        check("등록: 예산 초과 경고", "초과" in mp.inner_text("[data-testid=reg-preview-msg]"), mp.inner_text("[data-testid=reg-preview-msg]")[:50])
        mp.fill("[data-testid=reg-reflected]", "74180")
        mp.wait_for_timeout(150)
        shot(mp, "live_08_participant_register_review.png")
        mp.click("[data-testid=reg-submit]")
        mp.wait_for_function("() => { const el = document.querySelector('[data-testid=remaining]'); return el && el.textContent.includes('1,275,640'); }", timeout=8000)
        check("등록 후: 남은 사업비 1,275,640원", "1,275,640" in mp.inner_text("[data-testid=remaining]"))
        check("등록 후: 다과비 잔액 51,640원", "51,640" in mp.inner_text("[data-testid='cat-rem-다과비']"))
        check("등록 후: 확인할 자료 3건", "3건" in mp.inner_text("[data-testid=attention-card]"))
        shot_mobile_full(mp, "live_09_participant_after_register.png")

        ap.click("[data-testid=btn-back]")
        ap.wait_for_selector("[data-testid=kpi-total]")
        ap.wait_for_function("() => { const r = document.querySelector('[data-testid=team-row-chungbaji]'); return r && r.textContent.includes('변경분 제출됨'); }", timeout=9000)
        row = ap.inner_text("[data-testid=team-row-chungbaji]").replace("\n", " ")
        check("담당자 대시보드: 신규 등록 반영(1,724,360 · 57.5%)", "1,724,360" in row and "57.5%" in row, row[:120])
        shot(ap, "live_10_admin_dashboard_after_register.png", full=True)

        # ============================================================ 6) 데모 초기화
        print("\n[6] 데모 데이터 초기화")
        ap.once("dialog", lambda d: d.accept())
        ap.click("[data-action=reset-demo]")
        ap.wait_for_function("() => { const r = document.querySelector('[data-testid=team-row-chungbaji]'); return r && r.textContent.includes('1,650,180'); }", timeout=9000)
        row2 = ap.inner_text("[data-testid=team-row-chungbaji]").replace("\n", " ")
        check("초기화: 청바지팀 지출 1,650,180원 복귀", "1,650,180" in row2, row2[:100])
        mp.reload(wait_until="networkidle")
        mp.wait_for_selector("[data-testid=remaining]", timeout=10000)
        check("초기화: 참여자 홈 1,349,820원 복귀", "1,349,820" in mp.inner_text("[data-testid=remaining]"))
        shot(ap, "live_11_admin_dashboard_after_reset.png")

        # ============================================================ 7) 오류/404
        real_errors = [e for e in errors if "favicon" not in e]
        check("콘솔/페이지 오류 없음", len(real_errors) == 0, "; ".join(real_errors[:3]))
        check("네트워크 404/오류 없음", len(bad_responses) == 0, "; ".join(bad_responses[:3]))

        browser.close()

    passed = sum(1 for r in RESULTS if r["ok"])
    failed = [r for r in RESULTS if not r["ok"]]
    out = {"base": BASE, "total": len(RESULTS), "passed": passed, "failed": len(failed), "results": RESULTS}
    (SHOT_DIR / "verify-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== PAGES E2E 결과: {passed}/{len(RESULTS)} 통과, {len(failed)} 실패 (base={BASE}) ===")
    if failed:
        for f in failed:
            print("  FAILED:", f["name"], "|", f["detail"])
        sys.exit(1)


if __name__ == "__main__":
    main()
