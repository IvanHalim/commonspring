// Period-specific forms and views. All permissions, clocks and financial checks live on the server.
import {fairTerms} from './fair.js';

export function agreements({state, api, esc, money, heading, showModal, modal, refresh, toast, errorSlot, icon}) {
  const names = {shared:'Shared commitments', personal:'Personal balances', hybrid:'Hybrid'};
  const descriptions = {
    shared:'You keep ownership. Deposits here commit the full net amount to approved support until the end of the period.',
    personal:'Keep control of your money. Choose a gift of any affordable size, including zero. No collective deductions apply.',
    hybrid:'Choose a split together. Each deposit leaves part free and commits the remainder under the shared rules. Both parts still belong to you.'
  };
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const fmt = epoch => epoch ? new Date(epoch*1000).toLocaleString(undefined, {
    day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit'
  })+' · '+zone : 'On activation';
  const stamp = epoch => new Date(epoch*1000).toISOString().slice(0,16);
  const archived = t => t.policy_version===4;
  const fair = t => t.policy_version===6;
  const title = t => (archived(t)?'Archived '+t.arrangement+' agreement':names[t.arrangement])+' · v'+t.version+' · policy '+t.policy_version;
  const allowance = (t,need) => ({
    available:'1 available', expired:'Expired', spent:'Used',
    reserved_for_request:need ? (need===t.reserved_for?'Reserved for this request':'Reserved for another request'):'Reserved for a request'
  }[t.allowance]||'One per participant');
  const label = text => esc(String(text||'').replaceAll('_',' '));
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
  const debate = (circle,kind,id,caption='Open a private dispute') => `<button type="button" class="btn" data-action="v2-file" data-kind="${kind}" data-circle="${esc(circle)}" data-record="${esc(id)}">${esc(caption)}</button>`;
  const verify = '<button type="button" class="inline-link" data-action="period-auth">Verify my authenticator</button>';
  const loginHint = () => `<div class="period-note">${verify} for sensitive actions. Set it up in <a href="#security">Account security</a>.</div>`;
  const pairs = items => `<dl class="period-summary">${items.map(([k,v])=>`<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>`;
  const v6 = fairTerms({api,money,esc,fmt,pairs,note,callout,link,actions,form,amount,hidden,reason,check,options,debate,pane,termPath,termLink,tag});
  const steps = values => `<div class="period-grid">${values.join('')}</div>`;
  const pagination = (url,page,more) => actions(page>1&&link('Newer',url+'/'+(page-1)),more&&link('Older',url+'/'+(page+1)));
  const compare = () => `<div class="period-comparison">${Object.keys(names).map(k=>`<article>${icon({shared:'people',personal:'wallet',hybrid:'leaf'}[k])}<h3>${names[k]}</h3><p>${descriptions[k]}</p></article>`).join('')}</div>`;
  const endStates = ['cancelled','expired','ended'];
  const pending = t => ['draft','proposed','ready'].includes(t.state);
  const member = d => d.active_member && d.term.my_participation;
  const live = d => member(d) && d.term.state==='active' && d.term.starts<=d.now && d.now<d.term.ends;
  const example = () => pane('How ten members share a request',
    note('Ten members commit Rp100,000 each. Their circle has Rp1,000,000. A Rp200,000 request assigns Rp20,000 to each person, including the recipient. The recipient gets Rp180,000 of help from others.')+
    note('With one opt-out, the circle can pay Rp180,000 if the minimum allows. The exempt member keeps Rp100,000. Each other member has Rp80,000 left. Nobody pays more. If the minimum is higher, a separate gift can cover the gap.')+
    callout('Voting no or missing a vote still allows your agreed deduction. Only a personal opt-out exempts your share. You get one per contract, whether there are four requests or forty.')+
    note('Unspent commitments return to you at expiry, except for specific unresolved payments or disputes. Leaving the circle alone does not release them.'));
  const comparison = () => compare()+v6.intro()+
    '<details><summary>How legacy policy 5 differs</summary>'+
    pane('How shared and hybrid decisions work',
      note('Everyone assessed has an equal baseline share. A short balance reduces the amount available. No debt arises. The applicant contributes but cannot vote or opt out of their own request.')+
      note('Default timing after verification is seven days to vote and two more days for opt-outs. At least half of eligible voters must vote yes or no. At least 75% of those votes must be yes. Check the final version for the exact thresholds, large requests and urgent timing.')+
      note('Two independent stewards must approve payment after the opt-out deadline and before funding closes. The sponsor covers payout fees.'))+
    example()+'</details>';

  async function list(circle,page) {
    if (!circle) return heading('Circle agreements','Join or create a circle first.')+
      actions('<button class="btn primary" data-action="new-circle">Create a circle</button>',link('Former memberships and settlement','cases'))+comparison();
    const d = await api('/circles/'+encodeURIComponent(circle)+'/terms?page='+page);
    const steward = d.active_member && state.circleId===circle && state.circle?.role==='steward';
    const rows = d.terms.map(t=>`<article class="period-entry">${tag(t.state)}
      <div><h3>${esc(title(t))}</h3>${note(fmt(t.starts)+' – '+fmt(t.ends))}
      ${note(archived(t)?'Historical terms only. Shared gifts remain donations.':pending(t)?t.accepted+' of '+t.total+' accepted · expires '+fmt(t.expires):t.total+' original members')}
      ${t.allowance?note('My opt-out · '+allowance(t)):''}</div>
      ${link(pending(t)?'Review agreement':'Open agreement',termLink(t),t.state==='active')}</article>`).join('');
    const intro = d.limits.model?'Private pilot · '+names[d.limits.model]+' · '+fmt(d.limits.starts)+' – '+fmt(d.limits.ends):
      'Each period needs your acceptance. Founding fund donations stay separate.';
    return paused(d)+heading('Circle agreements',d.active_member?intro:'Review your own records and settle unspent personal funds.',
      steward?'<button class="btn" data-action="invite">Invite a member</button>'+link('Draft an agreement','terms/new',true):'',d.circle_name)+
      (rows?pane('Your periods',rows+pagination('terms/list/'+circle,page,d.more)):pane('No agreements here yet',note(steward?'Invite members to the circle first. All active members can then review the draft.':'A steward can draft an agreement with the circle’s active members.')))+
      actions(link('Compare scenarios','terms/compare'),link('Private cases','cases'))+
      (d.limits.model?exposure(d)+v6.intro():comparison());
  }

  function exposure(d) {
    const l=d.limits;
    return pane('Funding limits',pairs([
      ['Commitments per owner',money(l.member)],['One person per request',money(l.deduction)],
      ['Request or payment',money(l.request)],['Funds across agreements',money(l.funds)],['Outgoing including reservations',money(l.outgoing)]
    ])+(l.model?note('Fixed pilot · '+names[l.model]+' · '+l.seats+' participants · '+fmt(l.starts)+' – '+fmt(l.ends)):'')+
      note('Pending deposits and outstanding reservations use part of these limits.'));
  }

  const timelineFields = [
    ['reminder_day','First reminder day',1],['followup_day','Second reminder day',7],
    ['restrict_day','Restriction day',14],['inactive_day','Inactivity notice day',30],
    ['closure_day','Financial closure day',44],['response_days','Minimum days to respond',7],
    ['admission_days','Days of incident history for admissions',365]
  ];
  const fundingFields = [
    ['rolling_days','Rolling budget window (days)',30],
    ['review_pct','Outside review from this share of available commitments (%)',10,10],
    ['repeat_days','Repeat request review window (days)',30,365,30],
    ['offer_hours','Payout confirmation window (hours)',72,72],
    ['review_days','Internal payment review limit (days)',14,14],
    ['pause_review_days','Funding pause review interval (days)',30]
  ];

  function draft(d, prior) {
    const now=d.now, l=d.limits;
    const end = new Date(now*1000);
    end.setUTCFullYear(end.getUTCFullYear()+1);
    const t = prior || {arrangement:l.model||'shared',monthly:0,reserve:0,voting_hours:168,approval_pct:75,
      quorum_pct:50,cooldown:14,opt_out_hours:48,urgent_opt_out_hours:12,large_threshold:0};
    const shared = t.arrangement!=='personal';
    const schedule = t.participation?.schedule;
    const editor = fields=>'<div class="form-grid">'+fields.map(([key,title,value,max=365,min=1])=>
      amount(title,key,schedule?.[key]??value,min,max)).join('')+'</div>';
    const toggle = visible=>visible?'':'hidden disabled';
    return heading(prior?'Renew with a new agreement':'Draft a circle agreement','All active circle members form the initial roster. Review lasts up to seven days. No money, requests, commitments or acceptances carry over.',link('Back','terms'),state.circle.name)+compare()+exposure(d)+
      pane('Choose the terms',form('/circles/'+state.circleId+'/terms',
        options('Agreement policy','policy_version',{'6':'6 · Equal shares, independent review and notice','5':'5 · Legacy assessments and reviewed exit'},'6')+
        '<fieldset data-for="fair">'+note('Policy 6 requires independent staff. Confirm coverage before activation. Members choose their own exposure budgets when accepting. No previous version changes.')+
        '<div class="form-grid">'+amount('Exit notice (days)','notice_days',schedule?.notice_days||14,1,14)+
        amount('Expedited review (hours)','expedited_hours',schedule?.expedited_hours||72,1,72)+'</div>'+
        '<details><summary>Participation and review schedule</summary>'+
        note('Choose increasing days from the first reminder through financial closure. The timeline starts at the oldest unpaid due date and applies only when monthly deposits are required.')+
        editor(timelineFields)+'</details></fieldset>'+
        options('Arrangement','arrangement',l.model?{[l.model]:names[l.model]}:names,t.arrangement)+
        `<fieldset data-for="hybrid" ${toggle(t.arrangement==='hybrid')}>`+
          amount('Personal share (%)','personal_pct',t.arrangement==='hybrid'?t.personal_pct:'',1,99)+
          '<output aria-live="polite" data-split>Choose the split explicitly. An example is 80% personal and 20% committed.</output></fieldset>'+
        '<div class="form-grid">'+field('Start in UTC (leave blank for activation)','starts','datetime-local',l.starts?'readonly step="1" value="'+new Date(l.starts*1000).toISOString().slice(0,19)+'"':'')+
        field('End in UTC','ends','datetime-local',l.ends?'readonly step="1" value="'+new Date(l.ends*1000).toISOString().slice(0,19)+'"':'required value="'+stamp(end/1000)+'"')+'</div>'+
        amount('Required for each full UTC month (Rp)','monthly',t.monthly)+
        note('Enter zero for optional deposits. Members may request a private reduction or pause. This creates no automatic collection.')+
        amount('Repeat cooldown after rejection (days)','cooldown',t.cooldown,1,90)+
        check('Limit ordinary support requests to two per rolling 30 days. Private withdrawals and appeals are exempt.','cap',t.cap)+
        `<fieldset data-for="shared" ${toggle(shared)}><legend>Collective decisions</legend><div class="form-grid">`+
        amount('Grant cap (Rp)','grant_cap',t.grant_cap||Math.min(1000000,state.circle.request_cap,l.request),1)+amount('Protected reserve (Rp)','reserve',t.reserve)+
        amount('Ordinary voting window (hours)','voting_hours',t.voting_hours,1,168)+
        amount('Opt-out hours after the scheduled close','opt_out_hours',t.opt_out_hours,1,168)+
        '</div><fieldset data-for="legacy" hidden disabled>'+
        amount('Quorum among eligible voters (%)','quorum_pct',t.quorum_pct,1,100)+amount('Approval among yes and no (%)','approval_pct',t.approval_pct,51,100)+
        note('The recipient contributes but cannot vote or opt out. Only yes and no count toward quorum.')+'</fieldset>'+
        '<fieldset data-for="caps">'+amount('Equal recipient ceiling for the term (Rp)','beneficiary_ceiling',t.participation?.ceiling||400000,1)+
        '<div class="form-grid">'+amount('Budget per request (%)','request_pct',t.participation?.request_pct||20,1,100)+
        amount('Budget per rolling window (%)','rolling_pct',t.participation?.rolling_pct||40,1,100)+'</div>'+
        '<details><summary>Funding and payout schedule</summary>'+editor(fundingFields)+'</details>'+
        '<div class="form-grid">'+amount('Months to 25% of ceiling','first',schedule?.first||3,1,60)+
        amount('Months to 50%','second',schedule?.second||6,2,60)+amount('Months to full ceiling','full',schedule?.full||9,3,60)+'</div>'+
        note('The requester pays zero. Approval needs 75% of the full eligible electorate, rounded up. Silence and abstentions never count as yes. Each funder pays the same affordable share. A low balance may block the request.')+'</fieldset>'+
        amount('Use a 14-day vote from this amount (Rp, zero to disable)','large_threshold',t.large_threshold)+
        check('Allow a 48-hour vote for independently verified emergencies.','urgent',t.urgent)+
        `<fieldset data-for="urgent" ${toggle(t.urgent)}>`+amount('Urgent opt-out hours after the vote','urgent_opt_out_hours',t.urgent_opt_out_hours,1,168)+'</fieldset>'+
        note('Each participant gets one personal opt-out for this contract. It applies only to their own deduction.')+'</fieldset>'+
        callout('Initial roster · '+state.circle.members.map(m=>m.name).join(', '))+
        note('Review the dated terms before finalizing. Each member must accept the same final version.'),
        'Create draft','primary','data-draft'));
  }

  function departure(t) {
    if (fair(t)) return v6.departure(t);
    const entries = (t.exits||[]).map(x=>`<article class="period-record">
      <strong>${esc(x.name)} · ${esc(x.basis)}</strong> ${tag(x.status)}
      ${x.can_review?form(termPath(t)+'/review-exit',hidden('version',t.version)+hidden('exit_id',x.id)+
        options('Independent decision','approve',{'':'Choose after review',yes:'Approve',no:'Deny'})+
        check('I checked the basis for release and have no conflict.'),'Record exit decision'):''}</article>`).join('');
    const ask = t.actions.includes('exit') ? form(termPath(t)+'/exit',hidden('version',t.version)+
      options('Basis for early release','basis',{'':'Choose a basis',hardship:'Hardship','agreed termination':'Agreed termination'})+
      check('Ask for independent review. Outstanding obligations can remain held.'),'Request early exit'):'';
    return entries||ask?pane('Early exit',note('Leaving the social circle alone does not release your commitment. Open a private dispute below to challenge an error.')+ask+entries):'';
  }

  function agreement(d) {
    const t=d.term, can=a=>t.actions.includes(a);
    const post = (act,caption,extra='',style='') => can(act)?form(termPath(t)+'/'+act,hidden('version',t.version)+extra,caption,style):'';
    const roster = `<p><strong>${d.active_member?'Initial roster':'Your record'}</strong> · ${esc(t.roster.join(', '))}</p>`;
    const document = `<ol class="charter-list">${t.rules.map(rule=>'<li>'+esc(rule)+'</li>').join('')}</ol>`;
    if (archived(t)) return pane('Archived agreement',callout('Historical evidence only. These rights cannot be exercised here. Shared gifts remain donations. No contribution or renewal is available.')+roster+document)+actions(link('Private cases','cases'));
    const collective = t.arrangement!=='personal';
    const consent = `I accept version ${t.version}, its obligations and the displayed rules`+
      (collective?', including the use of my committed share even if I vote no or do not vote.':'.');
    const terms = pairs([['Start',fmt(t.starts)],['Scheduled end',fmt(t.ends)],...(t.ended&&t.ended<t.ends?[['Closed',fmt(t.ended)]]:[]),['Agreed per full UTC month',t.monthly?money(t.monthly):'Optional deposits'],
      ['Personal / committed',t.personal_pct+'% / '+(100-t.personal_pct)+'%'],['Ordinary request limit',t.cap?'Two per rolling 30 days':'Off'],
      ['Rejection cooldown',t.cooldown+' days'],['Payout fees','Sponsor pays'],...(collective?[
        ['Grant cap',money(t.grant_cap)],['Protected reserve',money(t.reserve)],['Vote',t.voting_hours+' hours'],['Opt-out after close',t.opt_out_hours+' hours'],
        ...(fair(t)?[['Approval','75% of all eligible voters'],['Term ceiling per recipient',money(t.participation.ceiling)]]:
          [['Quorum',t.quorum_pct+'% voting yes or no'],['Approval',t.approval_pct+'% of yes and no']]),
        ['Large requests',t.large_threshold?'14 days from '+money(t.large_threshold):'Ordinary timing'],
        ['Verified urgent vote',t.urgent?'48 hours + '+t.urgent_opt_out_hours+' hours to opt out':'Ordinary timing']]:[])]);
    const rules = pane('Agreement terms',terms+roster+document);
    const status = pane('Your participation',
      (fair(t)?v6.participation(t):'')+
      (t.my_acceptance?note('You accepted this version.'):'')+
      (pending(t)?note(t.accepted+' of '+t.total+' acceptances · proposal expires '+fmt(t.expires)):'')+
      (collective?callout('My opt-out · '+allowance(t))+note('An opt-out only exempts your own share. It cannot carry over to another agreement.'):'')+
      (pending(t)?actions(post('finalize','Finalize for acceptance',check('Freeze this roster and rules for everyone to review.'),'primary'),post('activate','Activate agreement',check('Activate this accepted version.'),'primary')):'')+
      (t.state==='ready'?note('All original members accepted. A steward can activate before expiry.'):'')+
      (fair(t)&&t.my_acceptance&&t.state==='active'&&d.active_member&&state.circleId===t.circle_id&&state.circle?.role==='steward'?
        actions(link('Nominate a steward successor','governance')):'')+
      loginHint());
    const end = actions(post('cancel','Cancel proposal',check('Close this proposal.'),'danger'),
      post('terminate','Consent to early termination',check('I agree to end early when all active participants consent. Pending governance will expire.'),'danger'),
      endStates.includes(t.state)&&!d.limits.model&&d.active_member&&t.circle_id===state.circleId&&state.circle?.role==='steward'&&link('Draft a new period',termLink(t)+'/renew'));
    const accept=(fair(t)&&collective?v6.budget(t):'')+check(consent);
    return steps([status,collective&&(fair(t)?v6.qualification(t,t.participation):example()),departure(t)].filter(Boolean))+
      (fair(t)&&collective?v6.intro(t.participation.schedule):'')+exposure(d)+rules+
      (can('accept')||can('join')?pane('Accept the final terms',note('This agreement cannot guarantee assistance. A new member joins future requests only.')+
        post('accept','Accept agreement',accept,'primary')+post('join','Join this period',accept,'primary')):'')+
      actions(debate(t.circle_id,'term',t.id),link('Follow my cases','cases'))+end;
  }

  function adjustments(d) {
    const t=d.term;
    const rows = t.adjustments.map(a=>`<article class="period-record">
      <strong>${esc(a.name)} · ${esc(a.period)} · ${money(a.amount)}</strong> ${tag(a.status)}
      <p class="post-text">${esc(a.reason)}</p>`+
      (a.can_review?actions(...['approve','deny'].map(k=>form(termPath(t)+'/'+k,hidden('version',t.version)+hidden('adjustment',a.id),k==='approve'?'Approve adjustment':'Deny adjustment'))):'')+'</article>').join('');
    return steps([fair(t)&&v6.episode(t),pane('My obligations',
      note(t.monthly?money(t.monthly)+' for each full participating UTC month. '+(fair(t)?
        'Confirmed deposits cover the oldest unpaid obligation first, through the current month. Wallet top-ups do not count.':'Deposits count in the month they are confirmed.'):'All deposits are optional.')+
      (fair(t)&&t.monthly?actions(link('Make a deposit',termLink(t)+'/funds')):'')+
      (Object.keys(t.dues||{}).length?'<details><summary>Month by month</summary>'+pairs(Object.entries(t.dues).map(([month,due])=>[month,money(due.paid)+' confirmed of '+money(due.due)+(fair(t)?' · '+due.status+' · '+fmt(due.due_at):'')]))+'</details>':'')+
      (t.actions.includes('adjust')&&Object.keys(t.dues||{}).length?form(termPath(t)+'/adjust',hidden('version',t.version)+
        options('UTC month','period',Object.fromEntries(Object.keys(t.dues||{}).map(month=>[month,month])),stamp(d.now).slice(0,7))+
        amount('Adjusted amount (Rp), zero to pause','amount',0,0,t.monthly-1)+
        reason('Private reason · synthetic example only','reason',5),'Request adjustment','primary'):'')+
      note(fair(t)?'An independent reviewer checks this monthly adjustment. A zero obligation skips that month for eligibility. Request a funding pause separately.':'An independent steward must approve changes before the period ends. Approved pauses count toward participation.')),
      pane('Private adjustments',loginHint()+(rows||note('No requests to display.')))].filter(Boolean));
  }

  const allocations = {own:'Self funding',gift:'Gift',grant:'Collective share',settlement:'Settlement'};
  function payment(p,simulation) {
    return `<article class="period-record">
      <h3>${p.settlement?'Balance settlement':'Support payout'} · ${money(p.amount)}</h3>
      ${tag(p.state)} ${esc(p.beneficiary)}
      ${note((p.destination==='wallet'?'Personal wallet':'Bank destination v'+p.destination_version+(simulation?' · synthetic':' · ending '+p.suffix))+' · '+p.signatures+' of 2 approvals'+(p.signed?' · signed by you':''))}
      ${note(Object.entries(p.sources).map(([kind,amount])=>allocations[kind]+' '+money(amount)).join(' · '))}
      ${note('Sponsor fee allowance · '+money(p.fee_cap)+' · charged '+money(p.fee_charged)+' · released '+money(p.fee_released))}
      ${Object.keys(p.source_status||{}).length?note('Provider sources · '+Object.entries(p.source_status).map(([key,count])=>count+' '+key).join(' · ')):''}
      ${p.held?callout('Payment on hold. An independent reviewer must clear the safety concern.'):''}
      ${p.state==='stale'?callout('The destination or authority changed. The applicant must cancel this plan and obtain fresh authorization.'):''}
      ${p.state==='uncertain'?callout('Awaiting confirmation. Funds stay reserved while the payment is checked. Do not send again.'):''}
      ${p.can_sign?form('/transfers/'+p.id+'/sign',hidden('digest',p.digest)+
        check('I checked this agreement, recipient, amount, sources, fee allowance and destination. The second approval '+(simulation?'executes this simulated payout.':'queues this test payout.')),'Authorize payout','primary'):''}
      ${p.can_cancel?form('/transfers/'+p.id+'/cancel',check('Cancel this unsubmitted payment and release its reserved funds.'),'Cancel payment','danger'):''}
    </article>`;
  }
  function paused(m) {
    if (m.restored) return callout('Historical snapshot. Further agreement and payment activity is paused until the original records can be verified.');
    if (m.provider_supported===false) return callout(m.unsupported_reason || 'This test provider lacks the capabilities required by this agreement. Contact an operator before adding funds.');
    if (sponsorMissing(m)) return '';
    if (m.blocked) return callout('Spending paused pending review. Contact an operator.'+(m.shortfall?' Your shortfall · '+money(m.shortfall):''));
    return '';
  }
  const sponsorMissing = m => m.fee_cap>m.sponsor_available;
  const sponsor = m => sponsorMissing(m)?
    callout('Payment blocked. The sponsor must fund the '+money(m.fee_cap)+' allowance. Your money cannot cover this fee.'):
    note('Sponsor fee allowance · '+money(m.fee_cap)+' per payout. Your payout fee · Rp0.');
  function destination(m,choose=false) {
    const dest=m.destination;
    if (!dest?.reviewed) return note('A current, independently reviewed destination is required before payment.');
    const message=m.mode==='simulation'?'Simulated bank destination v'+dest.version:'Test bank destination v'+dest.version+' ending '+dest.suffix;
    return hidden('destination_version',dest.version)+
      (choose&&m.mode==='simulation'?options('Receive support in','destination',{bank:message,wallet:'My personal wallet · uncommitted'},'bank'):note(message));
  }

  function deposits(d,m) {
    const t=d.term, simulation=m.mode==='simulation';
    const ref=()=>hidden('reference',crypto.randomUUID());
    const scope=d.circle_name+' · '+title(t)+' · ending '+fmt(t.ends);
    const deposit=form(termPath(t)+'/deposit',ref()+amount('Deposit amount (Rp)','amount','',1)+
      `<output aria-live="polite" data-deposit="${t.personal_pct}">${t.personal_pct}% personal · ${100-t.personal_pct}% committed</output>`+
      check('I agree to this split for '+scope+'. Both parts belong to me.'),simulation?'Record simulated deposit':'Request test deposit','primary');
    const topup=form(termPath(t)+'/top-up',ref()+amount('Wallet top-up (Rp)','amount','',1)+
      check('Credit this amount after any collection fee to my free balance for '+scope+'. Nothing will be committed.'),simulation?'Record wallet top-up':'Request test top-up');
    const commit=t.arrangement==='personal'?'':'<details><summary>Commit existing wallet funds</summary>'+
      note('Across your agreements · '+money(m.wallet_available)+' free. This action moves only the amount you enter to this agreement.')+
      (m.wallet_available?form(termPath(t)+'/commit',ref()+amount('Commitment amount (Rp)','amount','',1,m.wallet_available)+
        check('Commit this amount to '+scope+'. The agreed rules can spend it. Use this period’s free funds first, then free funds from my other agreements in order of expiry.'),'Commit funds'):note('Top up your personal wallet before committing funds.'))+
      '</details>';
    if (fair(t)&&t.participation.state!=='active') {
      if(t.participation.state==='awaiting consent') return pane('Restart contributions',
        note('Your earlier obligation is resolved. Give consent to resume before making new commitments.')+
        actions(link('Review participation',termLink(t)+'/obligations')));
      return pane('Resolve an overdue deposit',note('This deposit applies to your oldest obligation first. Give separate consent to resume once the record is current.')+
        deposit+actions(link('Request relief or review my record',termLink(t)+'/obligations')));
    }
    return pane('Add funds',note(scope)+note('Only confirmed deposits are available. Reserved money stays part of your balance until payment settles.')+
      loginHint()+deposit+(t.arrangement==='personal'?'':'<details><summary>Top up without committing</summary>'+topup+'</details>')+commit);
  }

  function moneyPage(d,m) {
    const t=d.term, simulation=m.mode==='simulation';
    const canPay = !m.blocked&&!m.restored&&m.payout_supported!==false&&!sponsorMissing(m);
    const breakdown = [['My total in this period',money(m.total)],['Personally available',money(m.available)],['Personal reservations',money(m.reserved)]];
    if (t.arrangement!=='personal') breakdown.push(['Still committed',money(m.committed)],['Free within commitment',money(m.committed_available)],['Committed reservations',money(m.committed_reserved)]);
    breakdown.push(['In flight within reservations',money(m.in_flight)],['Gifts paid',money(m.gifts_paid)],['Withdrawn',money(m.withdrawn)]);
    const complete = '<details><summary>My wallet across agreements</summary>'+
      pairs([['All member-owned funds',money(m.wallet_total)],['Personally available',money(m.wallet_available)]])+
      note('This total includes the current agreement. Up to 20 of your largest commitments are shown below.')+
      ((m.commitments||[]).map(x=>actions(link(x.circle+' · v'+x.version+' · '+money(x.committed),'terms/'+x.term+'/funds'))).join('')||note('No outstanding commitments.'))+
      '</details>';
    const wallet = pane('My balance',pairs(breakdown)+complete+
      note('Only personal funds can be withdrawn or added to a gift. Amounts in flight are included in reservations.')+
      (m.can_settle&&canPay&&m.destination?.reviewed?form(termPath(t)+'/settle',destination(m)+amount('Personal settlement (Rp)','amount','',1,m.available)+hidden('reference',crypto.randomUUID())+
        check('Withdraw this amount from my free funds after two independent approvals.'),'Request settlement','primary'):'')+
      (m.settlement_blocker?callout(m.settlement_blocker):m.available===0?note('No free balance to withdraw.'):''));
    const fund = t.arrangement==='personal'||!member(d)||['limited','inactive','awaiting consent'].includes(t.participation?.state)?'':pane('Circle commitments',pairs([['Total remaining',money(m.shared_total)],['Available for new grants',money(m.shared_available)],['Reserved',money(m.shared_reserved)],['Protected',money(m.shared_protected)]])+
      note('These are the members’ combined commitments to this agreement. Your own commitment is included.'));
    const receipts = pane('My receipts',note('Pending · '+money(m.pending))+
      ((m.receipts||[]).map(r=>`<article class="period-record">Gross ${money(r.amount)} ${tag(r.state)}
      ${r.at?note(fmt(r.at)):''}
      ${r.personal!=null?note('Fee '+money(r.fee)+' · net '+money(r.net)+' · '+money(r.personal)+' personal · '+money(r.shared)+' committed'):''}
      ${r.checkout&&r.checkout.startsWith('https://')?`<a href="${esc(r.checkout)}" rel="noreferrer">Open test checkout</a>`:''}</article>`).join('')||note('No receipts yet.')));
    const history = pane('My allocations',m.history.map(a=>`<article class="period-record">
      <strong>${esc(allocations[a.kind])} · ${money(a.amount)}</strong> ${tag(a.state)}
      ${note(fmt(a.at))}${a.need&&!d.active_member?debate(t.circle_id,'need',a.need):''}</article>`).join('')||note('No allocations yet.'));
    const release = fair(t)?v6.statement(t):pane('Release at the end of this period',
      pairs([['Unused commitment today',money(m.committed)],['Already released',money(m.released)]])+
      note('Unspent funds become personally available at expiry. Pending payments or safety holds can delay release of the exact amounts concerned. Request settlement from your free balance with two steward approvals.')+
      ((m.holds||[]).map(h=>callout(money(h.amount)+' · '+h.reason+' · '+h.reviewer+' · review by '+fmt(h.due))).join('')||note('No unresolved release holds.'))+
      actions(debate(t.circle_id,'term',t.id),link('My private cases','cases')));
    const dest = m.destination;
    const manage = !d.active_member&&(m.can_settle||fair(t)&&m.available>0) ?
      '<details><summary>Set a settlement destination</summary>'+
      form('/circles/'+t.circle_id+'/destinations',
        field('Synthetic BCA account number','account_number','text','required inputmode="numeric" pattern="[0-9]{6,24}"')+
        field('Synthetic account holder','account_holder_name','text','required minlength="2" maxlength="80"')+
        check('Replace my destination. An independent steward must verify it again.'),'Save test destination')+'</details>':
      (state.circleId===t.circle_id?link('Manage test destinations','payments'):'');
    const payouts = pane('Payment safety review',note(fair(t)?'Two eligible approvers must sign the same payment. The recipient and verifier cannot sign. If steward coverage fails, only authorized settlement staff may sign for a verified owner claim.':'Two eligible stewards must approve the same payment. Verification and voting are separate.')+
      sponsor(m)+(simulation?note('Only synthetic destinations are available.'):
        note(dest?'My bank destination v'+dest.version+' ending '+dest.suffix+' · '+(dest.reviewed?'reviewed':'awaiting independent review'):'No test destination on file.')+manage)+
      loginHint()+(m.payments.map(p=>payment(p,simulation)).join('')||note('No payment orders here yet.')));
    return paused(m)+steps([wallet,release,fund,!m.restored&&m.payout_supported!==false&&live(d)&&deposits(d,m),payouts,receipts,history].filter(Boolean))+
      pagination(termLink(t)+'/funds',m.page,m.more);
  }

  function limits(t,info) {
    const remaining = info.cap_until>info.now?' Next ordinary submission from '+fmt(info.cap_until)+'.':'';
    return note((t.cap?'Two ordinary requests per rolling 30 days.'+remaining:'No overall request cap.')+
      ' One open support case per category and expense month. Unchanged repeats wait '+t.cooldown+
      ' days after rejection. Add new evidence on the original request or dispute an error. Self-only withdrawals and disputes are exempt from the cap.');
  }
  function ask(d,m,info) {
    const t=d.term, shared=t.arrangement==='shared'&&!fair(t), hybrid=t.arrangement==='hybrid'||(fair(t)&&t.arrangement==='shared');
    const restricted=['limited','inactive','awaiting consent'].includes(t.participation?.state);
    const minimumHours=(t.large_threshold?336:t.voting_hours)+t.opt_out_hours;
    const deadline = stamp(Math.min(info.now+Math.max(14*24,minimumHours+(t.participation?.schedule.offer_hours??72))*3600,t.ends));
    const previous=info.items.filter(n=>n.mine && n.submitted && !n.private && (['open','finalized','submitted','uncertain','paid'].includes(n.status)||n.cooldown_until>info.now));
    const categories = ['Housing','Health','Livelihood','Education','Essentials','Other'];
    // Retain just the opaque command reference on retry. Never persist form contents.
    const reference=history.state?.requestReference || crypto.randomUUID();
    if (location.hash==='#'+termLink(t)+'/ask') history.replaceState({requestReference:reference},'');
    return paused(m)+(fair(t)?v6.qualification(t,info.aid):'')+pane('Request support',limits(t,info)+
      (previous.length?'<details><summary>Check your recent expenses first</summary>'+previous.map(n=>note(n.category+' · '+n.period+' · '+(n.cooldown_until>info.now?'eligible from '+fmt(n.cooldown_until):statuses[n.status]))).join('')+
        link('View existing requests',termLink(t)+'/support')+'</details>':'')+
      (t.arrangement==='personal'?'':note('After verification allow '+t.voting_hours+' hours to vote'+
        (t.large_threshold?' (14 days from '+money(t.large_threshold)+')':'')+' and '+t.opt_out_hours+' hours to opt out.'+
        (t.urgent?' A verified emergency allows a 48-hour vote and '+t.urgent_opt_out_hours+' hours to opt out.':'')+
        (fair(t)?' You pay no collective share. Allow time for review, gifts, your confirmation and two payment approvals before the deadline.':
        ' Leave at least one more hour for any gifts and two payment approvals before your deadline. You contribute a share of your own request.')))+
      (restricted?callout('Ordinary collective support is unavailable during this restriction. Request independent emergency review or set the grant to zero to ask for separate voluntary help.'): '')+
      sponsor(m)+
      note('You have '+money(m.available)+' personally available. If you fund the entire target yourself, your withdrawal stays private.')+
      loginHint()+form(termPath(t)+'/needs',hidden('reference',reference)+
        '<div class="form-grid">'+options('Need category','category',Object.fromEntries(categories.map(k=>[k,k])))+
        field('Expense month','period','month','required value="'+stamp(info.now).slice(0,7)+'"')+'</div>'+
        reason('Explain the need · safe to share with members','summary')+
        reason('Private evidence or alternative supporting statement','evidence',10,3000)+
        note('Use fictional text only. Authorized reviewers can inspect this evidence. The review checks the required facts and cannot guarantee authenticity.')+
        '<div class="form-grid">'+amount('Target amount (Rp)','target','',1,shared?t.grant_cap:d.limits.request)+
        (!shared?amount('Use from my own balance (Rp)','own',0,0,m.available):'')+
        (hybrid?amount('Shared grant requested (Rp)','grant_amount',0,0,t.grant_cap):'')+'</div>'+
        (shared?check('Use only my free personal balance for a private withdrawal. No collective assessment.','self_only'):'')+
        '<output data-sources aria-live="polite"></output>'+
        check('A partial payment is useful. I can accept less than the target.','partial')+
          '<fieldset data-for="partial" hidden disabled>'+amount('Minimum useful payment (Rp)','minimum','',1)+'</fieldset>'+
        (fair(t)&&hybrid&&!restricted?'<button type="button" class="btn" data-action="period-preview">Check equal shares</button><output aria-live="polite" data-quote></output>':'')+
        field('Funding deadline (UTC)','deadline','datetime-local',`required value="${deadline}" max="${stamp(t.ends)}"`)+
        '<output data-deadline aria-live="polite">'+esc(fmt(Date.parse(deadline+'Z')/1000))+'</output>'+
        check(fair(t)?'Request emergency review. Explain the urgent need in private evidence. An independent reviewer must authorize any early access.':'Request a private urgent exception. Explain the emergency in the evidence. A reviewer must approve the exception.','urgent')+
        options('Submission','draft',{'no':'Submit for review','yes':'Save as private draft'})+
        check('I authorize the stated use of my funds on submission and understand the target and minimum.'),
        'Save request','primary',`data-ask="${hybrid?'hybrid':t.arrangement}" data-grant-max="${t.grant_cap}" data-request-max="${d.limits.request}" data-free="${m.available}"`)+
      actions(link('Review existing requests',termLink(t)+'/support'),debate(t.circle_id,'term',t.id)));
  }

  const decisions = {
    invalid:'Procedural correction recorded. Fresh approval required.',
    none:'No collective grant',pending:'Awaiting checks',voting:'Voting open',provisional:'Approved · opt-out window open',
    approved:'Approved',rejected:'Rejected after quorum',unfunded:'Insufficient funds',
    expired_no_quorum:'Expired without quorum',expired:'Decision expired'
  };
  const statuses = {draft:'Private draft',open:'Open',cancelled:'Cancelled',expired:'Expired',finalized:'Funding finalized',
    submitted:'Payment submitted',uncertain:'Payment uncertain',paid:'Paid',reversed:'Payment reversed',
    denied:'Verification denied',insufficient:'Insufficient funds',failed:'Payment failed',expired_unfunded:'Expired below minimum'};
  function ballot(t,n,now) {
    if (!n.grant_amount) return '';
    const path='/needs/'+n.id;
    const stage = '<h3>Collective decision · '+money(n.grant_amount)+'</h3>'+tag(fair(t)&&n.decision==='rejected'?'Rejected':decisions[n.decision]||n.decision)+
      (fair(t)?v6.ballot(t,n):'');
    if (!n.closes_at) return '<section class="period-record">'+stage+note('Voting and reservations start only after independent verification.')+'</section>';
    const voting = n.decision==='voting' && now<n.closes_at && n.status==='open';
    const closing = n.decision==='provisional' || voting;
    const threshold = Math.ceil(n.electorate*t.quorum_pct/100);
    const timeline = [
      ['Vote closes',n.closes_at],['Opt-out closes',n.opt_out_until],['Fund and authorize by',n.deadline]
    ].map(([caption,at])=>`<li class="${now>=at?'elapsed':''}"><strong>${caption}</strong><br>${esc(fmt(at))}</li>`).join('');
    const details = pairs([['Funding roster',n.funding_count],['My baseline share',money(n.baseline)],
      [n.status==='paid'?'My deduction':'My proposed deduction',money(n.assessed)]]);
    const choose = voting && n.eligible ? form(path+'/vote',options('My private ballot','choice',{'':'Choose a ballot',yes:'Yes',no:'No',abstain:'Abstain'},n.choice||''),'Record ballot')+
      note('You can change your vote until the deadline. A missing ballot stays missing.'):'';
    const use = n.can_opt_out && now<n.opt_out_until ? form(path+'/opt-out',
      check('Exempt only my '+money(n.assessed)+' share. This reserves my one opt-out until payment or closure without payment.'),
      'Opt out of my share'):'';
    return `<section class="period-record">${stage}
      <ol class="period-timeline">${timeline}</ol>
      ${details}
      ${note(n.yes+' yes · '+n.no+' no · '+n.abstain+' abstain · '+n.did_not_vote+(voting?' yet to vote':' did not vote')+' · '+n.electorate+' eligible')}
      ${fair(t)?'':note('Quorum needs '+threshold+' yes or no votes ('+t.quorum_pct+'%). Approval needs '+t.approval_pct+'% yes among those votes and at least one yes. Abstentions count toward neither.')}
      ${n.invalidated?note('Invalid ballots · '+n.invalidated+' · still in the electorate'):''}
      ${n.choice?note('Your ballot · '+n.choice+(n.eligible?'':' · no longer counted')):''}
      ${closing?callout('Voting no or missing the vote still allows your deduction. Payment must wait until the opt-out deadline.'):''}
      ${choose}
      ${n.mine?note('You cannot vote on or opt out of your own request.'):''}
      ${t.allowance?note('My opt-out · '+allowance(t,n.id)):''}
      ${n.opted_out?note('Your share on this request is exempt. No one else’s share increases.'):''}
      ${use}
      ${closing&&!n.mine&&!n.assessed&&!n.opted_out?note('You have no deduction to exempt on this request.'):''}
      ${note('Other members see combined results. In a small circle they may still infer individual choices.')}
    </section>`;
  }

  function evidence(n,active,t) {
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
        options('Evidence assessment','result',n.verification==='verified'?
          {'':'Choose after review',verify:'Replace the disqualified verifier'}:
          {'':'Choose an outcome',verify:n.urgent&&!fair(t)?'Verify and allow urgent exception':'Verify evidence',more:'Request more information',deny:'Deny with reasons',recuse:'Recuse myself'})+
        reason('Review reason · omit sensitive details'),'Record assessment'):''}
    </section>`;
  }

  function pledge(n,m,t) {
    const prior = n.my_state==='reserved'?n.my_pledge:0;
    return (n.my_state?note('My gift · '+money(n.my_pledge)+' · '+n.my_state):'')+
      (prior&&!n.can_pledge&&n.status==='open'?form('/needs/'+n.id+'/pledge',hidden('reference',crypto.randomUUID())+amount('Withdraw pledge (Rp)','amount',0,0,0),'Withdraw pledge'):'')+
      (n.can_pledge&&m.available+prior===0?note('No personal funds available for an optional gift. You can top up without committing.')+link('See my funds',termLink(t)+'/funds'):'')+
      (n.can_pledge&&m.available+prior>0?'<h3>Optional gift</h3>'+form('/needs/'+n.id+'/pledge',
        note('Giving is optional. You can change or withdraw your pledge until the applicant finalizes funding. Enter zero to give nothing. No penalty applies.')+
        amount('My total pledge (Rp)','amount',prior,0,Math.min(m.available+prior,n.remaining+prior))+
        hidden('reference',crypto.randomUUID())+
        `<output aria-live="polite" data-after="${m.available+prior}">Available after this pledge · ${money(m.available)}</output>`+
        check('I authorize this amount from my available balance. It replaces any earlier pledge.') ,'Confirm pledge'):'');
  }

  function request(d,n,m,now) {
    const t=d.term,path='/needs/'+n.id, open=n.status==='open';
    const status = n.status==='insufficient'&&['expired_no_quorum','rejected'].includes(n.decision)?'Closed':statuses[n.status]||n.status;
    const funding=n.total>=n.target?'Fully funded':n.total>=n.minimum?'Minimum reached':n.total?'Partially funded':'Awaiting funds';
    const own=n.mine?actions(n.status==='draft'&&form(path+'/submit',check('Submit this request and reserve '+money(n.chosen)+' from my own funds.'),'Submit draft'),
      n.can_finalize&&!m.blocked&&m.payout_supported!==false&&!sponsorMissing(m)&&(m.destination?.reviewed?
        form(path+'/finalize-payment',hidden('amount',n.total)+destination(m,!(fair(t)&&n.grant))+check('Finalize '+money(n.total)+' now. This ends the donor cancellation window and requests payment review.'),'Finalize funding','primary'):
        destination(m)+link('Check destination',termLink(t)+'/funds')),
      (open||n.status==='draft')&&form(path+'/cancel',check('Cancel this request and release its reservations. Unused commitments remain in the agreement.'),'Cancel request','danger')):'';
    return `<article class="panel panel-pad period-request" data-request="${esc(n.id)}" tabindex="-1">
      <div class="period-actions">${tag(status)} ${n.mine?tag('My request'):''}
      ${n.private?tag('Private withdrawal'):''} ${n.urgent?tag('Urgent review'):''}</div>
      <h2>${esc(n.category)} · ${esc(n.period)}</h2>
      <p class="post-text">${esc(n.summary)}</p>
      ${n.prior?note('This is a new proposal for a previously submitted need.'):''}
      ${n.held?callout('A reviewer has placed a hold. Payment cannot proceed until it is cleared.'):''}
      ${n.cooldown_until>now?callout('Unchanged repeat available from '+fmt(n.cooldown_until)+'. You can dispute this decision with new evidence.'):''}
      ${note('Funding deadline · '+fmt(n.deadline)+' · Minimum '+money(n.minimum))}
      ${n.mine&&n.confirmation_state&&!n.offer?note('Payout confirmation · '+n.confirmation_state):''}
      ${n.mine&&fair(t)&&open&&n.grant&&!m.destination?.reviewed?actions(link('Review my payment destination',termLink(t)+'/funds')):''}
      ${n.mine&&n.status==='finalized'?actions(link('Review or cancel unsubmitted payment',termLink(t)+'/funds')):''}
      ${n.status==='uncertain'?callout('Payment outcome unknown. Reserved funds remain protected.'):''}
      ${pairs([['Target',money(n.target)],[n.status==='paid'?'Paid':'Allocated',money(n.total)],[n.status==='draft'?'Self funding chosen':'Self funding',money(n.status==='draft'?n.chosen:n.own)],['Voluntary gifts',money(n.gifts)],['Shared grant',money(n.grant)]])}
      ${n.mine&&n.verification==='verified'?pairs([['Your collective share',money(n.recipient_share)],['Help from others',money(n.net_help)]]):''}
      ${open&&n.verification==='verified'?note(funding+' · '+money(Math.max(0,n.target-n.total))+' short of target'+(!n.private?' · '+money(n.remaining)+' open to pledges':'')):''}
      ${open&&n.verification==='verified'&&n.total<n.minimum?callout('Payment blocked. Another '+money(n.minimum-n.total)+' is needed to reach the minimum before the funding deadline.'):''}
      ${open?sponsor(m):''}
      ${fair(t)&&n.mine?v6.offer(n,m):''}
      ${ballot(t,n,now)}
      ${evidence(n,live(d),t)}
      ${pledge(n,m,t)}
      ${own}
      ${n.status!=='draft'?actions(debate(t.circle_id,'need',n.id,fair(t)?'Report a concern':'Open a private dispute')):''}
    </article>`;
  }

  function support(d,m,info,page) {
    const t=d.term;
    return paused(m)+pane('Support requests',limits(t,info)+
      note('My personal balance available for gifts · '+money(m.available))+
      actions(live(d)&&link('Request support',termLink(t)+'/ask',true),link('Payments and deposits',termLink(t)+'/funds'),link('Private cases','cases'))+
      loginHint())+
      (fair(t)&&t.arrangement!=='personal'?pane('My current limits',pairs([
        ['Available collective aid',money(info.aid.remaining)],['Pending for me',money(info.aid.pending)],
        ['Used from my budget',money(info.aid.exposure_used)],['Used in '+t.participation.schedule.rolling_days+' days',money(info.aid.rolling_used)],
        ['My remaining capacity',money(info.aid.capacity)]])+
        (!info.aid.coverage?callout('Independent review coverage is unavailable. Collective spending is paused.'):'')+
        (!info.aid.capacity?note('A single empty commitment can block equal shares. You may add funds voluntarily, request a reviewed pause or leave.')+
          actions(link('My obligations',termLink(t)+'/obligations'),link('Exit options',termLink(t))):'')):'')+
      (info.items.length?steps(info.items.map(n=>request(d,{...n,...n.breakdown,chosen:n.own},m,info.now))):pane('No requests to show',note('Requests you can access will appear here.')))+
      pagination(termLink(t)+'/support',page,info.more);
  }

  function scenario() {
    return heading('Compare arrangements','This historical simulator illustrates policy 5. Policy 6 uses different assessments and caps. No funds or rights change.',link('Circle agreements','terms'))+
      pane('Repeatable scenarios',form('/simulate/terms',amount('Scenario seed','seed',42,0,1000000),'Compare scenarios','primary'))+
      '<div id="period-results" aria-live="polite"></div>';
  }
  function report(result) {
    const groups=[...new Set(result.items.map(x=>x.scenario))];
    const item=x=>{
      const description=names[x.arrangement];
      const collective=x.arrangement!=='personal';
      const reach=collective?
        note('One opt-out can cover '+x.protection_pct+'% of the '+x.requests+' requests over '+x.months+' months.')+
        note(x.opt_outs+' used · '+x.pending_opt_outs+' pending · '+x.rejected+' rejected · '+x.no_quorum+' without quorum'):
        note('Voluntary gifts only · '+x.requests+' requests over '+x.months+' months.');
      const hours=h=>h==null?'Unavailable':h+' h';
      const events=x.events.map(e=>`<li><strong>${esc(e.expense)}</strong> · ${label(e.outcome)}
        <br>${money(e.paid)} paid of ${money(e.requested)}</li>`).join('');
      return `<article class="period-record">
        <h3>${esc(description)}</h3>
        <progress aria-label="${esc(description)} · share of requested funds paid" value="${x.paid}" max="${x.requested}"></progress>
        <p>${money(x.paid)} paid of ${money(x.requested)} · <strong>${Math.round(x.paid*100/Math.max(1,x.requested))}%</strong></p>
        ${reach}
        <details><summary>Funding and review workload</summary>
          ${pairs([['Unmet',money(x.unmet)],['Shortfall',money(x.shortfall)],['Fees',money(x.fees)],
            ['Unused',money(x.unused)],['Uncertain amount',money(x.reserved)],['Review time',x.review_minutes+' min'],
            ['Participation',collective?x.participation_pct+'%':'No ballot'],['Median decision',hours(x.decision_hours)],
            ['Median payment eligibility',hours(x.median_hours)],['Manual interventions',x.manual_interventions],
            ['Voluntary gifts',money(x.gifts)],['Collective grants',money(x.shared)],['Released',money(x.releases)]])}
          <details><summary>Ten synthetic member balances</summary>
            ${x.distribution.map((paid,i)=>note('Member '+(i+1)+' · aid '+money(paid)+' · deducted '+money(x.deductions[i])+' · held '+money(x.held_by_owner[i])+' · remaining '+money(x.remaining_claims[i]))).join('')}
          </details>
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
    if (id==='new'&&state.circle) return draft(await api('/circles/'+state.circleId+'/terms'));
    const d = await api('/terms/'+encodeURIComponent(id)), t=d.term;
    if (!archived(t)&&!d.limits.model&&endStates.includes(t.state)&&page==='renew'&&state.circleId===t.circle_id) return draft(d,t);
    const base=termLink(t);
    const tabs = [['','Agreement']];
    if (!archived(t)&&(t.state==='active'||t.state==='ended')) {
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
    const budget=f.querySelector('[data-request-pct]');
    if(budget) budget.textContent=v6.budgetText(Number(nodes.exposure.value),budget.dataset.requestPct,budget.dataset.rollingPct,budget.dataset.days);
    if (f.hasAttribute('data-draft')) {
      const modern=nodes.policy_version.value==='6';
      toggle('fair',modern);
      toggle('legacy',!modern);
      toggle('caps',modern);
      const arrangement=nodes.arrangement.value;
      toggle('hybrid',arrangement==='hybrid');
      toggle('shared',arrangement!=='personal');
      toggle('urgent',nodes.urgent.checked);
      const pct=nodes.personal_pct.valueAsNumber;
      f.querySelector('[data-split]').textContent=pct>0&&pct<100?pct+'% personal · '+(100-pct)+'% committed':'Choose 1–99% for your personal share.';
    }
    if (f.hasAttribute('data-ask')) {
      const quote=f.querySelector('[data-quote]');
      if(quote) quote.textContent='';
      const self = nodes.self_only?.checked;
      if (self) nodes.partial.checked=false;
      nodes.partial.disabled=Boolean(self);
      if (f.dataset.ask==='shared') nodes.target.max=Math.min(Number(f.dataset.requestMax), Number(self?f.dataset.free:f.dataset.grantMax));
      toggle('partial',nodes.partial?.checked);
      f.querySelector('[data-deadline]').textContent=nodes.deadline.value?fmt(Date.parse(nodes.deadline.value+'Z')/1000):'';
      const target=Number(nodes.target.value);
      const own=self?target:Number(nodes.own?.value||0);
      const grant=f.dataset.ask==='shared'?target-own:Number(nodes.grant_amount?.value||0);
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
      deposit.textContent=money(own)+' personal · '+money(n-own)+' committed'+(state.meta.money_mode==='simulation'?'':' before any verified collection fees. The split applies to net funds.');
    }
  }
  document.addEventListener('input',event=>recalculate(event.target));
  document.addEventListener('change',event=>recalculate(event.target));

  async function submit(f,data) {
    const url=f.dataset.path;
    const request=f.closest('[data-request]')?.dataset.request;
    for (const node of f.querySelectorAll('input[name]:enabled')) {
      const k=node.name;
      if (node.type==='number'||['version','amount','destination_version'].includes(k)) data[k]=Number(data[k]);
      if (node.type==='checkbox') data[k]=node.checked;
      if (node.type==='datetime-local') data[k]=node.value?Date.parse(node.value+'Z')/1000:0;
    }
    if (f.hasAttribute('data-ask')) {
      if (!data.partial) data.minimum=data.target;
      delete data.partial;
      data.own??=data.self_only?data.target:0;
      data.grant_amount??=f.dataset.ask==='shared'?data.target-data.own:0;
      delete data.self_only;
      data.draft=data.draft==='yes';
    }
    if (f.hasAttribute('data-draft')) {
      data.policy_version=Number(data.policy_version);
      if(data.policy_version===6) {
        data.schedule={};
        const custom=[...timelineFields,...fundingFields].map(([key])=>key);
        for(const k of ['notice_days','expedited_hours','first','second','full',...custom]) {
          if(k in data) data.schedule[k]=data[k];
          delete data[k];
        }
      }
    }
    if (url.endsWith('/review-exit')) data.approve = data.approve==='yes';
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
    else {
      await refresh();
      // Keep the changed request in reach on small screens after a ballot, gift or response.
      if (request) document.querySelector('[data-request="'+CSS.escape(request)+'"]')?.focus();
    }
    toast('Recorded. Review the updated status.');
  }
  async function click(action,button) {
    if (action==='period-preview') {
      await v6.preview(button);
      return true;
    }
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
