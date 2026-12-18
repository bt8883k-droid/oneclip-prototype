/* OneClip — 정적 호스팅(GitHub Pages / file: 등 server.py가 없는 환경)용 브라우저 내장 백엔드.
 *
 * server.py + SQLite API와 동일한 경로·응답 계약을 브라우저 localStorage + 시드 데이터(JSON)로 구현한다.
 * - 서버 모드(./serve.sh, 127.0.0.1)에서는 이 모듈이 사용되지 않는다(기존 fetch 그대로).
 * - 정적 모드(window.ONECLIP_CONFIG.mode === 'static', github.io, file:, 또는 API 응답이 JSON이 아닐 때)에서
 *   team.js / admin.js 의 api() 가 이 모듈의 request() 로 자동 폴백한다.
 * - 같은 브라우저(같은 origin)의 탭끼리는 localStorage 를 공유하므로 3초 폴링으로 동기화된다.
 */
(function (global) {
  'use strict';

  const STORAGE_KEY = 'oneclip.pages.db.v1';

  const PROGRAM_NAME = '부산청년학교';
  const DEADLINE = '2027-01-10';

  const STATUS_LABELS = {
    done: '검토 완료',
    reviewing: '검토 대기',
    revision: '보완 요청',
    unsubmitted: '미제출',
  };
  const EXPENSE_STATUS_LABELS = {
    confirmed: '확정',
    reviewing: '검토중',
    revision: '보완요청',
  };
  const CATEGORY_GUIDE = {
    '다과비': '행사·모임 참석자에게 제공한 다과·음료 구입비. 참석 인원 확인이 필요합니다.',
    '재료비': '프로그램 운영에 직접 사용한 재료·소모품 구입비.',
    '인쇄제작비': '홍보물·배너·인쇄물 제작비. 10만원 이상은 견적서(비교견적)가 필요합니다.',
    '강사비': '강사에게 지급한 강의료. 청구서와 이체확인증, 참석자 확인이 필요합니다.',
    '행사운영비': '행사 진행에 필요한 물품 임차·운영비.',
  };
  const REQUIREMENT_RULES = {
    '다과비': [
      { key: 'receipt', label: '카드영수증', types: ['card_receipt', 'tax_invoice'], rule: 'always',
        why: '결제 사실과 금액을 확인하는 기본 증빙입니다.' },
      { key: 'item_photo', label: '구입물품 사진', types: ['item_photo'], rule: 'always',
        why: '물품이 실제로 구입되어 사용되었는지 확인합니다.' },
      { key: 'attendance', label: '참석자 출석부', types: ['attendance'], rule: 'always',
        why: '다과비는 참석 인원과 지출의 관련성을 확인해야 합니다.' },
    ],
    '재료비': [
      { key: 'receipt', label: '영수증·세금계산서', types: ['card_receipt', 'tax_invoice'], rule: 'always',
        why: '결제 사실과 금액을 확인하는 기본 증빙입니다.' },
      { key: 'item_photo', label: '구입물품 사진', types: ['item_photo'], rule: 'always',
        why: '재료가 실제로 구입되었는지 확인합니다.' },
      { key: 'statement', label: '거래명세서', types: ['statement', 'delivery_note'], rule: 'always',
        why: '품목과 수량이 영수증 내용과 일치하는지 확인합니다.' },
    ],
    '인쇄제작비': [
      { key: 'receipt', label: '세금계산서·영수증', types: ['tax_invoice', 'card_receipt'], rule: 'always',
        why: '거래 사실과 공급가액을 확인하는 기본 증빙입니다.' },
      { key: 'quote', label: '견적서·비교견적서', types: ['quote', 'compare_quote'], rule: 'gte_100000',
        why: '10만원 이상 제작비는 적정 가격 비교를 확인합니다.' },
      { key: 'transfer', label: '이체확인증', types: ['transfer'], rule: 'transfer',
        why: '계좌이체로 지급한 경우 실제 입금 사실을 확인합니다.' },
      { key: 'result_photo', label: '결과물 사진', types: ['item_photo', 'result_photo', 'design_sheet'], rule: 'always',
        why: '제작된 결과물이 실제로 납품되었는지 확인합니다.' },
    ],
    '강사비': [
      { key: 'invoice', label: '강사료 청구서', types: ['invoice', 'tax_invoice'], rule: 'always',
        why: '강의 제공과 지급 요청 사실을 확인합니다.' },
      { key: 'transfer', label: '이체확인증', types: ['transfer'], rule: 'always',
        why: '강사에게 실제로 지급되었는지 확인합니다.' },
      { key: 'attendance', label: '참석자 출석부', types: ['attendance'], rule: 'always',
        why: '강의가 실제로 진행되었는지 확인합니다.' },
    ],
    '행사운영비': [
      { key: 'receipt', label: '카드영수증·세금계산서', types: ['card_receipt', 'tax_invoice'], rule: 'always',
        why: '결제 사실과 금액을 확인하는 기본 증빙입니다.' },
      { key: 'event_photo', label: '행사 사진', types: ['event_photo', 'item_photo'], rule: 'always',
        why: '행사 운영에 사용되었는지 확인합니다.' },
    ],
  };
  const DOC_TYPE_LABELS = {
    card_receipt: '카드영수증', tax_invoice: '세금계산서', quote: '견적서', compare_quote: '비교견적서',
    transfer: '이체확인증', statement: '거래명세서', delivery_note: '납품서', biz_license: '사업자등록증',
    item_photo: '구입물품 사진', result_photo: '결과물 사진', design_sheet: '디자인 시안',
    invoice: '강사료 청구서', attendance: '참석자 출석부', event_photo: '행사 사진',
  };
  const GENERIC_PREVIEW = {
    card_receipt: 'previews/generic_receipt.svg', tax_invoice: 'previews/generic_taxinvoice.svg',
    quote: 'previews/generic_quote.svg', compare_quote: 'previews/generic_quote.svg',
    transfer: 'previews/generic_transfer.svg', statement: 'previews/generic_statement.svg',
    delivery_note: 'previews/generic_statement.svg', biz_license: 'previews/generic_doc.svg',
    item_photo: 'previews/generic_photo.svg', result_photo: 'previews/generic_photo.svg',
    design_sheet: 'previews/generic_photo.svg', invoice: 'previews/generic_quote.svg',
    attendance: 'previews/generic_attendance.svg', event_photo: 'previews/generic_photo.svg',
  };

  // ---------------------------------------------------------------- 유틸

  const pad2 = n => String(n).padStart(2, '0');
  function nowIso(d) {
    d = d || new Date();
    return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ` +
           `${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
  }
  function todayStr(d) {
    d = d || new Date();
    return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
  }
  function dday() {
    const dl = DEADLINE.split('-').map(Number);
    const t = new Date();
    const a = Date.UTC(dl[0], dl[1] - 1, dl[2]);
    const b = Date.UTC(t.getFullYear(), t.getMonth(), t.getDate());
    return Math.round((a - b) / 86400000);
  }
  function parseDt(s) {
    if (!s) return null;
    const d = new Date(String(s).slice(0, 19).replace(' ', 'T'));
    return isNaN(d.getTime()) ? null : d;
  }
  function wholeDays(from, to) {
    return Math.floor((to - from) / 86400000);
  }
  const intVal = v => {
    const n = Number(v);
    return isFinite(n) ? Math.trunc(n) : 0;
  };
  const round1 = n => Math.round(n * 10) / 10;
  const clone = o => JSON.parse(JSON.stringify(o));
  const randHex = len => {
    let s = '';
    const chars = '0123456789abcdef';
    for (let i = 0; i < len; i++) s += chars[Math.floor(Math.random() * 16)];
    return s;
  };
  const fmtNum = n => Number(n || 0).toLocaleString('en-US');

  // ---------------------------------------------------------------- 모드 판별

  function config() {
    return global.ONECLIP_CONFIG || {};
  }
  function isStatic() {
    const c = config();
    if (c.mode === 'static') return true;
    try {
      if (location.protocol === 'file:') return true;
      if (/\.github\.io$/i.test(location.hostname)) return true;
    } catch (e) { /* ignore */ }
    return false;
  }
  function available() {
    return !!(global.ONECLIP_SEED && Array.isArray(global.ONECLIP_SEED.teams));
  }
  function shouldUse() {
    return isStatic() && available();
  }

  // ---------------------------------------------------------------- 저장소

  let _mem = null;

  function readStore() {
    try {
      const raw = global.localStorage.getItem(STORAGE_KEY);
      if (raw) return JSON.parse(raw);
    } catch (e) { /* localStorage 비사용 환경 */ }
    return _mem ? clone(_mem) : null;
  }
  function writeStore(db) {
    _mem = db;
    try {
      global.localStorage.setItem(STORAGE_KEY, JSON.stringify(db));
    } catch (e) { /* 저장 실패 시 메모리 상태만 유지 */ }
  }
  function maxId(arr) {
    return (arr || []).reduce((m, x) => Math.max(m, Number(x.id) || 0), 0) + 1;
  }
  function freshSeed() {
    if (!available()) throw new Error('시드 데이터를 불러오지 못했습니다.');
    const db = clone(global.ONECLIP_SEED);
    db.program = db.program || { name: PROGRAM_NAME, deadline: DEADLINE };
    db.teams = db.teams || [];
    db.categories = db.categories || [];
    db.expenses = db.expenses || [];
    db.activity = db.activity || [];
    db.seq = {
      team: maxId(db.teams), category: maxId(db.categories),
      expense: maxId(db.expenses), activity: maxId(db.activity),
    };
    return db;
  }
  function ensureSeq(db) {
    if (!db.seq) {
      db.seq = {
        team: maxId(db.teams), category: maxId(db.categories),
        expense: maxId(db.expenses), activity: maxId(db.activity),
      };
    }
    return db.seq;
  }
  function getDb() {
    let db = readStore();
    if (!db || !Array.isArray(db.teams)) {
      db = freshSeed();
      writeStore(db);
    }
    ensureSeq(db);
    return db;
  }
  function commit(db) {
    writeStore(db);
  }

  function httpError(status, payload) {
    const msg = payload.message || payload.error || '요청을 처리하지 못했습니다.';
    const err = new Error(msg);
    err.status = status;
    err.payload = payload;
    return err;
  }

  // ---------------------------------------------------------------- 규칙/집계 (db.py 미러)

  function buildChecklist(categoryName, paymentMethod, amountReflected, docs) {
    const rules = REQUIREMENT_RULES[categoryName] || [];
    const out = [];
    for (const r of rules) {
      let label = r.label;
      if (r.key === 'receipt' && categoryName === '다과비' && paymentMethod !== '카드') {
        label = '세금계산서·영수증';
      }
      let required = true;
      if (r.rule === 'gte_100000') required = amountReflected >= 100000;
      else if (r.rule === 'transfer') required = paymentMethod === '계좌이체';
      const matched = (docs || []).filter(d => r.types.indexOf(d.type) >= 0);
      let status;
      if (!required) status = 'na';
      else if (matched.length) status = 'done';
      else status = 'missing';
      out.push({
        key: r.key,
        label,
        required,
        status,
        why: r.why,
        doc_label: matched.length ? matched[0].label : null,
        doc_id: matched.length ? matched[0].id : null,
        doc_count: matched.length,
      });
    }
    return out;
  }

  function expenseToDict(e, catNames) {
    const d = Object.assign({}, e);
    d.items = d.items || [];
    d.docs = d.docs || [];
    d.checklist = d.checklist || [];
    d.revision = d.revision || null;
    if (catNames && catNames[d.category_id]) d.category_name = catNames[d.category_id];
    d.status_label = EXPENSE_STATUS_LABELS[d.status] || d.status;
    d.missing_count = d.checklist.filter(c => c.status === 'missing').length;
    return d;
  }

  function refreshExpenseChecklist(db, expenseId) {
    const e = db.expenses.find(x => x.id === expenseId);
    if (!e) return;
    const cat = db.categories.find(c => c.id === e.category_id);
    e.checklist = buildChecklist(cat ? cat.name : '', e.payment_method, e.amount_reflected, e.docs || []);
    e.updated_at = nowIso();
  }

  function teamSummary(db, team) {
    const cats = db.categories.filter(c => c.team_id === team.id)
      .slice().sort((a, b) => (Number(a.sort) || 0) - (Number(b.sort) || 0));
    const catNames = {};
    cats.forEach(c => { catNames[c.id] = c.name; });
    const expRows = db.expenses.filter(e => e.team_id === team.id).slice().sort((a, b) => {
      if (a.date !== b.date) return a.date < b.date ? -1 : 1;
      return a.id - b.id;
    });
    const expenses = expRows.map(e => expenseToDict(e, catNames));

    const byCat = {};
    cats.forEach(c => { byCat[c.id] = { budget: c.budget, spent: 0, confirmed: 0, reviewing: 0, revision: 0 }; });
    let spent = 0, confirmed = 0, reviewing = 0, revision = 0, totalReq = 0, doneReq = 0;
    for (const e of expenses) {
      const amount = Number(e.amount_reflected) || 0;
      spent += amount;
      if (e.status === 'confirmed') confirmed += amount;
      else if (e.status === 'revision') revision += amount;
      else reviewing += amount;
      const c = byCat[e.category_id];
      if (c) {
        c.spent += amount;
        c[e.status] = (c[e.status] || 0) + amount;
      }
      for (const chk of e.checklist) {
        if (chk.required) {
          totalReq += 1;
          if (chk.status === 'done') doneReq += 1;
        }
      }
    }
    const categories = cats.map(c => {
      const b = byCat[c.id];
      const out = Object.assign({}, c, {
        spent: b.spent, confirmed: b.confirmed, reviewing: b.reviewing, revision: b.revision,
        remaining: c.budget - b.spent,
        rate: c.budget ? round1(b.spent / c.budget * 100) : 0,
      });
      out.guideline = c.guideline || CATEGORY_GUIDE[c.name] || '';
      out.required_docs = (REQUIREMENT_RULES[c.name] || []).map(r => r.label);
      return out;
    });

    const totalBudget = categories.reduce((s, c) => s + (Number(c.budget) || 0), 0);
    const remaining = totalBudget - spent;
    const evidenceRate = totalReq ? round1(doneReq / totalReq * 100) : 100.0;
    const attention = [];
    for (const e of expenses) {
      for (const chk of e.checklist) {
        if (chk.status === 'missing') {
          attention.push({
            type: 'missing_doc', expense_id: e.id, seq: e.seq,
            merchant: e.merchant, category_name: e.category_name,
            label: chk.label, key: chk.key,
            message: `${chk.label}가 아직 없습니다.`,
          });
        }
      }
      if (e.status === 'revision' && e.revision) {
        attention.push({
          type: 'revision', expense_id: e.id, seq: e.seq,
          merchant: e.merchant, category_name: e.category_name,
          label: '보완 요청', message: e.revision.message || '',
          items: e.revision.items || [],
        });
      }
    }

    return {
      team: {
        id: team.id, slug: team.slug, name: team.name, leader: team.leader,
        status: team.status, status_label: STATUS_LABELS[team.status] || team.status,
        token: team.token, submitted_at: team.submitted_at,
        needs_resubmit: !!team.needs_resubmit, last_activity: team.last_activity,
        is_virtual: !!team.is_virtual,
      },
      program: { name: PROGRAM_NAME, deadline: DEADLINE, dday: dday() },
      budget: {
        total: totalBudget, spent, remaining, confirmed, reviewing, revision,
        rate: totalBudget ? round1(spent / totalBudget * 100) : 0,
        over_budget: spent > totalBudget,
      },
      evidence: { rate: evidenceRate, done: doneReq, required: totalReq },
      categories, expenses, attention, attention_count: attention.length,
    };
  }

  function teamOverview(db, prog) {
    const now = new Date();
    const out = [];
    const teams = db.teams.slice().sort((a, b) => a.id - b.id);
    for (const t of teams) {
      let budget, spent, confirmed, reviewing, evidence, status, flags, missingItems;
      if (!t.is_virtual) {
        const summ = teamSummary(db, t);
        const b = summ.budget;
        budget = b.total; spent = b.spent;
        confirmed = b.confirmed; reviewing = b.reviewing + b.revision;
        evidence = summ.evidence.rate;
        status = t.status;
        const last = parseDt(t.last_activity || '');
        const longInactive = !!(last && wholeDays(last, now) >= 14 && (status === 'reviewing' || status === 'revision'));
        flags = {
          over_budget: spent > budget,
          missing_evidence: status !== 'unsubmitted' && evidence < 100.0,
          long_inactive: longInactive,
          deadline_imminent: status === 'unsubmitted' && prog.dday <= 30,
        };
        missingItems = summ.attention_count;
      } else {
        budget = t.total_budget; spent = t.v_spent;
        confirmed = t.v_confirmed; reviewing = t.v_reviewing;
        evidence = t.v_evidence_rate;
        status = t.status;
        flags = {
          over_budget: !!t.v_over_budget,
          missing_evidence: !!t.v_missing_evidence,
          long_inactive: !!t.v_long_inactive,
          deadline_imminent: !!t.v_deadline_imminent,
        };
        missingItems = 0;
      }
      const rate = budget ? round1(spent / budget * 100) : 0;
      const last = parseDt(t.last_activity || '');
      out.push({
        id: t.id, slug: t.slug, name: t.name, leader: t.leader,
        is_virtual: !!t.is_virtual, status,
        status_label: STATUS_LABELS[status] || status,
        budget, spent, remaining: budget - spent, confirmed, reviewing,
        rate, evidence_rate: evidence, flags,
        flag_count: Object.keys(flags).filter(k => flags[k]).length,
        attention_count: missingItems,
        last_activity: t.last_activity,
        days_inactive: last ? wholeDays(last, now) : null,
        submitted_at: t.submitted_at, token: t.token,
        needs_resubmit: !!t.needs_resubmit,
      });
    }
    return out;
  }

  function dashboardPayload(db) {
    const prog = { name: PROGRAM_NAME, deadline: DEADLINE, dday: dday() };
    const teams = teamOverview(db, prog);
    const counts = { total: teams.length, done: 0, reviewing: 0, revision: 0, unsubmitted: 0 };
    for (const t of teams) counts[t.status] = (counts[t.status] || 0) + 1;
    const totalBudget = teams.reduce((s, t) => s + t.budget, 0);
    const totalSpent = teams.reduce((s, t) => s + t.spent, 0);
    const totalConfirmed = teams.reduce((s, t) => s + t.confirmed, 0);
    const totalReviewing = teams.reduce((s, t) => s + t.reviewing, 0);
    const evidenceBase = teams.filter(t => t.status !== 'unsubmitted');
    const evBudget = evidenceBase.reduce((s, t) => s + t.budget, 0);
    const evidenceRate = evidenceBase.length
      ? round1(evidenceBase.reduce((s, t) => s + t.evidence_rate * t.budget, 0) / evBudget)
      : 0;
    const filters = {
      over_budget: teams.filter(t => t.flags.over_budget).length,
      missing_evidence: teams.filter(t => t.flags.missing_evidence).length,
      long_inactive: teams.filter(t => t.flags.long_inactive).length,
      deadline_imminent: teams.filter(t => t.flags.deadline_imminent).length,
    };
    const needAttention = teams.filter(t => t.flag_count > 0).length;
    return {
      program: prog,
      counts,
      aggregate: {
        total_budget: totalBudget,
        total_spent: totalSpent,
        expected_remaining: totalBudget - totalSpent,
        confirmed: totalConfirmed,
        reviewing: totalReviewing,
        execution_rate: totalBudget ? round1(totalSpent / totalBudget * 100) : 0,
        evidence_rate: evidenceRate,
      },
      filters,
      need_attention: needAttention,
      teams,
      updated_at: nowIso(),
    };
  }

  // ---------------------------------------------------------------- API 동작

  function getTeamBySlug(db, slug) {
    return db.teams.find(t => t.slug === slug) || null;
  }

  function apiTeamDetail(db, slug) {
    const t = getTeamBySlug(db, slug);
    if (!t) throw httpError(404, { error: 'team_not_found' });
    if (t.is_virtual) {
      const prog = { name: PROGRAM_NAME, deadline: DEADLINE, dday: dday() };
      const ov = teamOverview(db, prog).find(x => x.slug === slug);
      return {
        virtual: true, program: prog,
        team: {
          id: t.id, slug: t.slug, name: t.name, leader: t.leader,
          status: t.status, status_label: STATUS_LABELS[t.status] || t.status,
          is_virtual: true, submitted_at: t.submitted_at, last_activity: t.last_activity,
        },
        budget: {
          total: ov.budget, spent: ov.spent, remaining: ov.remaining,
          confirmed: ov.confirmed, reviewing: ov.reviewing,
          rate: ov.rate, over_budget: ov.flags.over_budget,
        },
        evidence: { rate: ov.evidence_rate },
        categories: [], expenses: [], attention: [], attention_count: ov.attention_count,
        overview: ov, activity: [],
      };
    }
    const summ = teamSummary(db, t);
    const activity = db.activity.filter(a => a.team_id === t.id)
      .slice().sort((a, b) => b.id - a.id).slice(0, 30)
      .map(a => Object.assign({}, a));
    summ.activity = activity;
    summ.virtual = false;
    return summ;
  }

  function apiTeamSummary(db, slug) {
    const t = getTeamBySlug(db, slug);
    if (!t) throw httpError(404, { error: 'team_not_found' });
    const summ = teamSummary(db, t);
    return {
      budget: summ.budget,
      evidence: summ.evidence,
      attention: summ.attention,
      attention_count: summ.attention_count,
      team: summ.team,
      categories: summ.categories.map(c => ({
        id: c.id, name: c.name, budget: c.budget, spent: c.spent,
        remaining: c.remaining, rate: c.rate, confirmed: c.confirmed,
        reviewing: c.reviewing, revision: c.revision,
      })),
      expenses: summ.expenses.map(e => ({
        id: e.id, seq: e.seq, status: e.status, status_label: e.status_label,
        missing_count: e.missing_count, participant_updated_at: e.participant_updated_at,
        revision: e.revision, updated_at: e.updated_at,
      })),
      updated_at: nowIso(),
    };
  }

  function logActivity(db, teamId, expenseId, actor, message) {
    const id = ensureSeq(db).activity++;
    db.activity.push({ id, team_id: teamId, expense_id: expenseId, ts: nowIso(), actor, message });
  }

  function recalcTeamStatus(db, teamId) {
    const team = db.teams.find(t => t.id === teamId);
    const statuses = db.expenses.filter(e => e.team_id === teamId).map(e => e.status);
    let st;
    if (statuses.indexOf('revision') >= 0) st = 'revision';
    else if (statuses.indexOf('reviewing') >= 0) st = 'reviewing';
    else if (statuses.length) st = 'done';
    else st = 'unsubmitted';
    if (team) {
      team.status = st;
      team.last_activity = nowIso();
    }
    return st;
  }

  function apiCreateExpense(db, slug, body) {
    const t = getTeamBySlug(db, slug);
    if (!t || t.is_virtual) throw httpError(404, { error: 'team_not_found' });
    const cat = db.categories.find(c => c.id === Number(body.category_id) && c.team_id === t.id);
    if (!cat) throw httpError(400, { error: 'category_required', message: '비목을 선택해 주세요.' });
    const seq = (db.expenses.filter(e => e.team_id === t.id).reduce((m, e) => Math.max(m, e.seq || 0), 0)) + 1;
    const items = body.items || [];
    const ts = nowIso();
    const docs = [];
    for (const d of (body.docs || [])) {
      if (!d.type) continue;
      docs.push({
        id: 'd_' + randHex(6),
        type: d.type,
        label: d.label || DOC_TYPE_LABELS[d.type] || d.type,
        filename: d.filename || '업로드_파일',
        amount: d.amount === undefined ? null : d.amount,
        preview: d.preview || GENERIC_PREVIEW[d.type] || 'previews/generic_doc.svg',
        source: 'upload', added_at: ts,
      });
    }
    const amountTotal = intVal(body.amount_total);
    const amountReflected = (body.amount_reflected === undefined || body.amount_reflected === null || body.amount_reflected === '')
      ? amountTotal : intVal(body.amount_reflected);
    const paymentMethod = body.payment_method || '카드';
    const checklist = buildChecklist(cat.name, paymentMethod, amountReflected, docs);
    const eid = ensureSeq(db).expense++;
    db.expenses.push({
      id: eid, team_id: t.id, seq, category_id: cat.id,
      merchant: body.merchant || '(가맹점 미입력)',
      date: body.date || todayStr(),
      payment_method: paymentMethod,
      list_total: intVal(body.list_total || (amountTotal + intVal(body.discount))),
      discount: intVal(body.discount),
      amount_total: amountTotal, amount_reflected: amountReflected,
      supply: body.supply === undefined ? null : body.supply,
      vat: body.vat === undefined ? null : body.vat,
      status: 'reviewing', memo: body.memo || '',
      items, docs, checklist, revision: null,
      participant_updated_at: null, created_at: ts, updated_at: ts, source: 'prototype',
    });
    const needs = t.submitted_at ? 1 : 0;
    t.last_activity = ts;
    t.needs_resubmit = needs;
    t.status = t.status === 'done' ? 'reviewing' : t.status;
    logActivity(db, t.id, eid, '참여자',
      `${cat.name} 지출을 등록했습니다 (${body.merchant || ''} ${fmtNum(amountReflected)}원)`);
    commit(db);
    return { ok: true, expense_id: eid, summary: teamSummary(db, getTeamBySlug(db, slug)) };
  }

  function apiUpdateExpense(db, eid, body) {
    const row = db.expenses.find(e => e.id === eid);
    if (!row) throw httpError(404, { error: 'expense_not_found' });
    let changed = false;
    for (const k of ['merchant', 'date', 'payment_method', 'memo']) {
      if (Object.prototype.hasOwnProperty.call(body, k)) { row[k] = body[k]; changed = true; }
    }
    for (const k of ['list_total', 'discount', 'amount_total', 'amount_reflected']) {
      if (Object.prototype.hasOwnProperty.call(body, k) && body[k] !== null && body[k] !== undefined) {
        row[k] = intVal(body[k]);
        changed = true;
      }
    }
    if (Object.prototype.hasOwnProperty.call(body, 'items')) { row.items = body.items; changed = true; }
    if (body.category_id) { row.category_id = intVal(body.category_id); changed = true; }
    if (changed) row.updated_at = nowIso();
    refreshExpenseChecklist(db, eid);
    const team = db.teams.find(t => t.id === row.team_id);
    if (team) team.last_activity = nowIso();
    commit(db);
    return { ok: true, expense: expenseToDict(row) };
  }

  function apiAddDoc(db, eid, body) {
    const row = db.expenses.find(e => e.id === eid);
    if (!row) throw httpError(404, { error: 'expense_not_found' });
    const dtype = body.type;
    if (!dtype) throw httpError(400, { error: 'type_required' });
    const prevStatus = row.status;
    const ts = nowIso();
    row.docs = row.docs || [];
    row.docs.push({
      id: 'd_' + randHex(6),
      type: dtype,
      label: body.label || DOC_TYPE_LABELS[dtype] || dtype,
      filename: body.filename || '업로드_파일',
      amount: body.amount === undefined ? null : body.amount,
      preview: body.preview || GENERIC_PREVIEW[dtype] || 'previews/generic_doc.svg',
      source: 'upload', added_at: ts,
    });
    row.status = prevStatus === 'revision' ? 'reviewing' : prevStatus;
    row.participant_updated_at = ts;
    row.updated_at = ts;
    refreshExpenseChecklist(db, eid);
    const checklist = row.checklist || [];
    if (prevStatus === 'revision') {
      const rev = row.revision || {};
      const reqKeys = (rev.items || []).map(i => i.key);
      if (reqKeys.length) {
        const doneKeys = new Set(checklist.filter(c => c.status === 'done').map(c => c.key));
        if (reqKeys.every(k => doneKeys.has(k))) {
          row.status = 'reviewing';
          row.revision = null;
        }
      }
    }
    logActivity(db, row.team_id, eid, '참여자',
      `${body.label || DOC_TYPE_LABELS[dtype] || dtype} 자료를 추가했습니다 (${row.merchant})`);
    recalcTeamStatus(db, row.team_id);
    const team = db.teams.find(t => t.id === row.team_id);
    if (team) team.needs_resubmit = team.submitted_at ? 1 : 0;
    commit(db);
    return { ok: true, expense: expenseToDict(row) };
  }

  function apiRequestRevision(db, eid, body) {
    const row = db.expenses.find(e => e.id === eid);
    if (!row) throw httpError(404, { error: 'expense_not_found' });
    const items = body.items || [];
    const message = (body.message || '').trim();
    if (!message && !items.length) throw httpError(400, { error: 'message_or_items_required' });
    const ts = nowIso();
    row.status = 'revision';
    row.revision = { items, message, requested_at: ts, by: '담당자' };
    row.participant_updated_at = null;
    row.updated_at = ts;
    logActivity(db, row.team_id, eid, '담당자',
      `보완 요청: ${message || items.map(i => i.label).join(', ')}`);
    recalcTeamStatus(db, row.team_id);
    commit(db);
    return { ok: true, expense: expenseToDict(row) };
  }

  function apiConfirmExpense(db, eid) {
    const row = db.expenses.find(e => e.id === eid);
    if (!row) throw httpError(404, { error: 'expense_not_found' });
    const ts = nowIso();
    row.status = 'confirmed';
    row.revision = null;
    row.participant_updated_at = null;
    row.updated_at = ts;
    logActivity(db, row.team_id, eid, '담당자',
      `검토 완료: ${row.merchant} (${fmtNum(row.amount_reflected)}원)`);
    const st = recalcTeamStatus(db, row.team_id);
    const team = db.teams.find(t => t.id === row.team_id);
    if (team) team.needs_resubmit = 0;
    commit(db);
    return { ok: true, expense: expenseToDict(row), team_status: st };
  }

  function apiSubmit(db, slug) {
    const t = getTeamBySlug(db, slug);
    if (!t || t.is_virtual) throw httpError(404, { error: 'team_not_found' });
    const ts = nowIso();
    const st = recalcTeamStatus(db, t.id);
    t.submitted_at = ts;
    t.needs_resubmit = 0;
    t.status = st !== 'unsubmitted' ? st : 'reviewing';
    t.last_activity = ts;
    logActivity(db, t.id, null, '참여자', '자료를 최종 제출했습니다');
    commit(db);
    return { ok: true, submitted_at: ts };
  }

  // ---------------------------------------------------------------- 라우터

  async function request(path, opts) {
    opts = opts || {};
    const method = String(opts.method || 'GET').toUpperCase();
    const body = opts.body || {};
    let clean = String(path || '').split('?')[0];
    try { clean = decodeURIComponent(clean); } catch (e) { /* ignore */ }
    if (clean.length > 1) clean = clean.replace(/\/+$/, '');
    const url = new URL(clean, 'http://oneclip.local');
    const p = url.pathname;
    let m;

    const db = getDb();

    if (method === 'GET') {
      if (p === '/api/meta') {
        return {
          program: { name: PROGRAM_NAME, deadline: DEADLINE, dday: dday() },
          today: todayStr(), updated_at: nowIso(),
        };
      }
      if (p === '/api/admin/dashboard') return dashboardPayload(db);
      if ((m = p.match(/^\/api\/admin\/team\/([^/]+)$/))) return apiTeamDetail(db, m[1]);
      if ((m = p.match(/^\/api\/team\/([^/]+)\/summary$/))) return apiTeamSummary(db, m[1]);
      if ((m = p.match(/^\/api\/team\/([^/]+)$/))) return apiTeamDetail(db, m[1]);
      throw httpError(404, { error: 'not_found' });
    }

    if (method === 'POST') {
      if (p === '/api/admin/reset') {
        const fresh = freshSeed();
        commit(fresh);
        return { ok: true };
      }
      if ((m = p.match(/^\/api\/team\/([^/]+)\/expenses$/))) return apiCreateExpense(db, m[1], body);
      if ((m = p.match(/^\/api\/team\/([^/]+)\/submit$/))) return apiSubmit(db, m[1]);
      if ((m = p.match(/^\/api\/expenses\/(\d+)\/docs$/))) return apiAddDoc(db, Number(m[1]), body);
      if ((m = p.match(/^\/api\/expenses\/(\d+)\/revision$/))) return apiRequestRevision(db, Number(m[1]), body);
      if ((m = p.match(/^\/api\/expenses\/(\d+)\/confirm$/))) return apiConfirmExpense(db, Number(m[1]));
      throw httpError(404, { error: 'not_found' });
    }

    if (method === 'PATCH') {
      if ((m = p.match(/^\/api\/expenses\/(\d+)$/))) return apiUpdateExpense(db, Number(m[1]), body);
      throw httpError(404, { error: 'not_found' });
    }

    throw httpError(404, { error: 'not_found' });
  }

  global.OneClipStatic = {
    STORAGE_KEY,
    isStatic,
    available,
    shouldUse,
    request,
    reset: () => { const fresh = freshSeed(); commit(fresh); return { ok: true }; },
  };
})(window);
