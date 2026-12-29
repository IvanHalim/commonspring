-- Rebuild only the parent. No accepted text, amounts or evidence are updated.
-- Use legacy_alter_table and FK validation inside the upgrade transaction.
CREATE TABLE terms6 (
    id TEXT PRIMARY KEY, circle_id TEXT NOT NULL REFERENCES circles,
    version INTEGER NOT NULL CHECK(version>0),
    created INTEGER NOT NULL, expires INTEGER NOT NULL, starts INTEGER NOT NULL,
    ends INTEGER NOT NULL CHECK(ends>starts), activated INTEGER, ended INTEGER,
    state TEXT NOT NULL CHECK(state IN ('draft','proposed','ready','active','ended','cancelled','expired')),
    arrangement TEXT NOT NULL CHECK(arrangement IN ('shared','personal','hybrid')),
    personal_pct INTEGER NOT NULL, reserve INTEGER NOT NULL CHECK(reserve>=0),
    monthly INTEGER NOT NULL CHECK(monthly>=0), grant_cap INTEGER NOT NULL CHECK(grant_cap>0),
    policy_version INTEGER NOT NULL DEFAULT 5 CHECK(policy_version IN (4,5,6)), urgent INTEGER NOT NULL CHECK(urgent IN (0,1)),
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
INSERT INTO terms6 SELECT * FROM terms;
DROP TABLE terms;
ALTER TABLE terms6 RENAME TO terms;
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

CREATE TRIGGER enforce_new_policy BEFORE INSERT ON terms WHEN NEW.policy_version NOT IN (5,6)
 BEGIN SELECT RAISE(ABORT,'Legacy terms are read only'); END;
CREATE TRIGGER schedule_close AFTER UPDATE OF state ON terms WHEN NEW.state='ended' BEGIN
 INSERT OR IGNORE INTO term_cleanup VALUES(NEW.id);
END;
DROP TRIGGER new_policy_need;
CREATE TRIGGER new_policy_need BEFORE INSERT ON needs WHEN NOT EXISTS
 (SELECT 1 FROM terms WHERE id=NEW.term AND policy_version IN (5,6) AND state='active')
 BEGIN SELECT RAISE(ABORT,'Active agreement required'); END;
DROP TRIGGER issue_allowance;
CREATE TRIGGER issue_allowance AFTER INSERT ON participants WHEN EXISTS
 (SELECT 1 FROM terms WHERE id=NEW.term AND policy_version IN (5,6) AND arrangement!='personal' AND state='active')
 BEGIN INSERT INTO allowances VALUES(NEW.term,NEW.user_id,'available',NULL); END;
DROP TRIGGER named_title;
CREATE TRIGGER named_title BEFORE INSERT ON ownership_entries
 WHEN (SELECT policy_version FROM terms WHERE id=NEW.term) IN (5,6) AND NEW.owner!='#fee'
 AND NOT EXISTS(SELECT 1 FROM participants WHERE term=NEW.term AND user_id=NEW.owner)
 BEGIN SELECT RAISE(ABORT,'A member title is required'); END;
DROP TRIGGER require_funds;
CREATE TRIGGER require_funds BEFORE INSERT ON allocations BEGIN
 SELECT CASE WHEN NEW.state!='reserved' OR NEW.owner='' OR
    NOT EXISTS(SELECT 1 FROM terms WHERE id=NEW.term AND policy_version IN (5,6))
    OR NEW.amount+COALESCE((SELECT SUM(amount) FROM allocations WHERE term=NEW.term
    AND owner=NEW.owner AND (kind='grant')=(NEW.kind='grant')
    AND state IN ('reserved','finalized','submitted','uncertain')),0)
    > COALESCE((SELECT CASE WHEN NEW.kind='grant' THEN committed ELSE balance-committed END
       FROM ownership_totals WHERE term=NEW.term AND owner=NEW.owner),0)
 THEN RAISE(ABORT,'Insufficient available funds') END;
 SELECT CASE WHEN NEW.need IS NOT NULL AND NOT EXISTS(SELECT 1 FROM needs n
    WHERE n.id=NEW.need AND n.term=NEW.term AND n.target>=NEW.amount+COALESCE(
    (SELECT SUM(amount) FROM allocations WHERE need=n.id AND state!='released'),0)
    AND (NEW.kind='grant' AND EXISTS(SELECT 1 FROM assessments a WHERE a.need=n.id
    AND a.owner=NEW.owner AND a.amount=NEW.amount) OR NEW.kind='own' AND NEW.owner=n.applicant
    AND NEW.amount=n.own OR NEW.kind='gift' AND NEW.owner!=n.applicant))
 THEN RAISE(ABORT,'Invalid funding source or target') END;
END;
DROP TRIGGER payment_authority_rotation;
CREATE TRIGGER payment_authority_rotation AFTER UPDATE OF active,role ON memberships
 WHEN (OLD.role='steward' OR NEW.role='steward') AND (OLD.active!=NEW.active OR OLD.role!=NEW.role) BEGIN
 INSERT OR IGNORE INTO invalid_orders SELECT o.id,'stewards changed' FROM payment_orders o JOIN terms t ON o.term=t.id
 WHERE t.policy_version!=6 AND t.circle_id=NEW.circle_id AND o.state IN ('finalized','queued');
END;
DROP TRIGGER pending_batch_authority;
CREATE TRIGGER pending_batch_authority AFTER UPDATE OF active,role ON memberships
 WHEN (OLD.role='steward' OR NEW.role='steward') AND (OLD.active!=NEW.active OR OLD.role!=NEW.role) BEGIN
 INSERT OR IGNORE INTO invalid_orders SELECT o.id,'stewards changed' FROM payment_orders o JOIN terms t ON o.term=t.id
 WHERE t.policy_version!=6 AND t.circle_id=NEW.circle_id AND o.state='uncertain'
 AND NOT EXISTS(SELECT 1 FROM batch_dispatch b WHERE b.transfer=o.id);
END;
DROP TRIGGER pending_batch_participant;
CREATE TRIGGER pending_batch_participant AFTER UPDATE OF departed,exited ON participants
 WHEN NEW.departed IS NOT OLD.departed OR NEW.exited IS NOT OLD.exited BEGIN
 INSERT OR IGNORE INTO invalid_orders SELECT o.id,'participation changed' FROM payment_orders o
 WHERE (SELECT policy_version FROM terms WHERE id=NEW.term)!=6 AND o.term=NEW.term AND o.state IN ('finalized','queued','uncertain')
 AND NOT EXISTS(SELECT 1 FROM batch_dispatch b WHERE b.transfer=o.id) AND
 ((o.owner=NEW.user_id AND o.need IS NOT NULL)
 OR EXISTS(SELECT 1 FROM order_signatures s WHERE s.transfer=o.id AND s.signer=NEW.user_id)
 OR EXISTS(SELECT 1 FROM allocations a WHERE a.transfer=o.id AND a.kind='gift' AND a.owner=NEW.user_id));
END;

-- A withdrawn authority cannot return by regaining a role. Keep the signatures.
CREATE TABLE revoked_signatures (
 transfer TEXT NOT NULL, signer TEXT NOT NULL, reason TEXT NOT NULL,
 PRIMARY KEY(transfer,signer), FOREIGN KEY(transfer,signer) REFERENCES order_signatures
);
CREATE TRIGGER fair_role_change AFTER UPDATE OF active,role ON memberships
 WHEN OLD.active AND OLD.role='steward' AND (NOT NEW.active OR NEW.role!='steward') BEGIN
 INSERT OR IGNORE INTO revoked_signatures
 SELECT s.transfer,s.signer,'steward lost authority' FROM order_signatures s
 JOIN payment_orders o ON o.id=s.transfer JOIN terms t ON t.id=o.term
 WHERE s.signer=NEW.user_id AND t.circle_id=NEW.circle_id AND t.policy_version=6
 AND o.state IN ('finalized','queued','uncertain')
 AND NOT EXISTS(SELECT 1 FROM batch_dispatch WHERE transfer=o.id);
END;
DROP TRIGGER order_approval_cap;
CREATE TRIGGER order_approval_cap BEFORE INSERT ON order_signatures WHEN
 (SELECT COUNT(*) FROM order_signatures s WHERE transfer=NEW.transfer
 AND NOT EXISTS(SELECT 1 FROM revoked_signatures r WHERE r.transfer=s.transfer AND r.signer=s.signer))>=2 OR
 NOT EXISTS(SELECT 1 FROM payment_orders WHERE id=NEW.transfer AND state='finalized'
            AND digest=NEW.digest AND owner!=NEW.signer)
 BEGIN SELECT RAISE(ABORT,'Independent approval required'); END;

CREATE TABLE fair_plans (
 need TEXT PRIMARY KEY REFERENCES needs, common_share INTEGER NOT NULL CHECK(common_share>0),
 funders INTEGER NOT NULL CHECK(funders>0), required_yes INTEGER NOT NULL CHECK(required_yes>0),
 binding TEXT NOT NULL, snapshot TEXT NOT NULL, created INTEGER NOT NULL
);
CREATE TRIGGER fair_assessment BEFORE INSERT ON assessments
 WHEN EXISTS(SELECT 1 FROM needs n JOIN terms t ON n.term=t.id WHERE n.id=NEW.need AND t.policy_version=6)
 AND NOT EXISTS(SELECT 1 FROM fair_plans f JOIN needs n ON f.need=n.id WHERE n.id=NEW.need
 AND n.applicant!=NEW.owner AND f.common_share=NEW.amount AND NEW.amount=NEW.baseline
 AND NEW.ordinal>=0 AND NEW.ordinal<f.funders)
 BEGIN SELECT RAISE(ABORT,'Equal non-requester assessment required'); END;
CREATE TABLE fair_offers (
 digest TEXT PRIMARY KEY, need TEXT NOT NULL REFERENCES needs, beneficiary TEXT NOT NULL REFERENCES users,
 amount INTEGER NOT NULL CHECK(amount>0), destination_version INTEGER NOT NULL, suffix TEXT,
 plan TEXT NOT NULL, issued INTEGER NOT NULL, deadline INTEGER NOT NULL CHECK(deadline>issued)
);
CREATE INDEX fair_offer_history ON fair_offers(need,issued);
CREATE TABLE fair_responses (
 digest TEXT PRIMARY KEY REFERENCES fair_offers, actor TEXT NOT NULL REFERENCES users,
 accepted INTEGER NOT NULL CHECK(accepted IN (0,1)), at INTEGER NOT NULL
);
CREATE TRIGGER fair_consent BEFORE INSERT ON fair_responses WHEN NOT EXISTS
 (SELECT 1 FROM fair_offers WHERE digest=NEW.digest AND beneficiary=NEW.actor AND NEW.at>=issued AND NEW.at<deadline)
 BEGIN SELECT RAISE(ABORT,'A timely recipient response is required'); END;
CREATE TABLE fair_settlements (
 transfer TEXT PRIMARY KEY REFERENCES payment_orders, settled INTEGER NOT NULL, recorded INTEGER NOT NULL
);
CREATE TABLE fair_blocks (
 need TEXT NOT NULL REFERENCES needs, reason TEXT NOT NULL, at INTEGER NOT NULL, deadline INTEGER NOT NULL,
 PRIMARY KEY(need,reason)
);
CREATE TRIGGER fair_plans_UPDATE BEFORE UPDATE ON fair_plans BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
CREATE TRIGGER fair_plans_DELETE BEFORE DELETE ON fair_plans BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
CREATE TRIGGER fair_offers_UPDATE BEFORE UPDATE ON fair_offers BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
CREATE TRIGGER fair_offers_DELETE BEFORE DELETE ON fair_offers BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
CREATE TRIGGER fair_responses_UPDATE BEFORE UPDATE ON fair_responses BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
CREATE TRIGGER fair_responses_DELETE BEFORE DELETE ON fair_responses BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
CREATE TRIGGER fair_settlements_UPDATE BEFORE UPDATE ON fair_settlements BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
CREATE TRIGGER fair_settlements_DELETE BEFORE DELETE ON fair_settlements BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
CREATE TRIGGER fair_blocks_UPDATE BEFORE UPDATE ON fair_blocks BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
CREATE TRIGGER fair_blocks_DELETE BEFORE DELETE ON fair_blocks BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
CREATE TRIGGER revoked_signatures_UPDATE BEFORE UPDATE ON revoked_signatures BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
CREATE TRIGGER revoked_signatures_DELETE BEFORE DELETE ON revoked_signatures BEGIN SELECT RAISE(ABORT,'Retain authorization history'); END;
-- Reappointment cannot revive an earlier verification.
CREATE TABLE invalid_verifications (
 event INTEGER PRIMARY KEY REFERENCES need_events, reason TEXT NOT NULL
);
CREATE TRIGGER fair_lost_verifier AFTER UPDATE OF active,role ON memberships
 WHEN OLD.active AND OLD.role='steward' AND (NOT NEW.active OR NEW.role!='steward') BEGIN
 INSERT OR IGNORE INTO invalid_verifications
 SELECT e.id,'steward lost authority' FROM need_events e JOIN needs n ON n.id=e.need
 JOIN terms t ON t.id=n.term WHERE t.policy_version=6 AND t.circle_id=NEW.circle_id
 AND e.actor=NEW.user_id AND e.event='verify' AND n.status IN ('open','finalized');
END;
CREATE TRIGGER invalid_verification_fixed BEFORE UPDATE ON invalid_verifications
 BEGIN SELECT RAISE(ABORT,'Retain invalidated verification'); END;
CREATE TRIGGER invalid_verification_kept BEFORE DELETE ON invalid_verifications
 BEGIN SELECT RAISE(ABORT,'Retain invalidated verification'); END;
