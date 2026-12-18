"""원본 증빙 프리뷰(데모용 SVG) 생성 — public/previews/*.svg"""
from pathlib import Path
import html

OUT = Path(__file__).resolve().parent / "public" / "previews"
OUT.mkdir(parents=True, exist_ok=True)
FONT = "'Noto Sans KR','Apple SD Gothic Neo','Malgun Gothic',sans-serif"


def esc(s):
    return html.escape(str(s))


def svg_wrap(w, h, body, bg="#ffffff"):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<rect width="{w}" height="{h}" fill="#eef2f7"/>
<rect x="14" y="14" width="{w-28}" height="{h-28}" rx="10" fill="{bg}" stroke="#d7dee8"/>
{body}
</svg>'''


def doc_base(title, subtitle, rows, stamp=None, accent="#1d4ed8", w=640, h=860):
    b = []
    b.append(f'<text x="{w/2}" y="74" text-anchor="middle" font-family="{FONT}" font-size="26" font-weight="700" fill="#0f172a">{esc(title)}</text>')
    b.append(f'<text x="{w/2}" y="102" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#64748b">{esc(subtitle)}</text>')
    b.append(f'<line x1="50" y1="122" x2="{w-50}" y2="122" stroke="#cbd5e1" stroke-width="2"/>')
    y = 158
    for r in rows:
        kind = r[0]
        if kind == "kv":
            _, k, v, *rest = r
            bold = rest[0] if rest else False
            b.append(f'<text x="56" y="{y}" font-family="{FONT}" font-size="14" fill="#64748b">{esc(k)}</text>')
            b.append(f'<text x="{w-56}" y="{y}" text-anchor="end" font-family="{FONT}" font-size="{16 if bold else 14}" font-weight="{"700" if bold else "500"}" fill="#0f172a">{esc(v)}</text>')
            y += 34
        elif kind == "hr":
            b.append(f'<line x1="56" y1="{y-8}" x2="{w-56}" y2="{y-8}" stroke="#e2e8f0"/>')
            y += 14
        elif kind == "head":
            b.append(f'<text x="56" y="{y}" font-family="{FONT}" font-size="13" fill="#94a3b8">{esc(r[1])}</text>')
            y += 26
        elif kind == "total":
            _, k, v = r
            b.append(f'<rect x="44" y="{y-24}" width="{w-88}" height="52" rx="10" fill="#eff6ff" stroke="#bfdbfe"/>')
            b.append(f'<text x="62" y="{y+8}" font-family="{FONT}" font-size="16" font-weight="700" fill="#1e3a8a">{esc(k)}</text>')
            b.append(f'<text x="{w-62}" y="{y+10}" text-anchor="end" font-family="{FONT}" font-size="24" font-weight="800" fill="{accent}">{esc(v)}</text>')
            y += 70
    if stamp:
        b.append(f'<g transform="translate({w-190},{h-150}) rotate(-12)"><rect x="0" y="0" width="150" height="44" rx="8" fill="none" stroke="#dc2626" stroke-width="3"/><text x="75" y="29" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="800" fill="#dc2626">{esc(stamp)}</text></g>')
    b.append(f'<text x="{w/2}" y="{h-32}" text-anchor="middle" font-family="{FONT}" font-size="11" fill="#94a3b8">OneClip 프로토타입 데모용 문서 (개인정보 미포함)</text>')
    return svg_wrap(w, h, "\n".join(b))


# 1) TEST 01 롯데마트 영수증 (16품목)
from seed import TEST01_ITEMS  # noqa: E402

lines = []
h = 380 + len(TEST01_ITEMS) * 27 + 190
lines.append(f'<text x="240" y="64" text-anchor="middle" font-family="{FONT}" font-size="24" font-weight="800" fill="#0f172a">영수증</text>')
lines.append(f'<text x="240" y="94" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="700" fill="#334155">롯데마트 광복점</text>')
lines.append(f'<text x="240" y="118" text-anchor="middle" font-family="{FONT}" font-size="12" fill="#64748b">2026-12-15 14:32  ·  카드결제  ·  POS 03</text>')
lines.append('<line x1="30" y1="136" x2="450" y2="136" stroke="#cbd5e1" stroke-width="2"/>')
lines.append(f'<text x="34" y="160" font-family="{FONT}" font-size="12" fill="#94a3b8">품목</text>')
lines.append(f'<text x="290" y="160" text-anchor="end" font-family="{FONT}" font-size="12" fill="#94a3b8">단가×수량</text>')
lines.append(f'<text x="360" y="160" text-anchor="end" font-family="{FONT}" font-size="12" fill="#94a3b8">금액</text>')
lines.append(f'<text x="446" y="160" text-anchor="end" font-family="{FONT}" font-size="12" fill="#94a3b8">할인</text>')
y = 186
for i, it in enumerate(TEST01_ITEMS, 1):
    lines.append(f'<text x="34" y="{y}" font-family="{FONT}" font-size="13" fill="#0f172a">{i:02d} {esc(it["name"])}</text>')
    lines.append(f'<text x="290" y="{y}" text-anchor="end" font-family="{FONT}" font-size="12" fill="#475569">{it["unit"]:,}×{it["qty"]}</text>')
    lines.append(f'<text x="360" y="{y}" text-anchor="end" font-family="{FONT}" font-size="13" fill="#0f172a">{it["amount"]:,}</text>')
    lines.append(f'<text x="446" y="{y}" text-anchor="end" font-family="{FONT}" font-size="13" fill="#dc2626">{-it["discount"] if it["discount"] else "-":,}</text>' if it["discount"] else f'<text x="446" y="{y}" text-anchor="end" font-family="{FONT}" font-size="13" fill="#94a3b8">-</text>')
    y += 27
    if it["note"]:
        lines.append(f'<text x="52" y="{y-4}" font-family="{FONT}" font-size="11" fill="#2563eb">{esc(it["note"])}</text>')
        y += 16
y += 6
lines.append(f'<line x1="30" y1="{y-16}" x2="450" y2="{y-16}" stroke="#cbd5e1" stroke-width="2"/>')
y += 12
for k, v, color in [("합계 (할인 전)", "92,140원", "#0f172a"), ("할인 합계", "-17,960원", "#dc2626")]:
    lines.append(f'<text x="34" y="{y}" font-family="{FONT}" font-size="15" fill="#334155">{k}</text>')
    lines.append(f'<text x="446" y="{y}" text-anchor="end" font-family="{FONT}" font-size="15" font-weight="600" fill="{color}">{v}</text>')
    y += 30
lines.append(f'<rect x="26" y="{y-14}" width="428" height="54" rx="10" fill="#eff6ff" stroke="#bfdbfe"/>')
lines.append(f'<text x="40" y="{y+20}" font-family="{FONT}" font-size="17" font-weight="800" fill="#1e3a8a">최종 결제금액</text>')
lines.append(f'<text x="440" y="{y+22}" text-anchor="end" font-family="{FONT}" font-size="26" font-weight="800" fill="#1d4ed8">74,180원</text>')
y += 76
lines.append(f'<text x="240" y="{h-56}" text-anchor="middle" font-family="{FONT}" font-size="12" fill="#64748b">품목 16건 · 1+1 행사 3건 · 행사 할인 5건</text>')
lines.append(f'<text x="240" y="{h-34}" text-anchor="middle" font-family="{FONT}" font-size="11" fill="#94a3b8">OneClip 프로토타입 데모용 문서 (개인정보 미포함)</text>')
(OUT / "test01_receipt.svg").write_text(svg_wrap(480, h, "\n".join(lines)), encoding="utf-8")

# 2) TEST 02
(OUT / "test02_transfer.svg").write_text(doc_base("이체확인증", "2026-12-02 10:14  ·  계좌이체 완료", [
    ("kv", "받는 분", "한빛기획", True),
    ("kv", "입금 계좌", "***-***-*****12"),
    ("kv", "이체 금액", "100,000 원", True),
    ("kv", "수수료", "0 원"),
    ("hr",),
    ("kv", "거래 구분", "전자금융 이체"),
    ("kv", "거래 번호", "T20261202-000181"),
    ("total", "이체 금액", "100,000원"),
], stamp="이체완료"), encoding="utf-8")

(OUT / "test02_taxinvoice.svg").write_text(doc_base("세금계산서", "2026-12-02  ·  공급자: 한빛기획", [
    ("kv", "공급자", "한빛기획 (사업자번호 ***-**-*****)"),
    ("kv", "공급받는자", "청바지팀"),
    ("hr",),
    ("kv", "품목", "X배너 제작 (800×1800)"),
    ("kv", "공급가액", "90,909 원"),
    ("kv", "세액 (10%)", "9,091 원"),
    ("total", "합계금액", "100,000원"),
], stamp="발행"), encoding="utf-8")

(OUT / "test02_quote.svg").write_text(doc_base("비교견적서", "2026-12-01  ·  공급자: 올인광고", [
    ("kv", "견적 품목", "X배너 제작 (800×1800)"),
    ("kv", "수량", "1개"),
    ("kv", "단가", "121,000 원"),
    ("kv", "견적 유효기간", "2026-12-31"),
    ("total", "견적 금액", "121,000원"),
], accent="#64748b"), encoding="utf-8")

# 3) TEST 03
(OUT / "test03_taxinvoice.svg").write_text(doc_base("세금계산서", "2026-12-10  ·  공급자: 스튜디오 디자인랩", [
    ("kv", "공급자", "스튜디오 디자인랩 (사업자번호 ***-**-*****)"),
    ("kv", "공급받는자", "청바지팀"),
    ("hr",),
    ("kv", "품목", "홍보 디자인 개발 용역"),
    ("kv", "공급가액", "800,000 원"),
    ("kv", "세액 (10%)", "80,000 원"),
    ("total", "합계금액", "880,000원"),
], stamp="발행"), encoding="utf-8")

(OUT / "test03_quote.svg").write_text(doc_base("견적서", "2026-12-08  ·  공급자: 스튜디오 디자인랩", [
    ("kv", "견적 품목", "홍보 디자인 개발 용역"),
    ("kv", "공급가액", "800,000 원"),
    ("kv", "부가세 (10%)", "80,000 원"),
    ("total", "견적 금액", "880,000원"),
], accent="#64748b"), encoding="utf-8")

(OUT / "test03_transfer.svg").write_text(doc_base("이체확인증", "2026-12-10 15:02  ·  계좌이체 완료", [
    ("kv", "받는 분", "스튜디오 디자인랩", True),
    ("kv", "입금 계좌", "***-***-*****45"),
    ("kv", "이체 금액", "880,000 원", True),
    ("kv", "수수료", "0 원"),
    ("hr",),
    ("kv", "적요", "홍보 디자인 개발비"),
    ("kv", "거래 번호", "T20261210-000442"),
    ("total", "이체 금액", "880,000원"),
], stamp="이체완료"), encoding="utf-8")

# 4) 공통 문서 프리뷰
(OUT / "generic_receipt.svg").write_text(doc_base("카드영수증", "가맹점 · 거래일 · 결제금액", [
    ("kv", "결제수단", "신용카드"),
    ("kv", "승인 구분", "일시불"),
    ("total", "결제금액", "영수증 금액"), ("hr",),
    ("head", "품목·단가·수량은 추출 결과에서 확인"),
], w=480, h=640), encoding="utf-8")

(OUT / "generic_taxinvoice.svg").write_text(doc_base("세금계산서", "공급자 · 공급받는자 · 공급가액 / 세액", [
    ("kv", "공급가액", "- 원"), ("kv", "세액", "- 원"), ("total", "합계금액", "- 원"),
], h=640), encoding="utf-8")

(OUT / "generic_quote.svg").write_text(doc_base("견적서 · 청구서", "공급자 · 품목 · 금액", [
    ("kv", "품목", "-"), ("kv", "금액", "- 원"), ("total", "합계", "- 원"),
], h=640, accent="#64748b"), encoding="utf-8")

(OUT / "generic_transfer.svg").write_text(doc_base("이체확인증", "받는 분 · 이체 금액 · 거래일", [
    ("kv", "받는 분", "-"), ("kv", "이체 금액", "- 원"), ("total", "이체 금액", "- 원"),
], h=640, stamp="이체완료"), encoding="utf-8")

(OUT / "generic_statement.svg").write_text(doc_base("거래명세서 · 납품서", "공급자 · 품목 · 수량 · 금액", [
    ("kv", "품목", "-"), ("kv", "수량", "-"), ("total", "합계", "- 원"),
], h=640, accent="#64748b"), encoding="utf-8")

(OUT / "generic_attendance.svg").write_text(doc_base("참석자 출석부", "일시 · 장소 · 참석자 서명란", [
    ("kv", "일시", "2026-12-15"), ("kv", "장소", "부산청년학교 교육실"),
    ("hr",), ("head", "참석자 (이름 / 서명)"),
    ("kv", "1", "참석자 A  ✓"), ("kv", "2", "참석자 B  ✓"), ("kv", "3", "참석자 C  ✓"),
    ("kv", "4", "참석자 D  ✓"), ("kv", "5", "참석자 E  ✓"), ("kv", "…", "총 12명 참석"),
], h=760), encoding="utf-8")

(OUT / "generic_photo.svg").write_text(svg_wrap(640, 520, f'''
<rect x="14" y="14" width="612" height="492" rx="10" fill="#f8fafc" stroke="#d7dee8"/>
<rect x="60" y="70" width="520" height="300" rx="14" fill="#e2e8f0"/>
<circle cx="180" cy="160" r="34" fill="#cbd5e1"/>
<path d="M90 350 L250 210 L340 300 L410 240 L550 350 Z" fill="#cbd5e1"/>
<text x="320" y="430" text-anchor="middle" font-family="{FONT}" font-size="18" font-weight="700" fill="#475569">증빙 사진</text>
<text x="320" y="460" text-anchor="middle" font-family="{FONT}" font-size="12" fill="#94a3b8">프로토타입 데모용 이미지</text>
'''), encoding="utf-8")

(OUT / "generic_doc.svg").write_text(doc_base("증빙 서류", "제출된 문서", [
    ("kv", "문서 유형", "-"), ("kv", "제출일", "-"), ("hr",),
    ("head", "원본 파일은 2차에서 Supabase Storage에 저장됩니다."),
], h=640, accent="#64748b"), encoding="utf-8")

print("previews written:", len(list(OUT.glob("*.svg"))))
