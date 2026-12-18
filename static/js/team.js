/* OneClip — 참여자 모바일 웹앱 (프로토타입 v0.2) */
const SLUG = (() => {
  // 로컬: /team/chungbaji · GitHub Pages: /oneclip-prototype/team/chungbaji/
  const segs = location.pathname.split('/').filter(Boolean);
  if (segs.length && segs[segs.length - 1] === 'index.html') segs.pop();
  const i = segs.lastIndexOf('team');
  return (i >= 0 && segs[i + 1]) ? segs[i + 1] : 'chungbaji';
})();
const CFG = window.ONECLIP_CONFIG || {};
const BASE = CFG.base || '/';
const asset = p => BASE + 'static/' + String(p || '').replace(/^\/+/, '');
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
const num = n => Number(n || 0).toLocaleString('ko-KR');
const won = n => num(n) + '원';
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const CAT_COLORS = {
  '다과비': { bg: '#fff7ed', fg: '#ea580c', ico: '☕' },
  '재료비': { bg: '#ecfdf5', fg: '#059669', ico: '🧵' },
  '인쇄제작비': { bg: '#eff6ff', fg: '#2563eb', ico: '🖨' },
  '강사비': { bg: '#f5f3ff', fg: '#7c3aed', ico: '🎓' },
  '행사운영비': { bg: '#fdf2f8', fg: '#db2777', ico: '🎪' },
};
const catColor = name => CAT_COLORS[name] || { bg: '#f1f5f9', fg: '#475569', ico: '📁' };

const DOC_LABELS = {
  card_receipt: '카드영수증', tax_invoice: '세금계산서', quote: '견적서', compare_quote: '비교견적서',
  transfer: '이체확인증', statement: '거래명세서', delivery_note: '납품서', biz_license: '사업자등록증',
  item_photo: '구입물품 사진', result_photo: '결과물 사진', design_sheet: '디자인 시안', invoice: '강사료 청구서',
  attendance: '참석자 출석부', event_photo: '행사 사진',
};
const DOC_PREVIEW = {
  card_receipt: 'previews/generic_receipt.svg', tax_invoice: 'previews/generic_taxinvoice.svg',
  quote: 'previews/generic_quote.svg', compare_quote: 'previews/generic_quote.svg',
  transfer: 'previews/generic_transfer.svg', statement: 'previews/generic_statement.svg',
  delivery_note: 'previews/generic_statement.svg', biz_license: 'previews/generic_doc.svg',
  item_photo: 'previews/generic_photo.svg', result_photo: 'previews/generic_photo.svg',
  design_sheet: 'previews/generic_photo.svg', invoice: 'previews/generic_quote.svg',
  attendance: 'previews/generic_attendance.svg', event_photo: 'previews/generic_photo.svg',
};

/* TEST 01 예시 인식 결과 (프로토타입: 실제 OCR 대신 사용되는 샘플) */
const SAMPLE = {
  merchant: '롯데마트 광복점', date: '2026-12-15', payment: '카드', memo: '2026년 12월 정기모임 다과 (참석 12명)',
  docType: 'card_receipt', docLabel: '카드영수증', docPreview: 'previews/test01_receipt.svg',
  suggestedCategory: '다과비', suggestReason: '카드영수증 품목 16건이 식음료(다과)에 해당합니다.',
  items: [
    { name: '생수 500ml(6입)', unit: 3480, qty: 2, discount: 1000, note: '행사 할인' },
    { name: '과자 모둠', unit: 4980, qty: 2, discount: 1520, note: '행사 할인' },
    { name: '컵라면(5입)', unit: 4480, qty: 1, discount: 1000, note: '행사 할인' },
    { name: '사각김밥', unit: 1200, qty: 10, discount: 0, note: '' },
    { name: '바나나 1.5kg', unit: 3980, qty: 1, discount: 0, note: '' },
    { name: '귤(봉)', unit: 5980, qty: 1, discount: 0, note: '' },
    { name: '요구르트 8입', unit: 4800, qty: 1, discount: 1200, note: '행사 할인' },
    { name: '종이컵 200개', unit: 2480, qty: 1, discount: 0, note: '' },
    { name: '접시 100개', unit: 1980, qty: 1, discount: 0, note: '' },
    { name: '냅킨 400매', unit: 2180, qty: 1, discount: 0, note: '' },
    { name: '커피믹스 50개입', unit: 7500, qty: 1, discount: 0, note: '' },
    { name: '초코파이 12입', unit: 5980, qty: 2, discount: 5980, note: '1+1 (1개 무료)' },
    { name: '감자칩', unit: 3980, qty: 2, discount: 3980, note: '1+1 (1개 무료)' },
    { name: '쌀과자', unit: 2980, qty: 1, discount: 800, note: '행사 할인' },
    { name: '사이다 1.5L', unit: 2480, qty: 2, discount: 2480, note: '1+1 (1개 무료)' },
    { name: '도시락김', unit: 1980, qty: 1, discount: 0, note: '' },
  ],
};

const S = {
  data: null, tab: 'home', sheet: null, filter: 'all', editMode: false, editDraft: null,
  whyOpen: {}, previewDoc: {}, confirmSubmit: false, reg: null, recognizing: false,
  pollSig: '', pendingDoc: null, busy: false,
};

let toastTimer = null;
function toast(msg) {
  const el = $('#toast');
  el.textContent = msg;
  el.classList.remove('hidden');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add('hidden'), 2600);
}

async function api(path, opts = {}) {
  // 정적 호스팅(GitHub Pages / file: 등)에서는 브라우저 내장 저장소(localStorage + 시드 JSON)로 자동 폴백
  if (window.OneClipStatic && window.OneClipStatic.shouldUse()) {
    return window.OneClipStatic.request(path, opts);
  }
  try {
    const res = await fetch(BASE.replace(/\/$/, '') + path, {
      method: opts.method || 'GET',
      headers: { 'Content-Type': 'application/json' },
      body: opts.body ? JSON.stringify(opts.body) : undefined,
      cache: 'no-store',
    });
    const ctype = res.headers.get('content-type') || '';
    if (!ctype.includes('application/json') && window.OneClipStatic && window.OneClipStatic.available()) {
      // 서버(Python API)가 없는 정적 호스팅: 404 HTML 대신 내장 저장소로 폴백
      return window.OneClipStatic.request(path, opts);
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.message || data.error || '요청을 처리하지 못했습니다.');
    return data;
  } catch (err) {
    if (err && err.status === undefined && window.OneClipStatic && window.OneClipStatic.available()) {
      return window.OneClipStatic.request(path, opts);
    }
    throw err;
  }
}

function sigOf(d) {
  return JSON.stringify({
    b: d.budget, e: d.evidence, a: d.attention_count,
    ad: d.attention.map(x => [x.expense_id, x.label, x.message]),
    t: [d.team.status, d.team.submitted_at, d.team.needs_resubmit],
    x: d.expenses.map(e => [e.id, e.status, e.participant_updated_at, e.missing_count]),
  });
}

async function load() {
  try {
    const d = await api(`/api/team/${SLUG}`);
    S.data = d;
    S.pollSig = sigOf(d);
    render();
  } catch (err) {
    $('#view').innerHTML = `<div class="card"><b>팀 정보를 불러오지 못했습니다.</b><p class="muted small">${esc(err.message)}</p></div>`;
  }
}

async function poll() {
  try {
    const sm = await api(`/api/team/${SLUG}/summary`);
    const sig = JSON.stringify({
      b: sm.budget, e: sm.evidence, a: sm.attention_count,
      ad: sm.attention.map(x => [x.expense_id, x.label, x.message]),
      t: [sm.team.status, sm.team.submitted_at, sm.team.needs_resubmit],
      x: sm.expenses.map(e => [e.id, e.status, e.participant_updated_at, e.missing_count]),
    });
    if (sig !== S.pollSig) {
      if (S.editMode) { S.pollSig = sig; return; }
      await load();
    }
  } catch (e) { /* 폴링 실패는 무시하고 다음 주기에 재시도 */ }
}

/* ------------------------------------------------------------------ render */

function render() {
  if (!S.data) return;
  const d = S.data;
  $('#program-chip').textContent = d.program.name;
  const view = $('#view');
  if (S.tab === 'home') view.innerHTML = renderHome(d);
  else if (S.tab === 'expenses') view.innerHTML = renderExpenses(d);
  else view.innerHTML = renderSubmit(d);
  $('#tabbar').innerHTML = renderTabbar(d);
  if (S.sheet && S.sheet.type !== 'register') renderSheet();
  else if (!S.sheet) $('#sheet').classList.add('hidden');
}

function renderTabbar(d) {
  const revCount = d.expenses.filter(e => e.status === 'revision').length;
  const tabs = [
    ['home', '홈', `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/></svg>`, d.attention_count],
    ['expenses', '지출내역', `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="4" y="3" width="16" height="18" rx="3"/><path d="M8 8h8M8 12h8M8 16h5"/></svg>`, 0],
    ['submit', '제출', `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M4 20h16"/></svg>`, revCount],
  ];
  return tabs.map(([key, label, icon, badge]) => `
    <button class="tab ${S.tab === key ? 'active' : ''}" data-action="tab" data-tab="${key}" data-testid="tab-${key}">
      ${icon}<span>${label}</span>${badge ? `<span class="dot">${badge}</span>` : ''}
    </button>`).join('');
}

function renderHome(d) {
  const b = d.budget, t = d.team;
  return `
  <div class="greet">
    <h1>안녕하세요, ${esc(t.name)} 👋</h1>
    <p>${esc(d.program.name)} · 정산 마감 D-${d.program.dday}</p>
  </div>
  <div class="card hero">
    <div class="label">현재 남은 사업비</div>
    <div class="amount" data-testid="remaining">${num(b.remaining)}<small>원</small></div>
    <div class="kv"><span class="k">전체 예산</span><span class="v" data-testid="total-budget">${won(b.total)}</span></div>
    <div class="kv"><span class="k">등록 지출</span><span class="v" data-testid="spent">${won(b.spent)}</span></div>
    <div class="kv"><span class="k">집행률</span><span class="v" data-testid="rate">${b.rate}%</span></div>
    <div class="bar"><span style="width:${Math.min(100, b.rate)}%"></span></div>
    <div class="split">
      <span class="chip ok" data-testid="chip-confirmed">확정 ${won(b.confirmed)}</span>
      <span class="chip blue" data-testid="chip-reviewing">검토중 ${won(b.reviewing)}</span>
      ${b.revision ? `<span class="chip danger" data-testid="chip-revision">보완요청 ${won(b.revision)}</span>` : ''}
    </div>
    <div style="margin-top:16px">
      <button class="btn btn-primary" data-action="open-register" data-testid="btn-register">＋ 증빙자료 등록하기</button>
    </div>
  </div>

  <div class="section-title">비목별 남은 금액 <span class="sub">눌러서 사용내역·증빙 보기</span></div>
  <div class="card" style="padding:6px 12px">
    <div class="cat-list">
      ${d.categories.map(c => { const col = catColor(c.name); return `
        <button class="cat-row" data-action="open-category" data-id="${c.id}" data-testid="cat-${c.name}">
          <span class="cat-ico" style="background:${col.bg};color:${col.fg}">${col.ico}</span>
          <span class="cat-left">
            <span class="cat-name">${esc(c.name)}</span>
            <span class="cat-sub">예산 ${won(c.budget)} · 집행 ${c.rate}%</span>
            <span class="mini-bar"><span style="width:${Math.min(100, c.rate)}%"></span></span>
          </span>
          <span class="cat-right"><span class="cat-amt ${c.remaining < 0 ? 'neg' : ''}" data-testid="cat-rem-${c.name}">${won(c.remaining)}</span></span>
          <span class="cat-chev">›</span>
        </button>`; }).join('')}
    </div>
  </div>

  ${d.attention_count ? `
  <div class="section-title">확인할 자료</div>
  <div class="card alert-card" data-testid="attention-card">
    <div style="font-weight:800;font-size:15px;margin-bottom:4px">⚠ 확인할 자료가 ${d.attention_count}건 있습니다</div>
    ${d.attention.map(a => `
      <button class="alert-row" data-action="open-expense" data-id="${a.expense_id}" data-testid="attention-${a.expense_id}-${a.key || a.type}">
        <span class="alert-dot ${a.type === 'revision' ? 'rev' : ''}"></span>
        <span class="alert-main"><b>${esc(a.merchant)} · ${esc(a.label)}</b><span>${esc(a.message)}</span></span>
        <span class="cat-chev">›</span>
      </button>`).join('')}
  </div>` : `
  <div class="card" style="margin-top:12px;text-align:center;padding:14px">
    <span class="chip ok">✓ 확인이 필요한 자료가 없습니다</span>
  </div>`}

  <div class="card deadline" style="margin-top:12px">
    <div><div class="muted small">정산 마감</div><div style="font-weight:700">${d.program.deadline}</div></div>
    <div class="dday" data-testid="dday">D-${d.program.dday}</div>
  </div>`;
}

function expenseCard(e) {
  const col = catColor(e.category_name);
  return `
  <button class="exp-card" data-action="open-expense" data-id="${e.id}" data-testid="expense-card-${e.id}">
    <div class="exp-top">
      <div>
        <div class="exp-merchant"><span class="seq-badge">${String(e.seq).padStart(3, '0')}</span>${esc(e.merchant)}</div>
        <div class="exp-meta">${esc(e.date)} · ${esc(e.category_name)} · ${esc(e.payment_method)}</div>
      </div>
      <div>
        <div class="exp-amt">${won(e.amount_reflected)}</div>
        ${e.amount_total !== e.amount_reflected ? `<div class="exp-amt-sub">결제 ${won(e.amount_total)}</div>` : ''}
      </div>
    </div>
    <div class="exp-bottom">
      <span class="pill ${e.status}">${e.status === 'confirmed' ? '✓ 확정' : e.status === 'reviewing' ? '검토중' : '! 보완요청'}</span>
      ${e.missing_count ? `<span class="chip warn">증빙 ${e.missing_count}건 부족</span>` : ''}
      ${e.revision && e.status === 'revision' ? `<span class="chip danger">${esc((e.revision.message || '보완 요청').slice(0, 26))}</span>` : ''}
      ${e.docs.length ? `<span class="chip">증빙 ${e.docs.length}건</span>` : ''}
    </div>
  </button>`;
}

function renderExpenses(d) {
  const count = st => d.expenses.filter(e => st === 'all' || e.status === st).length;
  const chips = [['all', '전체'], ['reviewing', '검토중'], ['confirmed', '확정'], ['revision', '보완요청']];
  const list = d.expenses.filter(e => S.filter === 'all' || e.status === S.filter);
  return `
  <div class="greet" style="padding-top:8px"><h1>지출내역</h1><p>등록한 지출 ${d.expenses.length}건 · 반영금액 ${won(d.budget.spent)}</p></div>
  <div class="filter-row">
    ${chips.map(([k, label]) => `<button class="filter-chip ${S.filter === k ? 'active' : ''}" data-action="filter" data-filter="${k}">${label} ${count(k)}</button>`).join('')}
  </div>
  ${list.length ? list.map(expenseCard).join('') : '<div class="card empty">해당 상태의 지출이 없습니다.</div>'}
  <div class="note-box" style="text-align:center">금액은 사업비 반영금액 기준입니다. 검토중 금액은 담당자가 확인하면 확정으로 바뀝니다.</div>`;
}

function renderSubmit(d) {
  const t = d.team;
  const cnt = st => d.expenses.filter(e => e.status === st);
  const missing = d.expenses.reduce((s, e) => s + e.missing_count, 0);
  const revCount = cnt('revision').length;
  const submittedLabel = t.submitted_at ? `${t.submitted_at.slice(0, 16)} 제출 완료` : '아직 제출하지 않았습니다';
  return `
  <div class="greet" style="padding-top:8px"><h1>제출</h1><p>평소엔 자유롭게 등록하고, 마지막에 한 번에 제출해요.</p></div>

  ${t.needs_resubmit ? `
  <div class="banner info" data-testid="resubmit-banner">
    <b>제출 이후 변경된 자료가 있습니다</b>
    변경분만 다시 제출하면 담당자가 변경된 자료만 확인합니다.
    <div style="margin-top:10px"><button class="btn btn-primary btn-sm" data-action="submit-final" data-testid="btn-resubmit">변경분 제출하기</button></div>
  </div>` : ''}

  <div class="card">
    <div class="row-between">
      <div>
        <div class="muted small">최종 제출 상태</div>
        <div style="font-weight:800;font-size:17px" data-testid="submit-status">${esc(t.status_label)}</div>
        <div class="small muted">${esc(submittedLabel)}</div>
      </div>
      <span class="pill ${t.status}">${esc(t.status_label)}</span>
    </div>
    <hr class="soft">
    <div class="grid2">
      <div class="stat"><div class="k">전체 지출</div><div class="v">${d.expenses.length}건</div></div>
      <div class="stat"><div class="k">확정</div><div class="v" style="color:var(--ok)">${cnt('confirmed').length}건</div></div>
      <div class="stat"><div class="k">검토중</div><div class="v" style="color:var(--blue-dark)">${cnt('reviewing').length}건</div></div>
      <div class="stat"><div class="k">보완요청</div><div class="v" style="color:${revCount ? 'var(--danger)' : 'var(--ink)'}">${revCount}건</div></div>
    </div>
    <div class="kv" style="margin-top:10px"><span class="k">누락된 증빙</span><span class="v" style="color:${missing ? 'var(--warn)' : 'var(--ok)'}">${missing}건</span></div>
    <div class="kv"><span class="k">증빙 준비율</span><span class="v">${d.evidence.rate}% (${d.evidence.done}/${d.evidence.required})</span></div>
    <div class="bar blue-soft"><span style="width:${Math.min(100, d.evidence.rate)}%"></span></div>
  </div>

  ${revCount ? `<div class="banner revision" style="margin-top:12px"><b>보완 요청 ${revCount}건이 있습니다</b>해당 지출만 수정해서 다시 제출하면 됩니다. 나머지 자료는 그대로 유지됩니다.</div>` : ''}

  <div class="section-title">제출 전 확인</div>
  <div class="card" style="padding:4px 16px">
    ${d.expenses.map(e => `
      <button class="alert-row" data-action="open-expense" data-id="${e.id}" data-testid="submit-row-${e.id}">
        <span class="check-ico ${e.status === 'confirmed' ? 'done' : e.status === 'revision' ? 'missing' : 'na'}" style="${e.status === 'reviewing' ? 'background:var(--blue-50);color:var(--blue-dark)' : ''}">${e.status === 'confirmed' ? '✓' : e.status === 'revision' ? '!' : '…'}</span>
        <span class="alert-main"><b>${String(e.seq).padStart(3, '0')} ${esc(e.merchant)}</b><span>${esc(e.category_name)} · ${e.status_label}${e.missing_count ? ` · 증빙 ${e.missing_count}건 부족` : ''}</span></span>
        <span style="font-weight:700;font-variant-numeric:tabular-nums">${won(e.amount_reflected)}</span>
      </button>`).join('')}
  </div>

  <div style="margin-top:16px">
    ${S.confirmSubmit ? `
      <div class="card" data-testid="submit-confirm">
        <b style="display:block;margin-bottom:4px">${missing ? `누락된 증빙이 ${missing}건 있습니다.` : '모든 확인을 마쳤나요?'}</b>
        <div class="muted small">${missing ? '누락 자료가 있어도 먼저 제출할 수 있고, 담당자가 보완을 요청할 수 있습니다.' : '제출하면 담당자 검토 대기 상태가 됩니다.'}</div>
        <div class="btn-row" style="margin-top:12px">
          <button class="btn btn-subtle" data-action="submit-cancel">취소</button>
          <button class="btn btn-primary" data-action="submit-confirm" data-testid="btn-submit-confirm">제출하기</button>
        </div>
      </div>` : `
      <button class="btn btn-primary" data-action="submit-ask" data-testid="btn-submit-final" ${S.busy ? 'disabled' : ''}>${t.needs_resubmit ? '변경분 제출하기' : '최종 제출하기'}</button>`}
  </div>
  <div class="note-box" style="text-align:center">정산서류 PDF 합본(표지·목차·지출결의서)은 4차에서 연결됩니다.</div>`;
}

/* ------------------------------------------------------------------ sheets */

function openSheet(sheet) {
  S.sheet = sheet;
  S.editMode = false; S.editDraft = null; S.whyOpen = {}; S.previewDoc = {}; S.confirmSubmit = false;
  if (sheet.type === 'register') { renderRegister(); }
  else renderSheet();
  $('#sheet').classList.remove('hidden');
  $('#sheet').scrollTop = 0;
}
function closeSheet() {
  S.sheet = null; S.reg = null; S.recognizing = false;
  $('#sheet').classList.add('hidden');
  $('#sheet').innerHTML = '';
}

function renderSheet() {
  const sh = S.sheet;
  if (!sh) return;
  const panel = $('#sheet');
  if (sh.type === 'category') {
    panel.innerHTML = renderCategorySheet(sh.id);
  } else if (sh.type === 'expense') {
    const e = S.data.expenses.find(x => x.id === sh.id);
    if (!e) { closeSheet(); return; }
    panel.innerHTML = renderExpenseSheet(e);
  }
  panel.scrollTop = panel.scrollTop;
}

function renderCategorySheet(catId) {
  const d = S.data;
  const c = d.categories.find(x => x.id === catId);
  if (!c) return '';
  const col = catColor(c.name);
  const exps = d.expenses.filter(e => e.category_id === catId);
  return `
  <div class="sheet-panel">
    <div class="sheet-head">
      <button class="icon-btn" data-action="close-sheet">←</button>
      <h2>${esc(c.name)}</h2>
    </div>
    <div class="sheet-body">
      <div class="card">
        <div class="row-between">
          <span class="cat-ico" style="background:${col.bg};color:${col.fg}">${col.ico}</span>
          <span class="chip">집행률 ${c.rate}%</span>
        </div>
        <div class="label muted small" style="margin-top:10px">남은 금액</div>
        <div class="amount" style="font-size:30px;font-weight:800;letter-spacing:-.03em" data-testid="cat-sheet-remaining">${won(c.remaining)}</div>
        <div class="kv"><span class="k">예산</span><span class="v">${won(c.budget)}</span></div>
        <div class="kv"><span class="k">사용 (반영)</span><span class="v">${won(c.spent)}</span></div>
        <div class="bar"><span style="width:${Math.min(100, c.rate)}%"></span></div>
        <div class="split">
          <span class="chip ok">확정 ${won(c.confirmed)}</span>
          <span class="chip blue">검토중 ${won(c.reviewing)}</span>
          ${c.revision ? `<span class="chip danger">보완요청 ${won(c.revision)}</span>` : ''}
        </div>
      </div>

      <div class="section-title">사용 기준</div>
      <div class="card"><div style="font-size:14px">${esc(c.guideline)}</div></div>

      <div class="section-title">필요한 증빙자료</div>
      <div class="card"><div class="split" style="margin-top:0">${c.required_docs.map(x => `<span class="chip">${esc(x)}</span>`).join('')}</div>
      <div class="note-box">결제수단(카드·계좌이체)과 금액(10만원 이상)에 따라 일부 항목은 면제됩니다.</div></div>

      <div class="section-title">사용내역 <span class="sub">${exps.length}건</span></div>
      ${exps.length ? exps.map(expenseCard).join('') : '<div class="card empty">이 비목의 사용내역이 없습니다.</div>'}
    </div>
  </div>`;
}

function renderExpenseSheet(e) {
  const d = S.data;
  const cat = d.categories.find(c => c.id === e.category_id) || { remaining: 0, name: e.category_name, budget: 0 };
  const remainingNow = cat.remaining;
  const before = remainingNow + e.amount_reflected;
  const isEdit = S.editMode && S.editDraft;
  const items = isEdit ? S.editDraft.items : e.items;
  const listTotal = items.reduce((s, it) => s + (Number(it.unit) * Number(it.qty)), 0);
  const discTotal = items.reduce((s, it) => s + Number(it.discount || 0), 0);
  const payTotal = listTotal - discTotal;
  const rev = e.revision;

  const infoRows = isEdit ? `
    <div class="field-row">
      <div class="field"><label>거래일자</label><input type="date" data-edit="date" value="${esc(S.editDraft.date)}"></div>
      <div class="field"><label>결제수단</label><select data-edit="payment_method">
        ${['카드', '계좌이체', '현금'].map(p => `<option ${S.editDraft.payment_method === p ? 'selected' : ''}>${p}</option>`).join('')}
      </select></div>
    </div>
    <div class="field"><label>가맹점명</label><input data-edit="merchant" value="${esc(S.editDraft.merchant)}"></div>
    <div class="field-row">
      <div class="field"><label>최종 결제금액</label><div class="input-unit"><input type="number" data-edit="amount_total" value="${S.editDraft.amount_total}"></div></div>
      <div class="field"><label>사업비 반영금액</label><div class="input-unit"><input type="number" data-edit="amount_reflected" value="${S.editDraft.amount_reflected}"></div></div>
    </div>
    <div class="field"><label>메모</label><input data-edit="memo" value="${esc(S.editDraft.memo || '')}"></div>
  ` : `
    <div class="kv"><span class="k">거래일자</span><span class="v">${esc(e.date)}</span></div>
    <div class="kv"><span class="k">가맹점</span><span class="v">${esc(e.merchant)}</span></div>
    <div class="kv"><span class="k">비목</span><span class="v">${esc(e.category_name)}</span></div>
    <div class="kv"><span class="k">결제수단</span><span class="v">${esc(e.payment_method)}</span></div>
    ${e.discount ? `<div class="kv"><span class="k">할인 전 금액</span><span class="v">${won(e.list_total)}</span></div>
    <div class="kv"><span class="k">할인금액</span><span class="v" style="color:var(--danger)">-${won(e.discount)}</span></div>` : ''}
    <div class="kv"><span class="k">최종 결제금액</span><span class="v" data-testid="exp-total">${won(e.amount_total)}</span></div>
    <div class="kv"><span class="k">사업비 반영금액</span><span class="v strong" style="color:var(--blue-dark)" data-testid="exp-reflected">${won(e.amount_reflected)}</span></div>
    ${e.amount_total !== e.amount_reflected ? `<div class="note-box">실제 결제 ${won(e.amount_total)} 중 ${won(e.amount_reflected)}만 사업비에 반영됩니다${e.vat ? ` (부가세 ${won(e.vat)} 제외)` : ` (차액 ${won(e.amount_total - e.amount_reflected)} 제외)`}.</div>` : ''}
    ${e.memo ? `<div class="note-box">메모: ${esc(e.memo)}</div>` : ''}
  `;

  return `
  <div class="sheet-panel">
    <div class="sheet-head">
      <button class="icon-btn" data-action="close-sheet">←</button>
      <h2>지출 상세 · ${String(e.seq).padStart(3, '0')}</h2>
      <span class="pill ${e.status}" data-testid="exp-status">${e.status === 'confirmed' ? '✓ 확정' : e.status === 'reviewing' ? '검토중' : '! 보완요청'}</span>
    </div>
    <div class="sheet-body">
      ${e.status === 'revision' && rev ? `
      <div class="banner revision" data-testid="revision-banner">
        <b>담당자가 보완을 요청했습니다</b>
        ${esc(rev.message || '아래 항목을 확인해 주세요.')}
        ${rev.items && rev.items.length ? `<ul style="margin:8px 0 0;padding-left:18px">${rev.items.map(i => `<li>${esc(i.label)}</li>`).join('')}</ul>` : ''}
        <div class="small" style="margin-top:6px;opacity:.8">요청받은 자료를 추가하면 이 지출만 다시 검토 대기로 바뀝니다.</div>
      </div>` : ''}

      <div class="card">
        <div class="row-between" style="margin-bottom:8px">
          <b style="font-size:15px">지출정보</b>
          ${e.status !== 'revision' ? `<button class="link-btn" data-action="toggle-edit">${isEdit ? '수정 취소' : '인식 내용 수정'}</button>` : ''}
        </div>
        ${infoRows}
        ${isEdit ? `<div class="btn-row" style="margin-top:8px"><button class="btn btn-subtle btn-sm" data-action="toggle-edit">취소</button><button class="btn btn-primary btn-sm" data-action="save-edit" data-testid="btn-save-edit">저장</button></div>` : ''}
      </div>

      <div class="card" style="margin-top:12px">
        <div class="row-between" style="margin-bottom:8px">
          <b style="font-size:15px">산출내역</b>
          <span class="chip">${items.length}개 품목</span>
        </div>
        <div class="tbl-scroll">
          <table class="items-table" data-testid="items-table">
            <thead><tr><th>품목명</th><th>단가</th><th>수량</th><th>금액</th><th>할인</th><th>결제금액</th></tr></thead>
            <tbody>
              ${items.map((it, idx) => {
                const amt = Number(it.unit) * Number(it.qty);
                const pay = amt - Number(it.discount || 0);
                if (isEdit) {
                  return `<tr>
                    <td class="name"><input class="name" data-edit-item="${idx}" data-field="name" value="${esc(it.name)}"></td>
                    <td><input type="number" data-edit-item="${idx}" data-field="unit" value="${it.unit}"></td>
                    <td><input type="number" data-edit-item="${idx}" data-field="qty" value="${it.qty}"></td>
                    <td class="calc-amt" data-idx="${idx}">${num(amt)}</td>
                    <td><input type="number" data-edit-item="${idx}" data-field="discount" value="${it.discount || 0}"></td>
                    <td class="calc-pay" data-idx="${idx}">${num(pay)}</td>
                  </tr>`;
                }
                return `<tr>
                  <td class="name">${esc(it.name)}${it.note ? `<div class="tiny" style="color:var(--blue-dark);font-weight:600">${esc(it.note)}</div>` : ''}</td>
                  <td>${num(it.unit)}</td><td>${it.qty}</td><td>${num(amt)}</td>
                  <td class="${it.discount ? 'disc' : ''}">${it.discount ? '-' + num(it.discount) : '-'}</td>
                  <td><b>${num(pay)}</b></td>
                </tr>`;
              }).join('')}
            </tbody>
          </table>
        </div>
        <hr class="soft">
        <div class="kv"><span class="k">할인 전 금액</span><span class="v">${won(listTotal)}</span></div>
        ${discTotal ? `<div class="kv"><span class="k">할인 합계</span><span class="v" style="color:var(--danger)">-${won(discTotal)}</span></div>` : ''}
        <div class="kv"><span class="k">최종 결제금액</span><span class="v strong">${won(payTotal)}</span></div>
      </div>

      <div class="card" style="margin-top:12px">
        <div class="row-between" style="margin-bottom:8px">
          <b style="font-size:15px">연결된 증빙자료</b>
          <span class="chip">${e.docs.length}건</span>
        </div>
        ${e.docs.map(doc => `
          <div class="doc-row">
            <img class="doc-thumb" src="${asset(doc.preview)}" alt="">
            <div class="doc-main"><b>${esc(doc.label)}</b><span>${esc(doc.filename)}</span></div>
            <span class="doc-amt">${doc.amount ? won(doc.amount) : ''}</span>
            <button class="link-btn" data-action="toggle-doc" data-doc="${doc.id}">${S.previewDoc[doc.id] ? '닫기' : '보기'}</button>
          </div>
          ${S.previewDoc[doc.id] ? `<div class="preview-frame"><img src="${asset(doc.preview)}" alt="${esc(doc.label)}"></div>` : ''}
        `).join('')}
        ${e.docs.length > 1 ? `<div class="note-box">증빙 ${e.docs.length}건은 모두 하나의 지출(${String(e.seq).padStart(3, '0')} ${esc(e.merchant)})에 연결되어 있습니다. 증빙 금액을 모두 합산하지 않고 사업비 반영금액 <b>${won(e.amount_reflected)}</b> 기준으로 계산합니다.</div>` : ''}
      </div>

      <div class="card" style="margin-top:12px">
        <div class="row-between" style="margin-bottom:4px">
          <b style="font-size:15px">필요한 증빙자료</b>
          <span class="chip ${e.missing_count ? 'warn' : 'ok'}">${e.missing_count ? e.missing_count + '건 부족' : '모두 확인됨'}</span>
        </div>
        ${e.checklist.map(chk => `
          <div class="check-row">
            <span class="check-ico ${chk.status}">${chk.status === 'done' ? '✓' : chk.status === 'missing' ? '○' : '–'}</span>
            <div class="check-main">
              <b>${esc(chk.label)}</b>
              <span class="sub">${chk.status === 'done' ? '확인됨' + (chk.doc_label ? ` · ${esc(chk.doc_label)}` : '') : chk.status === 'missing' ? '아직 없어요' : (chk.key === 'quote' ? '10만원 미만 · 면제' : chk.key === 'transfer' ? '계좌이체 아님 · 면제' : '해당 없음')}</span>
              <button class="link-btn" data-action="toggle-why" data-key="${chk.key}" style="margin-top:4px">왜 필요한가요?</button>
              ${S.whyOpen[chk.key] ? `<div class="why-box">${esc(chk.why)}</div>` : ''}
            </div>
            ${chk.status === 'missing' ? `
            <div class="check-actions">
              <button class="btn btn-soft btn-sm" data-action="add-doc" data-exp="${e.id}" data-key="${chk.key}" data-testid="add-doc-${chk.key}">추가하기</button>
              <button class="link-btn" data-action="add-doc-sample" data-exp="${e.id}" data-key="${chk.key}" data-testid="add-doc-sample-${chk.key}">샘플로 첨부</button>
            </div>` : ''}
          </div>`).join('')}
        <div class="note-box">필요한 증빙은 담당자가 설정한 비목별 체크리스트를 기준으로 안내합니다.</div>
      </div>

      <div class="card" style="margin-top:12px">
        <b style="font-size:15px">이 지출 반영 후 ${esc(cat.name)} 잔액</b>
        <div class="kv" style="margin-top:6px"><span class="k">등록 전 잔액</span><span class="v">${won(before)}</span></div>
        <div class="kv"><span class="k">이번 지출 (사업비 반영)</span><span class="v">-${won(e.amount_reflected)}</span></div>
        <div class="kv" style="border-top:1px solid var(--line);padding-top:10px;margin-top:4px"><span class="k"><b>현재 잔액</b></span><span class="v strong" style="color:${remainingNow < 0 ? 'var(--danger)' : 'var(--blue-dark)'}">${won(remainingNow)}</span></div>
      </div>
    </div>
    <div class="sheet-footer">
      <button class="btn btn-subtle" data-action="close-sheet">닫기</button>
    </div>
  </div>`;
}

/* ------------------------------------------------------------------ 등록(모달) */

function sampleCategoryId() {
  const c = S.data.categories.find(x => x.name === SAMPLE.suggestedCategory);
  return c ? c.id : null;
}

function startRegister(method, fromUnknown) {
  S.reg = {
    step: 1, method, auto: !!fromUnknown, filename: '', recognized: false,
    categoryId: null, merchant: '', date: '', payment: '카드',
    items: [], reflected: '', reflectedAuto: true, memo: '', docs: [], error: '',
  };
  S.sheet = { type: 'register' };
  renderRegister();
  $('#sheet').classList.remove('hidden');
}

function renderRegister() {
  const r = S.reg;
  if (!r) return;
  const panel = $('#sheet');
  if (r.step === 1) {
    panel.innerHTML = `
    <div class="sheet-panel">
      <div class="sheet-head"><h2>증빙자료 등록</h2><button class="icon-btn" data-action="close-sheet" data-testid="reg-close">✕</button></div>
      <div class="sheet-body">
        <p class="muted small" style="margin:0 4px 12px">영수증·물품 사진·견적서 등 가지고 있는 자료를 올려 주세요. 종류를 몰라도 괜찮아요.</p>
        <button class="method-card" data-action="reg-method" data-method="camera" data-testid="reg-camera">
          <span class="method-ico">📷</span><span><b>카메라로 촬영</b><span>영수증을 지금 바로 찍어요</span></span></button>
        <button class="method-card" data-action="reg-method" data-method="gallery" data-testid="reg-gallery">
          <span class="method-ico">🖼</span><span><b>갤러리에서 선택</b><span>사진 여러 장을 한 번에 골라요</span></span></button>
        <button class="method-card" data-action="reg-method" data-method="file" data-testid="reg-file">
          <span class="method-ico">📄</span><span><b>파일 선택</b><span>JPG · PNG · PDF를 한 번에 올려요</span></span></button>
        <div class="divider">또는</div>
        <div class="unknown-box">
          <p>어떤 비목인지, 무슨 서류인지 잘 모르겠다면</p>
          <button class="btn btn-soft" data-action="reg-unknown" data-testid="reg-unknown">잘 모르겠어요. 자료부터 등록할게요.</button>
        </div>
        <div style="text-align:center;margin-top:16px">
          <button class="link-btn" data-action="reg-sample" data-testid="reg-sample">예시 영수증(TEST 01)으로 체험하기</button>
        </div>
        <div class="note-box">프로토타입 안내: 실제 OCR은 3차에서 연결합니다. 지금은 파일을 고르면 TEST 01(롯데마트 광복점 · 74,180원 · 16품목) 인식 결과 예시가 채워집니다.</div>
      </div>
    </div>`;
    return;
  }
  if (S.recognizing) {
    panel.innerHTML = `
    <div class="sheet-panel">
      <div class="sheet-head"><button class="icon-btn" data-action="close-sheet">✕</button><h2>자료 인식 중</h2></div>
      <div class="sheet-body"><div class="card" style="text-align:center;padding:36px 18px"><div style="font-size:30px">🔎</div><b style="display:block;margin-top:8px">영수증을 읽고 있어요…</b><span class="muted small">${esc(r.filename)}</span></div></div>
    </div>`;
    return;
  }
  if (r.step === 2 && !r.recognized) {
    panel.innerHTML = `
    <div class="sheet-panel">
      <div class="sheet-head"><button class="icon-btn" data-action="close-sheet">✕</button><h2>자료부터 등록하기</h2></div>
      <div class="sheet-body">
        <div class="banner info"><b>비목을 몰라도 괜찮아요</b>자료를 올리면 원클립이 문서 종류를 보고 비목을 추천해 드립니다. 등록 전에 꼭 확인받아요.</div>
        <div class="card" style="text-align:center;padding:26px 18px">
          <div style="font-size:30px">📄</div>
          <b style="display:block;margin-top:8px">가지고 있는 자료를 올려 주세요</b>
          <span class="muted small">영수증 · 견적서 · 이체확인증 · 사진 · PDF</span>
          <div style="margin-top:14px"><button class="btn btn-primary" data-action="reg-pick-file" data-testid="reg-pick-file">파일 선택</button></div>
          <div style="margin-top:12px"><button class="link-btn" data-action="reg-sample" data-testid="reg-sample-auto">예시 영수증(TEST 01)으로 체험하기</button></div>
        </div>
      </div>
    </div>`;
    return;
  }

  const c = computeReg();
  const cats = S.data.categories;
  const selCat = cats.find(x => x.id === r.categoryId);
  const suggestion = sampleCategoryId();
  panel.innerHTML = `
  <div class="sheet-panel">
    <div class="sheet-head">
      <button class="icon-btn" data-action="reg-back" data-testid="reg-back">←</button>
      <h2>인식 결과 확인</h2>
      <button class="icon-btn" data-action="close-sheet" data-testid="reg-close">✕</button>
    </div>
    <div class="sheet-body">
      <div class="card" style="padding:12px 14px;display:flex;align-items:center;gap:10px">
        <span class="method-ico" style="width:36px;height:36px;font-size:17px">📄</span>
        <div class="doc-main"><b>${esc(r.filename)}</b><span>${r.method === 'camera' ? '카메라 촬영' : r.method === 'gallery' ? '갤러리 선택' : r.method === 'file' ? '파일 업로드' : '자료부터 등록'} · 인식 완료</span></div>
        <button class="link-btn" data-action="reg-back">다시 선택</button>
      </div>

      ${r.auto && !r.categoryId ? `
      <div class="banner info" data-testid="reg-suggestion" style="margin-top:12px">
        <b>추천 비목: ${esc(SAMPLE.suggestedCategory)}</b>
        ${esc(SAMPLE.suggestReason)}
        <div style="margin-top:8px"><button class="btn btn-primary btn-sm" data-action="reg-apply-suggestion" data-testid="reg-apply-suggestion">${esc(SAMPLE.suggestedCategory)}로 적용</button></div>
      </div>` : ''}

      <div class="card" style="margin-top:12px">
        <b style="font-size:15px;display:block;margin-bottom:10px">지출 정보</b>
        <div class="field">
          <label>비목 ${r.categoryId ? '' : '(아직 선택 안 됨)'}</label>
          <select data-reg="categoryId" data-testid="reg-category">
            <option value="">비목을 골라 주세요</option>
            ${cats.map(x => `<option value="${x.id}" ${x.id === r.categoryId ? 'selected' : ''}>${esc(x.name)} (남은 ${won(x.remaining)})</option>`).join('')}
          </select>
        </div>
        <div class="field-row">
          <div class="field"><label>거래일자</label><input type="date" data-reg="date" value="${esc(r.date)}" data-testid="reg-date"></div>
          <div class="field"><label>결제수단</label>
            <select data-reg="payment" data-testid="reg-payment">
              ${['카드', '계좌이체', '현금'].map(p => `<option ${r.payment === p ? 'selected' : ''}>${p}</option>`).join('')}
            </select>
          </div>
        </div>
        <div class="field"><label>가맹점명</label><input data-reg="merchant" value="${esc(r.merchant)}" placeholder="예: 롯데마트 광복점" data-testid="reg-merchant"></div>
        <div class="field-row">
          <div class="field"><label>할인 전 금액</label><div class="input-unit"><input value="${c.list_total}" disabled></div></div>
          <div class="field"><label>할인금액</label><div class="input-unit"><input value="${c.discount}" disabled></div></div>
        </div>
        <div class="field-row">
          <div class="field"><label>최종 결제금액</label><div class="input-unit"><input value="${c.amount_total}" disabled data-testid="reg-total"></div></div>
          <div class="field"><label>사업비 반영금액</label><div class="input-unit"><input type="number" data-reg="reflected" value="${esc(r.reflected)}" data-testid="reg-reflected"></div></div>
        </div>
        <div class="note-box">실제 결제금액과 사업비 반영금액이 다르면 반영금액을 고쳐 주세요 (예: 부가세 제외).</div>
      </div>

      <div class="card" style="margin-top:12px">
        <div class="row-between" style="margin-bottom:8px">
          <b style="font-size:15px">산출내역</b>
          <span class="chip">${r.items.length}개 품목</span>
        </div>
        <div class="ritem-list" data-testid="reg-items">
          ${r.items.map((it, idx) => {
            const amt = Number(it.unit) * Number(it.qty);
            const pay = amt - Number(it.discount || 0);
            return `<div class="ritem" data-row="${idx}">
              <div class="ritem-top">
                <input class="ritem-name" data-reg-item="${idx}" data-field="name" value="${esc(it.name)}" placeholder="품목명">
                <button class="ritem-del" data-action="reg-remove-item" data-idx="${idx}" title="품목 삭제">✕</button>
              </div>
              <div class="ritem-grid">
                <label>단가<input type="number" inputmode="numeric" data-reg-item="${idx}" data-field="unit" value="${it.unit}"></label>
                <label>수량<input type="number" inputmode="numeric" data-reg-item="${idx}" data-field="qty" value="${it.qty}"></label>
                <label>할인<input type="number" inputmode="numeric" data-reg-item="${idx}" data-field="discount" value="${it.discount || 0}"></label>
                <div class="ritem-pay"><span>결제금액</span><b class="calc-pay" data-idx="${idx}">${num(pay)}</b></div>
              </div>
              ${it.note ? `<div class="ritem-note">${esc(it.note)}</div>` : ''}
            </div>`;
          }).join('')}
        </div>
        <div style="margin-top:8px"><button class="link-btn" data-action="reg-add-item" data-testid="reg-add-item">＋ 품목 추가</button></div>
        <div class="note-box">인식이 틀린 품목·단가·수량·할인은 직접 고칠 수 있어요. 금액과 결제금액은 자동으로 다시 계산됩니다.</div>
      </div>

      <div class="section-title">등록 전후 잔액 미리보기</div>
      <div id="reg-preview">${renderRegPreview()}</div>

      <div class="card" style="margin-top:12px">
        <div class="field" style="margin-bottom:0"><label>메모 (선택)</label><input data-reg="memo" value="${esc(r.memo)}" placeholder="예: 12월 정기모임 다과" data-testid="reg-memo"></div>
      </div>

      <div class="note-box">등록하면 <b>검토중</b>으로 표시되고, 담당자가 확인하면 <b>확정</b>으로 바뀝니다. 최종 제출 전까지 언제든 수정할 수 있어요.</div>
      <div id="reg-error" class="banner revision" style="display:${r.error ? 'block' : 'none'};margin-top:10px">${esc(r.error)}</div>
    </div>
    <div class="sheet-footer">
      <button class="btn btn-primary" data-action="reg-submit" data-testid="reg-submit" ${S.busy ? 'disabled' : ''}>등록하기</button>
    </div>
  </div>`;
  updateRegPreview();
}

function computeReg() {
  const r = S.reg;
  const items = r.items.map(it => {
    const unit = Number(it.unit) || 0, qty = Number(it.qty) || 0, discount = Number(it.discount) || 0;
    const amount = unit * qty;
    return { ...it, unit, qty, discount, amount, pay: amount - discount };
  });
  const list_total = items.reduce((s, i) => s + i.amount, 0);
  const discount = items.reduce((s, i) => s + i.discount, 0);
  const amount_total = list_total - discount;
  return { items, list_total, discount, amount_total };
}

function regPreviewModel() {
  const r = S.reg, c = computeReg();
  const reflected = Number(r.reflected === '' ? c.amount_total : r.reflected) || 0;
  const cat = S.data.categories.find(x => x.id === r.categoryId);
  return { r, c, reflected, cat };
}

function renderRegPreview() {
  const { r, c, reflected, cat } = regPreviewModel();
  if (!cat) {
    return `<div class="preview-box" data-testid="reg-preview-box">
      <div style="font-size:14px;font-weight:700">비목을 선택하면 잔액을 미리 보여드려요.</div>
      <div class="note-box">모르겠다면 위의 추천 비목을 적용하거나, 자료를 더 보고 직접 골라 주세요.</div>
    </div>`;
  }
  const before = cat.remaining;
  const after = before - reflected;
  const over = after < 0;
  return `<div class="preview-box ${over ? 'over' : ''}" data-testid="reg-preview-box">
    <div style="font-weight:800;font-size:15px;margin-bottom:6px">${esc(cat.name)}</div>
    <div class="row"><span>등록 전 잔액</span><b>${won(before)}</b></div>
    <div class="row"><span>이번 지출</span><b>-${won(reflected)}</b></div>
    <div class="row total"><span>등록 후 잔액</span><b data-testid="reg-after">${won(after)}</b></div>
    ${reflected !== c.amount_total ? `<div class="note-box">실제 결제 ${won(c.amount_total)}원 중 <b>${won(reflected)}</b>만 사업비에 반영합니다${c.amount_total > reflected ? ` (차액 ${won(c.amount_total - reflected)} 제외)` : ''}.</div>` : ''}
    <div class="preview-msg" data-testid="reg-preview-msg">${over ? `⚠ 예산을 ${won(-after)} 초과합니다. 원클립은 다른 비목으로 자동 변경하거나 임의로 인정하지 않습니다.` : '✓ 예산 범위 내 지출입니다. 검토중으로 등록됩니다.'}</div>
  </div>`;
}

function updateRegPreview() {
  const el = $('#reg-preview');
  if (el) el.innerHTML = renderRegPreview();
  const r = S.reg;
  if (!r) return;
  const c = computeReg();
  $$('#sheet .calc-amt').forEach(td => { const it = c.items[Number(td.dataset.idx)]; if (it) td.textContent = num(it.amount); });
  $$('#sheet .calc-pay').forEach(td => { const it = c.items[Number(td.dataset.idx)]; if (it) td.textContent = num(it.pay); });
  $$('#sheet input[disabled]').forEach(inp => {
    const label = inp.closest('.field')?.querySelector('label')?.textContent || '';
    if (label.includes('할인 전')) inp.value = c.list_total;
    else if (label.includes('할인금액')) inp.value = c.discount;
    else if (label.includes('최종 결제')) inp.value = c.amount_total;
  });
  const refEl = $('#sheet input[data-reg="reflected"]');
  if (refEl && r.reflectedAuto) refEl.value = c.amount_total;
}

function recognize(filename) {
  const r = S.reg;
  r.filename = filename;
  r.step = 2;
  S.recognizing = true;
  renderRegister();
  setTimeout(() => {
    S.recognizing = false;
    if (!S.reg) return;
    S.reg.merchant = SAMPLE.merchant;
    S.reg.date = SAMPLE.date;
    S.reg.payment = SAMPLE.payment;
    S.reg.memo = SAMPLE.memo;
    S.reg.items = SAMPLE.items.map(x => ({ ...x }));
    const c = computeReg();
    S.reg.reflected = c.amount_total;
    S.reg.reflectedAuto = true;
    S.reg.docs = [{ type: SAMPLE.docType, label: SAMPLE.docLabel, filename, preview: SAMPLE.docPreview }];
    S.reg.recognized = true;
    if (!S.reg.auto) S.reg.categoryId = sampleCategoryId();
    renderRegister();
  }, 550);
}

async function submitRegister() {
  const r = S.reg;
  if (!r) return;
  const c = computeReg();
  const reflected = Number(r.reflected === '' ? c.amount_total : r.reflected) || 0;
  if (!r.categoryId) { r.error = '비목을 선택해 주세요. 모르겠다면 추천 비목을 적용해 보세요.'; renderRegister(); return; }
  if (!r.merchant.trim()) { r.error = '가맹점명을 입력해 주세요.'; renderRegister(); return; }
  if (!r.date) { r.error = '거래일자를 입력해 주세요.'; renderRegister(); return; }
  if (!c.items.length || c.amount_total <= 0) { r.error = '산출내역이 비어 있습니다. 품목과 금액을 확인해 주세요.'; renderRegister(); return; }
  if (reflected <= 0) { r.error = '사업비 반영금액을 확인해 주세요.'; renderRegister(); return; }
  S.busy = true;
  try {
    await api(`/api/team/${SLUG}/expenses`, {
      method: 'POST',
      body: {
        category_id: r.categoryId, merchant: r.merchant.trim(), date: r.date, payment_method: r.payment,
        list_total: c.list_total, discount: c.discount, amount_total: c.amount_total, amount_reflected: reflected,
        items: c.items, docs: r.docs, memo: r.memo,
      },
    });
    S.busy = false;
    closeSheet();
    toast('등록되었습니다 · 검토중으로 표시됩니다');
    await load();
  } catch (err) {
    S.busy = false;
    r.error = err.message;
    renderRegister();
  }
}

/* ------------------------------------------------------------------ 문서 추가 / 저장 */

function docTypeForKey(key, e) {
  if (key === 'receipt') return e.payment_method === '카드' ? 'card_receipt' : 'tax_invoice';
  const map = {
    item_photo: 'item_photo', attendance: 'attendance', statement: 'statement', quote: 'quote',
    transfer: 'transfer', result_photo: 'result_photo', invoice: 'invoice', event_photo: 'event_photo',
  };
  return map[key] || 'item_photo';
}

async function addDoc(expenseId, key, filename) {
  const e = S.data.expenses.find(x => x.id === expenseId);
  if (!e) return;
  const type = docTypeForKey(key, e);
  try {
    await api(`/api/expenses/${expenseId}/docs`, {
      method: 'POST',
      body: { type, label: DOC_LABELS[type] || type, filename, preview: DOC_PREVIEW[type] || 'previews/generic_doc.svg', amount: null },
    });
    toast(`${DOC_LABELS[type] || type}를 추가했습니다`);
    await load();
  } catch (err) {
    toast(err.message);
  }
}

async function saveEdit() {
  const e = S.data.expenses.find(x => x.id === S.sheet.id);
  const dr = S.editDraft;
  try {
    await api(`/api/expenses/${e.id}`, {
      method: 'PATCH',
      body: {
        merchant: dr.merchant, date: dr.date, payment_method: dr.payment_method,
        amount_total: Number(dr.amount_total), amount_reflected: Number(dr.amount_reflected),
        memo: dr.memo, items: dr.items.map(it => ({
          ...it, unit: Number(it.unit) || 0, qty: Number(it.qty) || 0, discount: Number(it.discount) || 0,
          amount: (Number(it.unit) || 0) * (Number(it.qty) || 0),
          pay: (Number(it.unit) || 0) * (Number(it.qty) || 0) - (Number(it.discount) || 0),
        })),
      },
    });
    S.editMode = false; S.editDraft = null;
    toast('수정 내용을 저장했습니다');
    await load();
  } catch (err) {
    toast(err.message);
  }
}

async function submitFinal() {
  S.busy = true;
  try {
    await api(`/api/team/${SLUG}/submit`, { method: 'POST', body: {} });
    S.busy = false; S.confirmSubmit = false;
    toast('제출 완료 · 담당자 검토 대기');
    await load();
  } catch (err) {
    S.busy = false;
    toast(err.message);
  }
}

/* ------------------------------------------------------------------ 이벤트 */

document.addEventListener('click', async (ev) => {
  const el = ev.target.closest('[data-action]');
  if (!el) return;
  const act = el.dataset.action;

  if (act === 'tab') { S.tab = el.dataset.tab; S.filter = 'all'; render(); window.scrollTo(0, 0); return; }
  if (act === 'filter') { S.filter = el.dataset.filter; render(); return; }
  if (act === 'open-register') { startRegister(null, false); return; }
  if (act === 'close-sheet') { closeSheet(); return; }
  if (act === 'open-category') { openSheet({ type: 'category', id: Number(el.dataset.id) }); return; }
  if (act === 'open-expense') { openSheet({ type: 'expense', id: Number(el.dataset.id) }); return; }
  if (act === 'toggle-why') { const k = el.dataset.key; S.whyOpen[k] = !S.whyOpen[k]; renderSheet(); return; }
  if (act === 'toggle-doc') { const id = el.dataset.doc; S.previewDoc[id] = !S.previewDoc[id]; renderSheet(); return; }

  if (act === 'toggle-edit') {
    if (S.editMode) { S.editMode = false; S.editDraft = null; }
    else {
      const e = S.data.expenses.find(x => x.id === S.sheet.id);
      S.editMode = true;
      S.editDraft = {
        merchant: e.merchant, date: e.date, payment_method: e.payment_method,
        amount_total: e.amount_total, amount_reflected: e.amount_reflected, memo: e.memo || '',
        items: e.items.map(it => ({ ...it })),
      };
    }
    renderSheet(); return;
  }
  if (act === 'save-edit') { await saveEdit(); return; }

  if (act === 'add-doc') {
    S.pendingDoc = { expenseId: Number(el.dataset.exp), key: el.dataset.key };
    const inp = $('#fi-doc'); inp.value = ''; inp.click(); return;
  }
  if (act === 'add-doc-sample') {
    const key = el.dataset.key;
    const e = S.data.expenses.find(x => x.id === Number(el.dataset.exp));
    const type = docTypeForKey(key, e);
    const names = { attendance: '참석자_출석부_샘플.pdf', item_photo: '물품사진_샘플.jpg', result_photo: '결과물_사진_샘플.jpg', receipt: '영수증_샘플.jpg', transfer: '이체확인증_샘플.pdf', quote: '견적서_샘플.pdf', invoice: '청구서_샘플.pdf', statement: '거래명세서_샘플.pdf', event_photo: '행사사진_샘플.jpg' };
    await addDoc(Number(el.dataset.exp), key, names[key] || `${DOC_LABELS[type] || type}_샘플.pdf`);
    return;
  }

  if (act === 'submit-ask') { S.confirmSubmit = true; render(); return; }
  if (act === 'submit-cancel') { S.confirmSubmit = false; render(); return; }
  if (act === 'submit-confirm') { await submitFinal(); return; }
  if (act === 'submit-final') { S.tab = 'submit'; await submitFinal(); return; }

  if (act === 'reg-method') {
    const m = el.dataset.method;
    startRegister(m, false);
    const inp = $(m === 'camera' ? '#fi-camera' : m === 'gallery' ? '#fi-gallery' : '#fi-file');
    inp.value = ''; inp.click();
    return;
  }
  if (act === 'reg-unknown') {
    startRegister('unknown', true);
    S.reg.step = 2;
    renderRegister();
    return;
  }
  if (act === 'reg-pick-file') {
    const inp = $('#fi-file'); inp.value = ''; inp.click();
    return;
  }
  if (act === 'reg-sample') {
    if (!S.reg) startRegister('file', false);
    recognize('TEST01_롯데마트_영수증.jpg');
    return;
  }
  if (act === 'reg-back') { if (S.reg) { S.reg.step = 1; S.reg.filename = ''; S.reg.recognized = false; renderRegister(); } return; }
  if (act === 'reg-apply-suggestion') {
    S.reg.categoryId = sampleCategoryId();
    renderRegister();
    return;
  }
  if (act === 'reg-add-item') {
    S.reg.items.push({ name: '', unit: 0, qty: 1, discount: 0, note: '' });
    renderRegister();
    return;
  }
  if (act === 'reg-remove-item') {
    S.reg.items.splice(Number(el.dataset.idx), 1);
    renderRegister();
    return;
  }
  if (act === 'reg-submit') { await submitRegister(); return; }
});

document.addEventListener('input', (ev) => {
  const t = ev.target;
  if (t.dataset && t.dataset.reg) {
    const k = t.dataset.reg;
    if (k === 'categoryId') G_regCategory(t.value);
    else if (k === 'reflected') { S.reg.reflected = t.value; S.reg.reflectedAuto = false; updateRegPreview(); }
    else if (k === 'payment') { /* change 이벤트에서 처리 */ }
    else S.reg[k] = t.value;
    return;
  }
  if (t.dataset && t.dataset.regItem != null) {
    const idx = Number(t.dataset.regItem), field = t.dataset.field;
    S.reg.items[idx][field] = field === 'name' ? t.value : (Number(t.value) || 0);
    if (S.reg.reflectedAuto) {
      const c = computeReg(); S.reg.reflected = c.amount_total;
    }
    updateRegPreview();
    return;
  }
  if (S.editMode && S.editDraft && t.dataset && t.dataset.edit) {
    const k = t.dataset.edit;
    S.editDraft[k] = (k === 'amount_total' || k === 'amount_reflected') ? (Number(t.value) || 0) : t.value;
    return;
  }
  if (S.editMode && S.editDraft && t.dataset && t.dataset.editItem != null) {
    const idx = Number(t.dataset.editItem), field = t.dataset.field;
    S.editDraft.items[idx][field] = field === 'name' ? t.value : (Number(t.value) || 0);
    const amt = Number(S.editDraft.items[idx].unit) * Number(S.editDraft.items[idx].qty);
    const a = $(`.calc-amt[data-idx="${idx}"]`, $('#sheet')); if (a) a.textContent = num(amt);
    const p = $(`.calc-pay[data-idx="${idx}"]`, $('#sheet')); if (p) p.textContent = num(amt - Number(S.editDraft.items[idx].discount || 0));
    return;
  }
});

function G_regCategory(v) {
  S.reg.categoryId = v ? Number(v) : null;
  renderRegister();
}

document.addEventListener('change', (ev) => {
  const t = ev.target;
  if (t.dataset && t.dataset.reg === 'categoryId') { S.reg.categoryId = t.value ? Number(t.value) : null; renderRegister(); return; }
  if (t.dataset && t.dataset.reg === 'payment') { S.reg.payment = t.value; renderRegister(); return; }
  if (S.editMode && S.editDraft && t.dataset && t.dataset.edit === 'payment_method') { S.editDraft.payment_method = t.value; return; }

  if (t.id === 'fi-camera' || t.id === 'fi-gallery' || t.id === 'fi-file') {
    const f = t.files && t.files[0];
    if (f && S.reg) recognize(f.name); else if (S.reg && S.reg.step === 1) { /* 취소: 그대로 */ }
    return;
  }
  if (t.id === 'fi-doc') {
    const f = t.files && t.files[0];
    if (f && S.pendingDoc) {
      const { expenseId, key } = S.pendingDoc;
      S.pendingDoc = null;
      addDoc(expenseId, key, f.name);
    }
    return;
  }
});

window.addEventListener('focus', () => { if (!S.editMode && !S.reg) poll(); });
document.addEventListener('visibilitychange', () => { if (!document.hidden && !S.editMode && !S.reg) poll(); });

load().then(() => setInterval(poll, 3000));
