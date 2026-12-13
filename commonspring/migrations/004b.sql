-- A subject survives the cancellation or amendment of a single application.
CREATE TABLE subjects (
 id TEXT PRIMARY KEY, term TEXT NOT NULL REFERENCES terms, applicant TEXT NOT NULL REFERENCES users,
 category TEXT NOT NULL, period TEXT NOT NULL, private INTEGER NOT NULL,
 UNIQUE(term, applicant, category, period, private)
);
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
 closes_at INTEGER, veto_until INTEGER, cooldown_until INTEGER, held INTEGER NOT NULL DEFAULT 0,
 CHECK(decision IN ('none','pending','voting','approved','provisional','rejected','no_quorum','vetoed','unfunded','expired','invalid')),
 CHECK(verification IN ('pending','verified','more','denied'))
);
CREATE UNIQUE INDEX active_subject ON needs(subject) WHERE private=0 AND status IN ('open','finalized','submitted','uncertain');
CREATE INDEX linked_needs ON needs(subject,created_at);
CREATE INDEX member_frequency ON needs(applicant,submitted) WHERE ordinary=1;
CREATE INDEX need_rate ON needs(applicant,created_at);
CREATE INDEX term_requests ON needs(term,created_at);
CREATE INDEX funding_expiry ON needs(deadline) WHERE status IN ('draft','open');
CREATE INDEX vote_expiry ON needs(closes_at) WHERE decision='voting' AND status='open';
CREATE INDEX veto_expiry ON needs(veto_until) WHERE decision='provisional' AND status='open';
CREATE TRIGGER fixed_need BEFORE UPDATE OF term,applicant,subject,category,period,summary,target,minimum,own,
 grant_amount,deadline,urgent,private,created_at ON needs BEGIN SELECT RAISE(ABORT,'New proposal required'); END;
CREATE TABLE need_events (
 id INTEGER PRIMARY KEY, need TEXT NOT NULL REFERENCES needs, actor TEXT REFERENCES users, event TEXT NOT NULL,
 details TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE INDEX procedural_history ON need_events(need,event,id);
CREATE INDEX support_rate ON need_events(actor,created_at);
CREATE TRIGGER fixed_need_events BEFORE UPDATE ON need_events BEGIN SELECT RAISE(ABORT,'Fixed application history'); END;
CREATE TRIGGER keep_need_events BEFORE DELETE ON need_events BEGIN SELECT RAISE(ABORT,'Keep application history'); END;
CREATE TABLE evidence (
 id TEXT PRIMARY KEY, need TEXT NOT NULL REFERENCES needs, body BLOB NOT NULL, created_at INTEGER NOT NULL
);
CREATE INDEX case_evidence ON evidence(need,created_at);
CREATE TRIGGER fixed_evidence BEFORE UPDATE ON evidence BEGIN SELECT RAISE(ABORT,'Append evidence'); END;
CREATE TRIGGER keep_evidence BEFORE DELETE ON evidence BEGIN SELECT RAISE(ABORT,'Keep evidence'); END;
CREATE TABLE electorate (
 need TEXT NOT NULL REFERENCES needs, voter TEXT NOT NULL REFERENCES users,
 choice TEXT CHECK(choice IN ('yes','no','abstain')), revoked INTEGER NOT NULL DEFAULT 0,
 invalid_case TEXT REFERENCES cases, PRIMARY KEY(need,voter)
);
CREATE TRIGGER revoke_grant_vote AFTER UPDATE OF active ON memberships WHEN OLD.active AND NOT NEW.active BEGIN
 UPDATE electorate SET revoked=1 WHERE voter=NEW.user_id AND need IN
 (SELECT n.id FROM needs n JOIN terms t ON n.term=t.id WHERE t.circle_id=NEW.circle_id
  AND n.status='open' AND n.decision IN ('pending','voting'));
END;
CREATE TABLE exercises (
 need TEXT PRIMARY KEY REFERENCES needs, term TEXT NOT NULL REFERENCES terms, voter TEXT NOT NULL REFERENCES users,
 at INTEGER NOT NULL, reason TEXT NOT NULL, invalid_case TEXT REFERENCES cases,
 FOREIGN KEY(need,voter) REFERENCES electorate
);
CREATE UNIQUE INDEX single_period_use ON exercises(term,voter) WHERE invalid_case IS NULL;
CREATE TABLE safety_holds (
 case_id TEXT PRIMARY KEY REFERENCES cases, need TEXT NOT NULL REFERENCES needs, reviewer TEXT NOT NULL REFERENCES users,
 reason TEXT NOT NULL, at INTEGER NOT NULL, released INTEGER
);
CREATE INDEX open_holds ON safety_holds(need) WHERE released IS NULL;
CREATE INDEX linked_cases ON cases(link_kind,link_id,stage);
CREATE TABLE review_links (
 case_id TEXT PRIMARY KEY REFERENCES cases, term TEXT NOT NULL REFERENCES terms, version INTEGER NOT NULL,
 need TEXT REFERENCES needs, corrected INTEGER, authority TEXT, reason TEXT
);
CREATE TABLE support_notices (
 need TEXT NOT NULL REFERENCES needs, user_id TEXT NOT NULL REFERENCES users, event TEXT NOT NULL,
 PRIMARY KEY(need,user_id,event)
);

CREATE TABLE application_commands (
 member TEXT NOT NULL REFERENCES users, reference TEXT NOT NULL, need TEXT UNIQUE NOT NULL REFERENCES needs,
 digest TEXT NOT NULL, PRIMARY KEY(member,reference)
);
-- Early endings schedule cleanup without scanning all historical agreements.
CREATE TABLE term_cleanup(term TEXT PRIMARY KEY REFERENCES terms);
CREATE TRIGGER schedule_close AFTER UPDATE OF state ON terms WHEN NEW.state='ended' BEGIN
 INSERT OR IGNORE INTO term_cleanup VALUES(NEW.id);
END;
CREATE INDEX open_term_needs ON needs(term) WHERE status IN ('open','draft');
CREATE INDEX subject_outcome ON needs(subject,decision,cooldown_until);
CREATE INDEX linked_reviewer ON cases(reviewer,link_kind,link_id);
CREATE INDEX unclaimed_deadlines ON needs(deadline) WHERE status='finalized';
