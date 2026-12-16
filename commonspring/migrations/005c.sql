-- One independent checkpoint lineage per database. A protected primary cannot
-- silently fall back to unprotected writes if configuration is lost.
CREATE TABLE recovery_state (
 singleton INTEGER PRIMARY KEY CHECK(singleton=1), lineage TEXT UNIQUE NOT NULL,
 seq INTEGER NOT NULL CHECK(seq>=0), previous TEXT NOT NULL, at INTEGER,
 field_probe BLOB, worker_at INTEGER
);
INSERT INTO recovery_state(singleton,lineage,seq,previous) VALUES(1,lower(hex(randomblob(16))),0,'');
CREATE TABLE reconstructions (
 checkpoint INTEGER PRIMARY KEY, witness TEXT NOT NULL, started INTEGER NOT NULL, previous_run INTEGER NOT NULL,
 first_operator TEXT REFERENCES users, first_at INTEGER,
 second_operator TEXT REFERENCES users, completed INTEGER,
 CHECK(first_operator!=second_operator)
);
CREATE UNIQUE INDEX pending_recovery ON reconstructions((1)) WHERE completed IS NULL;

CREATE TABLE emergency_stops (
 id INTEGER PRIMARY KEY, operator TEXT NOT NULL REFERENCES users, started INTEGER NOT NULL,
 reason BLOB NOT NULL, previous_run INTEGER NOT NULL, cleared INTEGER, reviewer TEXT REFERENCES users, resolution BLOB,
 CHECK(reviewer!=operator)
);
CREATE UNIQUE INDEX current_stop ON emergency_stops((1)) WHERE cleared IS NULL;
CREATE INDEX cases_overdue ON cases(due_at) WHERE stage IN ('assigned','reviewing','conflict','escalated');

-- Recovery references are opaque hashes of independent identity checks.
CREATE TABLE factor_reviews (
 id TEXT PRIMARY KEY, target TEXT NOT NULL REFERENCES users,
 first_reviewer TEXT NOT NULL REFERENCES users, first_proof TEXT NOT NULL UNIQUE,
 fingerprint TEXT NOT NULL, opened INTEGER NOT NULL,
 second_reviewer TEXT REFERENCES users, second_proof TEXT UNIQUE, completed INTEGER,
 CHECK(target!=first_reviewer AND target!=second_reviewer AND first_reviewer!=second_reviewer)
);
CREATE INDEX pending_factor_review ON factor_reviews(target,opened) WHERE completed IS NULL;
CREATE TRIGGER stale_factor_review AFTER INSERT ON ops_log WHEN NEW.action='credentials changed' BEGIN
 UPDATE factor_reviews SET completed=NEW.at WHERE completed IS NULL AND
 (target=NEW.actor OR first_reviewer=NEW.actor);
 UPDATE reconstructions SET first_operator=NULL, first_at=NULL
 WHERE completed IS NULL AND first_operator=NEW.actor;
END;
CREATE TABLE factor_fragments (
 target TEXT PRIMARY KEY REFERENCES users, request TEXT NOT NULL UNIQUE REFERENCES factor_reviews,
 first_hash TEXT NOT NULL, second_hash TEXT, expires INTEGER NOT NULL
);
CREATE TRIGGER stale_fragments AFTER INSERT ON ops_log WHEN NEW.action='credentials changed' BEGIN
 DELETE FROM factor_fragments WHERE target=NEW.actor OR request IN (
   SELECT id FROM factor_reviews WHERE first_reviewer=NEW.actor OR second_reviewer=NEW.actor);
END;
-- Keep a verified lost factor unusable even after handover fragments expire.
CREATE TABLE factor_quarantine (
 target TEXT PRIMARY KEY REFERENCES users,
 review TEXT NOT NULL REFERENCES factor_reviews
);

-- An approved early exit can leave base-circle membership intact. Revoke
-- linked review authority, preserving history and holds for reassignment.
CREATE TRIGGER leave_linked_review AFTER UPDATE OF exited ON participants
 WHEN NEW.exited IS NOT NULL AND OLD.exited IS NULL BEGIN
 UPDATE cases SET stage='escalated' WHERE id IN (
    SELECT x.case_id FROM review_challenges x JOIN review_links l ON l.case_id=x.case_id
    WHERE x.checker=NEW.user_id AND x.state='pending' AND l.term=NEW.term);
 UPDATE review_challenges SET checker=NULL WHERE checker=NEW.user_id AND state='pending'
    AND case_id IN (SELECT case_id FROM review_links WHERE term=NEW.term);
 UPDATE review_challenges SET state='recused' WHERE state='pending' AND case_id IN (
    SELECT k.id FROM cases k JOIN review_links l ON l.case_id=k.id
    WHERE k.reviewer=NEW.user_id AND l.term=NEW.term);
 UPDATE cases SET reviewer=NULL,stage=CASE WHEN stage='closed' THEN stage ELSE 'escalated' END,
    remedy=CASE WHEN stage='closed' THEN remedy ELSE '' END
    WHERE reviewer=NEW.user_id AND id IN (SELECT case_id FROM review_links WHERE term=NEW.term);
END;
