// Policy 6 views. Amounts, status, action eligibility and time boundaries come from the service.
export function fairTerms({api, money, esc, fmt, pairs, note, callout, link, actions, form, amount,
  hidden, reason, check, options, debate, pane, termPath, termLink, tag}) {
  const detail = (title, body) => '<details><summary>'+esc(title)+'</summary>'+body+'</details>';
  const collective = t => t.arrangement!=='personal';
  const intro = (schedule={}) => pane('Equal shares and one vote per eligible member',
    note('The requester pays no collective share. At least three in four eligible voters must vote yes. Conflicts exclude decision makers. Abstaining, voting no or staying silent never cancels your deduction. One opt-out per contract removes only your tentative share.')+
    note('A verifier checks evidence. Two other eligible stewards sign. An outside reviewer checks emergencies, large or repeated requests and reported conflicts. Without independent coverage, collective payments pause. A majority can still collude. Limits bound how much the circle can give.')+
    detail('What can the circle afford?',note('Suppose four people have Rp100,000, Rp50,000, Rp50,000 and Rp50,000. With any one of them requesting Rp250,000, three shares of Rp50,000 give at most Rp150,000. The gap is Rp100,000. With those four funding a fifth person, at most Rp200,000 is available and Rp50,000 remains unfunded.')+
      note('These examples assume sufficient approvals, budgets and allowance. One empty commitment can block the whole grant. Three funders splitting Rp100,000 can give Rp33,333 each, leaving Rp1. A separate gift can fill a gap. Nobody must pay extra.'))+
    detail('What if someone leaves after approval?',note('Under the example schedule with four funders on Rp500,000 budgets and a Rp400,000 recipient ceiling, a Rp400,000 request after three qualifying months can receive at most Rp100,000. The gap is Rp300,000. Each funder risks Rp25,000. If the recipient has deposited Rp300,000 and never spent it, that money still belongs to them.')+
      note('Approval alone moves no money. Unconfirmed offers expire within '+(schedule.offer_hours??72)+' hours. A recipient exit stops an unsent grant. A transfer already in progress must be reconciled. A completed grant stays a grant even if the recipient leaves immediately. Future deposits are never guaranteed. Report evidence of deception privately. Departure alone proves nothing.')));
  function budgetText(value,request,rolling,days) {
    return 'Up to '+money(Math.floor(value*request/100))+' per request · '+money(Math.floor(value*rolling/100))+' in '+days+' days · '+money(value)+' for the term';
  }
  function budget(t, increase=false) {
    const p=t.participation;
    const floor=increase?p.exposure+1:1;
    const initial=increase?'':500000;
    return amount(increase?'New exposure budget (Rp)':'My exposure budget for this term (Rp)','exposure',initial,floor)+
      '<output aria-live="polite" data-request-pct="'+p.request_pct+'" data-rolling-pct="'+p.rolling_pct+'" data-days="'+p.schedule.rolling_days+'">'+
      (initial?budgetText(initial,p.request_pct,p.rolling_pct,p.schedule.rolling_days):'Enter your proposed budget to see the limits.')+'</output>'+
      note('A maximum, never a deposit. Only confirmed commitments can be used. Open reservations count at any age, plus settled deductions in the last '+p.schedule.rolling_days+' days. Tighter pilot limits apply. Top-ups never raise the budget.');
  }
  function qualification(t,aid) {
    const p=t.participation;
    if (!collective(t)) return '';
    const current = t.my_acceptance && !['draft','proposed','ready'].includes(t.state);
    const labels=current?[[t.monthly?'Qualifying months':'Full months of tenure',p.months],
      ['Ordinary limit now',money(p.limit)], ...(aid?[
        ['Aid already received',money(aid.settled)],['Pending aid',money(aid.pending)],
        ['Remaining allowance',money(aid.remaining??Math.max(0,p.limit-aid.settled-aid.pending))]]:[])] : [];
    const limit = p.ceiling;
    const {first,second,full}=p.schedule;
    return pane(current?'My collective allowance':'When support becomes available',
      pairs([...labels,['First possible qualification',p.earliest?fmt(p.earliest):'Beyond this term'],
        ['Highest achievable ordinary limit',money(p.achievable)],['Term ceiling',money(limit)],
        ...(p.next_date?[['Next possible tier',fmt(p.next_date)]]:[])])+
      (!p.achievable&&!['closed','leaving'].includes(p.state)?callout('Ordinary support is out of reach this term. You can request emergency review or ask for voluntary gifts.'): '')+
      (aid?.coverage===false?callout(['draft','proposed','ready'].includes(t.state)?
        'Activation requires an available outside reviewer and a separate appeal reviewer. Ask the local operator to check staffing.':
        'Independent coverage is unavailable. Collective payments are paused. Exit and personal settlement remain available.'): '')+
      (['closed','leaving'].includes(p.state)?note('These figures show your record. New aid is unavailable after departure.'):
        note('Emergency review is available from day one. An independent exception may unlock up to the first tier early. Earlier aid and pending grants still count. A limit never guarantees payment.'))+
      detail('How the allowance works',pairs([['Months 0–'+(first-1),money(0)],['Months '+first+'–'+(second-1),money(Math.floor(limit/4))],
        ['Months '+second+'–'+(full-1),money(Math.floor(limit/2))],['Month '+full+' onward',money(limit)]])+
        note(t.monthly?'Each completed full UTC month counts once when its positive, adjusted obligation is met. A full waiver skips that month. An advance or extra payment cannot shorten the wait. Recognition credits are separate.':'Only completed full UTC months of active participation count. There are no scheduled dues.')+
        (p.qualifying_months?.length?note('Counted months · '+p.qualifying_months.join(', ')):'')+
        note('We subtract both settled and reserved collective aid. Verified returns to owners restore the corresponding amount. Gifts and personal funds do not use the allowance.'))+
      actions(current&&link('Review obligations',termLink(t)+'/obligations'),debate(t.circle_id,'term',t.id,'Correct my record')));
  }
  function participation(t) {
    const p=t.participation;
    const can=a=>p.actions?.includes(a);
    const command=(action,fields,title)=>form(termPath(t)+'/'+action,hidden('version',t.version)+fields,title);
    const state=p.state.replaceAll('_',' ');
    return tag(state)+
      (t.my_acceptance&&collective(t)?pairs([['Funding',p.paused?'Paused':state==='active'?'Active':state],
        ['My budget',money(p.exposure)],['Per request',money(p.request_limit)],['Rolling '+p.schedule.rolling_days+' days',money(p.rolling_limit)]]):'')+
      (can('exposure')?detail('Raise my exposure budget',command('exposure',budget(t,true)+check('I accept these new limits for future requests. Past use still counts.'),'Accept new budget')):'')+
      (['limited','inactive'].includes(state)?callout('New assessments, ordinary collective requests and new ballots are paused. Review overdue deposits or request emergency help.'):'')+
      (p.pause_review_at?note('Funding pause review · '+fmt(p.pause_review_at)):'')+
      (can('resume')?command('resume','<label class="check-label"><input type="checkbox" name="consent" required>I consent to restart contributions and future assessments. My history stays intact.</label>','Resume participation'):'')+
      (p.cutoff?note('Cutoff · '+fmt(p.cutoff)):'')+
      (p.deadline?note('Closure deadline · '+fmt(p.deadline)):'')+
      (t.my_acceptance&&p.statement?actions(link('View settlement',termLink(t)+'/funds'),
        can('pause')&&link('Request a pause',termLink(t)+'/obligations')):'');
  }
  function episode(t) {
    const p=t.participation,s=p.schedule;
    const timeline=t.monthly?detail('If a deposit is missed',note('Each full month closes at 00:00 UTC on the first day of the following month. The oldest unresolved due date starts the clock. We send reminders on days '+s.reminder_day+' and '+s.followup_day+'. Day '+s.restrict_day+' restricts new assessments, new votes, ordinary aid and future dues. Day '+s.inactive_day+' starts a closure notice. Day '+s.closure_day+' closes participation and releases unused money.')+
      note('No login is required to stay current. A missed due date after a grant can lead to independent review. You have at least '+s.response_days+' days to respond after delivery of the notice. A grant, a bounced message or silence alone cannot establish an incident. Correct a provider error, report lost access or request hardship relief privately.')):'';
    return pane('Participation and recovery',participation(t)+timeline+
      (p.episodes||[]).map(e=>'<article class="period-record"><strong>'+esc(e.period)+' · '+money(e.shortfall)+'</strong> '+
        tag(e.resolved?'Resolved':e.incident?'Reviewed incident':'Unresolved')+
        note('Due '+fmt(e.due_at)+(e.resolved?' · resolved '+fmt(e.resolved):' · day '+e.stage))+
        (e.notices?.length?detail('Private notice history',e.notices.map(m=>note('Day '+m.day+' · '+m.state+
          ' · '+m.attempts+' attempts'+(m.delivered?' · '+fmt(m.delivered):''))).join('')):'')+
        (e.case_id?actions(link('Review or appeal', 'case/'+e.case_id)):'')+'</article>').join('')+
      actions(debate(t.circle_id,'term',t.id,'Correct my record'),link('Cases and appeals','cases'),t.actions.includes('exit')&&link('Leave circle',termLink(t))))+
      (p.actions?.includes('pause')?pane('I need a pause or cannot continue',
        note('A funding pause stops new compulsory assessments. Your ballot and monthly deposits are separate. Ask for a monthly adjustment as well if you need one. An independent reviewer checks your request privately. If approved, the pause comes up for review within '+s.pause_review_days+' days.')+
        form(termPath(t)+'/pause',hidden('version',t.version)+reason('Private reason for a funding pause','reason',5),'Request a funding pause')):'');
  }
  function departure(t) {
    if (!t.actions.includes('exit')) return '';
    const schedule=t.participation.schedule;
    return pane('Leave this circle',
      note('No vote, repayment or penalty. Submission immediately stops new exposure, future dues and inclusion in new votes. Earlier obligations remain on record. Social membership closes and unused commitments release within '+schedule.notice_days+' days. Only identified payments can remain held. A final departure bars financial re-entry this term.')+
      note('A recipient exit cancels unpaid, safely unsent support. Leaving as a funder releases tentative shares only. Submitted transfers await proof. Completed grants stay settled.')+
      actions(link('Preview my settlement',termLink(t)+'/funds'))+
      form(termPath(t)+'/exit',hidden('version',t.version)+
        options('Exit route','basis',{ordinary:'Ordinary · '+schedule.notice_days+' days’ notice',hardship:'Expedited · hardship',emergency:'Expedited · emergency',harassment:'Expedited · harassment',safety:'Expedited · safety concern',breach:'Expedited · material breach'})+
        note('Expedited exits go to independent review with a '+schedule.expedited_hours+'-hour target. A late reviewer cannot extend the ordinary deadline.')+
        check('Stop new obligations now and close my membership. I understand the settlement rules.'),'Leave circle','danger'));
  }
  function statement(t) {
    const p=t.participation,s=p.statement;
    if(!s) return '';
    return pane(p.cutoff||p.state==='closed'?'My settlement':'Exit preview',
      pairs([['Policy',String(t.policy_version)],['Cutoff',p.cutoff?fmt(p.cutoff):'On submission'],
        ['Notice deadline',p.deadline?fmt(p.deadline):'Up to '+p.schedule.notice_days+' days'],['Gross deposits',money(s.gross)],
        ['Financed for others',money(s.financed)],['Collective aid received',money(s.received)],
        ['Owner balance',money(s.owner_balance)],['Free now',money(s.available)],
        ['Releasable',money(s.releasable)],['Release date',s.release_at?fmt(s.release_at):'See current status'],['Fees',money(s.fees)]])+
      (s.retained?.length?'<h3>Retained amounts</h3>'+s.retained.map(x=>
        '<article class="period-record"><strong>'+money(x.amount)+' · '+esc(x.kind)+'</strong>'+
        note('Owner · you. '+x.reason)+(x.transfer?note('Order · '+x.transfer):x.need?note('Request · '+x.need):'')+
        note(x.deadline?'Review by '+fmt(x.deadline):'Awaiting a conclusive provider outcome.')+'</article>').join(''):note('No unresolved amounts retained.'))+
      note('Your free balance is available in your wallet. External settlement requires a verified destination and two authorized approvals. If these are missing, the balance remains yours. Recover access through Account security.')+
      actions(link('Account security','security'),debate(t.circle_id,'term',t.id,'Challenge statement'),link('Cases and appeals','cases')));
  }
  function ballot(t,n) {
    return (n.blocker?callout(n.blocker):'')+
      (n.closes_at?pairs([['Common share',money(n.common_share)],[n.status==='paid'?'Paid collectively':'Still funded collectively',money(n.grant)],['Gap',money(n.shortfall)]])+
        note(n.required_yes+' of '+n.electorate+' yes votes required. Abstention, absence or an invalidated ballot cannot lower this threshold.')+
        (n.binding?detail('Why this share?',note(n.binding)+note('We use the lowest affordable equal share after request, member, pool and recipient limits. The requester is exempt. If one tentative share is released, the remaining shares stay fixed.')):''):'')+
      (n.mine?note('You are exempt from funding your own request. This uses none of your opt-out allowance.'):
        ['open','finalized'].includes(n.status)?detail('Declare a conflict',note('Step away from verifying, voting and authorizing payment for this request. Funding remains separate.')+
          form('/needs/'+n.id+'/conflict',reason('Private conflict reason'),'Declare my conflict')):'');
  }
  function offer(n,m) {
    const o=n.offer;
    if(!o) return '';
    const path='/needs/'+n.id;
    const accept=n.status==='open'&&!o.confirmed;
    return '<section class="period-offer"><h3>'+(o.confirmed?'Payout confirmed':accept?'Waiting for your confirmation':'Offer closed')+'</h3>'+
      pairs([['Offer',money(o.amount)],['Remaining gap',money(n.shortfall)],['Minimum',money(n.minimum)],
        ['Bank destination','v'+o.destination_version+(o.suffix?' · •••• '+o.suffix:m.mode==='simulation'?' · simulated':'')],
        ['Confirmation deadline',fmt(o.deadline)]])+
      (accept?note('The circle approved your request. Confirm before this deadline or the offer expires and we release the reservations. A changed plan needs fresh consent. No reminder extends the deadline.')+
        (n.blocker?callout('Confirmation is paused. Check the review status below.') : form(path+'/confirm',hidden('digest',o.digest)+check('The need remains. I accept this exact payout, its funding sources and destination.'),'Confirm payout','primary'))+
        form(path+'/decline',hidden('digest',o.digest)+check('Decline this offer and release the reserved funds.'),'Decline offer','danger'):
        o.confirmed&&n.status==='open'?note('Finalize this plan below. Two independent approvers must still authorize payment by '+fmt(n.deadline)+'.'):'')+'</section>';
  }
  async function preview(button) {
    const f=button.form,out=f.querySelector('[data-quote]');
    const data=Object.fromEntries(new FormData(f));
    const body={target:Number(data.target),minimum:Number(data.partial?data.minimum:data.target),
      grant_amount:Number(data.grant_amount||0),own:Number(data.own||0)};
    out.textContent='Checking current capacity…';
    try {
      const q=await api(f.dataset.path.replace(/\/needs$/,'/preview'),body);
      if (!button.isConnected||out.textContent==='') return;
      out.textContent='Ordinary preview · '+q.funding_count+' funders × '+money(q.common_share)+' = '+money(q.collective)+
        ' collective · '+money(q.gap)+' gap · '+q.required_yes+' yes required. '+q.binding+
        '. An estimate only. We freeze the plan at verification.'+(q.gap>body.target-body.minimum?' More funding is required to reach your minimum.':'');
    } catch (error) {out.textContent=error.message;}
  }
  return {intro,budget,budgetText,qualification,participation,episode,departure,statement,ballot,offer,preview};
}
