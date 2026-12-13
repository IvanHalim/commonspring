-- A period has its own account namespace. No invitation, award, or acceptance is backfilled.
CREATE TABLE terms (
    id TEXT PRIMARY KEY, circle_id TEXT NOT NULL REFERENCES circles,
    version INTEGER NOT NULL CHECK(version>0),
    created INTEGER NOT NULL, expires INTEGER NOT NULL, starts INTEGER NOT NULL,
    ends INTEGER NOT NULL CHECK(ends>starts), activated INTEGER, ended INTEGER,
    state TEXT NOT NULL CHECK(state IN ('draft','proposed','ready','active','ended','cancelled','expired')),
    arrangement TEXT NOT NULL CHECK(arrangement IN ('shared','personal','hybrid')),
    personal_pct INTEGER NOT NULL, reserve INTEGER NOT NULL CHECK(reserve>=0),
    monthly INTEGER NOT NULL CHECK(monthly>=0), grant_cap INTEGER NOT NULL CHECK(grant_cap>0),
    veto INTEGER NOT NULL CHECK(veto IN (0,1)), urgent INTEGER NOT NULL CHECK(urgent IN (0,1) AND urgent<=veto),
    cap INTEGER NOT NULL CHECK(cap IN (0,1)), cooldown INTEGER NOT NULL CHECK(cooldown BETWEEN 1 AND 90),
    voting_hours INTEGER NOT NULL CHECK(voting_hours BETWEEN 1 AND 168),
    quorum_pct INTEGER NOT NULL CHECK(quorum_pct BETWEEN 1 AND 100),
    approval_pct INTEGER NOT NULL CHECK(approval_pct BETWEEN 51 AND 100),
    veto_hours INTEGER NOT NULL CHECK(veto_hours BETWEEN 1 AND 168),
    urgent_hours INTEGER NOT NULL CHECK(urgent_hours BETWEEN 1 AND 168),
    policy TEXT NOT NULL, original INTEGER NOT NULL DEFAULT 0,
    CHECK((arrangement='shared' AND personal_pct=0)
       OR (arrangement='personal' AND personal_pct=100 AND veto=0 AND reserve=0)
       OR (arrangement='hybrid' AND personal_pct BETWEEN 1 AND 99)),
    UNIQUE(circle_id,version)
);
CREATE UNIQUE INDEX term_current ON terms(circle_id) WHERE state='active';
CREATE UNIQUE INDEX term_pending ON terms(circle_id) WHERE state IN ('draft','proposed','ready');
CREATE INDEX term_expiration ON terms(expires) WHERE state IN ('draft','proposed','ready');
CREATE INDEX term_ends ON terms(ends) WHERE state='active';
CREATE TRIGGER term_fixed BEFORE UPDATE OF id,circle_id,created,expires,ends,arrangement,personal_pct,
    reserve,monthly,grant_cap,veto,urgent,cap,cooldown,voting_hours,quorum_pct,approval_pct,veto_hours,urgent_hours,policy ON terms
BEGIN SELECT RAISE(ABORT,'Open a new agreement for changed terms'); END;
CREATE TRIGGER term_frozen BEFORE UPDATE ON terms WHEN
    OLD.state IN ('ended','expired','cancelled') OR (OLD.state='active' AND
    (NEW.state!='ended' OR NEW.version!=OLD.version OR NEW.starts!=OLD.starts OR NEW.original!=OLD.original
    OR NEW.activated IS NOT OLD.activated OR NEW.ended IS NULL))
BEGIN SELECT RAISE(ABORT,'Frozen agreement'); END;
CREATE TRIGGER term_start_fixed BEFORE UPDATE OF starts,activated ON terms
    WHEN OLD.state!='ready' OR NEW.state!='active' OR NEW.activated IS NULL
    OR (OLD.starts=0 AND NEW.starts!=NEW.activated) OR (OLD.starts!=0 AND NEW.starts!=OLD.starts)
    OR NEW.activated>NEW.starts OR NEW.activated>=OLD.expires
BEGIN SELECT RAISE(ABORT,'Activation does not match the agreed start'); END;

-- Immutable, private proposal and acceptance history even when proposal is reopened.
CREATE TABLE term_snapshots (
    term TEXT NOT NULL REFERENCES terms, version INTEGER NOT NULL,
    document TEXT NOT NULL, digest TEXT NOT NULL, finalized INTEGER NOT NULL,
    PRIMARY KEY(term,version)
);
CREATE TABLE term_acceptances (
    term TEXT NOT NULL, version INTEGER NOT NULL, user_id TEXT NOT NULL REFERENCES users,
    at INTEGER NOT NULL, digest TEXT NOT NULL, late INTEGER NOT NULL,
    PRIMARY KEY(term,version,user_id),
    FOREIGN KEY(term,version) REFERENCES term_snapshots
);
CREATE TRIGGER snapshots_fixed BEFORE UPDATE ON term_snapshots BEGIN SELECT RAISE(ABORT,'Fixed proposal'); END;
CREATE TRIGGER snapshots_kept BEFORE DELETE ON term_snapshots BEGIN SELECT RAISE(ABORT,'Fixed proposal'); END;
CREATE TRIGGER term_acceptances_fixed BEFORE UPDATE ON term_acceptances BEGIN SELECT RAISE(ABORT,'Fixed acceptance'); END;
CREATE TRIGGER term_acceptances_kept BEFORE DELETE ON term_acceptances BEGIN SELECT RAISE(ABORT,'Fixed acceptance'); END;
-- Even a join and immediate departure invalidates signatures on an in-flight proposal.
CREATE TRIGGER term_changed_member AFTER UPDATE OF active,joined_at ON memberships
    WHEN NEW.active!=OLD.active OR NEW.joined_at!=OLD.joined_at
BEGIN
    UPDATE terms SET state='draft',version=version+1,original=0 WHERE circle_id=NEW.circle_id AND state IN ('proposed','ready');
END;
CREATE TRIGGER term_new_member AFTER INSERT ON memberships
BEGIN
    UPDATE terms SET state='draft',version=version+1,original=0 WHERE circle_id=NEW.circle_id AND state IN ('proposed','ready');
END;

CREATE TABLE participants (
    term TEXT NOT NULL REFERENCES terms, user_id TEXT NOT NULL REFERENCES users,
    joined INTEGER NOT NULL, departed INTEGER, terminate INTEGER, late INTEGER NOT NULL,
    PRIMARY KEY(term,user_id)
);
CREATE INDEX participant_periods ON participants(user_id,term);
CREATE TABLE term_adjustments (
    id TEXT PRIMARY KEY, term TEXT NOT NULL, user_id TEXT NOT NULL,
    period TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount>=0), reason BLOB NOT NULL,
    created INTEGER NOT NULL, reviewer TEXT REFERENCES users CHECK(reviewer!=user_id),
    reviewed INTEGER, status TEXT NOT NULL CHECK(status IN ('pending','approved','denied')),
    UNIQUE(term,user_id,period), FOREIGN KEY(term,user_id) REFERENCES participants
);

-- A database has one immutable financial namespace. This is the per-user global ceiling.
CREATE TABLE tokens (
    id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users, source TEXT NOT NULL REFERENCES terms,
    issued INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('available','held','committed','consumed','void')),
    spent INTEGER, invalidated INTEGER, flagged INTEGER NOT NULL DEFAULT 0,
    UNIQUE(source,user_id), UNIQUE(id,user_id)
);
CREATE UNIQUE INDEX token_capacity ON tokens(user_id) WHERE state IN ('available','held','committed');
CREATE INDEX token_history ON tokens(user_id,issued);
CREATE TABLE commitments (
    term TEXT NOT NULL REFERENCES terms, user_id TEXT NOT NULL REFERENCES users, token TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('held','committed','released','consumed','void')),
    request_id TEXT, PRIMARY KEY(term,user_id), FOREIGN KEY(token,user_id) REFERENCES tokens(id,user_id)
);
CREATE UNIQUE INDEX exclusive_commitment ON commitments(token) WHERE state IN ('held','committed');
CREATE UNIQUE INDEX single_exercise ON commitments(request_id) WHERE request_id IS NOT NULL;
CREATE TRIGGER commitment_cutoff BEFORE INSERT ON commitments WHEN NOT EXISTS (
    SELECT 1 FROM terms WHERE id=NEW.term AND veto=1 AND state IN ('draft','proposed','ready'))
BEGIN SELECT RAISE(ABORT,'No new commitment after activation'); END;
CREATE TRIGGER commitment_frozen BEFORE UPDATE OF term,token,user_id ON commitments
    WHEN EXISTS(SELECT 1 FROM terms WHERE id=OLD.term AND activated IS NOT NULL)
BEGIN SELECT RAISE(ABORT,'No replacement commitments'); END;
CREATE TRIGGER commitment_kept BEFORE DELETE ON commitments BEGIN SELECT RAISE(ABORT,'Historical commitment'); END;
CREATE TABLE term_declines (
    term TEXT NOT NULL REFERENCES terms, user_id TEXT NOT NULL REFERENCES users, at INTEGER NOT NULL,
    PRIMARY KEY(term,user_id)
);
CREATE TABLE veto_evaluations (
    term TEXT NOT NULL, user_id TEXT NOT NULL, starts INTEGER NOT NULL, ends INTEGER NOT NULL,
    outcome TEXT NOT NULL, evaluated INTEGER NOT NULL, PRIMARY KEY(term,user_id),
    FOREIGN KEY(term,user_id) REFERENCES participants
);
CREATE INDEX veto_intervals ON veto_evaluations(user_id,ends) WHERE outcome IN ('earned','at capacity');
CREATE TRIGGER veto_credit_fixed BEFORE UPDATE ON veto_evaluations WHEN OLD.outcome IN ('earned','at capacity')
BEGIN SELECT RAISE(ABORT,'Participation already credited'); END;
CREATE TRIGGER veto_credit_kept BEFORE DELETE ON veto_evaluations BEGIN SELECT RAISE(ABORT,'Historical participation'); END;
CREATE TABLE term_events (
    id INTEGER PRIMARY KEY, term TEXT NOT NULL REFERENCES terms, user_id TEXT REFERENCES users,
    event TEXT NOT NULL, at INTEGER NOT NULL, details TEXT NOT NULL
);
CREATE INDEX private_term_history ON term_events(term,user_id,id);
CREATE INDEX term_action_rate ON term_events(user_id,at);
CREATE TRIGGER term_events_fixed BEFORE UPDATE ON term_events BEGIN SELECT RAISE(ABORT,'Fixed term history'); END;
CREATE TRIGGER term_events_kept BEFORE DELETE ON term_events BEGIN SELECT RAISE(ABORT,'Fixed term history'); END;
