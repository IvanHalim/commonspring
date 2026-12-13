// Period-specific forms and views. All permissions, clocks and financial checks live on the server.
export function agreements({state, api, esc, money, heading, showModal, modal, refresh, toast, errorSlot, icon}) {
  const names = {shared:'Shared mutual aid', personal:'Personal balances', hybrid:'Hybrid'};
  const descriptions = {
    shared:'Deposits become non-refundable donations. Eligible members vote on grants after setting aside the reserve. An optional absolute veto can block a grant.',
    personal:'You control your available funds. Keep them, use them for your needs or offer a gift. You may receive more than you deposited. No spending vote or veto applies.',
    hybrid:'Each deposit follows an agreed split. Combine personal funds and gifts with a separate shared grant. Only the grant goes to a vote and possible veto.'
  };
  const fmt = epoch => epoch ? new Date(epoch*1000).toISOString().slice(0,19).replace('T',' ')+' UTC' : 'On activation';
  const stamp = epoch => new Date(epoch*1000).toISOString().slice(0,16);
  const committed = t => t.committed+' committed '+(t.committed===1?'veto':'vetoes');
  const title = t => names[t.arrangement]+' · v'+t.version+(t.synthetic?' · Fictional example':'');
  const label = text => esc((text||'').replaceAll('_',' '));
  const pane = (name, html) => `<section class="panel panel-pad"><h2>${esc(name)}</h2>${html}</section>`;
  const note = text => `<p class="period-note">${esc(text)}</p>`;
  const callout = text => `<p class="period-callout">${esc(text)}</p>`;
  const tag = text => `<span class="pill">${label(text)}</span>`;
  const link = (name, route, primary=false) => `<a class="btn ${primary?'primary':''}" href="#${esc(route)}">${esc(name)}</a>`;
  const actions = (...items) => `<div class="period-actions">${items.filter(Boolean).join('')}</div>`;
  const field = (caption,key,type,attrs) => `<label class="field">${esc(caption)}<input type="${type}" name="${key}" ${attrs}></label>`;
  const amount = (caption,key,value='',min=0,max=1e12) => field(caption,key,'number',`min="${min}" max="${max}" value="${esc(value)}" inputmode="numeric" required`);
  const reason = (caption,key='reason',min=10,max=500) => `<label class="field">${esc(caption)}<textarea name="${key}" required minlength="${min}" maxlength="${max}"></textarea></label>`;
  const check = (caption,key='',checked=false) => `<label class="check-label"><input type="checkbox" ${key?'name="'+key+'"':'required'} ${checked?'checked':''}>${esc(caption)}</label>`;
  const hidden = (key,value) => `<input type="hidden" name="${key}" value="${esc(value)}">`;
  const options = (caption,key,opts,value) => `<label class="field">${esc(caption)}<select name="${key}" required>${Object.entries(opts).map(([k,v])=>`<option value="${esc(k)}" ${k===value?'selected':''}>${esc(v)}</option>`).join('')}</select></label>`;
  const form = (url,fields,button,style='',attrs='') => `<form data-form="period" autocomplete="off" data-path="${esc(url)}" ${attrs}>${fields}${errorSlot}<button class="btn ${style}" type="submit">${esc(button)}</button></form>`;
  const termPath = t => '/terms/'+t.id;
  const termLink = t => 'terms/'+t.id;
  const debate = (circle,kind,id) => `<button type="button" class="btn" data-action="v2-file" data-kind="${kind}" data-circle="${esc(circle)}" data-record="${esc(id)}">Open a private dispute</button>`;
  const verify = '<button type="button" class="inline-link" data-action="period-auth">Verify my authenticator</button>';
  const loginHint = () => `<div class="period-note">${verify} for sensitive actions. Set it up in <a href="#security">Account security</a>.</div>`;
  const pairs = items => `<dl class="period-summary">${items.map(([k,v])=>`<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>`;
  const steps = values => `<div class="period-grid">${values.join('')}</div>`;
  const pagination = (url,page,more) => actions(page>1&&link('Newer',url+'/'+(page-1)),more&&link('Older',url+'/'+(page+1)));
  const compare = () => `<div class="period-comparison">${Object.keys(names).map(k=>`<article>${icon({shared:'people',personal:'wallet',hybrid:'leaf'}[k])}<h3>${names[k]}</h3><p>${descriptions[k]}</p></article>`).join('')}</div>`;
  const endStates = ['cancelled','expired','ended'];
  const pending = t => ['draft','proposed','ready'].includes(t.state);
  const member = d => d.active_member && d.term.my_participation;
  const live = d => member(d) && d.term.state==='active' && d.term.starts<=d.now && d.now<d.term.ends;
  const holding = d => ({
    available:'Available to commit to one proposal.',
    held:'Held exclusively by a proposal until withdrawal, expiry, cancellation or activation.',
    committed:'Reserved exclusively until use or the end of the original period.',
    none:'No unspent veto.',review:'A changed receipt requires private review. This veto cannot be used.'
  }[d.holding]||'No unspent veto.');

  async function list(circle,page) {
    if (!circle) return heading('Circle agreements','Join or create a circle first.')+
      actions('<button class="btn primary" data-action="new-circle">Create a circle</button>',link('Former memberships and settlement','cases'))+compare();
    const d = await api('/circles/'+encodeURIComponent(circle)+'/terms?page='+page);
    const steward = d.active_member && state.circleId===circle && state.circle?.role==='steward';
    const rows = d.terms.map(t=>`<article class="period-entry">${tag(t.state)}
      <div><h3>${esc(title(t))}</h3>${note(fmt(t.starts)+' – '+fmt(t.ends))}
      ${note(pending(t)?t.accepted+' of '+t.total+' accepted · expires '+fmt(t.expires):t.total+' original members')}
      ${note(t.veto?committed(t)+' · '+t.used+' used':'No absolute veto')}</div>
      ${link(pending(t)?'Review agreement':'Open agreement',termLink(t),t.state==='active')}</article>`).join('');
    return paused(d)+heading('Circle agreements',d.active_member?'Each period has its own rules and funds. The founding shared fund stays separate.':'Review your own records and settle unspent personal funds.',
      steward?'<button class="btn" data-action="invite">Invite a member</button>'+link('Draft an agreement','terms/new',true):'',d.circle_name)+
      (rows?pane('Your periods',rows+pagination('terms/list/'+circle,page,d.more)):pane('No agreements here yet',note(steward?'Invite members to the circle first. All active members can then review the draft.':'A steward can draft an agreement with the circle’s active members.')))+
      pane('Your earned veto',`<strong>${esc(holding(d))}</strong>`+note('Complete a qualifying calendar year with all agreed amounts met or formally adjusted. Overlapping periods count once. You can hold one unspent veto. Payments and contribution points never buy one.'))+
      compare()+actions(link('Compare scenarios','terms/compare'),link('Private cases','cases'));
  }

  function draft(now, prior) {
    const end = new Date(now*1000);
    // A spare week lets members review the draft before a qualifying year begins.
    end.setUTCFullYear(end.getUTCFullYear()+1);
    end.setUTCDate(end.getUTCDate()+7);
    const t = prior || {arrangement:'shared',monthly:0,reserve:0,voting_hours:48,approval_pct:75,
      quorum_pct:50,cooldown:14,veto_hours:48,urgent_hours:6};
    const shared = t.arrangement!=='personal';
    const toggle = visible=>visible?'':'hidden disabled';
    return heading(prior?'Renew with a new agreement':'Draft a circle agreement','All active circle members form the initial roster. Review lasts up to seven days. No money, requests, commitments or acceptances carry over.',link('Back','terms'),state.circle.name)+compare()+
      pane('Choose the terms',form('/circles/'+state.circleId+'/terms',
        options('Arrangement','arrangement',names,t.arrangement)+
        `<fieldset data-for="hybrid" ${toggle(t.arrangement==='hybrid')}>`+
          amount('Personal share (%)','personal_pct',t.arrangement==='hybrid'?t.personal_pct:'',1,99)+
          '<output aria-live="polite" data-split>Choose the split explicitly. An example is 80% personal and 20% shared.</output></fieldset>'+
        '<div class="form-grid">'+field('Start in UTC (leave blank for activation)','starts','datetime-local','')+
        field('End in UTC','ends','datetime-local','required value="'+stamp(end/1000)+'"')+'</div>'+
        amount('Required for each full UTC month (Rp)','monthly',t.monthly)+
        note('Enter zero for optional deposits. Members may request a private reduction or pause. This creates no automatic collection.')+
        amount('Repeat cooldown after a final majority rejection (days)','cooldown',t.cooldown,1,90)+
        check('Limit ordinary support requests to two per rolling 30 days. Private withdrawals and appeals are exempt.','cap',t.cap)+
        `<fieldset data-for="shared" ${toggle(shared)}><legend>Shared grants</legend><div class="form-grid">`+
        amount('Grant cap (Rp)','grant_cap',t.grant_cap||state.circle.request_cap,1)+amount('Protected reserve (Rp)','reserve',t.reserve)+amount('Voting window (hours)','voting_hours',t.voting_hours,1,168)+
        amount('Quorum (%)','quorum_pct',t.quorum_pct,1,100)+amount('Approval among yes and no (%)','approval_pct',t.approval_pct,51,100)+'</div>'+
        check('Allow a committed holder who voted no to permanently block a majority-approved shared grant.','veto',t.veto)+
        `<fieldset data-for="veto" ${toggle(t.veto)}>`+
        amount('Veto window (hours)','veto_hours',t.veto_hours,1,168)+
        check('Allow a shorter veto window for independently verified emergencies.','urgent',t.urgent)+
        `<fieldset data-for="urgent" ${toggle(t.urgent)}>`+amount('Urgent window (hours)','urgent_hours',t.urgent_hours,1,168)+'</fieldset></fieldset></fieldset>'+
        callout('Initial roster · '+state.circle.members.map(m=>m.name).join(', '))+
        note('Review the dated terms and veto choices before finalizing. Each member must accept the same final version.'),
        'Create draft','primary','data-draft'));
  }

  function capacity(t) {
    return pane('Shared grant vetoes',t.veto?
      pairs([[pending(t)?'Committed':'Originally committed',t.committed],['Unspent',t.unspent],['Exercisable',t.exercisable],['Used',t.used]])+
      callout(`This agreement has ${t.total} members and ${committed(t)}. Up to ${t.committed} majority-approved shared ${t.committed===1?'grant':'grants'} can be blocked. Personal funds and gifts are outside this power.`)+
      note(`One eligible holder can block one grant per period after voting no on that grant. The window lasts ${t.veto_hours} hours after provisional approval.`+
        (t.urgent?' The accepted urgent window lasts '+t.urgent_hours+' hours.':' There is no shorter urgent window.'))+
      note('Only pre-activation commitments count. Each is reserved exclusively until used or released at the end. Use consumes the veto. Later earnings cannot enter this period. Counts cannot predict fairness.') :
      note('No veto can block payments in this period. Members can always open private disputes.'));
  }

  function agreement(d) {
    const t=d.term, can=a=>t.actions.includes(a);
    const post = (act,caption,extra='',style='') => can(act)?form(termPath(t)+'/'+act,hidden('version',t.version)+extra,caption,style):'';
    const ready = t.state==='ready';
    const consent = `I accept version ${t.version}, including the displayed obligations, ${t.total} members and ${committed(t)}.`;
    const held = t.my_choice==='held';
    const terms = pairs([['Start',fmt(t.starts)],['Scheduled end',fmt(t.ends)],...(t.ended&&t.ended<t.ends?[['Closed',fmt(t.ended)]]:[]),['Agreed per full UTC month',t.monthly?money(t.monthly):'Optional deposits'],
      ['Personal / shared',t.personal_pct+'% / '+(100-t.personal_pct)+'%'],['Shared reserve',money(t.reserve)],['Ordinary request cap',t.cap?'Two per rolling 30 days':'Off'],
      ['Rejection cooldown',t.cooldown+' days'],...(t.arrangement!=='personal'?[['Grant vote',t.voting_hours+' hours · '+t.quorum_pct+'% quorum · '+t.approval_pct+'% approval']]:[])]);
    const choices=actions(post('commit','Commit my veto',check('Reserve my veto only for this agreement. I can withdraw before activation.')),
      post('decline','Keep my veto uncommitted'),post('withdraw','Withdraw commitment',check('I understand this requires a new final review.')));
    const rules = pane('Agreement terms',terms+`<p><strong>Initial roster</strong> · ${esc(t.roster.join(', '))}</p>`+
      `<ol class="charter-list">${t.rules.map(rule=>'<li>'+esc(rule)+'</li>').join('')}</ol>`);
    const status = pane('Your participation',(t.synthetic?callout('This completed year uses fictional demo participation. It never establishes verified real-world history.'):'')+note(t.progress)+note('Your veto · '+holding(d))+
      (t.my_choice?callout('Your choice here · '+t.my_choice+(held?' exclusively until activation or release.':'')):'')+
      (pending(t)&&t.veto?note('Committing is optional. Keeping your veto does not affect your membership or ordinary vote.')+choices:'')+
      (t.my_acceptance?note('You accepted this version.'):'')+
      (pending(t)?note(t.accepted+' of '+t.total+' acceptances · proposal expires '+fmt(t.expires)):'')+
      (pending(t)?actions(post('finalize','Finalize for acceptance',check('Freeze this roster and commitment count for review.'),'primary'),post('activate','Activate agreement',check('Activate this accepted version and freeze all veto commitments.'),'primary')):'')+
      (ready?note('Activation requires the same final terms and valid commitments.'):'' )+
      loginHint());
    const end = actions(post('cancel','Cancel proposal',check('Release provisional commitments and close this proposal.'),'danger'),
      post('terminate','Consent to early termination',check('I agree to end early when all active participants consent. Pending governance will expire.'),'danger'),
      endStates.includes(t.state)&&d.active_member&&t.circle_id===state.circleId&&state.circle?.role==='steward'&&link('Draft a new period',termLink(t)+'/renew'));
    return steps([status,capacity(t)])+rules+
      (can('accept')||can('join')?pane('Accept the final terms',note('A recorded acceptance cannot guarantee assistance, repayment or legal enforceability.')+
        post('accept','Accept agreement',check(consent),'primary')+post('join','Join this period',check(consent+' I bring no new veto.'),'primary')):'')+
      actions(debate(t.circle_id,'term',t.id),link('Follow my cases','cases'))+end;
  }

  function adjustments(d) {
    const t=d.term;
    const rows = t.adjustments.map(a=>`<article class="period-record">
      <strong>${esc(a.name)} · ${esc(a.period)} · ${money(a.amount)}</strong> ${tag(a.status)}
      <p class="post-text">${esc(a.reason)}</p>`+
      (a.can_review?actions(...['approve','deny'].map(k=>form(termPath(t)+'/'+k,hidden('version',t.version)+hidden('adjustment',a.id),k==='approve'?'Approve adjustment':'Deny adjustment'))):'')+'</article>').join('');
    return steps([pane('My obligations',note(t.progress)+
      note(t.monthly?money(t.monthly)+' for each full participating UTC month. Deposits count in the month they are confirmed.':'All deposits are optional.')+
      (Object.keys(t.dues||{}).length?'<details><summary>Month by month</summary>'+pairs(Object.entries(t.dues).map(([month,due])=>[month,money(due.paid)+' confirmed of '+money(due.due)]))+'</details>':'')+
      (t.actions.includes('adjust')&&Object.keys(t.dues||{}).length?form(termPath(t)+'/adjust',hidden('version',t.version)+
        options('UTC month','period',Object.fromEntries(Object.keys(t.dues||{}).map(month=>[month,month])),stamp(d.now).slice(0,7))+
        amount('Adjusted amount (Rp), zero to pause','amount',0,0,t.monthly-1)+
        reason('Private reason · synthetic example only','reason',5),'Request adjustment','primary'):'')+
      note('An independent steward must approve changes before the period ends. Approved pauses count toward participation.')),
      pane('Private adjustments',loginHint()+(rows||note('No requests to display.')))]);
  }

  const allocations = {own:'Self funding',gift:'Gift',grant:'Shared grant',settlement:'Settlement'};
  function payment(p,simulation) {
    return `<article class="period-record">
      <h3>${p.settlement?'Balance settlement':'Support payout'} · ${money(p.amount)}</h3>
      ${tag(p.state)} ${esc(p.beneficiary)}
      ${note('Destination v'+p.destination_version+(simulation?' · synthetic':' · ending '+p.suffix)+' · '+p.signatures+' of 2 approvals'+(p.signed?' · signed by you':''))}
      ${note(Object.entries(p.sources).map(([kind,amount])=>allocations[kind]+' '+money(amount)).join(' · '))}
      ${note('Maximum payout fee · '+money(p.fee_cap))}
      ${p.held?callout('Payment on hold. An independent reviewer must clear the safety concern.'):''}
      ${p.state==='stale'?callout('The destination or authority has changed. The applicant must cancel this plan and obtain fresh authorization.'):''}
      ${p.state==='uncertain'?callout('Awaiting confirmation. Funds stay reserved while the payment is checked. Do not send again.'):''}
      ${p.can_sign?form('/transfers/'+p.id+'/sign',hidden('digest',p.digest)+
        check('I checked the amount and destination. The second approval '+(simulation?'executes this simulated payout.':'queues this test payout.')),'Authorize payout','primary'):''}
      ${p.can_cancel?form('/transfers/'+p.id+'/cancel',check('Cancel this unsubmitted payment and release its reserved funds.'),'Cancel payment','danger'):''}
    </article>`;
  }
  function paused(m) {
    if (m.restored) return callout('Historical snapshot. Further agreement and payment activity is paused until the original records can be verified.');
    if (m.payout_supported===false) return callout('Payout unavailable. This provider requires a fee allowance that the agreement does not authorize. Consider this before making a test deposit.');
    return m.blocked?callout('Spending paused pending review of a shortfall.'+(m.shortfall?' Your shortfall · '+money(m.shortfall):'')):'';
  }

  function destination(m) {
    const dest=m.destination;
    if (!dest?.reviewed) return note('A current, independently reviewed destination is required before payment.');
    const message=m.mode==='simulation'?'Simulated destination v'+dest.version:'Test destination v'+dest.version+' ending '+dest.suffix;
    return hidden('destination_version',dest.version)+note(message+' · no payout fee.');
  }

  function moneyPage(d,m) {
    const t=d.term, simulation=m.mode==='simulation';
    const wallet = t.arrangement==='shared'?'':pane('My personal balance',
      pairs([['Available',money(m.available)],['Reserved',money(m.reserved)],['Gifts paid',money(m.gifts_paid)],['Withdrawn',money(m.withdrawn)]])+
      note('Only confirmed funds are available. Paid gifts and withdrawals have already left your balance.')+
      (m.can_settle&&!m.blocked&&m.payout_supported!==false&&m.destination?.reviewed?form(termPath(t)+'/settle',destination(m)+amount('Personal settlement (Rp)','amount','',1,m.available)+hidden('reference',crypto.randomUUID())+
        check('Use my available balance for this settlement. Two stewards must review the payout.'),'Request settlement','primary'):''));
    const fund = t.arrangement==='personal'||!member(d)?'':pane('Shared fund',pairs([['Available for grants',money(m.shared_available)],['Reserved',money(m.shared_reserved)],['Protected',money(m.shared_protected)],['Total',money(m.shared_total)]])+note('Shared deposits remain non-refundable, including after departure.'));
    const receipts = (m.receipts||[]).map(r=>`<article class="period-record">${money(r.amount)} ${tag(r.state)}
      ${r.at?note(fmt(r.at)):''}
      ${r.personal!=null?note('Original split · '+money(r.personal)+' personal · '+money(r.shared)+' shared · '+money(r.fee)+' fee'):''}
      ${r.checkout&&r.checkout.startsWith('https://')?`<a href="${esc(r.checkout)}" rel="noreferrer">Open test checkout</a>`:''}</article>`).join('');
    const deposit = pane('Deposits',note('Pending receipts · '+money(m.pending))+
      (!m.restored&&live(d)?form(termPath(t)+'/deposit',hidden('reference',crypto.randomUUID())+amount('Deposit amount (Rp)','amount','',1)+
        `<output aria-live="polite" data-deposit="${t.personal_pct}">${t.personal_pct}% personal · ${100-t.personal_pct}% shared</output>`+
        check('I accept this split. Any shared portion is non-refundable.'),simulation?'Record simulated deposit':'Request test deposit','primary'):'')+
      receipts);
    const history = pane('My commitments',m.history.map(a=>`<article class="period-record">
      <strong>${esc(allocations[a.kind])} · ${money(a.amount)}</strong> ${tag(a.state)}
      ${note(fmt(a.at))}${a.need&&!d.active_member?debate(t.circle_id,'need',a.need):''}</article>`).join('')||note('No allocations yet.'));
    const dest = m.destination;
    const manage = !d.active_member&&m.can_settle ?
      '<details><summary>Set a settlement destination</summary>'+
      form('/circles/'+t.circle_id+'/destinations',
        field('Synthetic BCA account number','account_number','text','required inputmode="numeric" pattern="[0-9]{6,24}"')+
        field('Synthetic account holder','account_holder_name','text','required minlength="2" maxlength="80"')+
        check('Replace my destination. An independent steward must verify it again.'),'Save test destination')+'</details>':
      (state.circleId===t.circle_id?link('Manage test destinations','payments'):'');
    const payouts = pane('Payment safety review',note('Two eligible stewards must approve the same amount and destination. This check is separate from evidence review and grant voting.')+
      (simulation?note('All payouts use a fixed simulated destination.'):
        note(dest?'My destination v'+dest.version+' ending '+dest.suffix+' · '+(dest.reviewed?'reviewed':'awaiting independent review'):'No test destination on file.')+
        manage)+
      loginHint()+(m.payments.map(p=>payment(p,simulation)).join('')||note('No payment orders here yet.')));
    return paused(m)+steps([wallet,fund,deposit,payouts,history].filter(Boolean))+
      pagination(termLink(t)+'/funds',m.page,m.more);
  }

  function limits(t,info) {
    const remaining = info.cap_until>info.now?' Next ordinary submission from '+fmt(info.cap_until)+'.':'';
    return note((t.cap?'Two ordinary requests per rolling 30 days.'+remaining:'No overall request cap.')+
      ' One open support case per category and expense month. Unchanged repeats wait '+t.cooldown+
      ' days after a final majority rejection. Add new evidence on the original request or dispute an error. Self-only withdrawals and disputes are exempt from the cap.');
  }
  function ask(d,m,info) {
    const t=d.term, shared=t.arrangement==='shared', hybrid=t.arrangement==='hybrid';
    const minimumHours=t.voting_hours+(t.veto?t.veto_hours:0);
    const deadline = stamp(Math.min(info.now+Math.max(14*24,minimumHours+24)*3600,t.ends));
    const previous=info.items.filter(n=>n.mine && n.submitted && !n.private && (['open','finalized','submitted','uncertain','paid'].includes(n.status)||n.decision==='vetoed'||n.cooldown_until>info.now));
    const categories = ['Housing','Health','Livelihood','Education','Essentials','Other'];
    // Retain just the opaque command reference on retry. Never persist form contents.
    const reference=history.state?.requestReference || crypto.randomUUID();
    if (location.hash==='#'+termLink(t)+'/ask') history.replaceState({requestReference:reference},'');
    return paused(m)+pane('Request support',limits(t,info)+
      (previous.length?'<details><summary>Check your recent expenses first</summary>'+previous.map(n=>note(n.category+' · '+n.period+' · '+(n.cooldown_until>info.now?'eligible from '+fmt(n.cooldown_until):n.decision==='vetoed'?'shared grant blocked':statuses[n.status]))).join('')+
        link('View existing requests',termLink(t)+'/support')+'</details>':'')+
      (t.arrangement==='personal'?'':note('A grant needs time for the full '+t.voting_hours+'-hour vote'+
        (t.veto?' and '+t.veto_hours+'-hour veto window'+(t.urgent?' (or '+t.urgent_hours+' hours under verified urgency)':''):'')+
        ' after verification, before both your deadline and the end of this agreement. If time is short, request urgent review or use private cases.'))+
      (shared?'':note('You have '+money(m.available)+' available. You can use zero and still receive gifts. If you fund the entire target yourself, your withdrawal stays private.'))+
      loginHint()+form(termPath(t)+'/needs',hidden('reference',reference)+
        '<div class="form-grid">'+options('Need category','category',Object.fromEntries(categories.map(k=>[k,k])))+
        field('Expense month','period','month','required value="'+stamp(info.now).slice(0,7)+'"')+'</div>'+
        reason('Explain the need · safe to share with members','summary')+
        reason('Private evidence or alternative supporting statement','evidence',10,3000)+
        note('Use fictional text only. Authorized reviewers can inspect this evidence. The review checks the required facts and cannot guarantee authenticity.')+
        '<div class="form-grid">'+amount('Target amount (Rp)','target','',1,shared?t.grant_cap:1e12)+
        (!shared?amount('Use from my own balance (Rp)','own',0,0,m.available):'')+
        (hybrid?amount('Shared grant requested (Rp)','grant_amount',0,0,t.grant_cap):'')+'</div>'+
        '<output data-sources aria-live="polite"></output>'+
        (shared?'':check('A partial payment is useful, including if a shared grant is blocked.','partial')+
          '<fieldset data-for="partial" hidden disabled>'+amount('Minimum useful payment (Rp)','minimum','',1)+'</fieldset>')+
        field('Funding deadline (UTC)','deadline','datetime-local',`required value="${deadline}" max="${stamp(t.ends)}"`)+
        check('Request a private urgent exception. Explain the emergency in the evidence. A reviewer must approve the exception.','urgent')+
        options('Submission','draft',{'no':'Submit for review','yes':'Save as private draft'})+
        check('I authorize the stated use of my funds on submission and understand the target and minimum.'),
        'Save request','primary',`data-ask="${t.arrangement}"`)+
      actions(link('Review existing requests',termLink(t)+'/support'),debate(t.circle_id,'term',t.id)));
  }

  const decisions = {
    invalid:'Procedural correction recorded. Fresh approval required.',
    none:'No shared grant',pending:'Awaiting checks',voting:'Voting open',provisional:'Passed · veto window open',
    approved:'Approved',rejected:'Majority rejection',vetoed:'Shared grant blocked by veto',
    unfunded:'Insufficient shared funds',no_quorum:'No quorum',expired:'Decision expired'
  };
  const statuses = {draft:'Private draft',open:'Open',cancelled:'Cancelled',expired:'Expired',finalized:'Funding finalized',
    submitted:'Payment submitted',uncertain:'Payment uncertain',paid:'Paid',reversed:'Payment reversed',
    denied:'Verification denied',insufficient:'Insufficient funds',failed:'Payment failed'};
  function ballot(t,n,now) {
    if (!n.grant_amount) return '';
    const path='/needs/'+n.id;
    let controls='';
    if (n.decision==='voting') {
      controls=note('Vote closes '+fmt(n.closes_at)+' · '+t.quorum_pct+'% quorum · '+t.approval_pct+'% approval among yes and no.')+
        (n.eligible && now<n.closes_at?
          form(path+'/vote',options('My private ballot','choice',{'':'Choose a ballot',yes:'Yes',no:'No',abstain:'Abstain'},n.choice||''),'Record ballot')+
          note('You may change your ballot until voting closes.') :
          note(n.mine?'Applicants cannot vote on their own grant.':'You cannot cast or change a vote here.'))+
        (now>=n.closes_at || n.yes+n.no+n.abstain>=n.electorate ? form(path+'/close','','Close vote') : '');
    }
    if (n.decision==='provisional') controls=callout('Shared grant remains provisional until '+fmt(n.veto_until)+'. No payout before then.')+
      (n.can_veto?`<details><summary>Consider blocking this grant</summary>${form(path+'/veto',
        reason('Private explanation for exercising your veto')+
        check('Permanently use my committed veto to block this '+money(n.grant_amount)+' shared grant. Independently authorized personal funds and gifts may still proceed.'),'Exercise absolute veto','danger')}</details>`:'');
    return `<section class="period-record"><h3>Shared grant · ${money(n.grant_amount)}</h3>
      <p>${esc(decisions[n.decision]||n.decision)}</p>
      ${n.electorate?note(n.yes+' yes · '+n.no+' no · '+n.abstain+' abstain · '+n.electorate+' eligible'):''}
      ${n.choice?note('Your ballot · '+n.choice):''}
      ${n.decision==='vetoed'?note('This grant cannot be voted through again. Separate future needs can still be considered.'):''}
      ${controls}</section>`;
  }

  function evidence(n,active) {
    const path='/needs/'+n.id;
    const assessment={pending:'pending',more:'more information requested',verified:'verified',denied:'verification denied'};
    return `<section class="period-record"><h3>Evidence · ${esc(assessment[n.verification]||n.verification)}</h3>
      ${n.reason?note(n.reason):''}
      ${n.mine&&n.verification==='denied'?note('Open a private dispute with supporting material to challenge a denied check or exception.'):''}
      ${n.can_read?`<button type="button" class="btn" data-action="period-evidence" data-id="${esc(n.id)}">Read private evidence</button>`:''}
      ${n.mine&&active&&!['finalized','submitted','paid','uncertain'].includes(n.status)?`<details><summary>Add private evidence</summary>
        ${form(path+'/evidence',reason('New information or alternative evidence','body',10,3000),'Add evidence')}</details>`:''}
      ${n.can_verify?form(path+'/verify',
        note('Check purpose, expense month, amount, evidence or alternative account. Assess any urgent exception separately. Recuse if conflicted. This step alone cannot authorize spending.')+
        options('Evidence assessment','result',{'':'Choose an outcome',verify:n.urgent?'Verify and allow urgent exception':'Verify evidence',more:'Request more information',deny:'Deny with reasons',recuse:'Recuse myself'})+
        reason('Review reason · omit sensitive details'),'Record assessment'):''}
    </section>`;
  }

  function pledge(n,m) {
    const prior = n.my_state==='reserved'?n.my_pledge:0;
    return (n.my_state?note('My gift · '+money(n.my_pledge)+' · '+n.my_state):'')+
      (prior&&!n.can_pledge&&n.status==='open'?form('/needs/'+n.id+'/pledge',hidden('reference',crypto.randomUUID())+amount('Withdraw pledge (Rp)','amount',0,0,0),'Withdraw pledge'):'')+
      (n.can_pledge?form('/needs/'+n.id+'/pledge',
        note('Giving is optional. You can change or withdraw your pledge until the applicant finalizes funding. Enter zero to give nothing. No penalty applies.')+
        amount('My total pledge (Rp)','amount',prior,0,Math.min(m.available+prior,n.remaining+prior))+
        hidden('reference',crypto.randomUUID())+
        `<output aria-live="polite" data-after="${m.available+prior}">Available after this pledge · ${money(m.available)}</output>`+
        check('I authorize this amount from my available balance. It replaces any earlier pledge.') ,'Confirm pledge'):'');
  }

  function request(d,n,m,now) {
    const t=d.term,path='/needs/'+n.id, open=n.status==='open';
    const funding=n.total>=n.target?'Fully funded':n.total>=n.minimum?'Minimum reached':n.total?'Partially funded':'Awaiting funds';
    const own=n.mine?actions(n.status==='draft'&&form(path+'/submit',check('Submit this request and reserve '+money(n.chosen)+' from my own funds.'),'Submit draft'),
      n.can_finalize&&!m.blocked&&m.payout_supported!==false&&(m.destination?.reviewed?
        form(path+'/finalize-payment',hidden('amount',n.total)+destination(m)+check('Finalize '+money(n.total)+' now. This ends the donor cancellation window and requests payment review.'),'Finalize funding','primary'):
        destination(m)+link('Check destination',termLink(t)+'/funds')),
      (open||n.status==='draft')&&form(path+'/cancel',check('Cancel this request and release unspent commitments.'),'Cancel request','danger')):'';
    return `<article class="panel panel-pad period-request">
      <div class="period-actions">${tag(statuses[n.status]||n.status)} ${n.mine?tag('My request'):''}
      ${n.private?tag('Private withdrawal'):''} ${n.urgent?tag('Urgent review'):''}</div>
      <h2>${esc(n.category)} · ${esc(n.period)}</h2>
      <p class="post-text">${esc(n.summary)}</p>
      ${n.prior?note('This is a new proposal for a previously submitted need.'):''}
      ${n.held?callout('A reviewer has placed a hold. Payment cannot proceed until it is cleared.'):''}
      ${n.cooldown_until>now?callout('Unchanged repeat available from '+fmt(n.cooldown_until)+'. You can dispute this decision with new evidence.'):''}
      ${note('Funding deadline · '+fmt(n.deadline)+' · Minimum '+money(n.minimum))}
      ${n.status==='uncertain'?callout('Payment outcome unknown. Reserved funds remain protected.'):''}
      ${pairs([['Target',money(n.target)],[n.status==='paid'?'Paid':'Allocated',money(n.total)],[n.status==='draft'?'Self funding chosen':'Self funding',money(n.status==='draft'?n.chosen:n.own)],['Voluntary gifts',money(n.gifts)],['Shared grant',money(n.grant)]])}
      ${open?note(funding+(t.arrangement!=='shared'&&!n.private?' · '+money(n.remaining)+' open to pledges':'')):''}
      ${evidence(n,live(d))}
      ${ballot(t,n,now)}
      ${pledge(n,m)}
      ${own}
      ${n.status!=='draft'?actions(debate(t.circle_id,'need',n.id)):''}
    </article>`;
  }

  function support(d,m,info,page) {
    const t=d.term;
    return paused(m)+pane('Support requests',limits(t,info)+
      (t.arrangement==='shared'?'':note('Your available balance · '+money(m.available)))+
      actions(live(d)&&link('Request support',termLink(t)+'/ask',true),link('Payments and deposits',termLink(t)+'/funds'),link('Private cases','cases'))+
      loginHint())+
      (info.items.length?steps(info.items.map(n=>request(d,{...n,...n.breakdown,chosen:n.own},m,info.now))):pane('No requests to show',note('Requests you can access will appear here.')))+
      pagination(termLink(t)+'/support',page,info.more);
  }

  function scenario() {
    return heading('Compare arrangements','Run identical synthetic needs under different terms. Results describe only these assumptions. No circle funds or rights change.',link('Circle agreements','terms'))+
      pane('Repeatable scenarios',form('/simulate/terms',amount('Scenario seed','seed',42,0,1000000),'Compare scenarios','primary'))+
      '<div id="period-results" aria-live="polite"></div>';
  }
  function report(result) {
    const groups=[...new Set(result.items.map(x=>x.scenario))];
    const item=x=>{
      const description=names[x.arrangement]+(x.veto?' · veto on':' · veto off');
      const hours=h=>h==null?'Unavailable':h+' h';
      const events=x.events.map(e=>`<li><strong>${esc(e.expense)}</strong> · ${label(e.outcome)}
        <br>${money(e.paid)} paid of ${money(e.requested)}</li>`).join('');
      return `<article class="period-record">
        <h3>${esc(description)}</h3>
        <progress aria-label="${esc(description)} · share of requested funds paid" value="${x.paid}" max="${x.requested}"></progress>
        <p>${money(x.paid)} paid of ${money(x.requested)} · <strong>${x.fulfillment_pct}%</strong></p>
        ${note(x.blocked+' blocked · '+x.rejected+' rejected · '+x.no_quorum+' without quorum')}
        <details><summary>Funding and review workload</summary>
          ${pairs([['Own funds',money(x.own)],['Voluntary gifts',money(x.gifts)],['Grants',money(x.shared)],
            ['Unused',money(x.unused)],['Uncertain amount',money(x.reserved)],['Review time',x.review_minutes+' min'],
            ['Median decision',hours(x.decision_hours)],['Median payment eligibility',hours(x.median_hours)],
            ['Vetoes released',x.released_at_renewal],['Recommitted',x.recommitted]])}
          ${note('Support in recipient order · '+x.distribution.map(money).join(' / '))}
          <ol>${events}</ol>
        </details>
      </article>`;
    };
    return '<p class="period-note" role="status">'+result.items.length+' comparisons · seed '+result.seed+'</p>'+
      steps(groups.map(group=>pane(group,result.items.filter(x=>x.scenario===group).map(item).join(''))))+
      pane('Assumptions',result.assumptions.map(note).join(''));
  }

  async function period(hash) {
    const [,id,page,index]=hash.split('/');
    const number = Math.min(100000,Math.max(1,parseInt(index,10)||1));
    if (id==='compare') return scenario();
    if (!id) return list(state.circleId,1);
    if (id==='list') return list(page,number);
    if (id==='new'&&state.circle) return draft((await api('/circles/'+state.circleId+'/terms')).now);
    const d = await api('/terms/'+encodeURIComponent(id)), t=d.term;
    if (page==='renew'&&state.circleId===t.circle_id) return draft(d.now,t);
    const base=termLink(t);
    const tabs = [['','Agreement']];
    if (t.state==='active'||t.state==='ended') {
      if (t.my_acceptance) {
        tabs.push(['funds','Funds and payments']);
        if (member(d)) tabs.push(['support','Requests']);
        tabs.push(['obligations','Obligations']);
      }
      if (live(d)) tabs.push(['ask','Ask for support']);
    }
    const tab = tabs.find(([k])=>k===page)?.[0]||'';
    let body;
    if (tab==='obligations') body=adjustments(d);
    else if (tab==='funds') body=moneyPage(d,await api(termPath(t)+'/money?page='+number));
    else if (tab==='support'||tab==='ask') {
      const [m,info]=await Promise.all([api(termPath(t)+'/money'),api(termPath(t)+'/needs?page='+number)]);
      body=tab==='ask'?ask(d,m,info):support(d,m,info,number);
    } else body=agreement(d);
    return paused(d)+heading(title(t),label(t.state)+' · '+fmt(t.starts)+' – '+fmt(t.ended||t.ends),
      link('All periods','terms/list/'+t.circle_id),d.circle_name)+
      `<nav aria-label="Agreement sections" class="period-nav">${tabs.map(([k,v])=>
        `<a href="#${esc(base+(k?'/'+k:''))}" ${k===tab?'aria-current="page"':''}>${v}</a>`).join('')}</nav>`+body;
  }

  function recalculate(el) {
    const f=el.closest('form[data-form="period"]');
    if (!f) return;
    const nodes=f.elements;
    const toggle=(key,flag)=>{
      const group=f.querySelector('[data-for="'+key+'"]');
      if (group) group.disabled=group.hidden=!flag;
    };
    if (f.hasAttribute('data-draft')) {
      const arrangement=nodes.arrangement.value;
      toggle('hybrid',arrangement==='hybrid');
      toggle('shared',arrangement!=='personal');
      toggle('veto',nodes.veto.checked);
      toggle('urgent',nodes.urgent.checked);
      const pct=nodes.personal_pct.valueAsNumber;
      f.querySelector('[data-split]').textContent=pct>0&&pct<100?pct+'% personal · '+(100-pct)+'% shared':'Choose 1–99% for your personal share.';
    }
    if (f.hasAttribute('data-ask')) {
      toggle('partial',nodes.partial?.checked);
      const own=Number(nodes.own?.value||0), target=Number(nodes.target.value);
      const grant=f.dataset.ask==='shared'?target:Number(nodes.grant_amount?.value||0);
      const gifts=target-own-grant;
      nodes.target.setCustomValidity(gifts<0?'Your own amount and shared grant exceed the target.':'');
      if (nodes.minimum) nodes.minimum.max=Math.max(target,1);
      f.querySelector('[data-sources]').textContent=gifts<0?'Amounts exceed the target.':
        (own && own===target?'Private withdrawal · ':'')+money(own)+' own · '+money(grant)+' grant · '+money(gifts)+' requested in gifts';
    }
    const pledge=f.querySelector('[data-after]'),deposit=f.querySelector('[data-deposit]');
    if (pledge) pledge.textContent='Available after this pledge · '+money(Number(pledge.dataset.after)-Number(nodes.amount.value));
    if (deposit) {
      const n=Number(nodes.amount.value);
      const own=Math.floor(n*Number(deposit.dataset.deposit)/100);
      deposit.textContent=money(own)+' personal · '+money(n-own)+' shared'+(state.meta.money_mode==='simulation'?'':' before any verified collection fees. The split applies to net funds.');
    }
  }
  document.addEventListener('input',event=>recalculate(event.target));
  document.addEventListener('change',event=>recalculate(event.target));

  async function submit(f,data) {
    const url=f.dataset.path;
    for (const node of f.querySelectorAll('input[name]:enabled')) {
      const k=node.name;
      if (node.type==='number'||['version','amount','destination_version'].includes(k)) data[k]=Number(data[k]);
      if (node.type==='checkbox') data[k]=node.checked;
      if (node.type==='datetime-local') data[k]=node.value?Date.parse(node.value+'Z')/1000:0;
    }
    if (f.hasAttribute('data-ask')) {
      if (!data.partial) data.minimum=data.target;
      delete data.partial;
      data.own??=0;
      data.grant_amount??=f.dataset.ask==='shared'?data.target:0;
      data.draft=data.draft==='yes';
    }
    const result=await api(url,data);
    if (!f.isConnected) return;
    if (url==='/security/step') {
      modal.close();
      toast('Verified for five minutes. Return to the action to confirm.');
      return;
    }
    if (url==='/simulate/terms') {
      document.getElementById('period-results').innerHTML=report(result);
      return;
    }
    if (f.hasAttribute('data-draft')) location.hash='terms/'+result.id;
    else if (f.hasAttribute('data-ask')) {
      // A successful submission replaces this form in browser history. A later visit starts fresh.
      location.replace(location.hash.replace(/\/ask$/,'/support'));
    }
    else if (url.endsWith('/finalize-payment')) location.hash=location.hash.replace(/\/support(\/\d+)?$/,'/funds');
    else await refresh();
    toast('Recorded. Review the updated status.');
  }
  async function click(action,button) {
    if (action==='period-auth') {
      const data=await api('/security');
      if (!button.isConnected) return true;
      showModal('Verify for sensitive actions',data.enrolled?form('/security/step',
        field('Current password','password','password','required autocomplete="current-password"')+
        field('Authenticator code','code','text','required inputmode="numeric" autocomplete="one-time-code" maxlength="6"'),
        'Verify for five minutes','primary'):note('Set up an authenticator under Account security before continuing. Complete enrollment before entering any private information here.'));
      return true;
    }
    if (action==='period-evidence') {
      const {items}=await api('/needs/'+encodeURIComponent(button.dataset.id)+'/evidence');
      if (button.isConnected) showModal('Private evidence','<a download href="/api/needs/'+encodeURIComponent(button.dataset.id)+'/evidence?download=true">Download private text</a>'+items.map(x=>`<article class="period-record">${note(fmt(x.created_at))}<p class="post-text">${esc(x.body)}</p></article>`).join(''));
      return true;
    }
    return false;
  }
  return {view: async hash=>'<div class="period-view">'+await period(hash)+'</div>',submit,click};
}
