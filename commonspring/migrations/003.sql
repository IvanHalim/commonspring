CREATE TABLE environment (
 singleton INTEGER PRIMARY KEY CHECK(singleton=1), mode TEXT NOT NULL CHECK(mode IN ('simulation','fixture','xendit-test')),
 account TEXT NOT NULL, opened INTEGER NOT NULL, restored INTEGER, cleared INTEGER
);
CREATE TRIGGER environment_fixed BEFORE UPDATE OF mode,account,opened ON environment BEGIN SELECT RAISE(ABORT,'Environment is fixed'); END;
CREATE TRIGGER environment_kept BEFORE DELETE ON environment BEGIN SELECT RAISE(ABORT,'Environment is fixed'); END;
CREATE TABLE factors(user_id TEXT PRIMARY KEY REFERENCES users, secret BLOB NOT NULL, active INTEGER NOT NULL DEFAULT 0, last_step INTEGER NOT NULL DEFAULT -1, generation INTEGER NOT NULL DEFAULT 1, enrolled INTEGER NOT NULL);
CREATE TABLE recovery_codes(user_id TEXT NOT NULL REFERENCES users, digest TEXT NOT NULL, PRIMARY KEY(user_id,digest));
CREATE TABLE factor_attempts(user_id TEXT PRIMARY KEY REFERENCES users, since INTEGER NOT NULL, failures INTEGER NOT NULL);
CREATE TABLE session_proof(token_hash TEXT PRIMARY KEY REFERENCES sessions(token_hash) ON DELETE CASCADE, public_id TEXT UNIQUE NOT NULL, issued INTEGER NOT NULL, stepped INTEGER);
CREATE TABLE destinations(id TEXT PRIMARY KEY, circle_id TEXT NOT NULL REFERENCES circles, owner TEXT NOT NULL REFERENCES users, version INTEGER NOT NULL, account BLOB NOT NULL, suffix TEXT NOT NULL, reviewer TEXT REFERENCES users, created INTEGER NOT NULL, UNIQUE(circle_id,owner,version));
CREATE TRIGGER dest_fixed BEFORE UPDATE OF owner,circle_id,version,account,suffix ON destinations BEGIN SELECT RAISE(ABORT,'Destination is versioned'); END;
CREATE TABLE proposals(id TEXT PRIMARY KEY, circle_id TEXT NOT NULL REFERENCES circles, author TEXT NOT NULL REFERENCES users, kind TEXT NOT NULL CHECK(kind IN ('appoint','remove','replace','amend')), target TEXT REFERENCES users, replacement TEXT REFERENCES users, before_rules TEXT NOT NULL, after_rules TEXT NOT NULL, base INTEGER NOT NULL, reason TEXT NOT NULL, created INTEGER NOT NULL, opens INTEGER NOT NULL, closes INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'open', enacted INTEGER);
CREATE TABLE proposal_voters(proposal TEXT NOT NULL REFERENCES proposals, voter TEXT NOT NULL REFERENCES users, joined INTEGER NOT NULL, choice TEXT, PRIMARY KEY(proposal,voter));
CREATE INDEX proposals_circle ON proposals(circle_id,created);
CREATE TABLE circle_policies(circle_id TEXT NOT NULL REFERENCES circles, version INTEGER NOT NULL, request_cap INTEGER NOT NULL, monthly INTEGER NOT NULL, effective INTEGER NOT NULL, proposal TEXT NOT NULL REFERENCES proposals, PRIMARY KEY(circle_id,version));
CREATE TABLE policy_consents(circle_id TEXT NOT NULL, version INTEGER NOT NULL, member TEXT NOT NULL REFERENCES users, accepted INTEGER NOT NULL, starts TEXT NOT NULL, PRIMARY KEY(circle_id,version,member), FOREIGN KEY(circle_id,version) REFERENCES circle_policies);
CREATE TABLE request_policy(request_id TEXT PRIMARY KEY REFERENCES requests, version INTEGER NOT NULL);
CREATE TABLE hardship(id TEXT PRIMARY KEY, circle_id TEXT NOT NULL REFERENCES circles, member TEXT NOT NULL REFERENCES users, period TEXT NOT NULL, original INTEGER NOT NULL, adjusted INTEGER NOT NULL, reason BLOB NOT NULL, reviewer TEXT REFERENCES users, created INTEGER NOT NULL, UNIQUE(circle_id,member,period));
CREATE TABLE escalations(id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases, author TEXT NOT NULL REFERENCES users, issue TEXT NOT NULL, recipient TEXT NOT NULL, scope TEXT NOT NULL, instructions TEXT NOT NULL, consent INTEGER NOT NULL, handler TEXT REFERENCES users, state TEXT NOT NULL, acknowledgement TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE intents(id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('collection','payout')), circle_id TEXT NOT NULL REFERENCES circles, owner TEXT NOT NULL REFERENCES users, amount INTEGER NOT NULL CHECK(amount>0), client_key TEXT NOT NULL, request_id TEXT REFERENCES requests, dest TEXT REFERENCES destinations, policy INTEGER NOT NULL, fee_cap INTEGER NOT NULL, digest TEXT NOT NULL, state TEXT NOT NULL, remote_id TEXT UNIQUE, checkout TEXT, provider_status TEXT, paid_at INTEGER, created INTEGER NOT NULL, sent INTEGER, due INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, UNIQUE(circle_id,owner,kind,client_key));
CREATE UNIQUE INDEX one_active_payout ON intents(request_id) WHERE kind='payout' AND state NOT IN ('stale','failed');
CREATE INDEX intents_work ON intents(state,due);
CREATE INDEX intents_circle ON intents(circle_id,created);
CREATE TABLE approvals(intent TEXT NOT NULL REFERENCES intents, signer TEXT NOT NULL REFERENCES users, digest TEXT NOT NULL, generation INTEGER NOT NULL, at INTEGER NOT NULL, PRIMARY KEY(intent,signer));
CREATE TRIGGER intent_payload_fixed BEFORE UPDATE OF id,kind,circle_id,owner,amount,request_id,dest,policy,fee_cap,digest ON intents BEGIN SELECT RAISE(ABORT,'Payment payload is fixed'); END;
CREATE TABLE inbox(id TEXT PRIMARY KEY, intent TEXT REFERENCES intents, received INTEGER NOT NULL, state TEXT NOT NULL, due INTEGER NOT NULL, evidence TEXT NOT NULL);
CREATE INDEX inbox_work ON inbox(state,due);
CREATE TABLE movements(id TEXT PRIMARY KEY, intent TEXT NOT NULL REFERENCES intents, kind TEXT NOT NULL CHECK(kind IN ('collection','payout','refund','return','fee')), gross INTEGER NOT NULL, fee INTEGER NOT NULL CHECK(fee>=0), occurred INTEGER NOT NULL, recorded INTEGER NOT NULL, parent TEXT REFERENCES movements, proof TEXT NOT NULL);
CREATE INDEX movement_intent ON movements(intent);
CREATE TRIGGER movements_fixed BEFORE UPDATE ON movements BEGIN SELECT RAISE(ABORT,'Provider entries are append-only'); END;
CREATE TRIGGER movements_kept BEFORE DELETE ON movements BEGIN SELECT RAISE(ABORT,'Provider entries are append-only'); END;
CREATE TABLE runs(id TEXT PRIMARY KEY, account TEXT NOT NULL, mode TEXT NOT NULL, start INTEGER NOT NULL, end INTEGER NOT NULL, at INTEGER NOT NULL, pages INTEGER NOT NULL, complete INTEGER NOT NULL, cash INTEGER, local_cash INTEGER, state TEXT NOT NULL, cursor TEXT, seen INTEGER NOT NULL DEFAULT 0);
CREATE TABLE run_items(run TEXT NOT NULL REFERENCES runs, external_id TEXT NOT NULL, PRIMARY KEY(run,external_id));
CREATE TABLE findings(id TEXT PRIMARY KEY, signature TEXT NOT NULL UNIQUE, circle_id TEXT REFERENCES circles, intent TEXT REFERENCES intents, kind TEXT NOT NULL, severity TEXT NOT NULL, evidence TEXT NOT NULL, first_run TEXT REFERENCES runs, last_run TEXT REFERENCES runs, state TEXT NOT NULL, owner TEXT REFERENCES users, note TEXT NOT NULL DEFAULT '', reviewed TEXT REFERENCES users, resolution TEXT NOT NULL DEFAULT '');
CREATE INDEX findings_scope ON findings(circle_id,state,severity);
CREATE TABLE review_log(id INTEGER PRIMARY KEY, finding TEXT REFERENCES findings, actor TEXT NOT NULL REFERENCES users, action TEXT NOT NULL, note TEXT NOT NULL, at INTEGER NOT NULL);
CREATE TABLE pauses(scope TEXT PRIMARY KEY, reason TEXT NOT NULL, actor TEXT NOT NULL, at INTEGER NOT NULL);
CREATE TABLE ops_log(id INTEGER PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL, scope TEXT NOT NULL, at INTEGER NOT NULL);
CREATE TABLE source_contributions(id TEXT PRIMARY KEY, circle_id TEXT NOT NULL REFERENCES circles, member TEXT NOT NULL REFERENCES users, period TEXT NOT NULL, original INTEGER NOT NULL CHECK(original>0), remaining INTEGER NOT NULL CHECK(remaining>=0 AND remaining<=original), origin TEXT NOT NULL);
CREATE INDEX source_member_month ON source_contributions(member,period,circle_id);
CREATE TABLE credit_months(member TEXT NOT NULL REFERENCES users, period TEXT NOT NULL, PRIMARY KEY(member,period));
CREATE TABLE credit_events(id INTEGER PRIMARY KEY, member TEXT NOT NULL, period TEXT NOT NULL, change INTEGER NOT NULL, source TEXT NOT NULL, explanation TEXT NOT NULL);
CREATE TRIGGER credit_add AFTER INSERT ON source_contributions WHEN NEW.remaining>0 BEGIN
 INSERT INTO credit_events(member,period,change,source,explanation) SELECT NEW.member,NEW.period,1,NEW.id,'First confirmed positive contribution in UTC month' WHERE NOT EXISTS(SELECT 1 FROM credit_months WHERE member=NEW.member AND period=NEW.period);
 INSERT OR IGNORE INTO credit_months VALUES(NEW.member,NEW.period);
END;
CREATE TRIGGER credit_remove AFTER UPDATE OF remaining ON source_contributions WHEN OLD.remaining>0 AND NEW.remaining=0 AND NOT EXISTS(SELECT 1 FROM source_contributions WHERE member=NEW.member AND period=NEW.period AND remaining>0) BEGIN
 DELETE FROM credit_months WHERE member=NEW.member AND period=NEW.period;
 INSERT INTO credit_events(member,period,change,source,explanation) VALUES(NEW.member,NEW.period,-1,NEW.id,'Completed linked correction removed final positive contribution');
END;
INSERT INTO source_contributions SELECT id,circle_id,subject_id,strftime('%Y-%m',created_at,'unixepoch'),amount,amount,'legacy simulation' FROM ledger WHERE kind='contribution' ORDER BY created_at,id;
UPDATE source_contributions SET remaining=0 WHERE id IN (SELECT reversal_of FROM ledger WHERE kind='reversal');
CREATE TRIGGER simulated_source AFTER INSERT ON ledger WHEN NEW.kind='contribution' BEGIN
 INSERT INTO source_contributions VALUES(NEW.id,NEW.circle_id,NEW.subject_id,strftime('%Y-%m',NEW.created_at,'unixepoch'),NEW.amount,NEW.amount,'simulation');
END;
CREATE TRIGGER simulated_reversal AFTER INSERT ON ledger WHEN NEW.kind='reversal' BEGIN
 UPDATE source_contributions SET remaining=remaining+NEW.amount WHERE id=NEW.reversal_of;
END;
CREATE TRIGGER protect_namespace BEFORE INSERT ON ledger WHEN (SELECT mode FROM environment)!='simulation' BEGIN SELECT RAISE(ABORT,'Manual funds require simulation'); END;
CREATE TRIGGER protect_provider BEFORE INSERT ON intents WHEN (SELECT mode FROM environment)='simulation' BEGIN SELECT RAISE(ABORT,'Provider intents require a separate database'); END;
CREATE TRIGGER preserve_sent_reservation BEFORE UPDATE OF status ON requests WHEN OLD.status='approved' AND NEW.status NOT IN ('approved','paid') AND EXISTS(SELECT 1 FROM intents WHERE request_id=OLD.id AND sent IS NOT NULL AND state NOT IN ('failed','stale')) BEGIN SELECT RAISE(ABORT,'In-flight payout retains its reservation'); END;
CREATE INDEX audit_circle_recent ON audit_events(circle_id,created_at DESC);
CREATE INDEX members_by_user ON memberships(user_id,active);
CREATE INDEX requests_recent ON requests(circle_id,created_at DESC);
CREATE INDEX sessions_by_user ON sessions(user_id,expires_at);
CREATE INDEX credit_events_member ON credit_events(member,id);
CREATE INDEX cases_by_reviewer ON cases(circle_id,reviewer,stage);

CREATE TABLE correction_signatures(finding TEXT NOT NULL REFERENCES findings, signer TEXT NOT NULL REFERENCES users, binding TEXT NOT NULL, evidence TEXT NOT NULL, at INTEGER NOT NULL, PRIMARY KEY(finding,signer,binding));
CREATE TABLE correction_details(finding TEXT PRIMARY KEY REFERENCES findings, gross INTEGER NOT NULL, fee INTEGER NOT NULL);
CREATE TABLE historical_ledger(id TEXT PRIMARY KEY REFERENCES ledger);
INSERT INTO historical_ledger SELECT id FROM ledger;
CREATE TABLE run_deltas(run TEXT NOT NULL REFERENCES runs, external_id TEXT NOT NULL, delta INTEGER NOT NULL, PRIMARY KEY(run,external_id));
CREATE TABLE fee_batches(external_id TEXT PRIMARY KEY, report TEXT NOT NULL, binding TEXT NOT NULL, amount INTEGER NOT NULL, occurred INTEGER NOT NULL, state TEXT NOT NULL, creator TEXT NOT NULL REFERENCES users);
CREATE TABLE fee_lines(batch TEXT NOT NULL REFERENCES fee_batches, intent TEXT NOT NULL REFERENCES intents, amount INTEGER NOT NULL CHECK(amount>0), PRIMARY KEY(batch,intent));
CREATE TABLE fee_approvals(batch TEXT NOT NULL REFERENCES fee_batches, circle_id TEXT NOT NULL REFERENCES circles, signer TEXT NOT NULL REFERENCES users, binding TEXT NOT NULL, PRIMARY KEY(batch,circle_id,signer));
CREATE INDEX movements_date ON movements(occurred,id);
CREATE INDEX audit_target_kind ON audit_events(circle_id,target_id,event);
CREATE TABLE fund_summary(circle_id TEXT PRIMARY KEY REFERENCES circles, cash INTEGER NOT NULL, collected INTEGER NOT NULL, paid INTEGER NOT NULL, fees INTEGER NOT NULL, corrected INTEGER NOT NULL);
INSERT INTO fund_summary SELECT circle_id,SUM(amount),SUM(CASE WHEN kind='contribution' THEN amount ELSE 0 END),SUM(CASE WHEN kind='payout' THEN -amount ELSE 0 END),0,SUM(CASE WHEN kind='reversal' THEN amount ELSE 0 END) FROM ledger GROUP BY circle_id;
CREATE TRIGGER sim_fund_summary AFTER INSERT ON ledger BEGIN
 INSERT INTO fund_summary VALUES(NEW.circle_id,NEW.amount,CASE WHEN NEW.kind='contribution' THEN NEW.amount ELSE 0 END,CASE WHEN NEW.kind='payout' THEN -NEW.amount ELSE 0 END,0,CASE WHEN NEW.kind='reversal' THEN NEW.amount ELSE 0 END)
 ON CONFLICT(circle_id) DO UPDATE SET cash=cash+excluded.cash,collected=collected+excluded.collected,paid=paid+excluded.paid,corrected=corrected+excluded.corrected;
END;
CREATE TRIGGER provider_fund_summary AFTER INSERT ON movements BEGIN
 INSERT INTO fund_summary VALUES((SELECT circle_id FROM intents WHERE id=NEW.intent),NEW.gross-NEW.fee,CASE WHEN NEW.kind='collection' THEN NEW.gross ELSE 0 END,CASE WHEN NEW.kind='payout' THEN -NEW.gross ELSE 0 END,NEW.fee,CASE WHEN NEW.kind IN ('refund','return') THEN NEW.gross ELSE 0 END)
 ON CONFLICT(circle_id) DO UPDATE SET cash=cash+excluded.cash,collected=collected+excluded.collected,paid=paid+excluded.paid,fees=fees+excluded.fees,corrected=corrected+excluded.corrected;
END;
CREATE INDEX collection_rate ON intents(owner,created);
CREATE TABLE escalation_steps(id INTEGER PRIMARY KEY, record TEXT NOT NULL REFERENCES escalations, actor TEXT NOT NULL REFERENCES users, action TEXT NOT NULL, note TEXT NOT NULL, at INTEGER NOT NULL);
ALTER TABLE intents ADD COLUMN external_reference TEXT;
CREATE INDEX intent_external ON intents(external_reference,sent);
CREATE TRIGGER intent_reference_fixed BEFORE UPDATE OF external_reference ON intents BEGIN SELECT RAISE(ABORT,'Payment reference is fixed'); END;
CREATE TABLE restore_requests(request_id TEXT PRIMARY KEY REFERENCES requests);
CREATE TABLE contribution_consents(circle_id TEXT NOT NULL, version INTEGER NOT NULL, member TEXT NOT NULL, accepted INTEGER NOT NULL, starts TEXT NOT NULL, PRIMARY KEY(circle_id,version,member), FOREIGN KEY(circle_id,version,member) REFERENCES policy_consents(circle_id,version,member));
ALTER TABLE proposal_voters ADD COLUMN revoked INTEGER NOT NULL DEFAULT 0;
CREATE TRIGGER governance_departure AFTER UPDATE OF active ON memberships WHEN OLD.active=1 AND NEW.active=0 BEGIN
 UPDATE proposal_voters SET revoked=1 WHERE voter=NEW.user_id AND proposal IN (SELECT id FROM proposals WHERE circle_id=NEW.circle_id AND state='open');
 UPDATE proposals SET state='stale' WHERE circle_id=NEW.circle_id AND state='open' AND (target=NEW.user_id OR replacement=NEW.user_id);
END;
CREATE TABLE unbilled_fees(movement TEXT PRIMARY KEY REFERENCES movements, intent TEXT NOT NULL REFERENCES intents, allowance INTEGER NOT NULL CHECK(allowance>0), remaining INTEGER NOT NULL CHECK(remaining>=0 AND remaining<=allowance));
CREATE INDEX unbilled_intent ON unbilled_fees(intent,remaining);
