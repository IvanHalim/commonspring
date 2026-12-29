// Account and governance workflows use the same session, escaping and shell as the circle.
export function workspace({state, api, esc, money, time, heading, showModal, modal, refresh, toast}) {
  const pane = (title, body) => '<section class="panel panel-pad"><h2>'+esc(title)+'</h2>'+body+'</section>';
  const note = text => '<p class="field-help">'+esc(text)+'</p>';
  const link = (text, route) => '<a class="btn small-btn" href="#'+esc(route)+'">'+esc(text)+'</a>';
  const field = (label,name,type='text',attrs='required') => '<label class="field">'+esc(label)+'<input name="'+name+'" type="'+type+'" '+attrs+'></label>';
  const opt = (label,name,options) => '<label class="field">'+esc(label)+'<select name="'+name+'">'+options.map(([v,t])=>'<option value="'+esc(v)+'">'+esc(t)+'</option>').join('')+'</select></label>';
  const copy = name => '<input type="hidden" name="digest" value="'+esc(name)+'">';
  const form = (path,fields,submit) => '<form class="v3-form" data-form="workspace" data-api="'+esc(path)+'"><div class="field-error" role="alert"></div>'+fields+'<button class="btn" type="submit">'+esc(submit)+'</button></form>';
  const pw = () => field('Current password','password','password','required autocomplete="current-password" maxlength="128"');
  const otp = () => field('Authenticator code','code','text','required inputmode="numeric" autocomplete="one-time-code" maxlength="6"');
  const path = () => '/circles/'+encodeURIComponent(state.circleId);
  const zone = () => ({simulation:'Offline simulation',fixture:'Disconnected provider fixture','xendit-test':'Xendit test mode'}[state.meta.money_mode]);
  const pages = (route,page) => '<div class="tool-actions">'+(page>1?link('Previous',route+'/'+(page-1)):'')+link('Next',route+'/'+(page+1))+'</div>';

  function identityReview() {
    return pane('Independent identity check',
      note('Two assigned custodians must independently verify the person requesting recovery. Use only fictional checks and opaque references in this test. Never enter an identity document.')+
      form('/operations/identity-review',field('Member account ID','target','text','required maxlength="80"')+
        field('Independent evidence reference','reference','text','required minlength="12" maxlength="80" pattern="[a-zA-Z0-9_\\-]{12,80}"')+
        field('Review ID for second check only','review','text','maxlength="32" pattern="[a-f0-9]{32}"')+
        '<label class="check-label"><input type="checkbox" name="identity_check" required>I checked this identity independently. The second check revokes sessions and prior approvals.</label>',
        'Record independent check'));
  }

  async function account(page) {
    const [s,p]=await Promise.all([api('/security'),api('/participation?page='+page)]);
    const verification=s.enrolled?form('/security/step',pw()+otp(),'Verify for five minutes')+
      '<details><summary>Replace authenticator</summary>'+note('Verify your existing factor. Sign in again and enroll the replacement. Pending approvals expire.')+form('/security/replace',pw()+otp(),'Remove old factor')+'</details>':
      note('Use a TOTP authenticator for privileged actions. Save your one-use recovery codes separately.')+form('/security/enroll',pw(),'Set up authenticator');
    return heading('Account security',zone())+'<div class="v3-grid">'+pane('Authenticator',verification+'<details><summary>Change password</summary>'+form('/security/password',pw()+field('New password','new_password','password','minlength="12" maxlength="128" autocomplete="new-password" required')+(s.enrolled?otp():''),'Change password and sign out')+'</details>')+
      pane('Active sessions',s.sessions.map(x=>'<p>'+esc(x.current?'This session':'Other session')+' · expires '+time(x.expires_at)+'</p>'+form('/security/sessions/'+x.id+'/revoke',pw(),'Sign out this session')).join(''))+
      pane('My contribution months','<p><strong>'+p.count+'</strong> credited UTC months</p>'+note('A positive confirmed contribution earns one recognition credit per UTC month across all circles. An underpaid month can earn a credit without qualifying for collective aid. Check your agreement for actual dues and any private review.')+
      p.periods.map(esc).join(' · ')+p.sources.map(x=>'<p>'+esc(x.period)+' · '+esc(x.origin)+' · '+money(x.remaining)+' remaining of '+money(x.original)+'</p>').join('')+
      p.changes.map(x=>note(x.period+' · '+x.explanation)).join('')+pages('security',page)+link('Ask for a private review','cases'))+
      (s.custodian?identityReview():'')+
      (s.operator?pane('Operator access',link('Open reconciliation','operations')):'')+'</div>';
  }

  async function governance(page) {
    const g=await api(path()+'/governance?page='+page),c=state.circle;
    const members=[['','Select if needed'],...c.members.map(m=>[m.id,m.name+' · '+m.role])];
    const rules=g.policy, due=g.obligation;
    const labels={voting:'Voting',approved:'Awaiting payout',paid:'Paid',unfunded:'Approved but unfunded',rejected:'Rejected',expired:'Expired / no quorum',withdrawn:'Withdrawn',reversed:'Returned'};
    const history=Object.entries(labels).map(([k,l])=>{const x=g.history.find(h=>h.status===k);return '<li>'+esc(l)+' · '+(x?.count||0)+(x?.mean_decision_seconds!=null?' · mean decision '+Math.round(x.mean_decision_seconds/60)+' min':'')+(x?.oldest_pending_seconds!=null?' · oldest pending '+Math.round(x.oldest_pending_seconds/3600)+' h':'')+'</li>';}).join('');
    const proposer=form(path()+'/proposals',opt('Proposal','kind',[['appoint','Appoint steward'],['remove','Remove steward'],['replace','Replace steward'],['amend','Amend future rules']])+opt('Affected member','target',members)+opt('Successor for replacement','replacement',members)+field('New request cap, if amending','request_cap','number','min="1"')+field('Future agreed monthly amount, if amending','monthly','number','min="0"')+field('Reason','reason','text','required minlength="10" maxlength="500"'),'Publish proposal');
    return heading('Circle governance',c.name)+'<div class="v3-grid">'+pane('Circle history','<p>'+g.denominator+' requests opened from '+time(g.from_utc)+' to '+time(g.to_utc)+'. '+g.approved_total+' passed their vote.</p><ul>'+history+'</ul>')+
      pane('Prospective rules',note('These rules cover the founding shared fund. Review period contributions and adjustments under Agreements.')+'<p>Version '+rules.version+' · Request cap '+money(rules.request_cap)+' · Optional agreement '+money(rules.monthly)+' per month</p>'+note('The charter guide creates no debt. Accepting a monthly arrangement applies from the next UTC month.')+
      (rules.version&&(!g.accepted||!g.monthly_accepted)?form(path()+'/policy','<input type="hidden" name="version" value="'+rules.version+'"><label class="check-label"><input type="checkbox" name="accept" required> I accept these prospective request rules</label><label class="check-label"><input type="checkbox" name="accept_monthly"> I separately opt in to the stated monthly amount from next UTC month</label>','Accept version '+rules.version):'')+
      '<p>'+esc(due.period)+' · Original '+money(due.original)+' · Adjusted '+money(due.adjusted)+' · Confirmed '+money(due.paid)+' · Outstanding '+money(due.outstanding)+'</p>'+
      '<details><summary>Request a private reduction or pause</summary>'+form(path()+'/hardship',opt('UTC month','period',[due.period,g.next_obligation.period].map(x=>[x,x]))+field('Adjusted amount (zero for a pause)','amount','number','min="0" required')+field('Private reason','reason','text','required minlength="5"'),'Request adjustment')+'</details>'+
      g.hardship.map(x=>'<p>'+esc(x.period)+' · '+money(x.original)+' → '+money(x.adjusted)+' · '+esc(x.reason)+'</p>'+(c.role==='steward'&&x.member!==state.user.id?form(path()+'/hardship/'+x.id+'/review','','Approve adjustment'):'')).join(''))+
      pane('Propose a change',note('24 hours of notice, then three days to vote. Two thirds of the frozen non-conflicted roster and at least two yes votes must agree.')+proposer)+
      pane('Member ballots',(g.proposals.length?'':note('No proposals on this page.'))+g.proposals.map(p=>'<article class="v3-record"><h3>'+esc(p.kind)+' · '+esc(p.state)+'</h3><p>'+esc(p.reason)+'</p>'+
      (p.target?note('Affected member · '+(c.members.find(m=>m.id===p.target)?.name||'Former member')+(p.replacement?' · successor '+(c.members.find(m=>m.id===p.replacement)?.name||'Former member'):'')):'')+
      (p.kind==='amend'?note('Request cap '+money(JSON.parse(p.before_rules).request_cap)+' → '+money(JSON.parse(p.after_rules).request_cap)+' · Monthly '+money(JSON.parse(p.before_rules).monthly)+' → '+money(JSON.parse(p.after_rules).monthly)):'')+
      note(time(p.opens)+' to '+time(p.closes)+' · '+p.cast+'/'+p.eligible+' ballots · '+p.yes+' yes')+(p.state==='open'?form(path()+'/proposals/'+p.id+'/vote',opt('My ballot','choice',[['yes','Yes'],['no','No'],['abstain','Abstain']]),'Record ballot')+form(path()+'/proposals/'+p.id+'/finalize','','Finalize after close'):'')+ '<button type="button" class="btn" data-action="v2-file" data-circle="'+esc(c.id)+'" data-kind="proposal" data-record="'+esc(p.id)+'">Appeal procedure privately</button></article>').join('')+pages('governance' ,page)+link('Appeal a procedure','cases'))+'</div>';
  }

  async function payments(page) {
    const p=await api(path()+'/payments?page='+page),c=state.circle;
    if (p.mode==='simulation') return heading('Fund activity',zone())+pane('Simulated money',link('Open simulated ledger','ledger'));
    return heading('Test payments',zone())+'<div class="v3-grid">'+pane('Payment status',note('For period deposits and payment approvals, open Agreements. This list covers founding shared fund payments.')+link('Circle agreements','terms')+note(p.outgoing?'Outgoing controls are current.':'Outgoing payments are paused or awaiting reconciliation. Incoming payments continue.')+
      note('Awaiting settlement '+money(c.funds.pending)+' · posted fees '+money(c.funds.fees)+' · unbilled fee allowance '+money(c.funds.unbilled_fee_hold||0))+(p.items.length?'':note('No test payments on this page.'))+p.items.map(i=>'<article class="v3-record"><strong>'+esc(i.kind)+' · '+money(i.amount)+'</strong><p>'+esc(i.state)+' · '+time(i.created)+'</p>'+
      (i.state==='uncertain'?note('The provider may have accepted this payment. Keep the original reference and check again.'):'')+
      (i.checkout&&i.kind==='collection'?'<a class="btn" rel="noreferrer" href="'+esc(i.checkout)+'">Open test checkout</a>':'')+
      (i.kind==='payout'?note('IDR · fee allowance '+money(i.fee_cap)+' · '+i.signatures+' approvals')+
      (i.destination_version?note('Destination v'+i.destination_version+' ending '+i.suffix+' · policy v'+i.policy):''):'')+
      (i.kind==='payout'&&c.role==='steward'&&i.state==='draft'?form('/payments/'+i.id+'/sign',copy(i.digest),'Approve exact payout'):'')+'</article>').join('')+pages('payments',page))+
      pane('Test destination',form(path()+'/destinations',field('Synthetic BCA account number','account_number','text','required inputmode="numeric" pattern="[0-9]{6,24}"')+field('Synthetic account holder','account_holder_name'),'Save new destination version')+
      p.destinations.map(d=>'<article><p>Version '+d.version+' · ending '+esc(d.suffix)+' · '+(d.reviewer?'Reviewed':'Awaiting review')+'</p>'+form(path()+'/destinations/'+d.id+'/details','','Inspect protected details')+
      (!d.reviewer&&c.role==='steward'&&d.owner!==state.user.id?form(path()+'/destinations/'+d.id+'/review','','Confirm reviewed destination'):'')+'</article>').join(''))+
      pane('Daily fee allocations',p.fees.map(x=>note(x.report+' · '+x.intent+' · '+money(x.amount))+form(path()+'/billing/'+x.external_id,copy(x.binding),'Approve allocation from report')).join('')||note('No proposed allocations.'))+
      pane('Linked corrections',p.corrections.map(x=>note(x.statement+' · gross '+money(x.gross)+' · fee '+money(x.fee)+' · '+x.intent+' · policy v'+x.policy+(x.destination?' · destination v'+x.destination:'')+(x.request?' · request '+x.request:''))+form('/payments/corrections/'+x.id,copy(x.digest),'Sign verified correction')).join('')||note('No settled corrections await review.'))+'</div>';
  }

  function healthPanels(h) {
    const metrics = [
      ['Worker',h.worker_at?time(h.worker_at)+(h.worker_stale?' · stale':' · current'):'No heartbeat'],
      ['Overdue votes',h.overdue_votes],['Overdue funding',h.overdue_funding],['Overdue reviews',h.overdue_reviews],
      ['Uncertain transfers',h.uncertain],['Open differences',h.differences],
      ['Sponsor available',money(h.sponsor_available)],['Sponsor reserved',money(h.sponsor_reserved)],
      ['Last backup',h.backup_at?time(h.backup_at):'No evidence'],
      ['Backup health',h.backup_ok?'Current':'Review required'],['Unresolved releases',h.unresolved_releases],
      ['Recovery mode',h.recovery_mode],['Roles configured',h.appointments_ready?'Yes':'Incomplete']
    ];
    const approvals = h.recovery_mode==='reconstructed'?
      form('/operations/recover',note('Two independent operators must verify the reconstructed history before resuming.')+
        field('Reconstruction evidence reference','note','text','minlength="10" maxlength="300" required'),'Review rebuilt history'):'';
    return pane('Pilot operations','<dl class="period-summary">'+metrics.map(([name,value])=>
      '<div><dt>'+esc(name)+'</dt><dd>'+esc(value)+'</dd></div>').join('')+'</dl>')+
      pane('Emergency controls',note(h.paused?'Emergency pause active. A different operator must review before resuming.':'No emergency pause. Other payment safeguards still apply.')+
        note('This controls Commonspring only. Escalate separately to stop activity at a provider.')+
        form('/operations/emergency','<input type="hidden" name="action" value="'+(h.paused?'resume':'pause')+'">'+
          field('Reason or review evidence','note','text','minlength="10" maxlength="300" required'),
          h.paused?'Resume after independent checks':'Pause activity')+approvals);
  }

  async function operations(page) {
    const health = await api('/operations/health');
    const top = heading('Reconciliation',zone())+'<div class="v3-grid">'+healthPanels(health);
    if (state.meta.money_mode==='simulation') return top+'</div>';
    const ops=await api('/operations?page='+page);
    const rows=ops.runs.map(r=>'<li>'+time(r.start)+' – '+time(r.end)+' · '+esc(r.state)+' · '+r.pages+' pages / '+r.seen+' rows · provider '+money(r.cash)+' / local '+money(r.local_cash)+'</li>').join('');
    return top+pane('Provider statement',note('Outstanding commands '+ops.backlog+' · waiting callbacks '+ops.unread_callbacks+' · outgoing queue limit '+ops.limit)+form('/operations/reconcile','','Run full comparison')+'<ul>'+rows+'</ul>')+
      pane('Import a daily billing allocation',note('Compare the provider billing report lines with the single settled debit. Enter one original payment reference and IDR fee per line.')+form('/operations/billing',field('Provider debit ID','external_id')+field('Billing report reference','report')+'<label class="field">Payment reference and fee, separated by a space<textarea name="lines" required></textarea></label>','Import for steward review'))+
      pane('Outgoing controls',ops.pauses.map(x=>note(x.scope+' · '+x.reason)).join('')+form('/operations/control',opt('Control','action',[['pause','Pause'],['resume','Resume after review']])+field('Circle ID or account','scope')+field('Evidence or reason','note','text','minlength="10" required'),'Record control'))+
      pane('Discrepancies',(ops.findings.length?'':note('No recorded findings on this page.'))+ops.findings.map(f=>'<article class="v3-record"><strong>'+esc(f.kind)+'</strong>'+note(f.severity+' · '+f.state+' · '+(f.circle_id||'account')+' · '+(f.owner||'unassigned'))+note(f.note+' '+f.resolution)+form('/operations/findings/'+f.id,opt('Review action','action',[['assign','Take ownership'],['resolve','Review resolution']])+field('Investigation or resolution evidence','note','text','minlength="10" required'),'Record review')+'</article>').join('')+pages('operations',page))+'</div>';
  }

  async function external(key) {
    const endpoint='/cases/'+encodeURIComponent(key)+'/external',s=await api(endpoint);
    return heading('Private escalation','No external route has been established.')+pane('Routing record',s.records.map(x=>note(x.issue+' · '+x.recipient+' · '+x.state+' · '+(x.consent?'sharing consent recorded':'no sharing consent')+' · '+x.scope+' · '+x.instructions+' · '+x.acknowledgement)+form(endpoint+'/'+x.id,'<input type="hidden" name="action" value="'+(s.role==='review'?'acknowledge':'withdraw')+'">'+field('Private note','note','text','required minlength="5"'),s.role==='review'?'Acknowledge internally':'Withdraw sharing consent')).join('')+
    form(endpoint,field('Issue type','issue')+field('Intended recipient','recipient')+field('Eligibility or scope to confirm','scope')+field('Private access instructions','instructions')+'<label class="check-label"><input name="consent" type="checkbox"> I consent to the described sharing for my evidence</label>','Save preferences locally')+link('Return to case','case/'+key));
  }

  return {
    async view(hash) {
      const [name,part]=hash.split('/');
      const page=Math.min(100000,Math.max(1,Number(part)||1));
      if (name==='security') return account(page);
      if (name==='operations') return operations(page);
      if (name==='external') return external(part);
      if (state.circle && name==='governance') return governance(page);
      if (state.circle && name==='payments') return payments(page);
      return null;
    },
    async submit(formEl,data) {
      const endpoint=formEl.dataset.api;
      for (const k of ['request_cap','monthly','amount','version']) if (k in data) {
        if (data[k]==='') delete data[k]; else data[k]=Number(data[k]);
      }
      for (const k of ['target','replacement']) if (!data[k]) delete data[k];
      if (endpoint.endsWith('/policy')) {data.accept=data.accept==='on';data.accept_monthly=data.accept_monthly==='on';}
      if (endpoint.endsWith('/external')) data.consent=data.consent==='on';
      if (endpoint==='/operations/billing') data.lines=data.lines.trim().split(/\n+/).map(line=>{const [intent,amount]=line.trim().split(/\s+/);return {intent,amount:Number(amount)};});
      if (endpoint==='/operations/identity-review') {
        if (!data.review) delete data.review;
        data.identity_check=data.identity_check==='on';
      }
      const out=await api(endpoint,data);
      formEl.reset();
      if (out.first_fragment || out.second_fragment) {
        const first = Boolean(out.first_fragment);
        showModal('One-time recovery fragment',
          note('Review ID · '+out.review)+
          note(first?'Give only the review ID to another custodian for a separate identity check.':'The prior sessions and approvals have been revoked.')+
          note('Give this '+(first?'first':'second')+' fragment only to the verified member. Expires '+time(out.expires)+'.')+
          '<code class="v3-secret">'+esc(out.first_fragment||out.second_fragment)+'</code>'+
          note('The member signs in with their password and one-use recovery code. Enter the first and second fragments together without spaces within ten minutes of the second check.'));
        return;
      }
      if (out.secret) {
        showModal('Confirm authenticator',note('Add this setup key to your authenticator. It expires in ten minutes.')+'<code class="v3-secret">'+esc(out.secret)+'</code>'+form('/security/confirm',pw()+otp(),'Confirm enrollment')); return;
      }
      if (out.recovery_codes) {
        showModal('One-use recovery codes',note('Store these codes separately. They are displayed once. Recovery revokes sessions and expires pending approvals.')+'<pre class="v3-secret">'+out.recovery_codes.map(esc).join('\n')+'</pre>'); await refresh(); return;
      }
      if (out.account_number) {showModal('Protected test destination',note('Version '+out.version+' · '+out.account_holder_name+' · '+out.account_number));return;}
      if (modal.open) modal.close();
      await refresh();
      toast(endpoint==='/operations/recover'?out.status:'Change recorded.');
    }
  };
}
