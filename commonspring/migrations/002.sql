CREATE TABLE agreements (
    circle_id TEXT NOT NULL REFERENCES circles(id), version INTEGER NOT NULL,
    document TEXT NOT NULL, PRIMARY KEY(circle_id,version)
);
CREATE TABLE acceptances (
    id INTEGER PRIMARY KEY, circle_id TEXT NOT NULL, user_id TEXT NOT NULL REFERENCES users(id),
    version INTEGER NOT NULL, accepted_at INTEGER NOT NULL,
    FOREIGN KEY(circle_id,version) REFERENCES agreements(circle_id,version)
);
CREATE INDEX acceptance_member ON acceptances(circle_id,user_id,version);
CREATE TRIGGER agreement_fixed BEFORE UPDATE ON agreements BEGIN SELECT RAISE(ABORT,'Fixed agreement'); END;
CREATE TRIGGER agreement_kept BEFORE DELETE ON agreements BEGIN SELECT RAISE(ABORT,'Fixed agreement'); END;
CREATE TRIGGER acceptance_fixed BEFORE UPDATE ON acceptances BEGIN SELECT RAISE(ABORT,'Historical acceptance'); END;
CREATE TRIGGER acceptance_kept BEFORE DELETE ON acceptances BEGIN SELECT RAISE(ABORT,'Historical acceptance'); END;

CREATE TABLE governance (
    circle_id TEXT PRIMARY KEY REFERENCES circles(id), established INTEGER NOT NULL CHECK(established IN (0,1))
);
CREATE TABLE nominations (
    id TEXT PRIMARY KEY, circle_id TEXT NOT NULL REFERENCES circles(id), target TEXT NOT NULL REFERENCES users(id),
    proposer TEXT NOT NULL REFERENCES users(id), seconder TEXT REFERENCES users(id),
    state TEXT NOT NULL CHECK(state IN ('pending','granted','stale')), created_at INTEGER NOT NULL
);
CREATE UNIQUE INDEX pending_nominee ON nominations(circle_id,target) WHERE state='pending';
CREATE TABLE actions (
    id TEXT PRIMARY KEY, circle_id TEXT NOT NULL REFERENCES circles(id),
    kind TEXT NOT NULL CHECK(kind IN ('payout','reversal')), target TEXT NOT NULL,
    payload TEXT NOT NULL, digest TEXT NOT NULL, proposer TEXT NOT NULL REFERENCES users(id),
    state TEXT NOT NULL CHECK(state IN ('pending','executed','stale')), result TEXT REFERENCES ledger(id),
    created_at INTEGER NOT NULL
);
CREATE UNIQUE INDEX pending_target ON actions(circle_id,kind,target) WHERE state='pending';
CREATE TRIGGER action_fixed BEFORE UPDATE OF circle_id,kind,target,payload,digest,proposer ON actions
    BEGIN SELECT RAISE(ABORT,'An approved payload is immutable'); END;
CREATE TABLE signatures (
    action_id TEXT NOT NULL REFERENCES actions(id), signer TEXT NOT NULL REFERENCES users(id),
    digest TEXT NOT NULL, signed_at INTEGER NOT NULL, PRIMARY KEY(action_id,signer)
);
CREATE TRIGGER signature_fixed BEFORE UPDATE ON signatures BEGIN SELECT RAISE(ABORT,'Fixed signature'); END;
CREATE TRIGGER signature_kept BEFORE DELETE ON signatures BEGIN SELECT RAISE(ABORT,'Fixed signature'); END;

CREATE TABLE profiles (
    user_id TEXT PRIMARY KEY REFERENCES users(id), introduction TEXT NOT NULL, interests TEXT NOT NULL,
    skills TEXT NOT NULL, offers TEXT NOT NULL, shared INTEGER NOT NULL CHECK(shared IN (0,1))
);
CREATE TABLE reviewers (
    circle_id TEXT NOT NULL, user_id TEXT NOT NULL, enrolled_at INTEGER NOT NULL,
    PRIMARY KEY(circle_id,user_id), FOREIGN KEY(circle_id,user_id) REFERENCES memberships(circle_id,user_id)
);
CREATE TABLE content (
    id TEXT PRIMARY KEY, circle_id TEXT NOT NULL REFERENCES circles(id), author TEXT NOT NULL REFERENCES users(id),
    parent TEXT REFERENCES content(id), kind TEXT NOT NULL CHECK(kind IN ('offer','help','event','resource','update','announcement','comment')),
    body TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('open','fulfilled','closed')),
    visibility TEXT NOT NULL CHECK(visibility IN ('visible','hidden','deleted')), created_at INTEGER NOT NULL,
    edited_at INTEGER
);
CREATE INDEX content_page ON content(circle_id,parent,created_at);
CREATE TABLE content_history (
    id INTEGER PRIMARY KEY, content_id TEXT NOT NULL REFERENCES content(id),
    actor TEXT NOT NULL REFERENCES users(id), event TEXT NOT NULL, previous_body TEXT NOT NULL,
    reason TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE TRIGGER history_fixed BEFORE UPDATE ON content_history BEGIN SELECT RAISE(ABORT,'Fixed history'); END;
CREATE TRIGGER history_kept BEFORE DELETE ON content_history BEGIN SELECT RAISE(ABORT,'Fixed history'); END;
CREATE TABLE thanks (
    content_id TEXT NOT NULL REFERENCES content(id), user_id TEXT NOT NULL REFERENCES users(id),
    PRIMARY KEY(content_id,user_id)
);
CREATE TABLE cases (
    id TEXT PRIMARY KEY, circle_id TEXT NOT NULL REFERENCES circles(id), filer TEXT NOT NULL REFERENCES users(id),
    respondent TEXT REFERENCES users(id), category TEXT NOT NULL, allegation TEXT NOT NULL,
    concern TEXT NOT NULL, requested TEXT NOT NULL, link_kind TEXT NOT NULL, link_id TEXT NOT NULL,
    evidence TEXT NOT NULL, urgency TEXT NOT NULL CHECK(urgency IN ('standard','urgent')),
    stage TEXT NOT NULL CHECK(stage IN ('assigned','reviewing','decided','closed','escalated','conflict')),
    round INTEGER NOT NULL CHECK(round IN (1,2)), reviewer TEXT REFERENCES users(id),
    first_decider TEXT REFERENCES users(id), remedy TEXT NOT NULL DEFAULT '',
    created_at INTEGER NOT NULL, phase_at INTEGER NOT NULL, due_at INTEGER NOT NULL
);
CREATE INDEX cases_parties ON cases(circle_id,filer,respondent,reviewer);
CREATE TABLE case_conflicts (
    case_id TEXT NOT NULL REFERENCES cases(id), user_id TEXT NOT NULL REFERENCES users(id),
    PRIMARY KEY(case_id,user_id)
);
CREATE TABLE case_events (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), actor TEXT NOT NULL REFERENCES users(id),
    event TEXT NOT NULL, audience TEXT NOT NULL CHECK(audience IN ('shared','review','filer','respondent')),
    body TEXT NOT NULL, round INTEGER NOT NULL, created_at INTEGER NOT NULL
);
CREATE TRIGGER case_event_fixed BEFORE UPDATE ON case_events BEGIN SELECT RAISE(ABORT,'Fixed case history'); END;
CREATE TRIGGER case_event_kept BEFORE DELETE ON case_events BEGIN SELECT RAISE(ABORT,'Fixed case history'); END;
CREATE TABLE restrictions (
    circle_id TEXT NOT NULL, user_id TEXT NOT NULL, case_id TEXT NOT NULL REFERENCES cases(id),
    PRIMARY KEY(circle_id,user_id), FOREIGN KEY(circle_id,user_id) REFERENCES memberships(circle_id,user_id)
);
ALTER TABLE notifications ADD COLUMN case_id TEXT REFERENCES cases(id);
CREATE INDEX notices_case ON notifications(case_id,user_id);
ALTER TABLE notifications ADD COLUMN operation TEXT;
ALTER TABLE notifications ADD COLUMN record_id TEXT;
ALTER TABLE content_history ADD COLUMN case_id TEXT REFERENCES cases(id);
CREATE TABLE discussion_moderation (
    id INTEGER PRIMARY KEY, comment_id TEXT NOT NULL REFERENCES comments(id), case_id TEXT NOT NULL REFERENCES cases(id),
    actor TEXT NOT NULL REFERENCES users(id), event TEXT NOT NULL CHECK(event IN ('hide','restore')),
    reason TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE INDEX discussion_visibility ON discussion_moderation(comment_id,id);
CREATE TRIGGER discussion_history_fixed BEFORE UPDATE ON discussion_moderation BEGIN SELECT RAISE(ABORT,'Fixed moderation history'); END;
CREATE TRIGGER discussion_history_kept BEFORE DELETE ON discussion_moderation BEGIN SELECT RAISE(ABORT,'Fixed moderation history'); END;
CREATE TABLE review_challenges (
    id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), round INTEGER NOT NULL,
    challenged TEXT NOT NULL REFERENCES users(id), party TEXT NOT NULL REFERENCES users(id),
    checker TEXT REFERENCES users(id), reason TEXT NOT NULL, prior_stage TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('pending','upheld','dismissed','recused'))
);
CREATE UNIQUE INDEX one_open_challenge ON review_challenges(case_id) WHERE state='pending';
CREATE TABLE request_agreements (
    request_id TEXT PRIMARY KEY REFERENCES requests(id), circle_id TEXT NOT NULL, version INTEGER NOT NULL,
    FOREIGN KEY(circle_id,version) REFERENCES agreements(circle_id,version)
);
CREATE TRIGGER request_terms_fixed BEFORE UPDATE ON request_agreements BEGIN SELECT RAISE(ABORT,'Fixed request agreement'); END;
CREATE TRIGGER request_terms_kept BEFORE DELETE ON request_agreements BEGIN SELECT RAISE(ABORT,'Fixed request agreement'); END;
CREATE TABLE case_contacts (
    circle_id TEXT NOT NULL, user_id TEXT NOT NULL, reference TEXT NOT NULL UNIQUE,
    PRIMARY KEY(circle_id,user_id), FOREIGN KEY(circle_id,user_id) REFERENCES memberships(circle_id,user_id)
);
INSERT INTO case_contacts SELECT circle_id,user_id,lower(hex(randomblob(16))) FROM memberships;
