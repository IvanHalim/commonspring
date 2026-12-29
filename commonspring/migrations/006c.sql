-- Local appointments are separate from circle roles. Migration appoints nobody.
CREATE TABLE independent_staff (
 circle TEXT NOT NULL REFERENCES circles, duty TEXT NOT NULL CHECK(duty IN
 ('primary','backup','appeal','settlement1','settlement2')),
 actor TEXT NOT NULL REFERENCES users, appointed INTEGER NOT NULL,
 available INTEGER NOT NULL DEFAULT 1 CHECK(available IN (0,1)),
 PRIMARY KEY(circle,duty), UNIQUE(circle,actor)
);
CREATE TRIGGER staff_identity BEFORE UPDATE OF circle,duty,actor,appointed ON independent_staff
 BEGIN SELECT RAISE(ABORT,'Fixed appointment'); END;
CREATE TRIGGER staff_retained BEFORE DELETE ON independent_staff
 BEGIN SELECT RAISE(ABORT,'Keep appointment history'); END;
CREATE TABLE review_access (
 id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases, actor TEXT NOT NULL REFERENCES users,
 role TEXT NOT NULL, action TEXT NOT NULL, at INTEGER NOT NULL, expires INTEGER
);
CREATE INDEX scoped_access ON review_access(case_id,actor,role,action,id);
CREATE TRIGGER immutable_access BEFORE UPDATE ON review_access BEGIN SELECT RAISE(ABORT,'Fixed access evidence'); END;
CREATE TRIGGER keep_access BEFORE DELETE ON review_access BEGIN SELECT RAISE(ABORT,'Keep access evidence'); END;

CREATE TABLE review_snapshots (
 need TEXT PRIMARY KEY REFERENCES needs, capacity INTEGER NOT NULL CHECK(capacity>=0),
 opened INTEGER NOT NULL, triggers TEXT NOT NULL, links TEXT NOT NULL
);
CREATE TRIGGER fixed_review_snapshot BEFORE UPDATE ON review_snapshots BEGIN SELECT RAISE(ABORT,'Fixed opening'); END;
CREATE TRIGGER keep_review_snapshot BEFORE DELETE ON review_snapshots BEGIN SELECT RAISE(ABORT,'Keep opening'); END;
CREATE TABLE review_plans (
 case_id TEXT PRIMARY KEY REFERENCES cases, need TEXT NOT NULL REFERENCES needs,
 reason TEXT NOT NULL, created INTEGER NOT NULL
);
CREATE INDEX review_by_need ON review_plans(need);
CREATE TABLE review_decisions (
 case_id TEXT NOT NULL REFERENCES review_plans, round INTEGER NOT NULL,
 reviewer TEXT NOT NULL REFERENCES users, result TEXT NOT NULL CHECK(result IN ('approve','deny')),
 reason BLOB NOT NULL, at INTEGER NOT NULL, maximum INTEGER, expires INTEGER,
 allow_restricted INTEGER NOT NULL CHECK(allow_restricted IN (0,1)), evidence_id INTEGER,
 PRIMARY KEY(case_id,round)
);
CREATE TRIGGER fixed_review_decision BEFORE UPDATE ON review_decisions BEGIN SELECT RAISE(ABORT,'Fixed review decision'); END;
CREATE TRIGGER keep_review_decision BEFORE DELETE ON review_decisions BEGIN SELECT RAISE(ABORT,'Keep review evidence'); END;
CREATE TABLE hold_scope (
 case_id TEXT PRIMARY KEY REFERENCES safety_holds, owner TEXT NOT NULL REFERENCES users,
 amount INTEGER NOT NULL CHECK(amount>0), transfer TEXT REFERENCES payment_orders,
 review_at INTEGER NOT NULL, expires INTEGER NOT NULL
);
CREATE TRIGGER fixed_hold_scope BEFORE UPDATE ON hold_scope BEGIN SELECT RAISE(ABORT,'Fixed hold scope'); END;
CREATE TRIGGER keep_hold_scope BEFORE DELETE ON hold_scope BEGIN SELECT RAISE(ABORT,'Keep hold scope'); END;
CREATE TABLE request_conflicts (
 need TEXT NOT NULL REFERENCES needs, person TEXT NOT NULL REFERENCES users, authority TEXT NOT NULL REFERENCES users,
 basis BLOB NOT NULL, at INTEGER NOT NULL, case_id TEXT REFERENCES cases, PRIMARY KEY(need,person)
);
CREATE TRIGGER fixed_request_conflict BEFORE UPDATE ON request_conflicts BEGIN SELECT RAISE(ABORT,'Fixed conflict'); END;
CREATE TRIGGER keep_request_conflict BEFORE DELETE ON request_conflicts BEGIN SELECT RAISE(ABORT,'Keep conflict'); END;

CREATE TRIGGER fixed_review_plan BEFORE UPDATE ON review_plans BEGIN SELECT RAISE(ABORT,'Fixed review'); END;
CREATE TRIGGER keep_review_plan BEFORE DELETE ON review_plans BEGIN SELECT RAISE(ABORT,'Keep review'); END;
CREATE TRIGGER withdraw_conflict_signature AFTER INSERT ON request_conflicts BEGIN
 INSERT OR IGNORE INTO revoked_signatures
 SELECT s.transfer,s.signer,'request conflict' FROM order_signatures s
 JOIN payment_orders o ON o.id=s.transfer
 WHERE s.signer=NEW.person AND o.need=NEW.need AND o.state IN ('finalized','queued','uncertain')
 AND NOT EXISTS(SELECT 1 FROM batch_dispatch WHERE transfer=o.id);
END;
