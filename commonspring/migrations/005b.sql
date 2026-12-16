-- Personal titles include committed funds. A zero-cash entry can change the
-- encumbrance of a title, but cannot create money.
DROP TRIGGER update_ownership;
DROP TRIGGER fix_ownership;
DROP TRIGGER keep_ownership;
DROP INDEX statement_lines;
DROP INDEX original_lines;
ALTER TABLE ownership_totals ADD COLUMN committed INTEGER NOT NULL DEFAULT 0;
CREATE INDEX member_accounts ON ownership_totals(owner,term);
ALTER TABLE ownership_entries RENAME TO previous_entries;
CREATE TABLE ownership_entries (
 event TEXT NOT NULL, term TEXT NOT NULL REFERENCES terms, owner TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('deposit','refund','own','gift','grant','settlement','unallocated_fee',
                                    'commit','release','move','received')),
 amount INTEGER NOT NULL, source TEXT NOT NULL, created INTEGER NOT NULL,
 locked INTEGER NOT NULL DEFAULT 0, CHECK(amount!=0 OR locked!=0),
 PRIMARY KEY(event,term,owner,kind)
);
INSERT INTO ownership_entries SELECT *,0 FROM previous_entries;
DROP TABLE previous_entries;
CREATE TRIGGER fix_ownership BEFORE UPDATE ON ownership_entries BEGIN SELECT RAISE(ABORT,'Ownership entries are append-only'); END;
CREATE TRIGGER keep_ownership BEFORE DELETE ON ownership_entries BEGIN SELECT RAISE(ABORT,'Ownership entries are append-only'); END;
CREATE INDEX statement_lines ON ownership_entries(term,owner,created);
CREATE INDEX original_lines ON ownership_entries(source,owner);
CREATE TRIGGER update_ownership AFTER INSERT ON ownership_entries BEGIN
 INSERT INTO ownership_totals VALUES(NEW.term,NEW.owner,NEW.amount,
    CASE WHEN NEW.kind='gift' THEN -NEW.amount ELSE 0 END,
    CASE WHEN NEW.kind IN ('own','settlement') THEN -NEW.amount ELSE 0 END,NEW.locked)
 ON CONFLICT(term,owner) DO UPDATE SET balance=balance+excluded.balance,
    gifts_paid=gifts_paid+excluded.gifts_paid, withdrawn=withdrawn+excluded.withdrawn,
    committed=committed+excluded.committed;
END;
CREATE TRIGGER named_title BEFORE INSERT ON ownership_entries
 WHEN (SELECT policy_version FROM terms WHERE id=NEW.term)=5 AND NEW.owner!='#fee'
 AND NOT EXISTS(SELECT 1 FROM participants WHERE term=NEW.term AND user_id=NEW.owner)
 BEGIN SELECT RAISE(ABORT,'A member title is required'); END;
CREATE TABLE topups(id TEXT PRIMARY KEY);
CREATE TRIGGER topups_fixed BEFORE UPDATE ON topups BEGIN SELECT RAISE(ABORT,'Fixed top-up treatment'); END;
CREATE TRIGGER topups_kept BEFORE DELETE ON topups BEGIN SELECT RAISE(ABORT,'Fixed top-up treatment'); END;
CREATE TABLE assessments (
 need TEXT NOT NULL REFERENCES needs, owner TEXT NOT NULL REFERENCES users, ordinal INTEGER NOT NULL,
 baseline INTEGER NOT NULL CHECK(baseline>=0), amount INTEGER NOT NULL CHECK(amount BETWEEN 0 AND baseline),
 PRIMARY KEY(need,owner), UNIQUE(need,ordinal)
);
CREATE TRIGGER assessment_fixed BEFORE UPDATE ON assessments BEGIN SELECT RAISE(ABORT,'Frozen assessment'); END;
CREATE TRIGGER assessment_kept BEFORE DELETE ON assessments BEGIN SELECT RAISE(ABORT,'Frozen assessment'); END;

-- Keep old ownerless grants verbatim. All new grants require an attributed
-- assessment. A member can also contribute a separately authorized gift.
DROP TRIGGER release_departure;
DROP TRIGGER require_funds;
DROP TRIGGER fixed_allocation;
DROP TRIGGER keep_allocation;
DROP TRIGGER protect_allocation;
DROP TRIGGER no_reopen_source;
DROP INDEX one_allocation;
DROP INDEX by_transfer;
DROP INDEX by_need;
DROP INDEX by_owner;
DROP INDEX reserved_source;
DROP INDEX unsettled;
ALTER TABLE allocations RENAME TO old_allocations;
CREATE TABLE allocations (
 id TEXT PRIMARY KEY, term TEXT NOT NULL REFERENCES terms, need TEXT REFERENCES needs,
 owner TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('own','gift','grant','settlement')),
 amount INTEGER NOT NULL CHECK(amount>0), created INTEGER NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('reserved','finalized','submitted','uncertain','paid','released','reversed')),
 transfer TEXT REFERENCES payment_orders,
 CHECK((kind='settlement')=(need IS NULL))
);
INSERT INTO allocations SELECT * FROM old_allocations;
DROP TABLE old_allocations;
CREATE UNIQUE INDEX one_allocation ON allocations(need,owner,kind) WHERE state!='released';
CREATE INDEX by_transfer ON allocations(transfer);
CREATE INDEX by_need ON allocations(need,state);
CREATE INDEX by_owner ON allocations(term,owner,created);
CREATE INDEX reserved_source ON allocations(term,owner,state) WHERE state IN ('reserved','finalized','submitted','uncertain');
CREATE INDEX unsettled ON allocations(state,term);
CREATE TRIGGER require_funds BEFORE INSERT ON allocations BEGIN
 SELECT CASE WHEN NEW.state!='reserved' OR NEW.owner='' OR
    NOT EXISTS(SELECT 1 FROM terms WHERE id=NEW.term AND policy_version=5)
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
CREATE TRIGGER fixed_allocation BEFORE UPDATE OF id,term,need,owner,kind,amount,created ON allocations
 BEGIN SELECT RAISE(ABORT,'Replace commitments explicitly'); END;
CREATE TRIGGER keep_allocation BEFORE DELETE ON allocations BEGIN SELECT RAISE(ABORT,'Keep allocation history'); END;
CREATE TRIGGER protect_allocation BEFORE UPDATE OF state ON allocations
 WHEN OLD.state IN ('submitted','uncertain') AND NEW.state='released' AND NOT EXISTS (
 SELECT 1 FROM term_intents x JOIN intents i ON i.id=x.intent WHERE x.transfer=OLD.transfer AND i.state='failed')
 BEGIN SELECT RAISE(ABORT,'Retain submitted funds'); END;
CREATE TRIGGER release_departure AFTER UPDATE OF departed,exited ON participants
 WHEN (OLD.departed IS NULL AND NEW.departed IS NOT NULL) OR (OLD.exited IS NULL AND NEW.exited IS NOT NULL) BEGIN
 UPDATE allocations SET state='released' WHERE term=NEW.term AND owner=NEW.user_id
    AND kind='gift' AND state='reserved';
END;
CREATE TRIGGER no_reopen_source BEFORE UPDATE ON allocations WHEN
 OLD.state IN ('released','reversed') OR (OLD.state='paid' AND NEW.state!='reversed') OR
 (OLD.transfer IS NOT NULL AND (NEW.transfer IS NOT OLD.transfer OR NEW.state='reserved'))
 BEGIN SELECT RAISE(ABORT,'Do not reuse a closed allocation'); END;

ALTER TABLE payment_orders ADD COLUMN fee_cap INTEGER NOT NULL DEFAULT 0 CHECK(fee_cap>=0);
ALTER TABLE payment_orders ADD COLUMN destination TEXT NOT NULL DEFAULT 'bank' CHECK(destination IN ('wallet','bank'));
CREATE TRIGGER fixed_terms BEFORE UPDATE OF fee_cap,destination ON payment_orders
 BEGIN SELECT RAISE(ABORT,'Review a fresh payout'); END;

-- Independent sponsor funds, never part of a member balance.
CREATE TABLE sponsor_entries (
 event TEXT PRIMARY KEY, transfer TEXT REFERENCES payment_orders, amount INTEGER NOT NULL,
 at INTEGER NOT NULL, CHECK((transfer IS NULL AND amount>0) OR (transfer IS NOT NULL AND amount<0))
);
CREATE INDEX charges_by_order ON sponsor_entries(transfer);
CREATE TRIGGER sponsor_fixed BEFORE UPDATE ON sponsor_entries BEGIN SELECT RAISE(ABORT,'Append fee evidence'); END;
CREATE TRIGGER sponsor_kept BEFORE DELETE ON sponsor_entries BEGIN SELECT RAISE(ABORT,'Append fee evidence'); END;
-- Each child is independently claimed and looked up. Parent payout cannot
-- be attempted unless every claim has separately confirmed, bound evidence.
CREATE TABLE source_claims(
 id TEXT PRIMARY KEY, transfer TEXT NOT NULL REFERENCES payment_orders,
 allocation TEXT NOT NULL UNIQUE REFERENCES allocations, binding TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('prepared','unknown','secured','failed','released','captured')),
 proof TEXT
);
CREATE INDEX source_batch ON source_claims(transfer,state);
CREATE TRIGGER claim_fixed BEFORE UPDATE OF id,transfer,allocation,binding ON source_claims
 BEGIN SELECT RAISE(ABORT,'Fixed source reference'); END;
CREATE TRIGGER claim_kept BEFORE DELETE ON source_claims BEGIN SELECT RAISE(ABORT,'Keep source evidence'); END;
CREATE TABLE claim_events (
 id INTEGER PRIMARY KEY, claim TEXT NOT NULL REFERENCES source_claims, state TEXT NOT NULL,
 proof TEXT, at INTEGER NOT NULL
);
CREATE TRIGGER claim_events_fixed BEFORE UPDATE ON claim_events BEGIN SELECT RAISE(ABORT,'Fixed evidence'); END;
CREATE TRIGGER claim_events_kept BEFORE DELETE ON claim_events BEGIN SELECT RAISE(ABORT,'Keep source evidence'); END;
CREATE TABLE batch_dispatch(transfer TEXT PRIMARY KEY REFERENCES payment_orders, at INTEGER NOT NULL);
CREATE TRIGGER dispatch_fixed BEFORE UPDATE ON batch_dispatch BEGIN SELECT RAISE(ABORT,'Fixed dispatch'); END;
CREATE TRIGGER dispatch_kept BEFORE DELETE ON batch_dispatch BEGIN SELECT RAISE(ABORT,'Keep dispatch evidence'); END;

CREATE TRIGGER claim_progress BEFORE UPDATE OF state ON source_claims
 WHEN NOT (NEW.state=OLD.state OR OLD.state='prepared' AND NEW.state='unknown'
 OR OLD.state='unknown' AND NEW.state IN ('secured','released','failed')
 OR OLD.state='secured' AND NEW.state IN ('captured','released'))
 BEGIN SELECT RAISE(ABORT,'Source result is terminal'); END;
CREATE TRIGGER dispatch_manifest BEFORE INSERT ON batch_dispatch
 WHEN NOT EXISTS(SELECT 1 FROM payment_orders WHERE id=NEW.transfer AND state='uncertain')
 OR EXISTS (SELECT 1 FROM allocations a LEFT JOIN source_claims sc ON sc.allocation=a.id
    WHERE a.transfer=NEW.transfer AND (sc.state IS NOT 'secured' OR sc.transfer IS NOT NEW.transfer))
 OR (SELECT COALESCE(SUM(amount),0) FROM allocations WHERE transfer=NEW.transfer)
    !=(SELECT amount FROM payment_orders WHERE id=NEW.transfer)
 BEGIN SELECT RAISE(ABORT,'Secure every source before sending'); END;

-- A parent waiting for source confirmations has not crossed the payout
-- boundary yet. Invalidate changes during this interval, even if reversed.
CREATE TRIGGER pending_batch_credentials AFTER INSERT ON ops_log
 WHEN NEW.action='credentials changed' BEGIN
 INSERT OR IGNORE INTO invalid_orders SELECT o.id,'credentials changed' FROM payment_orders o
 WHERE o.state IN ('finalized','queued','uncertain')
 AND NOT EXISTS(SELECT 1 FROM batch_dispatch b WHERE b.transfer=o.id)
 AND (o.owner=NEW.actor OR EXISTS(SELECT 1 FROM order_signatures s WHERE s.transfer=o.id AND s.signer=NEW.actor)
 OR EXISTS(SELECT 1 FROM allocations a WHERE a.transfer=o.id AND a.kind='gift' AND a.owner=NEW.actor));
END;
CREATE TRIGGER pending_batch_authority AFTER UPDATE OF active,role ON memberships
 WHEN (OLD.role='steward' OR NEW.role='steward') AND (OLD.active!=NEW.active OR OLD.role!=NEW.role) BEGIN
 INSERT OR IGNORE INTO invalid_orders SELECT o.id,'stewards changed' FROM payment_orders o JOIN terms t ON o.term=t.id
 WHERE t.circle_id=NEW.circle_id AND o.state='uncertain'
 AND NOT EXISTS(SELECT 1 FROM batch_dispatch b WHERE b.transfer=o.id);
END;
CREATE TRIGGER pending_batch_participant AFTER UPDATE OF departed,exited ON participants
 WHEN NEW.departed IS NOT OLD.departed OR NEW.exited IS NOT OLD.exited BEGIN
 INSERT OR IGNORE INTO invalid_orders SELECT o.id,'participation changed' FROM payment_orders o
 WHERE o.term=NEW.term AND o.state IN ('finalized','queued','uncertain')
 AND NOT EXISTS(SELECT 1 FROM batch_dispatch b WHERE b.transfer=o.id) AND
 ((o.owner=NEW.user_id AND o.need IS NOT NULL)
 OR EXISTS(SELECT 1 FROM order_signatures s WHERE s.transfer=o.id AND s.signer=NEW.user_id)
 OR EXISTS(SELECT 1 FROM allocations a WHERE a.transfer=o.id AND a.kind='gift' AND a.owner=NEW.user_id));
END;

-- Mark compensation before attempting any child release. Once this branch
-- wins the writer lock a parent send can never be claimed, even after a crash.
CREATE TABLE batch_cancellations(transfer TEXT PRIMARY KEY REFERENCES payment_orders, at INTEGER NOT NULL);
CREATE TRIGGER no_compensate_after_dispatch BEFORE INSERT ON batch_cancellations
 WHEN EXISTS(SELECT 1 FROM batch_dispatch WHERE transfer=NEW.transfer)
 BEGIN SELECT RAISE(ABORT,'Parent payout already claimed'); END;
CREATE TRIGGER no_dispatch_after_compensation BEFORE INSERT ON batch_dispatch
 WHEN EXISTS(SELECT 1 FROM batch_cancellations WHERE transfer=NEW.transfer)
 BEGIN SELECT RAISE(ABORT,'Batch cancellation already claimed'); END;
CREATE TRIGGER cancellation_fixed BEFORE UPDATE ON batch_cancellations BEGIN SELECT RAISE(ABORT,'Fixed cancellation'); END;
CREATE TRIGGER cancellation_kept BEFORE DELETE ON batch_cancellations BEGIN SELECT RAISE(ABORT,'Keep cancellation evidence'); END;
