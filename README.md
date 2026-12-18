# OneClip(원클립) — Prototype v0.2 (SD1 핵심 기능 실증 · 1차 화면 프로토타입)

소규모 지원사업 참여팀의 정산 행정 노동을 줄이는 웹앱 프로토타입입니다.
**로컬 실행 전용 · 외부 API 호출 없음 · SQLite 기반 · 다른 프로젝트(PIU/신청큐브/seedlens)와 완전 분리된 신규 독립 폴더**입니다.

## 실행 방법

```bash
cd oneclip-prototype
./serve.sh                # 기본 포트 5060 → http://127.0.0.1:5060
./serve.sh 5080           # 포트 변경 시 (Chrome은 5060(SIP) 포트를 차단하므로, Chrome에서 안 열리면 5080 사용)
```

> 참고: Chromium/Chrome은 5060을 SIP 포트로 보고 `ERR_UNSAFE_PORT`로 차단합니다. 기본 포트는 요구사항대로 5060으로 두었고, E2E 스크립트는 `--explicitly-allowed-ports=5060` 플래그로 검증합니다. 일반 Chrome 창에서 열 때는 `./serve.sh 5080` 후 `http://127.0.0.1:5080/...`을 사용하세요.

- 참여자 모바일 웹앱: <http://127.0.0.1:5060/team/chungbaji>
- 담당자 PC 관리자 웹: <http://127.0.0.1:5060/admin>
- 안내 페이지: <http://127.0.0.1:5060/>
- 데이터 초기화: `python3 seed.py` 또는 관리자 화면 좌측 하단 "데모 데이터 초기화"

## 1차 프로토타입에 들어간 것

### 참여자 모바일 웹앱 (`/team/chungbaji`, 390×844 기준 · 화이트+블루 · 카드형 · 하단 3탭)

- **홈**: 남은 사업비 1,349,820원 · 전체 예산 3,000,000원 · 등록 지출 1,650,180원 · 집행률 55%
  - 확정 776,000원 / 검토중 874,180원 구분 표시
  - 비목별 남은 금액(다과비 125,820 / 재료비 450,000 / 인쇄제작비 90,000 / 강사비 400,000 / 행사운영비 284,000) — 탭하면 예산·사용내역·잔액·사용 기준·필요 증빙 표시
  - 확인할 자료 2건(출석부·결과물 사진 누락), 정산 마감 D-23
- **지출등록 모달**: 카메라 / 갤러리 / 파일(JPG·PNG·PDF) + `잘 모르겠어요. 자료부터 등록할게요.`
  - 인식 결과 확인(가맹점·거래일자·결제수단·16품목 산출내역·할인·1+1) — 품목·단가·수량·할인 직접 수정 가능
  - 등록 전후 잔액 미리보기(다과비 125,820 → 51,640 등), 예산 초과 경고(자동 비목 변경·임의 인정 없음), 결제금액 vs 사업비 반영금액 구분
  - 프로토타입에서는 파일을 고르면 TEST 01 인식 결과 예시가 채워집니다(실제 OCR은 3차).
- **지출내역**: 전체/검토중/확정/보완요청 필터, 지출 상세(지출정보·산출내역·연결된 증빙자료 프리뷰·증빙 체크리스트·"왜 필요한가요?"·잔액)
- **제출**: 제출 현황, 누락 증빙 건수, 증빙 준비율, 최종 제출 / 변경분 재제출, 보완 요청 확인

### 담당자 PC 관리자 웹 (`/admin`, 1280×800 기준)

- **대시보드**: 전체 60개 팀(실제 연결 1팀 청바지팀 + 가상 59팀)
  - 검토 완료 38 / 검토 대기 10 / 보완 요청 7 / 미제출 5
  - 전체 지원금 · 전체 등록 지출 · 예상 잔액 · 사업비 집행률 vs 증빙자료 준비율 **분리 표시**
  - 확인 필요(19) / 예산 초과(3) / 증빙 누락(13) / 장기간 미등록(4) / 마감 임박 미제출(5) 필터, 검색
- **검토 화면**: 좌측 원본 증빙 프리뷰(문서 전환) + 우측 지출정보/산출내역/증빙 확인 결과/보완 요청 내용
  - `[보완 요청]` → 참여자 화면에 즉시 반영(3초 폴링 공유 DB)
  - 참여자가 자료 추가 → 참여자 수정됨·변경분 표시 → 담당자 `[검토 완료]` → 참여자 화면 "확정"

### 테스트 데이터

| 번호 | 내용 | 상태 |
|---|---|---|
| 001 | TEST 01 다과비 — 롯데마트 광복점, 할인 전 92,140 / 할인 17,960 / 결제 74,180, 16개 품목 (1+1 3건·할인 5건) | 검토중 (출석부 누락) |
| 004 | TEST 02 X배너 제작 — 100,000원, 비교견적 121,000원, 증빙 7건을 1건 지출로 연결 | 확정 |
| 005 | TEST 03 홍보 디자인 — 이체 880,000원 / 공급가 800,000원·부가세 80,000원 제외 반영 | 검토중 (결과물 사진 누락) |

그 외 다과비·재료비·인쇄제작비·강사비·행사운영비 내역 5건 포함 총 8건.

## GitHub Pages 정적 배포

**라이브**: <https://bt8883k-droid.github.io/oneclip-prototype/>
- 메인(바로가기): <https://bt8883k-droid.github.io/oneclip-prototype/>
- 참여자 모바일: <https://bt8883k-droid.github.io/oneclip-prototype/team/chungbaji/>
- 담당자 PC: <https://bt8883k-droid.github.io/oneclip-prototype/admin/>

GitHub Pages에는 Python 백엔드가 없으므로, `public/js/backend.js`가 `server.py`+SQLite와 **동일한 API 경로·응답 계약**을
브라우저 내장 `localStorage` + 시드 JSON(`static/data/seed-data.json`)으로 구현합니다.
`team.js`/`admin.js`의 `api()`는 정적 호스팅 환경(`github.io`, `file:`, 또는 `/api/...` 응답이 JSON이 아닐 때)에서
이 내장 저장소로 **자동 폴백**합니다. 로컬 서버(`./serve.sh`)에서는 기존 fetch 경로가 그대로 사용됩니다.

- 정적 빌드: `python3 build_pages.py` → `dist-pages/` 생성 (`index.html`, `team/chungbaji/index.html`, `admin/index.html`, `static/...`)
- 모든 자산·링크는 `/oneclip-prototype/` 서브패스에서 동작하도록 상대 경로로 생성됩니다(원본 증빙 SVG 프리뷰 포함).
- 브랜치: `main` = 전체 소스, `gh-pages` = `dist-pages/` 빌드 결과물 루트( GitHub Pages 소스).
- ⚠️ 정적 모드에서는 서버가 없으므로 **폰↔PC 실시간 동기화는 되지 않습니다**(2차 Supabase 연결 시 지원).
  같은 브라우저의 참여자 탭과 담당자 탭은 같은 `localStorage`를 공유해 3초 폴링으로 서로 반영됩니다.
- 라이브 검증: `PAGES_BASE=https://bt8883k-droid.github.io/oneclip-prototype python3 tests/e2e_pages.py`

## 폴더 구조

```
oneclip-prototype/
├── serve.sh            로컬 실행 스크립트 (http://127.0.0.1:5060)
├── server.py           HTTP 서버 + JSON API (Python 표준 라이브러리)
├── db.py               SQLite 스키마 · 체크리스트 규칙 · 집계
├── seed.py             시드 데이터 (청바지팀 + 가상 59팀)
├── make_previews.py    데모용 원본 증빙 프리뷰 SVG 생성
├── build_pages.py      GitHub Pages 정적 빌드 → dist-pages/
├── public/
│   ├── index.html      진입 안내
│   ├── team.html       참여자 모바일 웹앱
│   ├── admin.html      담당자 PC 관리자 웹
│   ├── css/team.css, admin.css
│   ├── js/team.js, admin.js, backend.js(정적 모드 내장 저장소)
│   └── previews/*.svg  영수증·세금계산서·이체확인증 등 프리뷰
├── dist-pages/         정적 빌드 결과물 (gh-pages 브랜치 루트로 푸시)
├── data/oneclip.db     SQLite (실행 시 생성)
├── tests/e2e.py        로컬 Playwright E2E 검증 + 스크린샷
├── tests/e2e_pages.py  GitHub Pages 라이브 Playwright 검증
└── screenshots/        E2E 캡처
```

## 2차 이후 확장 (Supabase / Vercel 이식 메모)

- 현재 `db.py`의 테이블(program, teams, categories, expenses, activity)은 Supabase Postgres로 그대로 이식 가능한 평면 구조이며, 팀별 접근은 `teams.token`(전용 링크) + RLS(`team_id`)로 분리합니다.
- 원본 파일은 1차 프로토타입에서 파일명 메타데이터만 저장합니다. 2차에서 Supabase Storage에 저장하고 서명 URL로만 조회합니다.
- API 경로(`/api/team/:slug`, `/api/expenses/:id/...`, `/api/admin/...`)는 Next.js Route Handler로 대응됩니다.
- 실제 OCR(3차), 지출결의서·A4 PDF 합본(4차)은 아직 포함하지 않았습니다.

## E2E 검증

```bash
./serve.sh &                     # 서버 실행 후
python3 tests/e2e.py             # 모바일/PC 스크린샷 + 보완 요청 ↔ 참여자 상태 동기화 검증
```
