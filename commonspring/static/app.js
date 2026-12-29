import {agreements} from './terms.js';
import {workspace} from './workspace.js';
import {circleTools} from './circle-tools.js';
const $ = (selector, root = document) => root.querySelector(selector);
const state = {user: null, csrf: '', meta: {}, circles: [], circle: null, circleId: sessionStorage.getItem('commonspring-circle'), notifications: [], filter: 'all', authMode: 'login', scenario: null};
const app = $('#app');
const modal = $('#modal');
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const money = value => 'Rp' + new Intl.NumberFormat('id-ID', {maximumFractionDigits: 0}).format(value || 0);
const compactMoney = value => value >= 1e6 ? `Rp${(value / 1e6).toFixed(1)}m` : `Rp${Math.round(value / 1000)}k`;
const date = value => new Date(value * 1000).toLocaleDateString(undefined, {day: 'numeric', month: 'short', year: 'numeric'});
const time = value => new Date(value * 1000).toLocaleString(undefined, {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZoneName:'short'});
const initials = name => String(name || '').split(' ').slice(0, 2).map(s => s[0] || '').join('').toUpperCase();
const statuses = {voting: 'Open for voting', approved: 'Funds reserved', unfunded: 'Awaiting funds', paid: 'Paid', rejected: 'Not approved', expired: 'Quorum not reached', withdrawn: 'Withdrawn', reversed: 'Payout reversed'};
const paths = {
  home: '<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1Z"/><path d="M9 21v-8h6v8"/>',
  heart: '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z"/>',
  ledger: '<rect x="5" y="3" width="15" height="18" rx="2"/><path d="M9 3v18M13 8h3M13 12h3M13 16h3M3 7h3M3 12h3M3 17h3"/>',
  people: '<circle cx="9" cy="7" r="3"/><path d="M3 21v-3a6 6 0 0 1 12 0v3M16 4a3 3 0 0 1 0 6M17 13a6 6 0 0 1 4 5v3"/>',
  chart: '<path d="M4 3v17h17M8 15l4-5 4 2 5-6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  arrow: '<path d="M5 12h14m-5-5 5 5-5 5"/>',
  back: '<path d="M19 12H5m5-5-5 5 5 5"/>',
  bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/>',
  shield: '<path d="M12 3 3 6v5c0 6 9 10 9 10s9-4 9-10V6Z"/><path d="m8 12 3 3 5-6"/>',
  lock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v3"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  x: '<path d="m6 6 12 12M18 6 6 18"/>',
  leaf: '<path d="M20 3C10 2 3 5 4 13c0 4 5 7 9 4 4-2 6-8 7-14ZM4 21 15 9"/>',
  wallet: '<path d="M20 7V5a2 2 0 0 0-2-2H5a3 3 0 0 0 0 6h16v11H5a3 3 0 0 1-3-3V6"/><path d="M21 12h-5v5h5"/>',
  download: '<path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/>',
  logout: '<path d="M9 4H4v16h5M9 12h12m-5-5 5 5-5 5"/>',
  refresh: '<path d="M20 7v5h-5M4 17v-5h5"/><path d="M6 6a8 8 0 0 1 13 3M18 18a8 8 0 0 1-13-3"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  health: '<path d="M9 3h6v6h6v6h-6v6H9v-6H3V9h6Z"/>',
  work: '<rect x="3" y="7" width="18" height="14" rx="2"/><path d="M8 7V3h8v4M3 12h18M10 12v3h4v-3"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/>'
};
const icon = name => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${paths[name] || paths.heart}</svg>`;
const brand = extra => `<a class="brand ${extra || ''}" href="#overview"><img src="/static/favicon.svg" alt="">Commonspring</a>`;
const pill = status => `<span class="pill ${esc(status)}">${esc(status==='paid' ? (state.meta.money_mode==='simulation'?'Paid · simulated':'Paid · provider test') : statuses[status] || status)}</span>`;
const categoryIcon = category => ({Health: 'health', Housing: 'home', Livelihood: 'work', Family: 'people'})[category] || 'heart';
const isSteward = () => state.circle?.role === 'steward';

async function api(path, body, method) {
  const options = {method: method || (body === undefined ? 'GET' : 'POST'), credentials: 'same-origin', headers: {}};
  if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json';
    options.headers['X-CSRF-Token'] = state.csrf;
    options.body = JSON.stringify(body);
  }
  const response = await fetch('/api' + path, options);
  let data;
  try { data = await response.json(); } catch { throw new Error('The server returned an unexpected response.'); }
  if (!response.ok) {
    const error = new Error(data.error || 'The action could not be completed.');
    error.status = response.status;
    if (data.fields?.length) error.message += ' ' + data.fields.join(' ');
    throw error;
  }
  return data;
}

let toastTimer;
function toast(message, error = false) {
  const target = $('#toast');
  target.textContent = message;
  target.className = 'toast visible' + (error ? ' error' : '');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => target.classList.remove('visible'), 5500);
}

function showModal(title, body) {
  $('#modal-content').innerHTML = `<div class="modal-top"><h2 id="modal-title">${esc(title)}</h2><button class="icon-btn" data-action="close-modal" aria-label="Close dialog">${icon('x')}</button></div><div class="modal-body">${body}</div>`;
  if (!modal.open) modal.showModal();
}
const errorSlot = '<div class="field-error" role="alert"></div>';
const modalActions = (label, danger = false) => `<div class="modal-actions"><button class="btn" type="button" data-action="close-modal">Cancel</button><button class="btn ${danger ? 'danger' : 'primary'}" type="submit">${esc(label)}</button></div>`;
function confirmAction(title, text, callback, label = 'Confirm', danger = false) {
  state.confirmAction = callback;
  showModal(title, `<form data-form="confirm"><p class="modal-intro">${esc(text)}</p>${errorSlot}${modalActions(label, danger)}</form>`);
}
function empty(title, text, button = '') {
  return `<div class="empty-state">${icon('leaf')}<h2>${esc(title)}</h2><p>${esc(text)}</p>${button}</div>`;
}
function field(label, name, value, options = {}) {
  return `<div class="field"><label for="${esc(name)}">${esc(label)}</label><input id="${esc(name)}" name="${esc(name)}" type="${options.type || 'number'}" value="${esc(value)}" ${options.type === 'text' ? 'maxlength="100"' : `min="${options.min ?? 0}" max="${options.max ?? 1000000000000}" step="1"`} required>${options.help ? `<p class="field-help">${esc(options.help)}</p>` : ''}</div>`;
}

const modeLabel = () => ({simulation:'Simulation',fixture:'Offline provider fixture','xendit-test':'Xendit test mode'}[state.meta.money_mode] || 'Simulation');
const termViews = agreements({state,api,esc,money,heading,showModal,modal,refresh,toast,errorSlot,icon});
const workspaceViews = workspace({state,api,esc,money,time,heading,showModal,modal,refresh,toast});
const tools = circleTools({state, api, esc, time, date, money, initials, heading, showModal, modal,
  actions:modalActions, errorSlot, refresh, toast, confirmAction});

function renderAuth() {
  if (modal.open) modal.close();
  const register = state.authMode === 'register';
  app.innerHTML = `<main id="main" class="login-layout"><section class="login-story">${brand()}<h1>A small circle.<br>A shared<br>safety net.</h1><p class="intro">Build a little more breathing room with the people around you. Contribute together. Make decisions together. Be there for one another.</p>
  <svg class="growth-art" viewBox="0 0 280 190" aria-hidden="true"><circle cx="140" cy="101" r="78" fill="none" stroke="#779467" stroke-width="1"/><circle cx="140" cy="101" r="57" fill="none" stroke="#779467" stroke-width="1"/><path d="M140 179V93m0 37c-39 0-58-25-55-53 36 1 55 20 55 53Zm0-27c0-35 23-53 56-50 0 32-19 51-56 50Z" fill="#dce8ac"/><circle cx="63" cy="60" r="8" fill="#e5edb8"/><circle cx="213" cy="139" r="8" fill="#e5edb8"/><circle cx="187" cy="28" r="6" fill="#80985f"/></svg>
  <p class="eyebrow">Community care, with clarity.</p></section><section class="login-form-wrap"><span class="sim-indicator">v0.6 · ${esc(modeLabel())}</span><h2 class="mt-24">${register ? 'Start with your people.' : 'Welcome to your circle.'}</h2><p class="intro">${register ? 'Create an account, then start a circle or accept an invitation.' : 'Sign in to see how your community is doing.'}</p><form data-form="${register ? 'register' : 'login'}">${errorSlot}
  ${register ? '<div class="field"><label for="name">Your name</label><input id="name" name="name" autocomplete="name" minlength="2" maxlength="60" required></div>' : ''}
  <div class="field"><label for="email">Email</label><input id="email" name="email" type="email" autocomplete="email" maxlength="254" required placeholder="you@example.com"></div>
  <div class="field"><label for="password">Password</label><input id="password" name="password" type="password" autocomplete="${register ? 'new-password' : 'current-password'}" minlength="${register ? 12 : 1}" maxlength="128" required>${register ? '<p class="field-help">Use at least 12 characters. Email verification and password recovery are not available in this prototype.</p>' : ''}</div>
  ${register?'':'<details><summary>Authenticator or recovery code</summary><label class="field">Code<input name="code" autocomplete="one-time-code" maxlength="64"></label><label class="check-label"><input type="checkbox" name="recovery"> Use a one-use recovery code</label></details>'}
  <button class="btn primary full" type="submit">${register ? 'Create account' : 'Sign in'} ${icon('arrow')}</button></form>
  <p class="login-switch">${register ? 'Already have an account?' : 'New to Commonspring?'} <button data-action="auth-switch">${register ? 'Sign in' : 'Create an account'}</button></p>
  ${state.meta.demo ? `<div class="demo-accounts"><span class="eyebrow muted">Explore the demo</span><div class="demo-account-grid">${state.meta.demo_accounts.map(a => `<button class="demo-account" data-action="demo-login" data-email="${esc(a.email)}">${esc(a.name.split(' ')[0])} · ${esc(a.role)}</button>`).join('')}</div><p>Fictional members and balances. Demo password:<br><strong>CommonspringDemo1!</strong></p></div>` : ''}
  <p class="login-footer">No payments are collected. No financial protection is promised.</p></section></main>`;
}

function shell(content, section = 'overview') {
  let items = [['overview','home','Overview'],['terms','wallet','Agreements'],['requests','heart','Requests'],['ledger','ledger','Ledger'],['circle','people','Our circle'],['feed','leaf','Feed'],['cases','shield','Cases'],['simulator','chart','Simulator'],['governance','people','Governance'],['payments','ledger','Test payments'],['security','shield','Account security']];
  if (state.meta.money_mode==='simulation') items.splice(items.findIndex(x=>x[0]==='payments'),1);
  if (state.circle?.pilot) items = items.filter(([id])=>!['overview','requests','ledger'].includes(id));
  const count = state.circle?.requests.filter(r => r.status === 'voting').length || 0;
  const unread = state.notifications.some(n => !n.read_at);
  app.innerHTML = `<aside class="sidebar">${brand()}<div class="workspace-label eyebrow">Your community</div><label for="circle-select" class="sr-only">Select a circle</label><select class="circle-select" id="circle-select">${state.circles.length ? state.circles.map(c => `<option value="${esc(c.id)}" ${c.id === state.circleId ? 'selected' : ''}>${esc(c.name)}</option>`).join('') : '<option>No circle yet</option>'}</select>${state.circle?.pilot?'':'<button class="btn ghost small-btn new-circle mt-16" data-action="new-circle">'+icon('plus')+' Create a circle</button>'}
  <nav class="nav" aria-label="Main navigation">${items.map(([id, symbol, name]) => `<a href="#${id}" title="${name}" aria-label="${name}" class="${section === id ? 'active' : ''}" ${section === id ? 'aria-current="page"' : ''}>${icon(symbol)}<span>${name}</span>${id === 'requests' && count ? `<span class="nav-count">${count}</span>` : ''}</a>`).join('')}</nav><div class="side-bottom"><div class="side-note">${icon('leaf')}<p>Small contributions.<br>Shared possibilities.</p></div><div class="side-footer"><span>COMMONSPRING</span><span>v0.6</span></div></div></aside>
  <div class="app-body"><header class="topbar">${brand('mobile-brand')}<div class="breadcrumb">Your circles <span>/</span> <strong>${esc(state.circle?.name || 'Welcome')}</strong></div><div class="flex"><span class="sim-indicator">${esc(modeLabel())}</span><button class="icon-btn" data-action="refresh" aria-label="Refresh circle" title="Refresh circle">${icon('refresh')}</button><button class="icon-btn" data-action="notifications" aria-label="Notifications">${icon('bell')}${unread ? '<span class="badge-dot"></span>' : ''}</button><a class="avatar profile-link" href="#profile" aria-label="My profile">${esc(initials(state.user.name))}</a><div><div class="account-name">${esc(state.user.name)}</div><div class="account-role">${!state.circle ? 'Account' : isSteward() ? 'Circle steward' : 'Circle member'}</div></div><button class="btn ghost small-btn" data-action="logout" aria-label="Sign out">${icon('logout')}</button></div></header>
  <main id="main" class="content">${state.circles.length ? `<div class="mobile-circle field"><label for="mobile-circle-select" class="sr-only">Select a circle</label><div class="flex"><select id="mobile-circle-select">${state.circles.map(c => `<option value="${esc(c.id)}" ${c.id === state.circleId ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select>${state.circle?.pilot?'':'<button class="btn" data-action="new-circle" aria-label="Create circle">'+icon('plus')+'</button>'}</div></div>` : ''}${state.circle && !state.circle.accepted_current ? '<div class="help-box">Your original agreement is preserved. Review and explicitly accept v2 to participate in new governance. <a href="#circle">Our circle and agreement</a></div>' : ''}${content}<p class="footer-note">Commonspring v0.6 · All balances and payouts are test funds · Made for small circles.</p></main></div>`;
}

function heading(title, subtitle, actions = '', eyebrow = '') {
  return `<div class="page-heading"><div>${eyebrow ? `<div class="eyebrow">${esc(eyebrow)}</div>` : ''}<h1>${esc(title)}</h1><p>${esc(subtitle)}</p></div>${actions ? `<div class="page-actions">${actions}</div>` : ''}</div>`;
}
const contributeButton = '<button class="btn primary" data-action="contribute">' + icon('plus') + ' Contribute</button>';
const requestButton = '<button class="btn" data-action="new-request">' + icon('heart') + ' Request help</button>';

function requestCard(req) {
  return `<article class="panel request-card"><div class="request-card-top"><span class="category">${icon(categoryIcon(req.category))}${esc(req.category)}</span>${pill(req.status)}</div><h3>${esc(req.title)}</h3><p class="summary">${esc(req.summary)}</p><div class="request-card-money">${money(req.amount)}</div><div class="request-card-footer"><span class="small">${req.status === 'voting' ? `${req.tally.cast} of ${req.tally.eligible} ballots cast` : esc(req.applicant_name)}</span><a class="btn small-btn" href="#request/${req.id}">${req.can_vote ? 'Review & vote' : 'View request'} ${icon('arrow')}</a></div></article>`;
}

function ledgerTimeline(rows) {
  return `<div class="timeline-list">${rows.slice(0, 5).map(row => `<div class="timeline-item"><div class="timeline-icon">${icon(row.kind === 'contribution' ? 'plus' : row.kind === 'reversal' ? 'back' : 'heart')}</div><div class="timeline-text"><strong>${row.kind === 'contribution' ? 'Contribution received' : row.kind === 'reversal' ? 'Correction recorded' : 'Assistance paid'}</strong><p>${esc(row.subject_name)} · ${time(row.created_at)}</p></div><div class="timeline-money ${row.amount > 0 ? 'positive' : ''}">${row.amount > 0 ? '+' : '−'}${money(Math.abs(row.amount))}</div></div>`).join('') || empty('A clear beginning', 'Your first contribution will appear here.')}</div>`;
}

function overview() {
  const c = state.circle, f = c.funds;
  const active = c.requests.filter(r => ['voting', 'approved', 'unfunded'].includes(r.status));
  const paid = c.requests.filter(r => r.status === 'paid').length;
  const contributionMet = c.my_monthly_contribution >= c.monthly_contribution;
  return heading('Our shared safety net.', 'This overview shows founding fund donations. No real money moves.', requestButton + contributeButton, c.name) +
  `<div class="period-prompt">${icon('wallet')}<div><strong>Member-owned commitments</strong><p>Open Agreements for balances, support, opt-outs, pauses and departure. Donations to the founding fund below stay in that fund.</p></div><a class="btn primary" href="#terms">Circle agreements ${icon('arrow')}</a></div>
  <section class="overview-grid" aria-label="Fund overview"><div class="fund-card"><div class="eyebrow">Founding fund · available to help</div><div class="fund-amount">${money(f.available)}</div><p class="fund-caption">After approved requests and our protected reserve.</p><div class="fund-bottom"><div><div class="member-stack">${c.members.slice(0,5).map(m => `<span class="avatar" title="${esc(m.name)}">${esc(initials(m.name))}</span>`).join('')}</div><p class="fund-meta mt-16">${c.members.length} members in the founding fund</p></div><button class="btn lime" data-action="contribute">Add a contribution ${icon('arrow')}</button></div></div>
  <div class="panel breakdown"><h3>Every rupiah, accounted for.</h3><div class="breakdown-row"><span class="dot-label"><span class="dot forest"></span>Current fund balance</span><strong>${money(f.balance)}</strong></div><div class="breakdown-row"><span class="dot-label"><span class="dot amber"></span>Committed to approved requests</span><strong>${money(f.committed)}</strong></div><div class="breakdown-row"><span class="dot-label"><span class="dot"></span>Protected reserve</span><strong>${money(f.protected_reserve)}</strong></div><div class="breakdown-row total"><span>Available for new assistance</span><strong class="positive">${money(f.available)}</strong></div><p class="subnote">${icon(f.reconciled ? 'check' : 'info')}${f.reconciled ? 'Balance reconciles with the ledger' : 'Balance needs review'}</p>${f.protected_reserve < f.reserve_target ? `<p class="subnote">Reserve goal: ${money(f.reserve_target)}</p>` : ''}</div></section>
  <section class="stat-strip" aria-label="Circle at a glance"><div class="panel stat"><span class="stat-icon">${icon('people')}</span><div><strong>${c.members.length} members</strong><p>A circle of shared care</p></div></div><div class="panel stat"><span class="stat-icon">${icon('heart')}</span><div><strong>${paid} supported</strong><p>Requests paid so far</p></div></div><div class="panel stat"><span class="stat-icon">${icon('wallet')}</span><div><strong>${money(c.monthly_contribution)}</strong><p>Monthly contribution guide</p></div></div></section>
  <div class="section-title between"><h2>Where we can help</h2><a href="#requests">All requests ${icon('arrow')}</a></div><div class="requests-grid">${active.slice(0, 2).map(requestCard).join('') || `<div class="panel">${empty('A quiet moment for the circle', 'There are no open requests. Your shared fund is here when someone needs it.', requestButton)}</div>`}</div>
  <section class="two-col mt-24"><div class="panel"><div class="panel-heading between"><h2>Recent activity</h2><a href="#ledger" class="small">View ledger</a></div>${ledgerTimeline(c.ledger)}</div><div class="panel contribution-box"><span class="pill">Your contribution</span><h2 class="mt-16">${contributionMet ? 'You’re part of the support.' : 'A little, together.'}</h2><p>${contributionMet ? 'Thank you for helping make this circle possible. Your contribution is part of the shared fund.' : 'Contribute at a pace you can sustain. If circumstances change, speak with a steward.'}</p><div class="between small"><strong>${money(c.my_monthly_contribution)} this month</strong><span class="muted">Guide: ${money(c.monthly_contribution)}</span></div><progress value="${Math.min(c.my_monthly_contribution, c.monthly_contribution)}" max="${c.monthly_contribution}" aria-label="Your monthly contribution progress"></progress><button class="btn full mt-24" data-action="contribute">Record a contribution</button><p class="subnote">${icon('lock')}Your contribution progress is private.</p></div></section>`;
}

function requestsPage() {
  const filters = [['all','All requests'],['voting','Needs a decision'],['approved','Reserved'],['unfunded','Awaiting funds'],['closed','Closed']];
  const rows = state.circle.requests.filter(r => state.filter === 'all' || r.status === state.filter || state.filter === 'closed' && !['voting','approved','unfunded'].includes(r.status));
  return heading('Care starts with listening.', 'These requests use the founding shared fund. Find period requests in Agreements.', requestButton) +
    `<div class="filter-row" aria-label="Filter requests">${filters.map(([id,name]) => `<button class="filter-chip ${state.filter === id ? 'active' : ''}" data-action="filter" data-filter="${id}" aria-pressed="${state.filter === id}">${name}</button>`).join('')}</div><div class="requests-grid">${rows.map(requestCard).join('')}</div>${!rows.length ? `<div class="panel">${empty('No requests here yet', 'New requests will appear as members ask for support.')}</div>` : ''}`;
}

function ledgerPage() {
  const c = state.circle, f = c.funds;
  return heading('A clear view of our fund.', 'This ledger covers the founding shared fund. See Agreements for separate period balances.', `<a class="btn" href="/api/circles/${c.id}/ledger.csv" download>${icon('download')} Export CSV</a>`) +
  `<div class="ledger-summary">${[['Current balance',f.balance],['Contributions recorded',f.contributions],['Payouts recorded',f.payouts],['Net corrections',f.corrections]].map(([label,value]) => `<div class="panel"><p>${label}</p><strong>${money(value)}</strong></div>`).join('')}</div><div class="panel"><div class="panel-heading between"><h2>Fund ledger</h2><span class="pill">${state.meta.money_mode!=='simulation' ? 'Provider statement in Operations' : f.reconciled ? 'Reconciled' : 'Needs review'}</span></div><div class="table-wrap"><table><thead><tr><th>Date</th><th>Entry</th><th>Member</th><th class="text-right">Amount</th>${isSteward() && state.meta.money_mode==='simulation' ? '<th>Correction</th>' : ''}</tr></thead><tbody>${c.ledger.map(row => `<tr id="entry-${esc(row.id)}" tabindex="-1"><td class="nowrap">${date(row.created_at)}<br>${tools.reportButton('transaction',row.id,'Raise concern')}</td><td><strong>${esc(({contribution:'Contribution',collection:'Test collection',payout:state.meta.money_mode==='simulation'?'Simulated payout':'Test payout',fee:'Provider fee',refund:'Settled refund',return:'Settled return',reversal:'Reversal'})[row.kind]||row.kind)}</strong>${row.request_id ? `<small><a href="#request/${row.request_id}">Related request</a></small>` : ''}${row.source ? `<small>${esc(row.source)}</small>` : ''}${row.fee!=null ? `<small>Gross ${money(row.gross)} · fee ${money(row.fee)}</small>` : ''}${row.reason ? `<small class="break-word">${esc(row.reason)}</small>` : ''}${row.reversal_of ? `<small>Linked correction</small>` : ''}</td><td>${esc(row.subject_name)}${row.is_mine ? '<small>You</small>' : ''}</td><td class="text-right nowrap ${row.amount > 0 ? 'positive' : ''}">${row.amount > 0 ? '+' : '−'}${money(Math.abs(row.amount))}</td>${isSteward() && state.meta.money_mode==='simulation' ? `<td>${row.reversed_by ? '<span class="muted small">Reversed</span>' : row.kind !== 'reversal' ? `<button class="inline-link" data-action="reverse" data-id="${row.id}">Propose reversal</button>` : '—'}</td>` : ''}</tr>`).join('') || '<tr><td colspan="5">No ledger entries yet.</td></tr>'}</tbody></table></div></div><p class="subnote mt-16">${icon('info')}Original entries are preserved. Corrections appear as new, linked reversals. CSV exports follow your access permissions.</p>`;
}

function detailPage(r) {
  const t = r.tally, steward = isSteward();
  return `<a href="#requests" class="btn ghost small-btn">${icon('back')} Back to requests</a><div class="two-col mt-16"><div class="stack"><article class="panel"><div class="detail-header"><div class="between"><span class="category">${icon(categoryIcon(r.category))}${esc(r.category)}</span>${pill(r.status)}</div><h1>${esc(r.title)}</h1><p class="small muted mt-16">${esc(r.applicant_name)}${r.is_applicant ? ' · Your request' : ''} · Submitted ${date(r.created_at)}</p><div class="detail-money">${money(r.amount)}</div><p class="small muted">Founding fund · non-repayable grant</p><button class="inline-link" data-action="v2-agreement" data-circle="${esc(r.circle_id)}" data-version="${r.agreement_version}">View submission agreement v${r.agreement_version}</button></div><div class="detail-body"><h3>What this support would mean</h3><p class="mt-16">${esc(r.summary)}</p>${r.can_see_private && r.private_details ? `<div class="private-box"><h3>${icon('lock')} Private clarification</h3><p>${esc(r.private_details)}</p><p class="field-help mt-16">Visible to the applicant and current stewards.</p></div>` : ''}${r.reconsideration_of ? `<p class="small mt-16">Reconsideration of <a href="#request/${r.reconsideration_of}">an earlier request</a>.</p>` : ''}${r.decision_reason ? `<div class="decision-note">${esc(r.decision_reason)}</div>` : ''}${r.is_applicant && ['voting','approved','unfunded'].includes(r.status) ? `<button class="btn danger small-btn mt-16" data-action="withdraw" data-id="${r.id}">Withdraw request</button>` : ''}${r.is_applicant && ['rejected','expired'].includes(r.status) && !r.reconsideration_of && !r.has_reconsideration ? `<button class="btn mt-16" data-action="reconsider" data-id="${r.id}">Request reconsideration</button>` : ''}</div></article>
  <section class="panel panel-pad"><h2>Circle conversation</h2><p class="small muted mt-16">Keep questions relevant and respectful. Share sensitive details privately.</p>${r.comments.map(c => `<div class="comment"><div class="comment-header"><strong>${esc(c.author_name)}</strong><span class="muted">${time(c.created_at)}</span>${c.audience === 'private' ? '<span class="pill">Private</span>' : ''}</div><p>${esc(c.body)}</p>${tools.reportButton('discussion',c.id,'Report comment privately')}</div>`).join('') || '<p class="small muted mt-24">No comments yet. A thoughtful question can help.</p>'}<form class="comment-form" data-form="comment" data-id="${r.id}">${errorSlot}<label for="comment-body">Your message</label><textarea id="comment-body" name="body" maxlength="2000" required placeholder="Add a question or clarification…"></textarea><div class="between mt-16">${r.can_see_private ? '<div><label for="comment-audience" class="sr-only">Message visibility</label><select id="comment-audience" name="audience"><option value="circle">Visible to circle</option><option value="private">Applicant & stewards only</option></select></div>' : '<span class="small muted">Visible to the circle</span>'}<button class="btn primary" type="submit">Post message</button></div></form></section></div>
  <aside><section class="panel voting-panel"><div class="between"><h2>The circle’s decision</h2>${icon('people')}</div><div class="vote-numbers"><div><strong>${t.yes}</strong><span>Support</span></div><div><strong>${t.no}</strong><span>Do not support</span></div><div><strong>${t.abstain}</strong><span>Abstain</span></div></div><div class="voting-rules"><p>${t.cast} of ${t.eligible} eligible ballots cast</p><p>Quorum: ${t.quorum_required} ballots · Approval: ${r.approval_pct}% of yes/no votes</p><p>Deadline: ${time(r.closes_at)}</p></div>${r.can_vote ? `<div class="vote-buttons">${[['yes','Support'],['no','Do not support'],['abstain','Abstain']].map(([choice,label]) => `<button class="btn ${r.my_vote === choice ? 'selected' : ''}" data-action="vote" data-id="${r.id}" data-choice="${choice}" aria-pressed="${r.my_vote === choice}">${label}</button>`).join('')}</div><p class="field-help mt-16">${r.my_vote ? `Your current ballot: ${esc(r.my_vote)}. You can change it until voting closes.` : 'Your individual ballot is not shown to other members.'}</p>` : r.status === 'voting' ? `<div class="decision-note">${r.is_applicant ? 'Applicants do not vote on their own requests.' : 'You are not eligible to cast or change a ballot on this request.'}</div>` : ''}${r.can_finalize ? `<button class="btn primary full mt-24" data-action="finalize" data-id="${r.id}">Finalize decision</button>` : r.status === 'voting' ? '<p class="field-help mt-16">Any active member can finalize after the deadline, or once every eligible member has voted.</p>' : ''}
  ${steward && r.status === 'approved' && !r.is_applicant ? `<button class="btn primary full mt-24" data-action="pay" data-id="${r.id}">${state.meta.money_mode==='simulation'?'Propose simulated payout':'Propose test payout'}</button>` : ''}${steward && r.status === 'approved' && r.is_applicant ? '<div class="decision-note">Your payout requires two other accepting stewards.</div>' : ''}${steward && r.status === 'unfunded' ? `<button class="btn primary full mt-24" data-action="fund" data-id="${r.id}">Try reserving funds</button>` : ''}</section><div class="help-box mt-16">${icon('shield')} A vote reserves money. Two distinct active stewards who accepted v2 must sign the exact payout. Either signer may then execute it. Applicants cannot sign their own payout.</div></aside></div>`;
}

function simulationPage() {
  const defaults = {members:30,monthly_contribution:100000,starting_balance:1000000,reserve_floor:1000000,months:12,missed_pct:10,requests_per_month:1,request_amount:1000000,shock_month:4,shock_requests:3};
  const v = state.scenarioValues || defaults;
  return heading('What could our fund sustain?', 'Explore a few possibilities before making a promise.', '', 'Scenario explorer') +
  `<div class="simulation-banner">${icon('info')}This founding fund illustration cannot predict actual outcomes. For member-owned funds, <a href="#terms/compare">Compare arrangements</a></div><div class="simulation-layout"><section class="panel panel-pad"><h2>Set the scene</h2><form class="mt-24" data-form="simulation">${errorSlot}<div class="form-grid">${field('Members','members',v.members,{min:3,max:50})}${field('Months','months',v.months,{min:1,max:60})}</div>${field('Monthly amount per member (Rp)','monthly_contribution',v.monthly_contribution,{min:1})}${field('Starting balance (Rp)','starting_balance',v.starting_balance)}${field('Reserve goal (Rp)','reserve_floor',v.reserve_floor)}<div class="form-grid">${field('Missed contributions (%)','missed_pct',v.missed_pct,{max:100})}${field('Requests each month','requests_per_month',v.requests_per_month,{max:50})}</div>${field('Amount per request (Rp)','request_amount',v.request_amount,{min:1})}<div class="form-grid">${field('Shock in month','shock_month',v.shock_month,{max:60,help:'0 disables the shock.'})}${field('Extra shock requests','shock_requests',v.shock_requests,{max:100})}</div><button class="btn primary full" type="submit">Run scenario ${icon('arrow')}</button></form></section><section id="scenario-results">${scenarioResults()}</section></div>`;
}

function scenarioResults() {
  const result = state.scenario;
  if (!result) return `<div class="panel chart-empty">${empty('Try a possible future', 'Choose your assumptions and run a scenario to see the fund balance and unmet requests.')}</div>`;
  const rows = result.rows;
  const w = 640, h = 240, padX = 58, padTop = 18, padBottom = 35;
  const max = Math.max(...rows.map(r => r.closing), 1);
  const x = i => padX + i * (w-padX-20) / Math.max(1, rows.length-1);
  const y = value => h-padBottom-(value/max)*(h-padBottom-padTop);
  const line = rows.map((r,i) => `${i ? 'L' : 'M'}${x(i)},${y(r.closing)}`).join(' ');
  const area = `${line} L${x(rows.length-1)},${h-padBottom} L${padX},${h-padBottom} Z`;
  const grid = [0,.5,1].map(r => `<line x1="${padX}" x2="${w-20}" y1="${y(max*r)}" y2="${y(max*r)}" stroke="#e5eadf"/><text class="chart-label" x="${padX-10}" y="${y(max*r)+4}" text-anchor="end">${compactMoney(max*r)}</text>`).join('');
  return `<div class="panel panel-pad"><h2>A view of the next ${rows.length} months</h2><div class="scenario-stats"><div><strong>${money(result.ending_balance)}</strong><span>Ending balance</span></div><div><strong>${money(result.total_paid)}</strong><span>Assistance funded</span></div><div><strong class="negative">${money(result.total_unmet)}</strong><span>Unmet requests</span></div></div><svg class="scenario-chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="Closing fund balance over the scenario months. Exact values are in the table below.">${grid}<path d="${area}" fill="#e6efcf"/><path d="${line}" fill="none" stroke="#456d40" stroke-width="2.5"/>${rows.filter((_,i) => rows.length <= 12 || i % Math.ceil(rows.length/12) === 0).map(r => `<text class="chart-label" x="${x(r.month-1)}" y="${h-12}" text-anchor="middle">${r.month}</text>`).join('')}</svg><p class="small muted">Closing fund balance · month number</p><p class="assumptions mt-16">${esc(result.assumptions)} Missed contributors are rounded up to ${result.missed_members} whole members; monthly inflow is ${money(result.monthly_inflow)}.</p></div><div class="panel mt-24"><div class="panel-heading"><h2>Month by month</h2></div><div class="table-wrap"><table><thead><tr><th>Month</th><th>Inflow</th><th>Paid</th><th>Unmet</th><th>Closing</th></tr></thead><tbody>${rows.map(r => `<tr><td>${r.month}</td><td class="nowrap">${money(r.contributions)}</td><td class="nowrap">${money(r.paid)}</td><td class="nowrap ${r.unmet ? 'negative' : ''}">${money(r.unmet)}</td><td class="nowrap">${money(r.closing)}</td></tr>`).join('')}</tbody></table></div></div>`;
}

let routeSequence = 0;
async function refreshData() {
  state.circles = await api('/circles');
  if (!state.circles.some(c => c.id === state.circleId)) state.circleId = state.circles[0]?.id || null;
  sessionStorage.setItem('commonspring-circle', state.circleId || '');
  [state.circle, state.notifications] = await Promise.all([state.circleId ? api('/circles/' + state.circleId) : null, api('/notifications')]);
}

async function route() {
  const sequence = ++routeSequence;
  if (!state.user) { renderAuth(); return; }
  let hash = location.hash.slice(1) || 'overview';
  if (state.circle?.pilot) {
    if (/^(overview|requests|ledger|requests-page|ledger-page|payments)(\/|$)/.test(hash)) hash='terms';
    if (hash==='simulator') hash='terms/compare';
  }
  try {
    if (hash.startsWith('join/')) {
      const token = hash.slice(5);
      const circle = await api('/invites/preview', {token});
      if (sequence !== routeSequence) return;
      shell(heading('You’re invited.', 'This charter covers the founding shared fund. Joining a separate agreement period requires its own acceptance.') + `<div class="panel panel-pad"><h2>${esc(circle.name)}</h2><p class="muted small mt-16">${esc(circle.description)}</p><div class="mt-24">${tools.agreement(circle.agreement)}</div><form data-form="join" data-version="${circle.agreement.version}" data-token="${esc(token)}">${errorSlot}<label class="check-label"><input type="checkbox" name="accept_rules" required> I understand and accept this circle’s fixed rules.</label><button class="btn primary" type="submit">Join the circle</button></form></div>`, 'circle');
      return;
    }
    if (hash.split('/')[0]==='terms') {
      const body=await termViews.view(hash);
      if (sequence===routeSequence) {
        shell(body, 'terms');
        const title = document.querySelector('main h1');
        if (title) {title.tabIndex=-1; title.focus({preventScroll:true});}
        window.scrollTo(0,0);
      }
      return;
    }
    const view=await workspaceViews.view(hash);
    if (view!==null) { if (sequence===routeSequence) shell(view,hash.split('/')[0]); return; }
    if (await tools.view(hash, () => sequence === routeSequence, shell)) return;
    const historyRoute=hash.match(/^(requests|ledger)(?:-page\/(\d+))?$/);
    if (state.circle && historyRoute) {
      const kind=historyRoute[1], page=Math.min(100000,Math.max(1,Number(historyRoute[2])||1));
      const rows=await api('/circles/'+state.circleId+'/'+kind+'-page?page='+page);
      if (sequence!==routeSequence) return;
      const navigation='<nav class="tool-actions" aria-label="History pages">'+(page>1?'<a class="btn" href="#'+kind+'-page/'+(page-1)+'">Previous page</a>':'')+
        '<span>Page '+page+'</span>'+(rows.length===(kind==='ledger'?50:30)?'<a class="btn" href="#'+kind+'-page/'+(page+1)+'">Next page</a>':'')+'</nav>';
      const saved=state.circle[kind]; state.circle[kind]=rows;
      const body=kind==='ledger'?ledgerPage():requestsPage();
      state.circle[kind]=saved;
      const queue=kind==='ledger'&&isSteward()&&state.meta.money_mode==='simulation'?tools.proposals(await api('/circles/'+state.circleId+'/actions')):'';
      if (sequence===routeSequence) shell(body+navigation+queue,kind);
      return;
    }
    if (!state.circle && hash !== 'simulator') {
      shell(heading('Your account', 'Open private cases to review assignments or recover funds from a former circle.',
        '<a class="btn" href="#cases">Cases and settlement</a>') + `<div class="panel">${empty('Start your first circle', 'Create a shared fund with clear rules, then invite people you know.', '<button class="btn primary" data-action="new-circle">Create a circle</button>')}</div>`);
      return;
    }
    if (hash.startsWith('request/')) {
      const request = await api('/requests/' + encodeURIComponent(hash.slice(8)));
      if (sequence !== routeSequence) return;
      if (request.circle_id !== state.circleId) {
        state.circleId = request.circle_id;
        await refreshData();
        if (sequence !== routeSequence) return;
      }
      state.request = request;
      const queue = isSteward() ? await api('/circles/'+state.circleId+'/actions') : [];
      if (sequence !== routeSequence) return;
      const pending = queue.filter(a => a.payload.kind === 'payout' && a.payload.target === request.id);
      shell(detailPage(request) + tools.reportButton('request',request.id,'Raise a procedure concern') +
        (pending.length ? tools.proposals(pending) : ''), 'requests');
      return;
    }
    if ((hash === 'ledger' || hash.startsWith('ledger/')) && isSteward()) {
      const proposals = await api('/circles/'+state.circleId+'/actions');
      if (sequence === routeSequence) {
        shell(ledgerPage()+tools.proposals(proposals),'ledger');
        if (hash.startsWith('ledger/')) document.getElementById('entry-'+hash.slice(7))?.focus();
      }
      return;
    }
    const pages = {overview, requests: requestsPage, ledger: ledgerPage, simulator: simulationPage};
    const section = pages[hash] ? hash : 'overview';
    shell(pages[section](), section);
  } catch (error) {
    if (sequence !== routeSequence) return;
    if (error.status === 401) { state.user = null; state.csrf = ''; renderAuth(); }
    else shell(`<div class="page-error"><h2>We couldn’t open that view.</h2><p>${esc(error.message)}</p><a class="btn" href="#overview">Back to overview</a></div>`);
  }
}

async function refresh() { await refreshData(); await route(); }

function newCircleModal() {
  showModal('Start a circle', `<p class="modal-intro">A small group, a shared purpose, and rules everyone can understand. The founding charter covers the original shared fund. After members join, use Agreements to choose shared, personal or hybrid terms for a new period.</p><form data-form="preview-circle">${errorSlot}${field('Circle name','name','',{type:'text'})}<div class="field"><label for="description">What brings you together?</label><textarea id="description" name="description" minlength="10" maxlength="1000" required placeholder="Who is this circle for, and what kinds of help will you offer?"></textarea></div><div class="form-grid">${field('Monthly guide (Rp)','monthly_contribution',100000,{min:1})}${field('Request cap (Rp)','request_cap',2000000,{min:1})}${field('Reserve goal (Rp)','reserve_floor',1000000)}${field('Member cap','member_cap',50,{min:3,max:50})}${field('Quorum (%)','quorum_pct',50,{min:1,max:100})}${field('Approval (%)','approval_pct',75,{min:51,max:100})}${field('Voting window (hours)','voting_hours',48,{min:1,max:168})}</div>${modalActions('Review agreement')}</form>`);
}

function contributeModal() {
  showModal('Donate to the founding fund', `<p class="modal-intro">${state.meta.money_mode==='simulation'?'Record a simulated contribution to':'Request a test payment for'} ${esc(state.circle.name)}. This donation uses charter v${esc(state.circle.agreement.version)}. Use Agreements for member-owned commitments.</p><form data-form="contribution" data-reference="${crypto.randomUUID()}">${errorSlot}${field('Contribution amount (Rp)','amount',state.circle.monthly_contribution,{min:1})}<div class="help-box">No money is transferred. This non-refundable gift belongs to the circle. It creates no personal balance or guarantee of assistance.</div>${modalActions('Record contribution')}</form>`);
}

function requestModal(original = null) {
  showModal(original ? 'Ask for reconsideration' : 'Let your circle know.', `<p class="modal-intro">This request uses the founding shared fund. For a personal, hybrid or period grant request, use Agreements. Keep sensitive details in the private field.</p><form data-form="aid-request" ${original ? `data-original="${original.id}"` : ''}>${errorSlot}<div class="field"><label for="title">A short title</label><input id="title" name="title" value="${esc(original?.title || '')}" minlength="3" maxlength="100" required placeholder="What would this support make possible?"></div><div class="form-grid">${field('Amount requested (Rp)','amount',original?.amount || '',{min:1,max:state.circle.request_cap})}<div class="field"><label for="category">Category</label><select id="category" name="category">${['Health','Housing','Livelihood','Family','Other'].map(cat => `<option ${original?.category === cat ? 'selected' : ''}>${cat}</option>`).join('')}</select></div></div><div class="field"><label for="summary">Summary for the circle</label><textarea id="summary" name="summary" minlength="10" maxlength="1200" required>${esc(original?.summary || '')}</textarea><p class="field-help">Every member can read this. You can ask for up to ${money(state.circle.request_cap)}.</p></div><div class="field"><label for="private_details">Private details (optional)</label><textarea id="private_details" name="private_details" maxlength="3000">${esc(original?.private_details || '')}</textarea><p class="field-help">Only you and current stewards can read this. Use fictional details while testing.</p></div><label class="check-label"><input type="checkbox" name="share_name" ${original?.share_name ? 'checked' : ''}>Show my name to the circle on this request. Otherwise members see “Circle member”; stewards still see my identity.</label><div class="help-box">The amount and summary are fixed after submission so members vote on the same request. You may withdraw an open request.</div>${modalActions(original ? 'Submit for reconsideration' : 'Submit request')}</form>`);
}

document.addEventListener('click', async event => {
  const button = event.target.closest('[data-action]');
  if (!button) return;
  const action = button.dataset.action;
  if (button.disabled) return;
  try {
    if (await termViews.click(action,button)) return;
    if (await tools.click(action,button)) return;
    if (action === 'close-modal') { modal.close(); return; }
    if (action === 'auth-switch') { state.authMode = state.authMode === 'login' ? 'register' : 'login'; renderAuth(); return; }
    if (action === 'new-circle') { newCircleModal(); return; }
    if (action === 'contribute') { contributeModal(); return; }
    if (action === 'new-request') { requestModal(); return; }
    if (action === 'filter') { state.filter = button.dataset.filter; await route(); return; }
    if (action === 'refresh') { button.disabled = true; await refresh(); toast('Your circle is up to date.'); return; }
    if (action === 'demo-login') {
      button.disabled = true;
      const data = await api('/login', {email: button.dataset.email, password: 'CommonspringDemo1!'});
      state.user = data.user; state.csrf = data.csrf_token;
      await refresh(); return;
    }
    if (action === 'logout') {
      await api('/logout', {}); ++routeSequence; modal.close();
      sessionStorage.removeItem('commonspring-circle');
      state.circles = []; state.circleId = null; state.user = null; state.csrf = ''; state.circle = null; state.request = null; state.notifications=[]; state.confirmAction=null; state.draftCircle=null; state.authMode = 'login';
      location.hash = 'overview'; renderAuth(); return;
    }
    if (action === 'vote') {
      button.disabled = true;
      await api(`/requests/${button.dataset.id}/vote`, {choice: button.dataset.choice});
      await refresh(); toast('Your ballot was recorded.'); return;
    }
    if (action === 'finalize') {
      confirmAction('Finalize this decision?', 'The vote will close, and the result will be recorded using the fixed rules and current available funds.', async () => {await api(`/requests/${button.dataset.id}/finalize`, {}); await refresh();}, 'Finalize decision'); return;
    }
    if (action === 'pay') {
      confirmAction(state.meta.money_mode==='simulation'?'Propose the simulated payout?':'Propose the test payout?', 'Your signature is the first approval. A different eligible steward must sign the exact amount and recipient before execution.', async () => {await api(`/requests/${button.dataset.id}/pay`, {}); await refresh();}, 'Propose payout'); return;
    }
    if (action === 'fund') {
      button.disabled = true;
      await api(`/requests/${button.dataset.id}/fund`, {}); await refresh(); toast('Funds are now reserved.'); return;
    }
    if (action === 'withdraw') {
      confirmAction('Withdraw this request?', 'The request will close and any reserved funds will become available again.', async () => {await api(`/requests/${button.dataset.id}/withdraw`, {}); await refresh();}, 'Withdraw request', true); return;
    }
    if (action === 'reconsider') { requestModal(await api('/requests/' + button.dataset.id)); return; }
    if (action === 'reverse') {
      showModal('Propose a correction', `<p class="modal-intro">Two stewards must sign the exact reversal. Changing a pending reason starts a new proposal. Execution adds a linked entry. Reversing a payout closes that request; it cannot be paid again.</p><form data-form="reverse" data-id="${button.dataset.id}">${errorSlot}<div class="field"><label for="reason">Reason for this correction</label><textarea name="reason" id="reason" minlength="10" maxlength="500" required></textarea><p class="field-help">Explain the accounting correction without including sensitive personal details.</p></div>${modalActions('Propose reversal')}</form>`); return;
    }
    if (action === 'invite') {
      button.disabled = true;
      const data = await api(`/circles/${state.circleId}/invites`, {});
      const url = location.origin + '/#join/' + data.token;
      showModal('Bring someone into the circle', `<p class="modal-intro">Share this invitation privately. It can be used once and expires ${date(data.expires_at)}.</p><div class="invite-token">${esc(url)}</div><button class="btn primary full mt-24" data-action="copy-invite" data-url="${esc(url)}">Copy invitation</button><p class="field-help mt-16">The recipient signs in or creates an account, reviews the charter, and accepts it before joining.</p>`); return;
    }
    if (action === 'copy-invite') { await navigator.clipboard.writeText(button.dataset.url); toast('Invitation copied.'); return; }
    if (action === 'promote') {
      location.hash='governance'; return;
    }
    if (action === 'leave') {
      confirmAction('Leave this circle?', 'Your founding fund requests close. Donations and past ballots remain. In policy 6, leaving stops new exposure. Unused commitments release under the notice rules and uncertain transfers await reconciliation. Older agreements retain their own release and steward replacement rules. Use Cases to reach your statements, settlement and appeals.', async () => {await api(`/circles/${state.circleId}/leave`, {}); await refreshData(); location.hash = 'overview'; await route();}, 'Leave circle', true); return;
    }
    if (action === 'reminders') {
      button.disabled = true; await api(`/circles/${state.circleId}/reminders`, {}); await refresh(); toast('An in-app reminder was sent to circle members.'); return;
    }
    if (action === 'notifications') {
      state.notifications = await api('/notifications');
      showModal('Updates from your circles', `<p class="field-help">In-app notices only. Test delivery does not confirm anyone received an email or message.</p><div class="notifications-list">${state.notifications.map(n => `<button class="notification" data-action="open-notification" data-circle="${esc(n.circle_id)}" data-term="${esc(n.term_id)}" data-need="${esc(n.need_id)}" data-case="${esc(n.case_id || '')}" data-ledger="${esc(n.operation === 'correction' ? n.record_id : '')}" data-request="${esc(n.request_id)}">${!n.read_at ? '• ' : ''}${esc(n.message)}<small>${time(n.created_at)}${n.delivery_state?' · Test delivery '+esc(n.delivery_state):''}</small></button>`).join('') || '<p class="small muted">You’re all caught up.</p>'}</div>`);
      await api('/notifications/read', {});
      state.notifications.forEach(n => n.read_at ||= Date.now()/1000);
      $('.badge-dot')?.remove(); return;
    }
    if (action === 'open-notification') {
      modal.close(); if (button.dataset.case) {location.hash='case/'+button.dataset.case; await route(); return;} state.circleId = button.dataset.circle; await refreshData();
      if (button.dataset.term) {
        location.hash='terms/'+encodeURIComponent(button.dataset.term)+(button.dataset.need?'/support':'/funds');
        await route();
        return;
      }
      location.hash = button.dataset.ledger ? 'ledger/'+button.dataset.ledger : button.dataset.request ? 'request/' + button.dataset.request : 'overview'; await route(); return;
    }
  } catch (error) { toast(error.message, true); }
  finally { button.disabled = false; }
});

document.addEventListener('submit', async event => {
  const form = event.target.closest('form[data-form]');
  if (!form) return;
  event.preventDefault();
  if (form.dataset.busy) return;
  form.dataset.busy = '1';
  form.setAttribute('aria-busy','true');
  const submit = form.querySelector('[type="submit"]');
  if (submit) submit.disabled = true;
  const error = $('.field-error', form);
  if (error) error.textContent = '';
  const data = Object.fromEntries(new FormData(form).entries());
  try {
    const type = form.dataset.form;
    if (type==='period') { await termViews.submit(form,data); return; }
    if (type==='workspace') { await workspaceViews.submit(form,data); return; }
    if (type==='login') data.recovery=data.recovery==='on';
    if (await tools.submit(type,form,data)) return;
    if (type === 'login' || type === 'register') {
      const response = await api('/' + type, data);
      state.user = response.user; state.csrf = response.csrf_token;
      await refresh();
    } else if (type === 'preview-circle') {
      for (const key of ['monthly_contribution','reserve_floor','request_cap','quorum_pct','approval_pct','voting_hours','member_cap']) data[key] = Number(data[key]);
      const agreement = await api('/agreement-preview?version=3',data);
      state.draftCircle = data;
      showModal('Review the fixed agreement',tools.agreement(agreement)+`<form data-form="create-circle">${errorSlot}<label class="check-label"><input type="checkbox" name="accept_rules" required>I accept agreement version ${agreement.version} for this circle.</label>${modalActions('Create circle')}</form>`);
    } else if (type === 'create-circle') {
      const result = await api('/circles', {...state.draftCircle,version:3,accept_rules:data.accept_rules==='on'});
      state.draftCircle = null;
      state.circleId = result.id; modal.close(); await refreshData(); location.hash = 'circle'; await route(); toast('Your circle is ready. Invite the people you want to support.');
    } else if (type === 'contribution') {
      await api(`/circles/${state.circleId}/contributions`, {amount: Number(data.amount), reference: form.dataset.reference});
      modal.close(); await refresh(); toast(state.meta.money_mode==='simulation'?'Simulated contribution recorded. Thank you.':'Test contribution requested. Open Test payments for checkout and settlement.');
    } else if (type === 'aid-request') {
      data.amount = Number(data.amount); data.share_name = data.share_name === 'on';
      if (form.dataset.original) data.reconsideration_of = form.dataset.original;
      const result = await api(`/circles/${state.circleId}/requests`, data);
      modal.close(); await refreshData(); location.hash = 'request/' + result.id; await route(); toast('Your request is open for the circle to consider.');
    } else if (type === 'comment') {
      data.audience ||= 'circle'; await api(`/requests/${form.dataset.id}/comments`, data); await refresh(); toast('Message posted.');
    } else if (type === 'confirm') {
      await state.confirmAction(); modal.close(); toast('The change was recorded.');
    } else if (type === 'reverse') {
      await api(`/circles/${state.circleId}/ledger/${form.dataset.id}/reverse`, data);
      modal.close(); await refresh(); toast('Reversal proposed. Review pending authorizations below the ledger.');
    } else if (type === 'join') {
      const result = await api('/join', {token: form.dataset.token, version:Number(form.dataset.version), accept_rules: data.accept_rules === 'on'});
      state.circleId = result.id; await refreshData(); location.hash = 'overview'; await route(); toast('Welcome to the circle.');
    } else if (type === 'simulation') {
      for (const key of Object.keys(data)) data[key] = Number(data[key]);
      state.scenario = await api('/simulate', data); state.scenarioValues = data;
      $('#scenario-results').innerHTML = scenarioResults(); toast('Scenario updated. Your circle’s fund is unchanged.');
    }
  } catch (failure) { if (error) {error.textContent = failure.message; error.tabIndex=-1; error.focus();} else toast(failure.message, true); }
  finally { form.removeAttribute('aria-busy'); delete form.dataset.busy; if (submit) submit.disabled = false; }
});

document.addEventListener('change', async event => {
  if (['circle-select','mobile-circle-select'].includes(event.target.id)) {
    try {state.circleId = event.target.value; await refreshData(); location.hash = 'overview'; await route();}
    catch (error) {toast(error.message, true);}
  }
});
window.addEventListener('hashchange', () => {
  if (modal.open) modal.close();
  route();
});
document.querySelector('.skip-link').addEventListener('click', event => {
  event.preventDefault();
  const main = document.getElementById('main');
  if (main) {main.tabIndex = -1; main.focus();}
});
modal.addEventListener('close', () => { if (!modal.open) $('#modal-content').replaceChildren(); });
// Clicking the backdrop closes a dialog while preserving ordinary dialog clicks.
modal.addEventListener('click', event => {if (event.target === modal) {const r = modal.getBoundingClientRect(); if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) modal.close();}});

async function boot() {
  try {
    state.meta = await api('/meta');
    try {const session = await api('/me'); state.user = session.user; state.csrf = session.csrf_token;} catch (error) {if (error.status !== 401) throw error;}
    if (state.user) await refreshData();
    await route();
  } catch (error) {
    app.innerHTML = `<main id="main" class="content"><div class="page-error"><h2>Commonspring couldn’t connect.</h2><p>${esc(error.message)}</p><p>Make sure the Python server is running, then reload this page.</p></div></main>`;
  }
}
boot();
