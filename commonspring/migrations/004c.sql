-- A term is its own pool. An empty owner denotes that term's shared fund.
-- The provider's existing movements retain the independent cash record.
CREATE TABLE term_receipts (
 id TEXT PRIMARY KEY REFERENCES source_contributions, term TEXT NOT NULL REFERENCES terms,
 owner TEXT NOT NULL REFERENCES users, amount INTEGER NOT NULL CHECK(amount>0),
 paid_at INTEGER NOT NULL, fee INTEGER NOT NULL CHECK(fee>=0)
);
CREATE INDEX receipt_period ON term_receipts(term,owner,paid_at);
CREATE TRIGGER keep_term_receipt BEFORE DELETE ON term_receipts BEGIN SELECT RAISE(ABORT,'Keep confirmed receipt'); END;
CREATE TRIGGER fix_term_receipt BEFORE UPDATE ON term_receipts BEGIN SELECT RAISE(ABORT,'Receipt is immutable'); END;

CREATE TABLE payment_orders (
 id TEXT PRIMARY KEY, term TEXT NOT NULL REFERENCES terms, need TEXT REFERENCES needs,
 owner TEXT NOT NULL REFERENCES users, amount INTEGER NOT NULL CHECK(amount>0),
 dest TEXT REFERENCES destinations, destination_version INTEGER NOT NULL,
 digest TEXT NOT NULL, created INTEGER NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('finalized','queued','submitted','uncertain','paid','cancelled','failed','reversed'))
);
CREATE UNIQUE INDEX single_order ON payment_orders(need) WHERE state NOT IN ('cancelled','failed');
CREATE INDEX order_history ON payment_orders(term,owner,created);
CREATE INDEX order_work ON payment_orders(state,created);
CREATE TRIGGER fixed_order BEFORE UPDATE OF id,term,need,owner,amount,dest,destination_version,digest,created ON payment_orders
 BEGIN SELECT RAISE(ABORT,'Review a fresh payout'); END;
CREATE TABLE order_signatures (
 transfer TEXT NOT NULL REFERENCES payment_orders, signer TEXT NOT NULL REFERENCES users,
 generation INTEGER NOT NULL, digest TEXT NOT NULL, at INTEGER NOT NULL, PRIMARY KEY(transfer,signer)
);
CREATE TRIGGER order_signatures_keep BEFORE DELETE ON order_signatures BEGIN SELECT RAISE(ABORT,'Keep approvals'); END;
CREATE TRIGGER order_signatures_fix BEFORE UPDATE ON order_signatures BEGIN SELECT RAISE(ABORT,'Approval is immutable'); END;
CREATE TABLE term_intents (
 intent TEXT PRIMARY KEY REFERENCES intents, term TEXT NOT NULL REFERENCES terms,
 transfer TEXT UNIQUE REFERENCES payment_orders
);
CREATE INDEX term_collections ON term_intents(term,intent);
CREATE TRIGGER fix_term_intent BEFORE UPDATE ON term_intents BEGIN SELECT RAISE(ABORT,'Payment binding is immutable'); END;
CREATE TRIGGER keep_term_intent BEFORE DELETE ON term_intents BEGIN SELECT RAISE(ABORT,'Keep payment binding'); END;
-- Only legacy movements can fund a legacy request. No balance is migrated.
DROP TRIGGER provider_fund_summary;
CREATE TRIGGER provider_fund_summary AFTER INSERT ON movements
 WHEN NOT EXISTS(SELECT 1 FROM term_intents WHERE intent=NEW.intent) BEGIN
 INSERT INTO fund_summary VALUES((SELECT circle_id FROM intents WHERE id=NEW.intent),NEW.gross-NEW.fee,CASE WHEN NEW.kind='collection' THEN NEW.gross ELSE 0 END,CASE WHEN NEW.kind='payout' THEN -NEW.gross ELSE 0 END,NEW.fee,CASE WHEN NEW.kind IN ('refund','return') THEN NEW.gross ELSE 0 END)
 ON CONFLICT(circle_id) DO UPDATE SET cash=cash+excluded.cash,collected=collected+excluded.collected,paid=paid+excluded.paid,fees=fees+excluded.fees,corrected=corrected+excluded.corrected;
END;
CREATE TABLE money_commands (
 owner TEXT NOT NULL REFERENCES users, reference TEXT NOT NULL, operation TEXT NOT NULL,
 subject TEXT NOT NULL, amount INTEGER NOT NULL, result TEXT NOT NULL, at INTEGER NOT NULL,
 PRIMARY KEY(owner,reference)
);
CREATE INDEX money_rate ON money_commands(owner,operation,at);

CREATE TABLE ownership_entries (
 event TEXT NOT NULL, term TEXT NOT NULL REFERENCES terms, owner TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('deposit','refund','own','gift','grant','settlement','unallocated_fee')),
 amount INTEGER NOT NULL CHECK(amount!=0), source TEXT NOT NULL, created INTEGER NOT NULL,
 PRIMARY KEY(event,owner,kind)
);
CREATE TRIGGER fix_ownership BEFORE UPDATE ON ownership_entries BEGIN SELECT RAISE(ABORT,'Ownership entries are append-only'); END;
CREATE TRIGGER keep_ownership BEFORE DELETE ON ownership_entries BEGIN SELECT RAISE(ABORT,'Ownership entries are append-only'); END;
CREATE INDEX statement_lines ON ownership_entries(term,owner,created);
CREATE INDEX original_lines ON ownership_entries(source,owner);
CREATE TABLE ownership_totals (
 term TEXT NOT NULL, owner TEXT NOT NULL, balance INTEGER NOT NULL,
 gifts_paid INTEGER NOT NULL, withdrawn INTEGER NOT NULL, PRIMARY KEY(term,owner)
);
CREATE TRIGGER update_ownership AFTER INSERT ON ownership_entries BEGIN
 INSERT INTO ownership_totals VALUES(NEW.term,NEW.owner,NEW.amount,
    CASE WHEN NEW.kind='gift' THEN -NEW.amount ELSE 0 END,
    CASE WHEN NEW.kind IN ('own','settlement') THEN -NEW.amount ELSE 0 END)
 ON CONFLICT(term,owner) DO UPDATE SET balance=balance+excluded.balance,
    gifts_paid=gifts_paid+excluded.gifts_paid, withdrawn=withdrawn+excluded.withdrawn;
END;

CREATE TABLE allocations (
 id TEXT PRIMARY KEY, term TEXT NOT NULL REFERENCES terms, need TEXT REFERENCES needs,
 owner TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('own','gift','grant','settlement')),
 amount INTEGER NOT NULL CHECK(amount>0), created INTEGER NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('reserved','finalized','submitted','uncertain','paid','released','reversed')),
 transfer TEXT REFERENCES payment_orders,
 CHECK((kind='grant')=(owner='')), CHECK((kind='settlement')=(need IS NULL))
);
CREATE UNIQUE INDEX one_allocation ON allocations(need,owner) WHERE state!='released';
CREATE INDEX by_transfer ON allocations(transfer);
CREATE INDEX by_need ON allocations(need,state);
CREATE INDEX by_owner ON allocations(term,owner,created);
CREATE INDEX reserved_source ON allocations(term,owner,state) WHERE state IN ('reserved','finalized','submitted','uncertain');
CREATE INDEX unsettled ON allocations(state,term);
CREATE TRIGGER require_funds BEFORE INSERT ON allocations BEGIN
 SELECT CASE WHEN NEW.amount+COALESCE((SELECT SUM(amount) FROM allocations WHERE term=NEW.term
    AND owner=NEW.owner AND state IN ('reserved','finalized','submitted','uncertain')),0)
    + CASE WHEN NEW.owner='' THEN (SELECT reserve FROM terms WHERE id=NEW.term) ELSE 0 END
    > COALESCE((SELECT balance FROM ownership_totals WHERE term=NEW.term AND owner=NEW.owner),0)
 THEN RAISE(ABORT,'Insufficient available funds') END;
 SELECT CASE WHEN NEW.need IS NOT NULL AND NOT EXISTS(SELECT 1 FROM needs n
    WHERE n.id=NEW.need AND n.term=NEW.term AND n.target>=NEW.amount+COALESCE(
    (SELECT SUM(amount) FROM allocations WHERE need=n.id AND state!='released'),0)
    AND (NEW.kind='grant' AND NEW.amount=n.grant_amount OR NEW.kind='own' AND NEW.owner=n.applicant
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
CREATE TRIGGER release_departure AFTER UPDATE OF departed ON participants
 WHEN OLD.departed IS NULL AND NEW.departed IS NOT NULL BEGIN
 UPDATE allocations SET state='released' WHERE term=NEW.term AND owner=NEW.user_id
    AND kind='gift' AND state='reserved';
END;
-- Credential replacement and steward rotation stale pending signatures even
-- if the same person reenrolls or later regains the same office.
CREATE TABLE invalid_orders (
 transfer TEXT PRIMARY KEY REFERENCES payment_orders, reason TEXT NOT NULL
);
CREATE INDEX signatures_by_account ON order_signatures(signer,transfer);
CREATE TRIGGER credential_rotation AFTER INSERT ON ops_log
 WHEN NEW.action='credentials changed' BEGIN
 INSERT OR IGNORE INTO invalid_orders SELECT o.id,'credentials changed' FROM payment_orders o
 WHERE o.state IN ('finalized','queued') AND (o.owner=NEW.actor OR o.id IN
 (SELECT transfer FROM order_signatures WHERE signer=NEW.actor));
END;
CREATE TRIGGER payment_authority_rotation AFTER UPDATE OF active,role ON memberships
 WHEN (OLD.role='steward' OR NEW.role='steward') AND (OLD.active!=NEW.active OR OLD.role!=NEW.role) BEGIN
 INSERT OR IGNORE INTO invalid_orders SELECT o.id,'stewards changed' FROM payment_orders o JOIN terms t ON o.term=t.id
 WHERE t.circle_id=NEW.circle_id AND o.state IN ('finalized','queued');
END;
CREATE TRIGGER order_approval_cap BEFORE INSERT ON order_signatures WHEN
 (SELECT COUNT(*) FROM order_signatures WHERE transfer=NEW.transfer)>=2 OR
 NOT EXISTS(SELECT 1 FROM payment_orders WHERE id=NEW.transfer AND state='finalized'
            AND digest=NEW.digest AND owner!=NEW.signer)
 BEGIN SELECT RAISE(ABORT,'Independent approval required'); END;
CREATE TRIGGER no_reopen_source BEFORE UPDATE ON allocations WHEN
 OLD.state IN ('released','reversed') OR (OLD.state='paid' AND NEW.state!='reversed') OR
 (OLD.transfer IS NOT NULL AND (NEW.transfer IS NOT OLD.transfer OR NEW.state='reserved'))
 BEGIN SELECT RAISE(ABORT,'Do not reuse a closed allocation'); END;
CREATE TRIGGER no_reopen_payment BEFORE UPDATE OF state ON payment_orders WHEN
 OLD.state IN ('failed','cancelled','reversed') OR (OLD.state='paid' AND NEW.state!='reversed') OR
 (OLD.state IN ('submitted','uncertain') AND NEW.state NOT IN ('submitted','uncertain','paid','failed'))
 BEGIN SELECT RAISE(ABORT,'Do not reopen this payment'); END;
CREATE INDEX unbacked_sources ON ownership_totals(balance) WHERE balance<0;
CREATE INDEX legacy_shortfalls ON fund_summary(cash) WHERE cash<0;
CREATE INDEX payment_review_queue ON payment_orders(term,(state IN ('finalized','queued')),created);
CREATE INDEX pending_receipts_by_owner ON intents(owner,state) WHERE kind='collection';
