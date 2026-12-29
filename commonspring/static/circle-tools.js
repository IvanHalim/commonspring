// Circle community, private cases and approval views share the original app shell.
export function circleTools({state, api, esc, time, date, money, initials, heading, showModal, modal,
                            actions, errorSlot, refresh, toast, confirmAction}) {
  const cpath = () => '/circles/' + encodeURIComponent(state.circleId);
  const button = (label, action, attrs = '') => `<button type="button" class="btn small-btn" data-action="${action}" ${attrs}>${esc(label)}</button>`;
  const link = (label, hash) => `<a class="btn small-btn" href="#${esc(hash)}">${esc(label)}</a>`;
  const panel = (title, html) => `<section class="panel panel-pad"><h2>${esc(title)}</h2><div class="mt-16">${html}</div></section>`;
  const note = text => `<p class="field-help">${esc(text)}</p>`;
  const options = values => values.map(([value,label]) => `<option value="${esc(value)}">${esc(label)}</option>`).join('');
  const select = (label, name, values) => `<label class="field">${esc(label)}<select name="${name}">${options(values)}</select></label>`;
  const area = (label, name, value = '', min = 1, max = 2000) =>
    `<label class="field">${esc(label)}<textarea name="${name}" minlength="${min}" maxlength="${max}" ${min ? 'required' : ''}>${esc(value)}</textarea></label>`;
  const check = (label, name, checked = false, required = false) =>
    `<label class="check-label"><input type="checkbox" name="${name}" ${checked ? 'checked' : ''} ${required ? 'required' : ''}> ${esc(label)}</label>`;
  const form = (kind, contents, submit, attrs = '') => `<form autocomplete="off" data-form="v2-${kind}" ${attrs}>${errorSlot}${contents}${actions(submit)}</form>`;
  const idAttr = id => `data-id="${esc(id)}"`;
  const wrap = items => `<div class="tool-actions">${items.filter(Boolean).join('')}</div>`;
  const types = {offer:'Offer of help', help:'Nonfinancial help request', event:'Event', resource:'Resource', update:'General update', announcement:'Announcement', comment:'Comment'};
  const categories = {assistance:'Assistance procedure',transaction:'Transaction record',steward:'Steward conduct or conflict',conduct:'Community conduct',misuse:'Suspected financial misuse'};
  const remedies = {explanation:'Document an explanation',correction:'Track a linked ledger correction',reconsideration:'Request a fresh reconsideration vote',hide:'Hide reported content',restore:'Restore moderated content',suspend:'Suspend circle access',reinstate:'Reinstate access on appeal'};
  const periodRemedies = {material_conflict:'Uphold material conflict of the named respondent',approve:'Approved',deny:'Denied',
    allow_relief:'Approve requested relief',decline_relief:'Decline requested relief',
    incident:'Substantiate one missed obligation',excused:'Excuse with documented grounds',
    unsubstantiated:'Insufficient evidence for a finding',review_again:'Permit a fresh application after a procedural error',invalid_vote:'Correct a compromised ballot'};
  const stages = {conflict:'Paused for independent conflict check',assigned:'Awaiting acknowledgement',reviewing:'In review',decided:'Decision recorded · remedy pending',closed:'Remedy completed',escalated:'Unresolved · independent review needed'};
  const stepNames = {triage:'Review new evidence',hold:'Place a payment hold',release:'Release a payment hold','rule-conflict':'Rule on conflict',acknowledge:'Acknowledge case',statement:'Add a statement',urgency:'Classify urgency',challenge:'Declare or challenge a conflict',decide:'Record outcome',complete:'Complete remedy',appeal:'Appeal decision',escalate:'Request independent fallback',retry:'Retry internal assignment'};
  const profileFields = {introduction:'Introduction',interests:'Interests',skills:'Skills',offers:'Help offered'};

  function agreement(doc) {
    return `<div class="agreement"><p class="eyebrow">Agreement v${doc.version}</p><p class="agreement-summary">${esc(doc.summary)}</p><p class="small">${esc(doc.limits)}</p><details><summary>Read the full agreement</summary><p>${esc(doc.purpose)}</p><ol class="charter-list">${doc.rules.map(rule => '<li>'+esc(rule)+'</li>').join('')}</ol></details></div>`;
  }
  function agreementLinks(channel) {
    const versions = [...new Set(channel.versions.map(v => v.version))];
    return versions.map(v => `<div class="agreement-file"><span>Version ${v} · accepted ${channel.versions.filter(a => a.version === v).map(a => time(a.accepted_at)).join(', ')}</span> ${button('View agreement','v2-agreement',`data-circle="${esc(channel.id)}" data-version="${v}"`)} <a href="/api/circles/${esc(channel.id)}/agreements/${v}?download=true" download>Download text</a></div>`).join('');
  }
  function reportButton(kind, id, label = 'Report privately') {
    return button(label,'v2-file',`data-circle="${esc(state.circleId)}" data-kind="${kind}" data-record="${esc(id)}"`);
  }
  function circlePage(channels) {
    const c = state.circle, steward = c.role === 'steward', g = c.governance;
    const channel = channels.find(ch => ch.id === c.id);
    const memberName = id => c.members.find(m => m.id === id)?.name || 'Member';
    let directory = c.members.map(m => `<div class="member-row"><div class="flex"><span class="avatar">${esc(initials(m.name))}</span><div><button class="inline-link" data-action="v2-member" ${idAttr(m.id)}>${esc(m.name)}</button><p>${esc(m.role)} · joined ${date(m.joined_at)}</p></div></div>${steward && m.role === 'member' ? button('Nominate','promote',idAttr(m.id)+' data-name="'+esc(m.name)+'"') : ''}</div>`).join('');
    const rules = agreement(c.agreement) + (c.accepted_current ? '' : form('accept',check('I accept agreement version '+c.agreement.version+' for this circle.','accept_rules',false,true),'Accept agreement')) + (channel ? agreementLinks(channel) : '');
    const setup = note(g.eligible+' accepting stewards. Steward appointments, replacements and removals require a noticed member ballot.')+link('Open governance','governance');
    const review = `<p>Ordinary members can volunteer for founding fund and older agreement reviews. Policy 6 requires designated reviewers outside the circle. The app assigns a reviewer outside the parties and known conflicts. Reviewers acknowledge cases, hear statements and give reasons. Stewards manage invitations, reservations and two-account fund actions.</p>${!steward ? button(c.reviewer ? 'Leave reviewer pool' : 'Volunteer for review','v2-volunteer') : ''}`;
    return heading('Our circle, our agreement.',c.description,steward ? button('Invite a member','invite') : '') +
      wrap([link('Circle agreements','terms'),link('Community feed','feed'),!c.pilot&&link('Fund ledger','ledger'),link('Private cases','cases'),link('Edit my profile','profile')])+
      `<div class="two-col mt-24"><div class="stack">${panel('Member agreement',rules)}${panel('Stewards and reviewers',review+setup)}${panel('Announcements',c.announcements.length ? c.announcements.map(p => `<p class="post-text">${esc(p.body)}</p>${link('Open announcement','post/'+p.id)}`).join('') : note('No announcements yet.'))}</div><div class="stack">${panel('Member directory',directory)}${panel('Circle history','<div class="audit-list">'+c.audit.map(a=>`<div class="audit-line">${esc(a.event.replaceAll('.',' '))}<small>${time(a.created_at)}</small></div>`).join('')+'</div>')}${panel('Membership',note('Donations stay shared. Check Agreements to preview your release, request a pause or give notice. Policy 6 stops new exposure on departure. Older agreements retain their own exit rules. Access your own agreements, personal settlement and private disputes through Cases.')+wrap([button('Leave this circle','leave'),steward && !c.pilot && button('Send contribution reminder','reminders')]))}</div></div>`;
  }

  function profilePage(p) {
    const contents = `<label class="field">Display name<input name="name" value="${esc(p.name)}" minlength="2" maxlength="60" required></label>`+
      Object.entries(profileFields).map(([key,label]) => area(label,key,p[key],0,key==='introduction'?500:240)).join('')+
      check('Share these optional details with active members of my circles.','shared',p.shared)+
      note('Your display name, circle role and join date appear in that circle’s directory. Optional details are private until you share them.');
    return heading('My profile','Choose what your circle peers can see.')+panel('Community profile',`<form data-form="v2-profile">${errorSlot}${contents}<button class="btn primary" type="submit">Save profile</button></form>`);
  }
  function pager(result, base) {
    return wrap([result.page>1 && link('Newer',base+'/'+(result.page-1)),result.more && link('Older',base+'/'+(result.page+1))]);
  }
  function contentItem(p, detail = false) {
    const id = idAttr(p.id);
    return `<article class="panel panel-pad feed-item"><div class="between"><strong>${esc(types[p.kind])}</strong><span class="small">${time(p.created_at)}</span></div><p class="post-text">${esc(p.body)}</p><p class="small muted">${esc(p.name)}${p.edited_at ? ' · edited' : ''}${['offer','help'].includes(p.kind) ? ' · '+esc(p.status)+' (author reported)' : ''}${p.appreciated && p.mine ? ' · Appreciation received' : ''}</p>${wrap([
      !detail && p.kind!=='comment' && link('Open discussion','post/'+p.id),
      !p.mine && (p.thanked ? '<span class="pill">Thanked</span>' : button('Say thanks','v2-thank',id)),
      p.mine && button('Edit','v2-edit',id),p.mine && button('Delete','v2-delete',id),
      p.mine && ['offer','help'].includes(p.kind) && button('Change status','v2-status',id),
      reportButton(p.kind==='comment'?'comment':'post',p.id)
    ])}</article>`;
  }
  function feedPage(result) {
    const write = button('Create a post','v2-post');
    return heading('Community feed','Offers, events and everyday help in your circle.',write)+
      `<div class="stack">${result.items.map(p=>contentItem(p)).join('') || panel('No posts yet',note('Share an offer or ask for nonfinancial help.'))}</div>`+pager(result,'feed');
  }
  function postPage(result) {
    return link('Back to feed','feed')+heading('Post discussion','Visible to active members of this circle.')+contentItem(result.post,true)+
      panel('Comments',`<div class="stack">${result.items.map(p=>contentItem(p,true)).join('') || note('No comments yet.')}</div>${pager(result,'post/'+result.post.id)}<form data-form="v2-comment" ${idAttr(result.post.id)}>${errorSlot}${area('Comment','body')}<button class="btn primary" type="submit">Add comment</button></form>`);
  }
  function proposals(list) {
    if (!list.length) return panel('Pending authorizations',note('No simulated fund proposals awaiting signatures or execution.'));
    return panel('Pending authorizations',list.map(a=>{
      const p=a.payload, attrs=idAttr(a.id)+' data-digest="'+esc(a.digest)+'"';
      const member = state.circle.members.find(m=>m.id===p.subject);
      return `<article class="proposal"><h3>${p.kind==='payout'?'Simulated payout':'Linked reversal'} · ${money(Math.abs(p.amount))}</h3><p>${p.amount<0?'Deduct from':'Add to'} the simulated balance · ${esc(member?.name || 'Former member')}</p><p class="small">${esc(p.reason)}</p><details><summary>Exact action and reference</summary><pre>${esc(JSON.stringify(p,null,2))}</pre><small>SHA-256 ${esc(a.digest)}</small></details><p>Signed by ${a.signers.map(s=>esc(s.name)).join(', ')} (${a.signers.length}/2)</p>${wrap([a.can_sign && button('Approve exact proposal','v2-sign',attrs),a.can_execute && button('Execute simulated action','v2-execute',attrs)])}</article>`;
    }).join(''));
  }
  function staff(result,queue) {
    const auth = wrap([button('Verify my authenticator','period-auth'),link('Account security','security')]);
    const status=typeof result.available==='boolean'?panel('Independent assignments',
      note('You are '+(result.available?'available':'unavailable')+'. Only assigned cases grant temporary access. Review evidence privately and step aside if conflicted.')+
      auth+button(result.available?'Mark unavailable':'Resume availability','v2-available','data-next="'+(!result.available)+'"')):'';
    const orders=queue.items.map(p=>`<article class="period-record">
      <h3>${esc(p.beneficiary)} · ${money(p.amount)}</h3>
      ${note('Bank destination v'+p.destination_version+(p.suffix?' ending '+p.suffix:' · simulated'))}
      ${form('settlement',check('I checked this owner claim, amount and destination. I am independent of the recipient.','',false,true)+
        '<input type="hidden" name="digest" value="'+esc(p.digest)+'">','Authorize settlement',idAttr(p.id))}
      </article>`).join('');
    return status+(orders?panel('Owner settlements',note('These assignments authorize only the listed owner claims. Two independent approvals are required.')+(status?'':auth)+orders):'');
  }
  function caseList(result,channels,queue) {
    return heading('Private cases','File or appeal a concern privately. For a dispute about a specific period, open that agreement or request first.')+
      staff(result,queue)+panel('Your case channels',channels.map(c=>`<div class="channel"><strong>${esc(c.name)}</strong>${!c.active?' · Former or restricted membership':''} ${button('Open a private case','v2-file',`data-circle="${esc(c.id)}"`)}${link('Agreements and settlement','terms/list/'+c.id)}${!c.active?agreementLinks(c):''}</div>`).join('')||note('A case channel is available once you have belonged to a circle.'))+
      panel('Cases you can access',result.items.map(r=>`<div class="member-row"><div><strong>${esc(categories[r.category])}</strong><p>${esc(stages[r.stage])} · ${r.round===2?'Appeal':'Initial review'} · ${esc(r.urgency)}${r.overdue?' · Target overdue':''}</p></div>${link('View case','case/'+r.id)}</div>`).join('')||note('You have no cases or review assignments.'))+pager(result,'cases');
  }
  function independentReview(r) {
    const p=r.review_plan;
    if(!p) return '';
    const emergency=p.emergency;
    const conditions=emergency?
      '<label class="field">Emergency maximum (Rp)<input name="maximum" type="number" inputmode="numeric" min="1" max="'+esc(p.requested)+'" required></label>'+
      '<label class="field">Exception expires (UTC)<input name="expires" type="datetime-local" value="'+new Date(p.deadline*1000).toISOString().slice(0,16)+'" required></label>'+
      check('Allow consideration during a participation restriction. Closed participation stays closed.','allow_restricted'):'';
    const pending=r.role==='review'&&p.decision==='pending'&&['assigned','reviewing'].includes(r.stage)&&!r.conflict_pending;
    return panel(emergency?'Emergency exception':'Independent payment review',
      note('Requested '+money(p.requested)+' · confirmed capacity at opening '+money(p.capacity))+
      note('Decision · '+p.decision+' · funding deadline '+time(p.deadline))+
      note('Review reasons · '+p.triggers.join(', '))+
      (p.links?.length?note('Linked activity · '+p.links.join(', ')):'')+
      note('Check the underlying beneficiary, expense, potential conflicts and earlier support. A link, shared bill or family relationship alone proves no wrongdoing.')+
      (pending?form('independent',
        select('Authorization','result',[['','Choose after review'],['approve','Approve'],['deny','Deny']])+
        note('The applicant can read your reason for appeal. Omit other people’s private information.')+
        (conditions?'<fieldset disabled hidden>'+conditions+'</fieldset>':'')+area('Decision and evidence basis','reason','',10,500)+
        check('I checked the evidence and have no conflict. This cannot bypass voting, payment approval or recipient confirmation.','',false,true),
        'Record independent review',idAttr(p.need)):''));
  }
  document.addEventListener('change', event=>{
    const input=event.target;
    if (input.matches('form[data-form="v2-step"] [name="remedy"]')) {
      const field=input.form.querySelector('[data-incident]');
      if (field) field.hidden=field.disabled=input.value!=='incident';
      return;
    }
    if(!input.matches('form[data-form="v2-independent"] [name="result"]')) return;
    const fields=input.form.querySelector('fieldset');
    if (fields) fields.hidden=fields.disabled=input.value!=='approve';
  });
  function participationReview(p) {
    if (!p) return '';
    return panel('Participation review',
      note(p.kind+(p.period?' · '+p.period:''))+
      (p.reason?'<p class="post-text">'+esc(p.reason)+'</p>':'')+
      (p.amount!=null?note('Amount · '+money(p.amount)):'')+
      (p.shortfall!=null?note('Unresolved · '+money(p.shortfall)):'')+
      (p.due_at?note('Due · '+time(p.due_at)):'')+
      (p.review_at?note('Review by '+time(p.review_at)):'')+
      (p.grants?.length?note('Earlier grants linked to this obligation · '+p.grants.length):'')+
      (p.notices||[]).map(m=>note('Day '+m.day+' · '+m.state+' · '+m.attempts+' attempts'+(m.delivered?' · '+time(m.delivered):''))).join('')+
      note('Check actual dues, notice delivery and time to respond. Check for provider issues, lost access, adjustments and hardship. A grant or quick departure adds no penalty.'));
  }
  function casePage(r) {
    const reviewer=r.role==='review', active=['assigned','reviewing','decided'].includes(r.stage);
    const step = k=>button(stepNames[k],'v2-step',`data-step="${k}" data-kind="${esc(r.link_kind)}" data-external="${Boolean(r.access_until)}" data-respondent="${Boolean(r.respondent_name && r.decision_due)}" data-remedies="${esc(r.participation?.remedies?.join(','))}" ${idAttr(r.id)}`);
    if(r.role==='conflict_check') {
      return link('All private cases','cases')+heading('Independent conflict check','Decide whether the assigned reviewer may continue.')+
        panel('Challenge concerning '+r.challenged_name,'<p class="post-text">'+esc(r.challenge_reason)+'</p>'+
          (r.access_until?note('Your access ends '+time(r.access_until)+'. Verify your authenticator to decide.'):'')+
          wrap([r.access_until&&button('Verify my authenticator','period-auth'),step('rule-conflict'),
            button('Recuse from conflict check','v2-step',`data-step="challenge" data-external="${Boolean(r.access_until)}" ${idAttr(r.id)}`)]));
    }
    const linked = ['need','term'].includes(r.link_kind);
    const hold = reviewer && r.link_kind==='need' && ['reviewing','decided'].includes(r.stage);
    const scope=r.hold_scope, auth=r.authorization;
    const access=(scope?note('Payment hold · '+money(scope.amount)+(scope.transfer?' · order '+scope.transfer:'')+
      (scope.released?' · released '+time(scope.released):' · next review '+time(scope.review_at)+' · expires '+time(scope.expires))):'')+
      (auth?note('Independent decision · '+auth.result+(auth.maximum?' · up to '+money(auth.maximum)+' until '+time(auth.expires):'')):'')+
      (r.access_until?note('Private access ends '+time(r.access_until)+'. Access is logged.'):'')+
      (r.decision_due?note('Decision target · '+time(r.decision_due)):'');
    const policy = linked ? note('Check the accepted procedure and evidence. Ordinary disagreement cannot block an approved request. Filing alone does not pause deadlines. An unresolved safety hold can still block payment.')+
      (r.procedure?'<p class="post-text">'+esc(r.procedure)+'</p>':'')+
      (reviewer ? wrap([button('Verify my authenticator','period-auth'),link('Account security','security'),
        active&&r.link_kind==='need'&&!r.conflict_pending&&button('Read private evidence','period-evidence',idAttr(r.link_id))])+note('Outcomes, corrections and holds require fresh authenticator verification.'):'') : '';
    const controls=wrap([hold && r.access_until && step('triage'),hold && step('hold'),hold && step('release'),r.stage!=='closed' && step('statement'), reviewer && r.stage==='assigned' && step('acknowledge'),
      reviewer && ['assigned','reviewing'].includes(r.stage) && step('urgency'), reviewer && r.stage==='reviewing' && r.review_plan?.decision!=='pending' && step('decide'),
      reviewer && r.stage==='decided' && step('complete'),((active && !r.conflict_pending) || (reviewer && r.conflict_pending)) && step('challenge'),
      !reviewer && r.round===1 && ['closed','decided'].includes(r.stage) && step('appeal'),
      !reviewer && r.stage==='escalated' && step('retry'),r.role!=='review' && step('escalate')]);
    return link('All private cases','cases')+heading(categories[r.category],(r.round===2?'Appeal · ':'Initial review · ')+stages[r.stage])+
      `<div class="two-col"><div class="stack">${panel('Allegation shared with the parties',`<p class="post-text">${esc(r.allegation)}</p>${r.respondent_name?note('Respondent · '+r.respondent_name):''}`)}${r.role!=='respondent'?panel('Confidential submission',
        Object.entries({filer_name:'Filed by',concern:'Private concern',requested:'Requested remedy',evidence:'Supporting evidence'}).filter(([k])=>r[k]).map(([k,l])=>`<h3>${esc(l)}</h3><p class="post-text">${esc(r[k])}</p>`).join('')):''}
      ${panel('Case timeline',r.timeline.map(e=>`<article class="case-event"><strong>${esc(e.event.replaceAll('_',' '))}</strong><small>${time(e.created_at)} · round ${e.round} · ${esc(e.author_role)} · ${e.audience==='shared'?'shared with parties':'confidential'}</small><p class="post-text">${esc(e.body)}</p></article>`).join(''))}</div><div class="stack">${panel('Review and response',`<p>${r.reviewer_name?'Assigned to '+esc(r.reviewer_name):'No assigned independent reviewer'}</p><p>${esc(r.urgency)} · target ${time(r.due_at)}${r.overdue?' · Overdue':''}</p>${note('Operational response target. Participants must check the app.')}${r.remedy?note('Remedy · '+(periodRemedies[r.remedy]||remedies[r.remedy])):''}${access}${policy}${controls}<a href="/api/cases/${esc(r.id)}?download=true" download>Download my case view</a>`)}${independentReview(r)}${participationReview(r.participation)}${panel('Independent fallback',note(r.fallback)+(['filer','review'].includes(r.role)?link('Private escalation record','external/'+r.id):''))}</div></div>`;
  }
  async function view(hash,sequenceIsCurrent,shell) {
    const [page,id,number] = hash.split('/');
    let html, section=page;
    if (page==='circle' && state.circle) html=circlePage(await api('/case-channels'));
    else if (page==='profile') html=profilePage(await api('/profile'));
    else if (page==='cases') html=caseList(...await Promise.all([api('/cases?page='+encodeURIComponent(id||1)),api('/case-channels'),api('/settlement-queue')]));
    else if (page==='case') {html=casePage(await api('/cases/'+encodeURIComponent(id))); section='cases';}
    else if (page==='feed' && state.circle) html=feedPage(await api(cpath()+'/feed?page='+encodeURIComponent(id || 1)));
    else if (page==='post' && state.circle) {html=postPage(await api(cpath()+'/posts/'+encodeURIComponent(id)+'?page='+encodeURIComponent(number||1)));section='feed';}
    else return false;
    if (sequenceIsCurrent()) shell(html,section);
    return true;
  }

  async function fileModal(circle, kind, record) {
    const linked = kind==='need'||kind==='term';
    const c=state.circles.find(ch=>ch.id===circle);
    const members=c?(c.id===state.circleId?state.circle:await api('/circles/'+encodeURIComponent(circle))).members:[];
    const respondent=members.length?select('Respondent (optional)','respondent',[['','None specified'],...members.filter(m=>m.id!==state.user.id).map(m=>[m.id,m.name])]):
       '<label class="field">Circle case contact reference (optional)<input name="contact_reference" maxlength="32"></label>'+note('Use a previously shared reference to address a person, or describe the role in the allegation.');
    showModal('Open a private case',form('file',
      (linked ? note('This dispute links directly to the selected '+(kind==='term'?'circle agreement':'request')+'. Report a rule error, urgent exception, new evidence or a compromised action. For your own compromised ballot, select suspected financial misuse and leave the respondent blank.'):'')+
      select('Type of concern','category',Object.entries(categories).filter(([k])=>!linked||['assistance','misuse'].includes(k)))+respondent+
      area('Allegation to share with the respondent','allegation','',10,1200)+note('Describe what the person needs to answer. Keep names of other parties and sensitive evidence in the confidential fields.')+
      area('Confidential concern','concern','',linked?10:0)+area('Requested remedy (confidential)','requested','',5,1000)+
      area('Supporting statements or evidence (confidential)','evidence','',linked?10:0)+select('Urgency','urgency',linked?[['standard','Target · two working days'],['urgent','Target · four hours']]:[['standard','Standard · 72 hours'],['urgent','Urgent · 24 hours']])+
      (linked?'<input type="hidden" name="link_kind" value="'+esc(kind)+'"><input type="hidden" name="link_id" value="'+esc(record)+'">':
      select('Linked record type','link_kind',[['','None'],['request','Assistance request'],['transaction','Ledger transaction'],['post','Feed post'],['comment','Feed comment'],['discussion','Assistance discussion comment'],['proposal','Governance proposal']])+
      `<label class="field">Record reference<input name="link_id" maxlength="64" value="${esc(record||'')}"></label>`)+
      note('For a reported post or comment, its author is the responding party by default. Suspected financial misuse always receives urgent classification. No money moves when a case is filed.'),
      'File private case',`data-circle="${esc(circle)}"`));
    modal.querySelector('[name="link_kind"]').value=kind||'';
    if(kind==='discussion') {
      const who=modal.querySelector('[name="respondent"]');
      if(who) who.disabled=true;
    }
    if(kind) modal.querySelector('[name="category"]').value=({need:'assistance',term:'assistance',proposal:'assistance',request:'assistance',transaction:'transaction',post:'conduct',comment:'conduct',discussion:'conduct'})[kind];
  }

  async function click(action,b) {
    if (!action.startsWith('v2-')) return false;
    const {id,step,kind,record,circle,digest,version}=b.dataset;
    switch(action) {
      case 'v2-available':
        await api('/independent/availability',{available:b.dataset.next==='true'}); await refresh(); break;
      case 'v2-agreement': showModal('Circle agreement',agreement(await api('/circles/'+circle+'/agreements/'+version))); break;
      case 'v2-member': {
        const p=await api(cpath()+'/profiles/'+id);
        showModal(p.name,note(p.role+' · joined '+date(p.joined_at))+Object.entries(profileFields).filter(([k])=>p[k]).map(([k,l])=>`<h3>${esc(l)}</h3><p class="post-text">${esc(p[k])}</p>`).join('')+(!p.shared?note('Minimal circle profile.'):'')+`<details><summary>Private case contact reference</summary><p class="post-text">${esc(p.case_contact)}</p>${note('For a private concern in this circle, including after departure.')}</details>`);
        break;
      }
      case 'v2-endorse': confirmAction('Endorse this appointment?','This grants steward access to private assistance records and invalidates pending spending proposals.',async()=>{await api(cpath()+'/nominations/'+id+'/endorse',{});await refresh();},'Endorse appointment');break;
      case 'v2-volunteer': await api(cpath()+'/reviewers/me',{enrolled:!state.circle.reviewer});await refresh();break;
      case 'v2-post': showModal('Create a circle post',form('post',select('Post type','kind',Object.entries(types).filter(([k])=>k!=='comment'&&(k!=='announcement'||state.circle.role==='steward')))+area('Post text','body'),'Publish post'));break;
      case 'v2-edit': showModal('Edit content',form('edit',area('Updated text','body',b.closest('article').querySelector('.post-text').textContent),'Save edit',idAttr(id)));break;
      case 'v2-status':showModal('Help post status',form('status',select('Author-reported status','status',['open','fulfilled','closed'].map(k=>[k,k])),'Save status',idAttr(id)));break;
      case 'v2-delete':confirmAction('Delete this content?','Circle access to the content and its discussion will end. The local audit retains the text.',async()=>{await api(cpath()+'/content/'+id+'/delete',{});if(location.hash==='#post/'+id)location.hash='feed';await refresh();},'Delete content',true);break;
      case 'v2-thank':await api(cpath()+'/content/'+id+'/thank',{});await refresh();break;
      case 'v2-sign':case 'v2-execute': {
        const execute=action==='v2-execute';
        confirmAction(execute?'Execute this simulated action?':'Approve this exact proposal?',execute?'The signed amount will be recorded in the simulated ledger.':'Your signature binds to the displayed amount, recipient, reference and reason.',async()=>{await api('/actions/'+id+'/'+(execute?'execute':'approve'),{digest});await refresh();},execute?'Execute action':'Sign proposal'); break;
      }
      case 'v2-file':await fileModal(circle,kind,record);break;
      case 'v2-step': {
        if(['acknowledge','retry'].includes(step)){await api('/cases/'+id+'/'+step,{});await refresh();break;}
        let fields='';
        if(step==='rule-conflict') fields=select('Conflict ruling','uphold',[['yes','Uphold and reassign'],['no','Dismiss and resume review']])+area('Ruling shared with parties','body','',10);
        else if(step==='urgency') fields=select('Response target','urgency',[['standard','Standard'],['urgent','Urgent']]);
        else if(step==='decide') {
          const fixes=kind==='need'?['review_again','invalid_vote']:[];
          if (b.dataset.respondent==='true' && kind==='need') fixes.push('material_conflict');
          const specific=b.dataset.remedies?.split(',').filter(k=>periodRemedies[k]);
          const choices=specific?.length?specific.map(k=>[k,periodRemedies[k]]):['term','need'].includes(kind)?[['explanation',remedies.explanation],...fixes.map(k=>[k,periodRemedies[k]])]:Object.entries(remedies);
          fields=(fixes.length?note('Record the rule, evidence considered and reason. Correct a compromised ballot only after a personal misuse report. An ordinary disagreement cannot invalidate a decision.'):'')+
            select('Remedy to track','remedy',specific?.length?[['','Choose a remedy'],...choices]:choices)+area('Reasoned outcome shared with parties','body','',10)+
            (specific?.includes('incident')?'<fieldset data-incident disabled hidden>'+
              check('I checked the accepted duties, notice history, chance to respond and applicable exceptions.','exceptions_checked',false,true)+'</fieldset>':'');
        }
        else if(['hold','release','triage'].includes(step)) fields=area('Reason for this payment decision','body','',10)+note('This action is limited to the linked request and does not extend the vote or opt-out deadline.');
        else {
          const labels={appeal:'Confidential grounds for appeal',challenge:'Confidential conflict reason',escalate:'Confidential reason for escalation',complete:'Completion record shared with parties',statement:'Statement'};
          fields=area(labels[step],'body');
          if(step==='statement') fields+=check('Share this statement with both parties. Otherwise it stays with the author and reviewer.','shared');
        }
        showModal(stepNames[step],form('step',fields,stepNames[step],idAttr(id)+' data-step="'+esc(step)+'" data-external="'+esc(b.dataset.external)+'"'));break;
      }
    }
    return true;
  }
  async function submit(kind,formEl,data) {
    if (!kind.startsWith('v2-')) return false;
    const {id,circle,step} = formEl.dataset;
    switch(kind){
      case 'v2-accept':await api(cpath()+'/accept',{version:state.circle.agreement.version,accept_rules:data.accept_rules==='on'});break;
      case 'v2-profile':data.shared=data.shared==='on';await api('/profile',data);state.user.name=data.name;break;
      case 'v2-post':await api(cpath()+'/feed',data);break;
      case 'v2-comment':await api(cpath()+'/posts/'+id+'/comments',data);break;
      case 'v2-edit':case 'v2-status':await api(cpath()+'/content/'+id+'/'+kind.slice(3),data);break;
      case 'v2-file':{const r=await api('/circles/'+circle+'/cases',data);location.hash='case/'+r.id;break;}
      case 'v2-step': {
        if(step==='rule-conflict') data.uphold=data.uphold==='yes';
        if(step==='decide'&&data.remedy==='incident') data.exceptions_checked=data.exceptions_checked==='on';
        if(step==='statement') data.shared=data.shared==='on';
        const result=await api('/cases/'+id+'/'+step,data);
        if((result.stage==='closed'||step==='challenge'||step==='rule-conflict') && formEl.dataset.external==='true') location.hash='cases';
        break;
      }
      case 'v2-independent':
        if ('expires' in data) {
          data.expires=Date.parse(data.expires+'Z')/1000;
          data.maximum=Number(data.maximum);
          data.allow_restricted=data.allow_restricted==='on';
        }
        await api('/needs/'+id+'/independent',data);
        location.hash='cases';
        break;
      case 'v2-settlement':
        await api('/transfers/'+id+'/sign',data);
        break;
    }
    modal.close();await refresh();toast('Saved.');return true;
  }
  return {agreement,view,click,submit,proposals,reportButton};
}
