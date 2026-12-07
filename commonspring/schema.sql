CREATE TABLE users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE TABLE sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    csrf_token TEXT NOT NULL,
    expires_at INTEGER NOT NULL
);
CREATE TABLE login_attempts (
    email TEXT PRIMARY KEY,
    failures INTEGER NOT NULL,
    window_start INTEGER NOT NULL
);
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE circles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    monthly_contribution INTEGER NOT NULL CHECK(monthly_contribution > 0),
    reserve_floor INTEGER NOT NULL CHECK(reserve_floor >= 0),
    request_cap INTEGER NOT NULL CHECK(request_cap > 0),
    quorum_pct INTEGER NOT NULL CHECK(quorum_pct BETWEEN 1 AND 100),
    approval_pct INTEGER NOT NULL CHECK(approval_pct BETWEEN 51 AND 100),
    voting_hours INTEGER NOT NULL CHECK(voting_hours BETWEEN 1 AND 168),
    member_cap INTEGER NOT NULL CHECK(member_cap BETWEEN 3 AND 50),
    created_at INTEGER NOT NULL
);
CREATE TABLE memberships (
    circle_id TEXT NOT NULL REFERENCES circles(id),
    user_id TEXT NOT NULL REFERENCES users(id),
    role TEXT NOT NULL CHECK(role IN ('member','steward')),
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    joined_at INTEGER NOT NULL,
    accepted_at INTEGER NOT NULL,
    PRIMARY KEY(circle_id,user_id)
);
CREATE TABLE invites (
    token_hash TEXT PRIMARY KEY,
    circle_id TEXT NOT NULL REFERENCES circles(id),
    created_by TEXT NOT NULL REFERENCES users(id),
    expires_at INTEGER NOT NULL,
    used_by TEXT REFERENCES users(id)
);
CREATE TABLE requests (
    id TEXT PRIMARY KEY,
    circle_id TEXT NOT NULL REFERENCES circles(id),
    applicant_id TEXT NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    summary TEXT NOT NULL,
    private_details TEXT NOT NULL DEFAULT '',
    share_name INTEGER NOT NULL DEFAULT 0 CHECK(share_name IN (0,1)),
    amount INTEGER NOT NULL CHECK(amount > 0),
    status TEXT NOT NULL CHECK(status IN ('voting','approved','unfunded','paid','rejected','expired','withdrawn','reversed')),
    created_at INTEGER NOT NULL,
    closes_at INTEGER NOT NULL,
    decided_at INTEGER,
    decision_reason TEXT NOT NULL DEFAULT '',
    quorum_pct INTEGER NOT NULL,
    approval_pct INTEGER NOT NULL,
    reserve_floor INTEGER NOT NULL,
    reconsideration_of TEXT UNIQUE REFERENCES requests(id)
);
CREATE TABLE eligible_voters (
    request_id TEXT NOT NULL REFERENCES requests(id),
    user_id TEXT NOT NULL REFERENCES users(id),
    revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN (0,1)),
    PRIMARY KEY(request_id,user_id)
);
CREATE TABLE votes (
    request_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    choice TEXT NOT NULL CHECK(choice IN ('yes','no','abstain')),
    cast_at INTEGER NOT NULL,
    PRIMARY KEY(request_id,user_id),
    FOREIGN KEY(request_id,user_id) REFERENCES eligible_voters(request_id,user_id)
);
CREATE TABLE ledger (
    id TEXT PRIMARY KEY,
    circle_id TEXT NOT NULL REFERENCES circles(id),
    actor_id TEXT NOT NULL REFERENCES users(id),
    subject_id TEXT NOT NULL REFERENCES users(id),
    request_id TEXT REFERENCES requests(id),
    kind TEXT NOT NULL CHECK(kind IN ('contribution','payout','reversal')),
    amount INTEGER NOT NULL CHECK(amount != 0),
    reference TEXT NOT NULL,
    reversal_of TEXT UNIQUE REFERENCES ledger(id),
    reason TEXT NOT NULL DEFAULT '',
    created_at INTEGER NOT NULL,
    UNIQUE(circle_id,actor_id,reference),
    CHECK((kind='contribution' AND amount>0 AND request_id IS NULL AND reversal_of IS NULL)
       OR (kind='payout' AND amount<0 AND request_id IS NOT NULL AND reversal_of IS NULL)
       OR (kind='reversal' AND reversal_of IS NOT NULL))
);
CREATE UNIQUE INDEX one_payout_per_request ON ledger(request_id) WHERE kind='payout';
CREATE TABLE comments (
    id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL REFERENCES requests(id),
    author_id TEXT NOT NULL REFERENCES users(id),
    body TEXT NOT NULL,
    audience TEXT NOT NULL CHECK(audience IN ('circle','private')),
    created_at INTEGER NOT NULL
);
CREATE TABLE notifications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    circle_id TEXT NOT NULL REFERENCES circles(id),
    request_id TEXT REFERENCES requests(id),
    message TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    read_at INTEGER
);
CREATE TABLE audit_events (
    id TEXT PRIMARY KEY,
    circle_id TEXT NOT NULL REFERENCES circles(id),
    actor_id TEXT NOT NULL REFERENCES users(id),
    event TEXT NOT NULL,
    target_id TEXT,
    details TEXT NOT NULL DEFAULT '{}',
    created_at INTEGER NOT NULL
);
CREATE INDEX ledger_circle_time ON ledger(circle_id,created_at);
CREATE INDEX requests_circle_status ON requests(circle_id,status);
CREATE INDEX notifications_user_time ON notifications(user_id,created_at);
CREATE TRIGGER ledger_no_update BEFORE UPDATE ON ledger BEGIN SELECT RAISE(ABORT,'Ledger entries are append-only'); END;
CREATE TRIGGER ledger_no_delete BEFORE DELETE ON ledger BEGIN SELECT RAISE(ABORT,'Ledger entries are append-only'); END;
CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit_events BEGIN SELECT RAISE(ABORT,'Audit events are append-only'); END;
CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit_events BEGIN SELECT RAISE(ABORT,'Audit events are append-only'); END;
CREATE TRIGGER charter_no_update BEFORE UPDATE ON circles BEGIN SELECT RAISE(ABORT,'Circle charters are fixed in v0.1'); END;
