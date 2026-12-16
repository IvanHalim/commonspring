-- Rebuild the two policy tables without the coupled governance constraints.
-- Parent names are preserved during replacement (see Database.initialize).
CREATE TABLE archive_terms AS SELECT * FROM terms;
CREATE TABLE archive_needs AS SELECT * FROM needs;
DROP TABLE terms;
DROP TABLE needs;
DROP TRIGGER term_changed_member;
DROP TRIGGER term_new_member;
DROP TRIGGER commitment_cutoff;
DROP TRIGGER commitment_frozen;
DROP TRIGGER commitment_kept;
DROP TRIGGER veto_credit_fixed;
DROP TRIGGER veto_credit_kept;
DROP INDEX veto_intervals;
DROP INDEX token_capacity;
DROP INDEX token_history;
DROP INDEX exclusive_commitment;
DROP INDEX single_exercise;
DROP INDEX single_period_use;
CREATE TABLE terms (
    id TEXT PRIMARY KEY, circle_id TEXT NOT NULL REFERENCES circles,
    version INTEGER NOT NULL CHECK(version>0),
    created INTEGER NOT NULL, expires INTEGER NOT NULL, starts INTEGER NOT NULL,
    ends INTEGER NOT NULL CHECK(ends>starts), activated INTEGER, ended INTEGER,
    state TEXT NOT NULL CHECK(state IN ('draft','proposed','ready','active','ended','cancelled','expired')),
    arrangement TEXT NOT NULL CHECK(arrangement IN ('shared','personal','hybrid')),
    personal_pct INTEGER NOT NULL, reserve INTEGER NOT NULL CHECK(reserve>=0),
    monthly INTEGER NOT NULL CHECK(monthly>=0), grant_cap INTEGER NOT NULL CHECK(grant_cap>0),
    policy_version INTEGER NOT NULL DEFAULT 5 CHECK(policy_version IN (4,5)), urgent INTEGER NOT NULL CHECK(urgent IN (0,1)),
    cap INTEGER NOT NULL CHECK(cap IN (0,1)), cooldown INTEGER NOT NULL CHECK(cooldown BETWEEN 1 AND 90),
    voting_hours INTEGER NOT NULL CHECK(voting_hours BETWEEN 1 AND 168),
    quorum_pct INTEGER NOT NULL CHECK(quorum_pct BETWEEN 1 AND 100),
    approval_pct INTEGER NOT NULL CHECK(approval_pct BETWEEN 51 AND 100),
    opt_out_hours INTEGER NOT NULL CHECK(opt_out_hours BETWEEN 1 AND 168),
    urgent_opt_out_hours INTEGER NOT NULL CHECK(urgent_opt_out_hours BETWEEN 1 AND 168),
    policy TEXT NOT NULL, large_threshold INTEGER NOT NULL DEFAULT 0 CHECK(large_threshold>=0),
    CHECK((arrangement='shared' AND personal_pct=0)
       OR (arrangement='personal' AND personal_pct=100 AND reserve=0)
       OR (arrangement='hybrid' AND personal_pct BETWEEN 1 AND 99)),
    UNIQUE(circle_id,version)
);
CREATE UNIQUE INDEX term_current ON terms(circle_id) WHERE state='active';
CREATE UNIQUE INDEX term_pending ON terms(circle_id) WHERE state IN ('draft','proposed','ready');
CREATE INDEX term_expiration ON terms(expires) WHERE state IN ('draft','proposed','ready');
CREATE INDEX term_ends ON terms(ends) WHERE state='active';
CREATE TRIGGER term_fixed BEFORE UPDATE OF id,circle_id,created,expires,ends,arrangement,personal_pct,
    reserve,monthly,grant_cap,policy_version,large_threshold,urgent,cap,cooldown,voting_hours,quorum_pct,approval_pct,opt_out_hours,urgent_opt_out_hours,policy ON terms
BEGIN SELECT RAISE(ABORT,'Open a new agreement for changed terms'); END;
CREATE TRIGGER term_frozen BEFORE UPDATE ON terms WHEN
    OLD.state IN ('ended','expired','cancelled') OR (OLD.state='active' AND
    (NEW.state!='ended' OR NEW.version!=OLD.version OR NEW.starts!=OLD.starts
    OR NEW.activated IS NOT OLD.activated OR NEW.ended IS NULL))
BEGIN SELECT RAISE(ABORT,'Frozen agreement'); END;
CREATE TRIGGER term_start_fixed BEFORE UPDATE OF starts,activated ON terms
    WHEN OLD.state!='ready' OR NEW.state!='active' OR NEW.activated IS NULL
    OR (OLD.starts=0 AND NEW.starts!=NEW.activated) OR (OLD.starts!=0 AND NEW.starts!=OLD.starts)
    OR NEW.activated>NEW.starts OR NEW.activated>=OLD.expires
BEGIN SELECT RAISE(ABORT,'Activation does not match the agreed start'); END;

CREATE TABLE needs (
 id TEXT PRIMARY KEY, term TEXT NOT NULL REFERENCES terms, subject TEXT NOT NULL REFERENCES subjects,
 applicant TEXT NOT NULL REFERENCES users, prior TEXT REFERENCES needs,
 category TEXT NOT NULL, period TEXT NOT NULL, summary TEXT NOT NULL,
 target INTEGER NOT NULL CHECK(target>0), minimum INTEGER NOT NULL CHECK(minimum>0 AND minimum<=target),
 own INTEGER NOT NULL CHECK(own>=0), grant_amount INTEGER NOT NULL CHECK(grant_amount>=0 AND grant_amount+own<=target),
 private INTEGER NOT NULL CHECK(private=(target=own)), urgent INTEGER NOT NULL CHECK(urgent IN (0,1)),
 deadline INTEGER NOT NULL, created_at INTEGER NOT NULL, submitted INTEGER, ordinary INTEGER NOT NULL DEFAULT 0,
 status TEXT NOT NULL DEFAULT 'draft', verification TEXT NOT NULL DEFAULT 'pending', decision TEXT NOT NULL,
 verifier TEXT REFERENCES users CHECK(verifier!=applicant), reason TEXT NOT NULL DEFAULT '',
 closes_at INTEGER, opt_out_until INTEGER, cooldown_until INTEGER, held INTEGER NOT NULL DEFAULT 0,
 CHECK(decision IN ('none','pending','voting','approved','provisional','rejected','expired_no_quorum','archived','unfunded','expired','invalid')),
 CHECK(verification IN ('pending','verified','more','denied'))
);
CREATE UNIQUE INDEX active_subject ON needs(subject) WHERE private=0 AND status IN ('open','finalized','submitted','uncertain');
CREATE INDEX linked_needs ON needs(subject,created_at);
CREATE INDEX member_frequency ON needs(applicant,submitted) WHERE ordinary=1;
CREATE INDEX need_rate ON needs(applicant,created_at);
CREATE INDEX term_requests ON needs(term,created_at);
CREATE INDEX funding_expiry ON needs(deadline) WHERE status IN ('draft','open');
CREATE INDEX vote_expiry ON needs(closes_at) WHERE decision='voting' AND status='open';
CREATE INDEX opt_out_expiry ON needs(opt_out_until) WHERE decision='provisional' AND status='open';
CREATE TRIGGER fixed_need BEFORE UPDATE OF term,applicant,subject,category,period,summary,target,minimum,own,
 grant_amount,deadline,urgent,private,created_at ON needs BEGIN SELECT RAISE(ABORT,'New proposal required'); END;

INSERT INTO terms SELECT id,circle_id,version,created,expires,starts,ends,activated,ended,state,arrangement,
 personal_pct,reserve,monthly,grant_cap,4,urgent,cap,cooldown,voting_hours,quorum_pct,approval_pct,48,12,policy,0
 FROM archive_terms;
INSERT INTO needs SELECT id,term,subject,applicant,prior,category,period,summary,target,minimum,own,grant_amount,
 private,urgent,deadline,created_at,submitted,ordinary,status,verification,'archived',verifier,reason,
 closes_at,NULL,cooldown_until,held FROM archive_needs;
CREATE TRIGGER enforce_new_policy BEFORE INSERT ON terms WHEN NEW.policy_version!=5
 BEGIN SELECT RAISE(ABORT,'Legacy terms are read only'); END;
CREATE TRIGGER lock_archive_needs BEFORE UPDATE ON needs WHEN OLD.decision='archived'
 BEGIN SELECT RAISE(ABORT,'Archived request'); END;
CREATE TRIGGER new_policy_need BEFORE INSERT ON needs WHEN NOT EXISTS
 (SELECT 1 FROM terms WHERE id=NEW.term AND policy_version=5 AND state='active')
 BEGIN SELECT RAISE(ABORT,'Active agreement required'); END;
CREATE TRIGGER term_changed_member AFTER UPDATE OF active,joined_at ON memberships
    WHEN NEW.active!=OLD.active OR NEW.joined_at!=OLD.joined_at
BEGIN
    UPDATE terms SET state='draft',version=version+1 WHERE circle_id=NEW.circle_id AND state IN ('proposed','ready');
END;
CREATE TRIGGER term_new_member AFTER INSERT ON memberships
BEGIN
    UPDATE terms SET state='draft',version=version+1 WHERE circle_id=NEW.circle_id AND state IN ('proposed','ready');
END;

CREATE TRIGGER schedule_close AFTER UPDATE OF state ON terms WHEN NEW.state='ended' BEGIN
 INSERT OR IGNORE INTO term_cleanup VALUES(NEW.id);
END;
CREATE INDEX open_term_needs ON needs(term) WHERE status IN ('open','draft');
CREATE INDEX subject_outcome ON needs(subject,decision,cooldown_until);
CREATE INDEX unclaimed_deadlines ON needs(deadline) WHERE status='finalized';
CREATE TRIGGER locked_archive_terms_insert BEFORE INSERT ON archive_terms
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_archive_terms_update BEFORE UPDATE ON archive_terms
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_archive_terms_delete BEFORE DELETE ON archive_terms
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_archive_needs_insert BEFORE INSERT ON archive_needs
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_archive_needs_update BEFORE UPDATE ON archive_needs
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_archive_needs_delete BEFORE DELETE ON archive_needs
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_tokens_insert BEFORE INSERT ON tokens
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_tokens_update BEFORE UPDATE ON tokens
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_tokens_delete BEFORE DELETE ON tokens
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_commitments_insert BEFORE INSERT ON commitments
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_commitments_update BEFORE UPDATE ON commitments
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_commitments_delete BEFORE DELETE ON commitments
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_exercises_insert BEFORE INSERT ON exercises
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_exercises_update BEFORE UPDATE ON exercises
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_exercises_delete BEFORE DELETE ON exercises
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_veto_evaluations_insert BEFORE INSERT ON veto_evaluations
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_veto_evaluations_update BEFORE UPDATE ON veto_evaluations
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_veto_evaluations_delete BEFORE DELETE ON veto_evaluations
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_term_declines_insert BEFORE INSERT ON term_declines
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_term_declines_update BEFORE UPDATE ON term_declines
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;
CREATE TRIGGER locked_term_declines_delete BEFORE DELETE ON term_declines
 BEGIN SELECT RAISE(ABORT,'Read-only historical evidence'); END;

ALTER TABLE participants ADD COLUMN exited INTEGER;
CREATE TABLE allowances (
 term TEXT NOT NULL, user_id TEXT NOT NULL, state TEXT NOT NULL
 CHECK(state IN ('available','reserved_for_request','spent','expired')),
 need TEXT REFERENCES needs, PRIMARY KEY(term,user_id),
 FOREIGN KEY(term,user_id) REFERENCES participants,
 CHECK((state IN ('reserved_for_request','spent'))=(need IS NOT NULL))
);
CREATE INDEX allowances_by_need ON allowances(need) WHERE need IS NOT NULL;
CREATE TRIGGER issue_allowance AFTER INSERT ON participants WHEN EXISTS
 (SELECT 1 FROM terms WHERE id=NEW.term AND policy_version=5 AND arrangement!='personal' AND state='active')
 BEGIN INSERT INTO allowances VALUES(NEW.term,NEW.user_id,'available',NULL); END;
CREATE TRIGGER protect_allowance BEFORE UPDATE ON allowances WHEN
 NEW.term!=OLD.term OR NEW.user_id!=OLD.user_id OR OLD.state IN ('spent','expired') OR
 (OLD.state='available' AND NEW.state NOT IN ('reserved_for_request','expired')) OR
 (OLD.state='reserved_for_request' AND (NEW.state='reserved_for_request' OR
  (NEW.state='spent' AND OLD.need!=NEW.need))) OR
 (NEW.need IS NOT NULL AND NOT EXISTS (SELECT 1 FROM needs WHERE id=NEW.need AND term=NEW.term AND applicant!=NEW.user_id))
 BEGIN SELECT RAISE(ABORT,'Invalid personal allowance transition'); END;
CREATE TRIGGER retain_allowance BEFORE DELETE ON allowances BEGIN SELECT RAISE(ABORT,'Keep allowance history'); END;

CREATE TABLE exit_requests (
 id TEXT PRIMARY KEY, term TEXT NOT NULL, user_id TEXT NOT NULL,
 basis TEXT NOT NULL CHECK(basis IN ('hardship','agreed termination')),
 status TEXT NOT NULL CHECK(status IN ('pending','approved','denied','expired')),
 requested INTEGER NOT NULL, reviewer TEXT REFERENCES users CHECK(reviewer!=user_id), reviewed INTEGER,
 FOREIGN KEY(term,user_id) REFERENCES participants
);
CREATE UNIQUE INDEX pending_exit ON exit_requests(term,user_id) WHERE status='pending';

CREATE TABLE vote_openings (
 need TEXT PRIMARY KEY REFERENCES needs, opened INTEGER NOT NULL, digest TEXT NOT NULL,
 grant_amount INTEGER NOT NULL, closes_at INTEGER NOT NULL, opt_out_until INTEGER NOT NULL,
 deadline INTEGER NOT NULL, fee_payer TEXT NOT NULL CHECK(fee_payer='sponsor')
);
CREATE TRIGGER lock_opening BEFORE UPDATE ON vote_openings BEGIN SELECT RAISE(ABORT,'Fixed opening'); END;
CREATE TRIGGER keep_opening BEFORE DELETE ON vote_openings BEGIN SELECT RAISE(ABORT,'Keep opening'); END;
CREATE TRIGGER timeline_fixed BEFORE UPDATE OF closes_at,opt_out_until ON needs WHEN OLD.closes_at IS NOT NULL
 BEGIN SELECT RAISE(ABORT,'Restart the ballot to change its dates'); END;
CREATE TRIGGER electorate_fixed BEFORE INSERT ON electorate WHEN EXISTS(SELECT 1 FROM vote_openings WHERE need=NEW.need)
 BEGIN SELECT RAISE(ABORT,'Frozen electorate'); END;
CREATE TRIGGER keep_voter BEFORE DELETE ON electorate BEGIN SELECT RAISE(ABORT,'Frozen electorate'); END;
CREATE TRIGGER fix_voter BEFORE UPDATE OF need,voter ON electorate BEGIN SELECT RAISE(ABORT,'Frozen electorate'); END;

ALTER TABLE notifications ADD COLUMN term_id TEXT REFERENCES terms;
ALTER TABLE notifications ADD COLUMN need_id TEXT REFERENCES needs;
CREATE TABLE deliveries (
 id TEXT PRIMARY KEY, recipient TEXT NOT NULL REFERENCES users, generated INTEGER NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('queued','delivered','failed')), attempts INTEGER NOT NULL,
 due INTEGER NOT NULL, delivered INTEGER, error TEXT
);
CREATE INDEX ready_deliveries ON deliveries(due) WHERE state='queued';
CREATE TRIGGER enqueue_notice AFTER INSERT ON notifications BEGIN
 INSERT INTO deliveries VALUES(NEW.id,NEW.user_id,NEW.created_at,'queued',0,NEW.created_at,NULL,NULL);
END;
CREATE TABLE reminders (
 need TEXT NOT NULL REFERENCES needs, phase TEXT NOT NULL, due INTEGER NOT NULL, deadline INTEGER NOT NULL,
 PRIMARY KEY(need,phase)
);
CREATE INDEX reminder_queue ON reminders(due);
CREATE TABLE test_receipts (id TEXT PRIMARY KEY REFERENCES deliveries, received INTEGER NOT NULL);

CREATE TABLE pilot_limits (
 id INTEGER PRIMARY KEY CHECK(id=1), member INTEGER NOT NULL CHECK(member>0),
 deduction INTEGER NOT NULL CHECK(deduction>0), request INTEGER NOT NULL CHECK(request>0),
 funds INTEGER NOT NULL CHECK(funds>0), outgoing INTEGER NOT NULL CHECK(outgoing>0),
 circle TEXT REFERENCES circles, starts INTEGER, ends INTEGER, seats INTEGER NOT NULL,
 model TEXT CHECK(model IN ('shared','personal','hybrid'))
);
INSERT INTO pilot_limits VALUES(1,5000000,1000000,5000000,50000000,100000000,NULL,NULL,NULL,10000,NULL);
