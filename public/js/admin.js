/* OneClip Admin — 담당자 PC 관리자 웹 (프로토타입 v0.2) */
const CFG = window.ONECLIP_CONFIG || {};
const BASE = CFG.base || '/';
const asset = p => BASE + 'static/' + String(p || '').replace(/^\/+/, '');
const teamUrl = slug => (CFG.mode === 'static' || CFG.teamBase)
  ? (CFG.teamBase || '../team/') + encodeURIComponent(slug) + '/'
  : '/team/' + encodeURIComponent(slug);
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
const num = n => Number(n || 0).toLocaleString('ko-KR');
const won = n => num(n) + '원';
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pad3 = n => String(n).padStart(3, '0');

const A = {
  dash: null, view: 'dashboard', slug: null, detail: null, expId: null, docId: null,
  filter: 'all', statusFilter: 'all', search: '', revMode: false, revItems: {}, revMsg: '',
  busy: false, pollSig: '', why: {},
};

let toastTimer = null;
function toast(msg) {
  const el = $('#toast');
  el.textContent = msg;
  el.classList.remove('hidden');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add('hidden'), 2800);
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

function dashSig(d) {
  return JSON.stringify({
    c: d.counts, a: d.aggregate, f: d.filters,
    t: d.teams.map(t => [t.slug, t.status, t.spent, t.evidence_rate, t.flag_count, t.needs_resubmit, t.submitted_at]),
  });
}
function detailSig(d) {
  if (d.virtual) return JSON.stringify(d.budget) + d.team.status;
  return JSON.stringify({
    b: d.budget, e: d.evidence, t: [d.team.status, d.team.submitted_at, d.team.needs_resubmit],
    x: d.expenses.map(e => [e.id, e.status, e.updated_at, e.participant_updated_at, e.docs.length, e.checklist.map(c => c.status).join('')]),
  });
}

async function loadDashboard() {
  A.dash = await api('/api/admin/dashboard');
  A.pollSig = dashSig(A.dash);
}

async function openReview(slug) {
  A.view = 'review'; A.slug = slug; A.revMode = false; A.revItems = {}; A.revMsg = ''; A.why = {};
  const d = await api(`/api/admin/team/${slug}`);
  A.detail = d;
  A.pollSig = detailSig(d);
  if (!d.virtual) {
    const exps = d.expenses;
    const preferred = exps.find(e => e.status === 'revision') || exps.find(e => e.status === 'reviewing') || exps[0];
    A.expId = preferred ? preferred.id : null;
    const e = currentExpense();
    A.docId = e && e.docs.length ? e.docs[0].id : null;
  }
  render();
  window.scrollTo(0, 0);
}

function currentExpense() {
  if (!A.detail || A.detail.virtual) return null;
  return A.detail.expenses.find(e => e.id === A.expId) || null;
}
function currentDoc(e) {
  if (!e) return null;
  return e.docs.find(d => d.id === A.docId) || e.docs[0] || null;
}

function isChangedDoc(e, dc) {
  return dc.source === 'upload' && e.participant_updated_at &&
    (dc.added_at || '').slice(0, 19) === e.participant_updated_at.slice(0, 19);
}

function goDashboard() {
  A.view = 'dashboard'; A.slug = null; A.detail = null;
  loadDashboard().then(render);
}

/* ------------------------------------------------------------------ dashboard */

function filteredTeams() {
  const d = A.dash;
  let list = d.teams.slice();
  if (A.statusFilter !== 'all') list = list.filter(t => t.status === A.statusFilter);
  if (A.filter === 'attention') list = list.filter(t => t.flag_count > 0);
  else if (A.filter !== 'all') list = list.filter(t => t.flags[A.filter]);
  const q = A.search.trim();
  if (q) list = list.filter(t => (t.name + ' ' + (t.leader || '')).includes(q));
  const order = { revision: 0, reviewing: 1, unsubmitted: 2, done: 3 };
  list.sort((a, b) => {
    if (a.is_virtual !== b.is_virtual) return a.is_virtual ? 1 : -1;
    if (a.is_virtual) {
      if (b.flag_count !== a.flag_count) return b.flag_count - a.flag_count;
      if (order[a.status] !== order[b.status]) return order[a.status] - order[b.status];
      return a.id - b.id;
    }
    return 0;
  });
  return list;
}

function renderDashboard() {
  const d = A.dash;
  if (!d) return '<div class="empty">불러오는 중…</div>';
  const c = d.counts, a = d.aggregate, f = d.filters;
  const kpis = [
    ['total', 'all', '전체 참여팀', c.total, '개'],
    ['done', 'done', '검토 완료', c.done, '개'],
    ['reviewing', 'reviewing', '검토 대기', c.reviewing, '개'],
    ['revision', 'revision', '보완 요청', c.revision, '개'],
    ['unsubmitted', 'unsubmitted', '미제출', c.unsubmitted, '개'],
  ];
  return `
  <div class="topbar">
    <div>
      <h1>대시보드</h1>
      <div class="sub">${esc(d.program.name)} · 전체 ${c.total}개 팀 · 정산 마감 ${d.program.deadline} (D-${d.program.dday}) · ${d.updated_at.slice(11, 16)} 기준</div>
    </div>
    <input class="search" id="search" placeholder="팀명·담당자 검색" value="${esc(A.search)}">
  </div>

  <div class="kpi-row">
    ${kpis.map(([cls, st, label, val, unit]) => `
      <button class="kpi ${cls} ${A.statusFilter === st ? 'active' : ''}" data-action="status-filter" data-status="${st}" data-testid="kpi-${cls}">
        <div class="k"><span class="dot ${cls === 'total' ? '' : cls}"></span>${label}</div>
        <div class="v">${val}<small>${unit}</small></div>
      </button>`).join('')}
  </div>

  <div class="agg-row">
    <div class="agg"><div class="k">전체 지원금</div><div class="v">${won(a.total_budget)}</div></div>
    <div class="agg"><div class="k">전체 등록 지출금액</div><div class="v">${won(a.total_spent)}</div></div>
    <div class="agg"><div class="k">예상 잔액</div><div class="v">${won(a.expected_remaining)}</div></div>
    <div class="agg rate"><div class="k">전체 사업비 집행률</div><div class="v">${a.execution_rate}%</div><div class="bar"><span style="width:${Math.min(100, a.execution_rate)}%"></span></div></div>
    <div class="agg evidence"><div class="k">증빙자료 준비율</div><div class="v">${a.evidence_rate}%</div><div class="bar purple"><span style="width:${Math.min(100, a.evidence_rate)}%"></span></div></div>
  </div>
  <div class="metric-note">집행률 = 등록 지출(사업비 반영) ÷ 지원금 · 증빙 준비율 = 필요한 증빙 중 준비된 비율. 두 지표는 서로 다릅니다.</div>

  <div class="panel">
    <div class="panel-head">
      <h2>참여팀 <span class="count" id="team-count"></span></h2>
      <div class="filter-row" id="filter-row">
        <button class="fchip blue ${A.filter === 'attention' ? 'active' : ''}" data-action="filter" data-filter="attention">확인 필요<span class="n">${d.need_attention}</span></button>
        <button class="fchip danger ${A.filter === 'over_budget' ? 'active' : ''}" data-action="filter" data-filter="over_budget">예산 초과<span class="n">${f.over_budget}</span></button>
        <button class="fchip warn ${A.filter === 'missing_evidence' ? 'active' : ''}" data-action="filter" data-filter="missing_evidence">증빙 누락<span class="n">${f.missing_evidence}</span></button>
        <button class="fchip ${A.filter === 'long_inactive' ? 'active' : ''}" data-action="filter" data-filter="long_inactive">장기간 미등록<span class="n">${f.long_inactive}</span></button>
        <button class="fchip ${A.filter === 'deadline_imminent' ? 'active' : ''}" data-action="filter" data-filter="deadline_imminent">마감 임박 미제출<span class="n">${f.deadline_imminent}</span></button>
        <button class="fchip ${A.filter === 'all' ? 'active' : ''}" data-action="filter" data-filter="all">전체<span class="n">${c.total}</span></button>
      </div>
    </div>
    <div class="table-wrap">
      <table class="teams">
        <thead><tr>
          <th>팀명</th><th>상태</th><th class="num">지원금</th><th class="num">등록 지출</th><th class="num">예상 잔액</th>
          <th>집행률</th><th>증빙 준비율</th><th>확인 필요</th><th>최근 등록</th><th></th>
        </tr></thead>
        <tbody id="team-tbody">${renderTeamRows()}</tbody>
      </table>
    </div>
  </div>`;
}

function renderTeamRows() {
  const list = filteredTeams();
  const totalCount = A.dash ? A.dash.teams.length : 0;
  if (!list.length) return '<tr><td colspan="10" class="empty">조건에 맞는 팀이 없습니다.</td></tr>';
  return list.map(t => {
    const fl = [];
    if (t.flags.over_budget) fl.push('<span class="flag over">예산 초과</span>');
    if (t.flags.missing_evidence) fl.push('<span class="flag missing">증빙 누락</span>');
    if (t.flags.long_inactive) fl.push('<span class="flag inactive">장기간 미등록</span>');
    if (t.flags.deadline_imminent) fl.push('<span class="flag imminent">마감 임박</span>');
    return `
    <tr class="${t.is_virtual ? '' : 'real'} clickable" data-action="open-review" data-slug="${esc(t.slug)}" data-testid="team-row-${esc(t.slug)}">
      <td>
        <div class="team-name">${esc(t.name)} <span class="badge ${t.is_virtual ? 'virtual' : 'real'}">${t.is_virtual ? '가상' : '실제 연결'}</span>${t.needs_resubmit ? '<span class="tag-updated">변경분 제출됨</span>' : ''}</div>
        <div class="team-leader">담당 ${esc(t.leader || '-')}</div>
      </td>
      <td><span class="pill ${t.status}">${esc(t.status_label)}</span></td>
      <td class="num">${num(t.budget)}</td>
      <td class="num">${num(t.spent)}</td>
      <td class="num ${t.remaining < 0 ? 'neg' : ''}"><b>${num(t.remaining)}</b></td>
      <td><div class="rate-cell"><div class="mini"><span style="width:${Math.min(100, t.rate)}%"></span></div><b class="${t.rate > 100 ? 'neg' : ''}">${t.rate}%</b></div></td>
      <td><div class="rate-cell"><div class="mini purple"><span style="width:${Math.min(100, t.evidence_rate)}%"></span></div><b>${t.evidence_rate}%</b></div></td>
      <td>${fl.join('') || '<span class="muted">-</span>'}</td>
      <td class="muted">${t.last_activity ? esc(t.last_activity.slice(5, 10)) : '-'}${t.days_inactive != null ? ` <span class="muted">(${t.days_inactive}일 전)</span>` : ''}</td>
      <td><button class="btn btn-outline btn-sm" data-action="open-review" data-slug="${esc(t.slug)}" data-testid="review-btn-${esc(t.slug)}">검토 →</button></td>
    </tr>`;
  }).join('');
}

function refreshTable() {
  const tb = $('#team-tbody');
  if (!tb) return;
  tb.innerHTML = renderTeamRows();
  const cnt = $('#team-count');
  if (cnt) cnt.textContent = `${filteredTeams().length}개 팀 표시 중 / 전체 ${A.dash.teams.length}개 · 확인 필요 ${A.dash.need_attention}개`;
}

/* ------------------------------------------------------------------ review */

function renderReview() {
  const d = A.detail;
  if (!d) return '<div class="empty">불러오는 중…</div>';
  if (d.virtual) return renderVirtualReview(d);
  const t = d.team, b = d.budget, e = currentExpense(), doc = currentDoc(e);
  const revCount = d.expenses.filter(x => x.status === 'revision').length;

  return `
  <div class="review-head">
    <button class="back-btn" data-action="go-dashboard" data-testid="btn-back">← 대시보드</button>
    <h1>${esc(t.name)} <span class="badge real">실제 연결</span></h1>
    <span class="pill ${t.status}" data-testid="review-team-status">${esc(t.status_label)}</span>
    ${t.needs_resubmit ? '<span class="tag-updated">참여자 변경분 재제출됨</span>' : ''}
    <span class="muted small">최근 활동 ${esc((t.last_activity || '').slice(0, 16))} · 전용 링크 /team/${esc(t.slug)}</span>
    <div style="flex:1"></div>
    <a class="btn btn-outline" href="${teamUrl(t.slug)}" target="_blank">참여자 화면 보기 ↗</a>
  </div>

  <div class="review-summary">
    <div class="mini-stat"><div class="k">지원금</div><div class="v">${won(b.total)}</div></div>
    <div class="mini-stat"><div class="k">등록 지출</div><div class="v">${won(b.spent)}</div><div class="muted" style="font-size:11px">확정 ${num(b.confirmed)} · 검토중 ${num(b.reviewing)}${b.revision ? ` · 보완 ${num(b.revision)}` : ''}</div></div>
    <div class="mini-stat"><div class="k">예상 잔액</div><div class="v ${b.remaining < 0 ? 'neg' : ''}" data-testid="review-remaining">${won(b.remaining)}</div></div>
    <div class="mini-stat"><div class="k">집행률</div><div class="v">${b.rate}%</div></div>
    <div class="mini-stat"><div class="k">증빙 준비율</div><div class="v" style="color:var(--purple)">${d.evidence.rate}% (${d.evidence.done}/${d.evidence.required})</div></div>
    <div class="mini-stat"><div class="k">확인 필요</div><div class="v" style="color:${d.attention_count ? 'var(--warn)' : 'var(--ok)'}">${d.attention_count}건</div></div>
  </div>

  <div class="panel" style="margin-bottom:12px">
    <div class="exp-tabs">
      ${d.expenses.map(x => `
        <button class="exp-tab ${x.id === A.expId ? 'active' : ''}" data-action="select-exp" data-id="${x.id}" data-testid="exp-tab-${x.seq}">
          ${pad3(x.seq)} ${esc(x.merchant)}
          <span class="pill ${x.status}">${x.status === 'confirmed' ? '확정' : x.status === 'reviewing' ? '검토중' : '보완요청'}</span>
          ${x.missing_count ? `<span class="flag missing">증빙 ${x.missing_count} 누락</span>` : ''}
          ${x.participant_updated_at ? '<span class="tag-updated">참여자 수정됨</span>' : ''}
          <small>${esc(x.category_name)} · 반영 ${won(x.amount_reflected)}${x.amount_total !== x.amount_reflected ? ` (결제 ${won(x.amount_total)})` : ''}</small>
        </button>`).join('')}
    </div>
  </div>

  ${!e ? '<div class="panel empty">등록된 지출이 없습니다.</div>' : `
  <div class="review-grid">
    <div class="panel preview-panel">
      <div class="panel-head">
        <h2>원본 증빙자료 <span class="count">${e.docs.length}건 · ${pad3(e.seq)} ${esc(e.merchant)}</span></h2>
      </div>
      <div class="preview-body">
        ${e.docs.length ? `
        <div class="doc-chips">
          ${e.docs.map(dc => `<button class="doc-chip ${doc && dc.id === doc.id ? 'active' : ''}" data-action="select-doc" data-doc="${dc.id}" data-testid="doc-chip-${dc.label}">${esc(dc.label)}${dc.amount ? ` · ${num(dc.amount)}` : ''}${isChangedDoc(e, dc) ? ' <span class="tag-updated">변경분</span>' : ''}</button>`).join('')}
        </div>
        <div class="preview-frame">
          <img src="${asset(doc.preview)}" alt="${esc(doc.label)}" data-testid="preview-img">
        </div>
        <div class="preview-meta">
          <div><b>${esc(doc.label)}</b>${isChangedDoc(e, doc) ? ' <span class="tag-updated">변경분</span>' : ''} · ${esc(doc.filename)}</div>
          <div>${doc.amount ? won(doc.amount) : ''}</div>
        </div>
        ${e.docs.length > 1 ? `<div class="note">증빙 ${e.docs.length}건이 하나의 지출로 묶여 있습니다. 금액을 합산하지 않고 사업비 반영금액 기준으로 검토합니다.</div>` : ''}
        ` : '<div class="empty">연결된 증빙자료가 없습니다.</div>'}
      </div>
    </div>

    <div class="right-col">
      ${e.participant_updated_at ? `
      <div class="banner warn" data-testid="participant-updated-banner">
        <b>참여자가 자료를 수정했습니다 · 변경된 자료만 다시 확인하세요</b>
        수정 시각 ${esc(e.participant_updated_at.slice(0, 16))} · 변경분에는 <span class="tag-updated">변경분</span> 표시가 붙습니다.
      </div>` : ''}
      ${e.status === 'revision' && e.revision ? `
      <div class="banner revision" data-testid="revision-sent-banner">
        <b>보완 요청됨 · 참여자 화면에 반영되었습니다</b>
        ${esc(e.revision.message || '')}${e.revision.items && e.revision.items.length ? ` (요청 항목: ${e.revision.items.map(i => esc(i.label)).join(', ')})` : ''}
      </div>` : ''}

      <div class="card">
        <h3>지출정보 <span class="pill ${e.status}">${e.status === 'confirmed' ? '✓ 검토 완료(확정)' : e.status === 'reviewing' ? '검토 대기' : '보완 요청'}</span></h3>
        <div class="kv"><span class="k">거래일자</span><span class="v">${esc(e.date)}</span></div>
        <div class="kv"><span class="k">가맹점</span><span class="v">${esc(e.merchant)}</span></div>
        <div class="kv"><span class="k">비목</span><span class="v">${esc(e.category_name)}</span></div>
        <div class="kv"><span class="k">결제수단</span><span class="v">${esc(e.payment_method)}</span></div>
        ${e.discount ? `<div class="kv"><span class="k">할인 전 금액</span><span class="v">${won(e.list_total)}</span></div>
        <div class="kv"><span class="k">할인금액</span><span class="v disc">-${won(e.discount)}</span></div>` : ''}
        <div class="kv"><span class="k">최종 결제금액</span><span class="v">${won(e.amount_total)}</span></div>
        <div class="kv"><span class="k">사업비 반영금액</span><span class="v strong" data-testid="review-reflected">${won(e.amount_reflected)}</span></div>
        ${e.amount_total !== e.amount_reflected ? `<div class="note">실제 결제 ${won(e.amount_total)} 중 ${won(e.amount_reflected)}만 사업비 반영${e.vat ? ` (부가세 ${won(e.vat)} 제외)` : ` (차액 ${won(e.amount_total - e.amount_reflected)} 제외)`}.</div>` : ''}
        ${e.memo ? `<div class="note">참여자 메모: ${esc(e.memo)}</div>` : ''}
      </div>

      <div class="card">
        <h3>산출내역 <span class="count muted" style="font-weight:600;font-size:12px">${e.items.length}개 품목</span></h3>
        <div class="items-scroll">
          <table class="items" data-testid="review-items">
            <thead><tr><th>품목명</th><th>단가</th><th>수량</th><th>금액</th><th>할인</th><th>결제금액</th></tr></thead>
            <tbody>
              ${e.items.map(it => {
                const amt = Number(it.unit) * Number(it.qty);
                const pay = it.pay != null ? it.pay : amt - Number(it.discount || 0);
                return `<tr>
                  <td>${esc(it.name)}${it.note ? `<div class="muted" style="font-size:10.5px">${esc(it.note)}</div>` : ''}</td>
                  <td>${num(it.unit)}</td><td>${it.qty}</td><td>${num(amt)}</td>
                  <td class="${it.discount ? 'disc' : ''}">${it.discount ? '-' + num(it.discount) : '-'}</td>
                  <td><b>${num(pay)}</b></td>
                </tr>`;
              }).join('')}
              <tr class="total"><td>합계</td><td></td><td></td><td>${num(e.list_total)}</td><td class="disc">${e.discount ? '-' + num(e.discount) : '-'}</td><td>${num(e.amount_total)}</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <h3>증빙 확인 결과 <span class="pill ${e.missing_count ? 'revision' : 'confirmed'}">${e.missing_count ? e.missing_count + '건 누락' : '모두 충족'}</span></h3>
        ${e.checklist.map(chk => `
          <div class="check-row">
            <span class="check-ico ${chk.status}">${chk.status === 'done' ? '✓' : chk.status === 'missing' ? '○' : '–'}</span>
            <div class="check-main">
              <b>${esc(chk.label)} <span class="muted" style="font-weight:500">${chk.status === 'done' ? '· 확인됨' : chk.status === 'missing' ? '· 누락' : '· 해당 없음'}</span></b>
              <span>${chk.status === 'done' && chk.doc_label ? esc(chk.doc_label) + (chk.doc_count > 1 ? ` 외 ${chk.doc_count - 1}건` : '') : chk.why}</span>
            </div>
          </div>`).join('')}
        <div class="note">기준: 담당자가 설정한 비목별 체크리스트(다과비·재료비·인쇄제작비·강사비·행사운영비). 10만원 이상 견적서, 계좌이체 시 이체확인증이 추가로 필요합니다.</div>
      </div>

      ${e.revision && e.status === 'revision' ? `
      <div class="card" data-testid="revision-card">
        <h3>보완 요청 내용</h3>
        <div class="kv"><span class="k">요청 시각</span><span class="v">${esc((e.revision.requested_at || '').slice(0, 16))}</span></div>
        <div style="margin-top:4px;font-weight:700">${esc(e.revision.message || '')}</div>
        ${e.revision.items && e.revision.items.length ? `<div class="note">요청 항목: ${e.revision.items.map(i => esc(i.label)).join(', ')}</div>` : ''}
      </div>` : ''}

      ${A.revMode ? `
      <div class="card rev-form" data-testid="rev-form">
        <h3>보완 요청 작성</h3>
        ${e.checklist.filter(c => c.status === 'missing').length ? `
          <div class="muted" style="font-size:12px;margin-bottom:4px">보완 요청할 항목</div>
          ${e.checklist.filter(c => c.status === 'missing').map(c => `
            <label class="cb"><input type="checkbox" data-rev-item="${c.key}" ${A.revItems[c.key] !== false ? 'checked' : ''}> ${esc(c.label)}</label>`).join('')}
        ` : '<div class="note" style="margin-top:0">누락된 체크리스트 항목은 없습니다. 메시지로 보완을 요청할 수 있습니다.</div>'}
        <textarea data-rev-msg placeholder="예: 참석자 출석부를 첨부해 주세요." data-testid="rev-msg">${esc(A.revMsg)}</textarea>
        <div class="row">
          <button class="btn btn-outline" data-action="rev-cancel">취소</button>
          <button class="btn btn-danger" data-action="rev-send" data-testid="rev-send" ${A.busy ? 'disabled' : ''}>보완 요청 보내기</button>
        </div>
      </div>` : ''}

      <div class="card" style="padding:0">
        <div class="action-bar">
          <button class="btn btn-danger-soft" data-action="rev-open" data-testid="btn-request-revision" ${e.status === 'confirmed' && !e.missing_count ? '' : ''}>보완 요청</button>
          <div class="spacer"></div>
          <span class="muted" style="font-size:11.5px">${e.status === 'confirmed' ? '이미 검토 완료된 지출입니다' : e.missing_count ? `누락 증빙 ${e.missing_count}건` : '누락 증빙 없음'}</span>
          <button class="btn btn-ok" data-action="confirm-exp" data-testid="btn-confirm" ${A.busy || e.status === 'confirmed' ? 'disabled' : ''}>검토 완료</button>
        </div>
      </div>

      <div class="card">
        <h3>최근 활동</h3>
        <div class="timeline">
          ${(d.activity || []).slice(0, 8).map(a => `
            <div class="item"><span class="who ${a.actor === '담당자' ? 'admin' : 'participant'}">${esc(a.actor)}</span><span style="flex:1">${esc(a.message)}</span><span class="ts">${esc(a.ts.slice(5, 16))}</span></div>`).join('') || '<div class="muted">활동 기록이 없습니다.</div>'}
        </div>
      </div>
    </div>
  </div>`}`;
}

function renderVirtualReview(d) {
  const t = d.team, b = d.budget, ov = d.overview;
  return `
  <div class="review-head">
    <button class="back-btn" data-action="go-dashboard">← 대시보드</button>
    <h1>${esc(t.name)} <span class="badge virtual">가상 팀</span></h1>
    <span class="pill ${t.status}">${esc(t.status_label)}</span>
    <span class="muted small">담당 ${esc(t.leader || '-')} · 최근 활동 ${esc((t.last_activity || '').slice(0, 16))}</span>
  </div>
  <div class="review-summary">
    <div class="mini-stat"><div class="k">지원금</div><div class="v">${won(b.total)}</div></div>
    <div class="mini-stat"><div class="k">등록 지출</div><div class="v">${won(b.spent)}</div></div>
    <div class="mini-stat"><div class="k">예상 잔액</div><div class="v ${b.remaining < 0 ? 'neg' : ''}">${won(b.remaining)}</div></div>
    <div class="mini-stat"><div class="k">집행률</div><div class="v">${b.rate}%</div></div>
    <div class="mini-stat"><div class="k">증빙 준비율</div><div class="v" style="color:var(--purple)">${d.evidence.rate}%</div></div>
    <div class="mini-stat"><div class="k">확인 필요</div><div class="v">${ov.flag_count}건</div></div>
  </div>
  <div class="panel virtual-note">
    <b>가상 팀 요약 데이터입니다.</b>
    <p class="muted">1차 프로토타입에서는 60개 팀 현황 집계를 위해 가상 59개 팀을 요약 값으로 생성했습니다. 실제 증빙 프리뷰·보완 요청·검토 완료 동작은 실제 연결된 <b>청바지팀</b>에서 확인할 수 있습니다.</p>
    <div style="margin-top:8px">
      ${ov.flags.over_budget ? '<span class="flag over">예산 초과</span>' : ''}
      ${ov.flags.missing_evidence ? '<span class="flag missing">증빙 누락</span>' : ''}
      ${ov.flags.long_inactive ? '<span class="flag inactive">장기간 미등록</span>' : ''}
      ${ov.flags.deadline_imminent ? '<span class="flag imminent">마감 임박</span>' : ''}
    </div>
    <div class="note">전용 링크: /team/${esc(t.slug)} (가상) · 제출일 ${esc((t.submitted_at || '-').slice(0, 10))}</div>
  </div>`;
}

/* ------------------------------------------------------------------ actions */

async function reloadReview(keepScroll = true) {
  const y = window.scrollY;
  A.detail = await api(`/api/admin/team/${A.slug}`);
  A.pollSig = detailSig(A.detail);
  if (!A.detail.virtual) {
    if (!A.detail.expenses.find(e => e.id === A.expId)) {
      const e = A.detail.expenses[0]; A.expId = e ? e.id : null; A.docId = e && e.docs.length ? e.docs[0].id : null;
    }
    const e = currentExpense();
    if (e && !e.docs.find(d => d.id === A.docId)) A.docId = e.docs.length ? e.docs[0].id : null;
  }
  render();
  if (keepScroll) window.scrollTo(0, y);
}

async function sendRevision() {
  const e = currentExpense();
  if (!e) return;
  const items = e.checklist.filter(c => c.status === 'missing' && A.revItems[c.key] !== false)
    .map(c => ({ key: c.key, label: c.label }));
  const message = (A.revMsg || '').trim() || (items.length ? `${items.map(i => i.label).join(', ')} 자료를 보완해 주세요.` : '');
  if (!items.length && !message) { toast('보완 요청 항목이나 메시지를 입력해 주세요.'); return; }
  A.busy = true;
  try {
    await api(`/api/expenses/${e.id}/revision`, { method: 'POST', body: { items, message } });
    A.busy = false; A.revMode = false; A.revItems = {}; A.revMsg = '';
    toast('보완 요청을 보냈습니다 · 참여자 화면에 반영됩니다');
    await reloadReview();
  } catch (err) { A.busy = false; toast(err.message); }
}

async function confirmExpense() {
  const e = currentExpense();
  if (!e) return;
  A.busy = true;
  try {
    await api(`/api/expenses/${e.id}/confirm`, { method: 'POST', body: {} });
    A.busy = false; A.revMode = false;
    toast('검토 완료로 처리했습니다 · 참여자 화면에 확정으로 표시됩니다');
    await reloadReview();
  } catch (err) { A.busy = false; toast(err.message); }
}

/* ------------------------------------------------------------------ render root */

function render() {
  if (A.view === 'dashboard') {
    $('#main').innerHTML = renderDashboard();
    refreshTable();
  } else {
    $('#main').innerHTML = renderReview();
  }
  if (A.dash) {
    $('#side-program').textContent = A.dash.program.name;
    $('#side-deadline').textContent = `정산 마감 D-${A.dash.program.dday}`;
  }
}

document.addEventListener('click', async (ev) => {
  const el = ev.target.closest('[data-action]');
  if (!el) return;
  const act = el.dataset.action;

  if (act === 'go-dashboard') { A.view = 'dashboard'; A.slug = null; A.detail = null; await loadDashboard(); render(); window.scrollTo(0, 0); return; }
  if (act === 'status-filter') { A.statusFilter = el.dataset.status; render(); return; }
  if (act === 'filter') { A.filter = el.dataset.filter; render(); return; }
  if (act === 'open-review') {
    const slug = el.dataset.slug;
    if (slug) { await openReview(slug); }
    return;
  }
  if (act === 'select-exp') {
    A.expId = Number(el.dataset.id);
    const e = currentExpense();
    A.docId = e && e.docs.length ? e.docs[0].id : null;
    A.revMode = false; A.revItems = {}; A.revMsg = '';
    render(); return;
  }
  if (act === 'select-doc') { A.docId = el.dataset.doc; render(); return; }
  if (act === 'rev-open') { A.revMode = true; A.revItems = {}; A.revMsg = ''; render();
    const ta = $('[data-rev-msg]'); if (ta) { ta.focus(); } return; }
  if (act === 'rev-cancel') { A.revMode = false; A.revItems = {}; A.revMsg = ''; render(); return; }
  if (act === 'rev-send') { await sendRevision(); return; }
  if (act === 'confirm-exp') { await confirmExpense(); return; }
  if (act === 'reset-demo') {
    if (!confirm('데모 데이터를 처음 상태로 되돌릴까요?')) return;
    await api('/api/admin/reset', { method: 'POST', body: {} });
    A.view = 'dashboard'; A.slug = null; A.detail = null; A.statusFilter = 'all'; A.filter = 'all'; A.search = '';
    await loadDashboard(); render(); toast('데모 데이터를 초기화했습니다'); return;
  }
});

document.addEventListener('input', (ev) => {
  const t = ev.target;
  if (t.id === 'search') { A.search = t.value; refreshTable(); return; }
  if (t.dataset && t.dataset.revMsg != null) { A.revMsg = t.value; return; }
});
document.addEventListener('change', (ev) => {
  const t = ev.target;
  if (t.dataset && t.dataset.revItem) { A.revItems[t.dataset.revItem] = t.checked; }
});

/* polling: 참여자 화면의 변경(자료 추가·제출)을 담당자 화면에 즉시 반영 */
async function poll() {
  try {
    if (A.view === 'dashboard') {
      const d = await api('/api/admin/dashboard');
      const sig = dashSig(d);
      if (sig !== A.pollSig) {
        A.dash = d; A.pollSig = sig;
        if (!document.activeElement || document.activeElement.id !== 'search') render();
      }
    } else if (A.view === 'review' && A.slug && !A.revMode) {
      const d = await api(`/api/admin/team/${A.slug}`);
      const sig = detailSig(d);
      if (sig !== A.pollSig) { A.detail = d; A.pollSig = sig; render(); }
    }
  } catch (e) { /* ignore */ }
}

(async () => {
  try {
    await loadDashboard();
    const slug = new URLSearchParams(location.search).get('team');
    if (slug) { await openReview(slug); } else { render(); }
    setInterval(poll, 3000);
  } catch (err) {
    $('#main').innerHTML = `<div class="empty">데이터를 불러오지 못했습니다: ${esc(err.message)}</div>`;
  }
})();
